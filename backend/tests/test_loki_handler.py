"""
Unit tests for app.loki_handler.

All HTTP calls are mocked via unittest.mock so no real Loki instance is needed.
Tests are synchronous (no async) because LokiHandler itself is threaded, not async.
"""

from __future__ import annotations

import json
import logging
import threading
import urllib.error
from unittest.mock import MagicMock, patch

from app.loki_handler import LokiHandler, _build_line, make_loki_handler

# ── Helpers ───────────────────────────────────────────────────────────────────


def _make_record(
    msg: str = "hello",
    level: int = logging.INFO,
    name: str = "test.logger",
    extra: dict | None = None,
) -> logging.LogRecord:
    """Create a LogRecord without going through a real Logger."""
    record = logging.LogRecord(
        name=name,
        level=level,
        pathname="test_loki_handler.py",
        lineno=1,
        msg=msg,
        args=(),
        exc_info=None,
    )
    if extra:
        for k, v in extra.items():
            setattr(record, k, v)
    return record


def _make_handler(
    url: str = "http://loki:3100", labels: dict | None = None, **kwargs
) -> LokiHandler:
    """Build a LokiHandler whose worker thread is patched out so it never runs."""
    if labels is None:
        labels = {"service": "test"}
    with patch("threading.Thread"):
        h = LokiHandler(url=url, labels=labels, **kwargs)
    return h


# ── Bug 1: Timestamp uses record.created, not time.time_ns() ─────────────────


class TestTimestamp:
    def test_timestamp_uses_record_created(self):
        """_push_batch must derive the Loki timestamp from record.created."""
        record = _make_record()
        expected_ts = str(int(record.created * 1e9))

        captured: list[bytes] = []

        def fake_urlopen(req, timeout=None):
            captured.append(req.data)
            ctx = MagicMock()
            ctx.__enter__ = MagicMock(return_value=ctx)
            ctx.__exit__ = MagicMock(return_value=False)
            return ctx

        handler = _make_handler()
        with patch("urllib.request.urlopen", side_effect=fake_urlopen):
            handler._push_batch([record])

        assert captured, "urlopen was not called"
        payload = json.loads(captured[0])
        ts_in_payload = payload["streams"][0]["values"][0][0]
        assert ts_in_payload == expected_ts

    def test_timestamp_is_not_send_time(self):
        """Loki timestamp must NOT be time.time_ns() called at send time."""
        record = _make_record()
        record.created = 1_700_000_000.123  # a fixed past time

        captured: list[bytes] = []

        def fake_urlopen(req, timeout=None):
            captured.append(req.data)
            ctx = MagicMock()
            ctx.__enter__ = MagicMock(return_value=ctx)
            ctx.__exit__ = MagicMock(return_value=False)
            return ctx

        handler = _make_handler()
        with patch("urllib.request.urlopen", side_effect=fake_urlopen):
            handler._push_batch([record])

        payload = json.loads(captured[0])
        ts_in_payload = int(payload["streams"][0]["values"][0][0])
        expected = int(1_700_000_000.123 * 1e9)
        # Allow 1 ms of float rounding tolerance
        assert abs(ts_in_payload - expected) < 1_000_000


# ── Bug 2: Batching ───────────────────────────────────────────────────────────


class TestBatching:
    def test_multiple_records_sent_in_one_post(self):
        """Several records at different levels must arrive in a single HTTP POST."""
        records = [
            _make_record("msg1", logging.INFO),
            _make_record("msg2", logging.WARNING),
            _make_record("msg3", logging.ERROR),
        ]

        captured: list[bytes] = []

        def fake_urlopen(req, timeout=None):
            captured.append(req.data)
            ctx = MagicMock()
            ctx.__enter__ = MagicMock(return_value=ctx)
            ctx.__exit__ = MagicMock(return_value=False)
            return ctx

        handler = _make_handler()
        with patch("urllib.request.urlopen", side_effect=fake_urlopen):
            handler._push_batch(records)

        # All 3 records → exactly 1 POST
        assert len(captured) == 1
        payload = json.loads(captured[0])
        # Payload contains one stream per level
        assert len(payload["streams"]) == 3

    def test_records_grouped_by_level(self):
        """Records with the same level must be merged into one stream entry."""
        records = [
            _make_record("a", logging.INFO),
            _make_record("b", logging.INFO),
            _make_record("c", logging.ERROR),
        ]

        captured: list[bytes] = []

        def fake_urlopen(req, timeout=None):
            captured.append(req.data)
            ctx = MagicMock()
            ctx.__enter__ = MagicMock(return_value=ctx)
            ctx.__exit__ = MagicMock(return_value=False)
            return ctx

        handler = _make_handler()
        with patch("urllib.request.urlopen", side_effect=fake_urlopen):
            handler._push_batch(records)

        payload = json.loads(captured[0])
        streams_by_level = {
            s["stream"]["level"]: s["values"] for s in payload["streams"]
        }
        assert len(streams_by_level["info"]) == 2
        assert len(streams_by_level["error"]) == 1

    def test_drain_batch_sends_all_queued_records(self):
        """_drain_batch must consume items from the real queue and call _push_batch."""
        handler = _make_handler()
        for i in range(5):
            handler._queue.put_nowait(_make_record(f"msg{i}"))

        batches: list[list] = []

        def fake_push_batch(batch):
            batches.append(batch)

        handler._push_batch = fake_push_batch  # type: ignore[method-assign]
        handler._drain_batch()

        assert len(batches) == 1
        assert len(batches[0]) == 5

    def test_drain_batch_respects_50_record_cap(self):
        """_drain_batch must stop at 50 records even if more are queued."""
        handler = _make_handler()
        for i in range(100):
            handler._queue.put_nowait(_make_record(f"msg{i}"))

        batches: list[list] = []

        def fake_push_batch(batch):
            batches.append(batch)

        handler._push_batch = fake_push_batch  # type: ignore[method-assign]
        handler._drain_batch()

        assert len(batches) == 1
        assert len(batches[0]) == 50
        # Remaining 50 records still in queue
        assert handler._queue.qsize() == 50

    def test_drain_batch_returns_immediately_when_queue_empty(self):
        """_drain_batch must return without calling _push_batch if queue is empty."""
        handler = _make_handler()

        push_called = []

        def fake_push_batch(batch):
            push_called.append(batch)

        handler._push_batch = fake_push_batch  # type: ignore[method-assign]
        handler._drain_batch()

        assert push_called == []

    def test_content_type_header(self):
        """HTTP POST must carry Content-Type: application/json."""
        record = _make_record()
        captured_headers: list[dict] = []

        def fake_urlopen(req, timeout=None):
            captured_headers.append(dict(req.headers))
            ctx = MagicMock()
            ctx.__enter__ = MagicMock(return_value=ctx)
            ctx.__exit__ = MagicMock(return_value=False)
            return ctx

        handler = _make_handler()
        with patch("urllib.request.urlopen", side_effect=fake_urlopen):
            handler._push_batch([record])

        assert captured_headers
        assert captured_headers[0].get("Content-type") == "application/json"

    def test_labels_included_in_stream(self):
        """Static labels passed to the handler must appear on every stream."""
        record = _make_record()
        captured: list[bytes] = []

        def fake_urlopen(req, timeout=None):
            captured.append(req.data)
            ctx = MagicMock()
            ctx.__enter__ = MagicMock(return_value=ctx)
            ctx.__exit__ = MagicMock(return_value=False)
            return ctx

        handler = _make_handler(labels={"service": "myapp", "env": "prod"})
        with patch("urllib.request.urlopen", side_effect=fake_urlopen):
            handler._push_batch([record])

        payload = json.loads(captured[0])
        stream_labels = payload["streams"][0]["stream"]
        assert stream_labels["service"] == "myapp"
        assert stream_labels["env"] == "prod"


# ── Bug 3: Shutdown draining ──────────────────────────────────────────────────


class TestShutdownDraining:
    def test_drain_flushes_queue_after_stop(self):
        """After _stop is set, _drain must continue flushing remaining records."""
        handler = _make_handler(drain_timeout=5)
        # Pre-load 3 records
        for i in range(3):
            handler._queue.put_nowait(_make_record(f"shutdown-msg-{i}"))

        pushed_batches: list[list] = []

        def fake_push_batch(batch):
            pushed_batches.append(batch)

        handler._push_batch = fake_push_batch  # type: ignore[method-assign]

        # Signal stop immediately, then run _drain in a thread
        handler._stop.set()
        t = threading.Thread(target=handler._drain)
        t.start()
        t.join(timeout=5)

        total_pushed = sum(len(b) for b in pushed_batches)
        assert total_pushed == 3, f"Expected 3 records flushed, got {total_pushed}"

    def test_drain_timeout_parameter(self):
        """drain_timeout must be stored and used in close() join."""
        handler = _make_handler(drain_timeout=42)
        assert handler._drain_timeout == 42

    def test_close_sets_stop_and_joins(self):
        """close() must signal stop and join the worker thread."""
        handler = _make_handler(drain_timeout=2)

        stop_set = []
        join_called = []

        original_set = handler._stop.set

        def track_set():
            stop_set.append(True)
            original_set()

        handler._stop.set = track_set  # type: ignore[method-assign]

        original_join = handler._worker.join

        def track_join(**kwargs):
            join_called.append(kwargs)
            original_join(**kwargs)

        handler._worker.join = track_join  # type: ignore[method-assign]

        with patch("urllib.request.urlopen"):
            handler.close()

        assert stop_set, "_stop.set() was not called"
        assert join_called, "_worker.join() was not called"
        assert join_called[0].get("timeout") == 2


# ── make_loki_handler factory ─────────────────────────────────────────────────


class TestFactory:
    def test_factory_returns_loki_handler(self):
        with patch("threading.Thread"):
            h = make_loki_handler(url="http://loki:3100")
        assert isinstance(h, LokiHandler)

    def test_factory_default_drain_timeout(self):
        with patch("threading.Thread"):
            h = make_loki_handler(url="http://loki:3100")
        assert h._drain_timeout == 30

    def test_factory_custom_drain_timeout(self):
        with patch("threading.Thread"):
            h = make_loki_handler(url="http://loki:3100", drain_timeout=60)
        assert h._drain_timeout == 60

    def test_factory_sets_level(self):
        with patch("threading.Thread"):
            h = make_loki_handler(url="http://loki:3100", level=logging.WARNING)
        assert h.level == logging.WARNING

    def test_factory_default_labels(self):
        with patch("threading.Thread"):
            h = make_loki_handler(url="http://loki:3100")
        assert h._labels == {"service": "backend"}

    def test_factory_custom_labels(self):
        with patch("threading.Thread"):
            h = make_loki_handler(
                url="http://loki:3100", labels={"service": "api", "env": "staging"}
            )
        assert h._labels["service"] == "api"


# ── _build_line helper ────────────────────────────────────────────────────────


class TestBuildLine:
    def test_standard_fields_present(self):
        record = _make_record("hello world", logging.ERROR)
        line = _build_line(record)
        assert line["message"] == "hello world"
        assert line["level"] == "ERROR"
        assert line["logger"] == "test.logger"
        assert "ts" in line
        assert "module" in line
        assert "func" in line
        assert "line" in line

    def test_extra_fields_included(self):
        record = _make_record(extra={"match_id": 42, "user_id": 7})
        line = _build_line(record)
        assert line["match_id"] == 42
        assert line["user_id"] == 7

    def test_stdlib_attrs_excluded(self):
        record = _make_record()
        line = _build_line(record)
        # These are internal and should NOT appear as top-level keys
        assert "args" not in line
        assert "exc_text" not in line
        assert "relativeCreated" not in line

    def test_exception_formatted(self):
        try:
            raise ValueError("boom")
        except ValueError:
            import sys

            exc_info = sys.exc_info()

        record = _make_record()
        record.exc_info = exc_info
        line = _build_line(record)
        assert "exception" in line
        assert "ValueError" in line["exception"]
        assert "boom" in line["exception"]


# ── emit: queue behaviour ────────────────────────────────────────────────────


class TestEmit:
    def test_emit_enqueues_record(self):
        handler = _make_handler()
        record = _make_record()
        handler.emit(record)
        assert handler._queue.qsize() == 1

    def test_emit_drops_when_full(self):
        """emit() must not raise when the queue is full."""
        handler = _make_handler(queue_size=2)
        for _ in range(5):
            handler.emit(_make_record())  # should not raise
        assert handler._queue.qsize() == 2

    def test_urlopen_error_does_not_crash_worker(self):
        """URLError from Loki must be swallowed silently."""
        record = _make_record()
        handler = _make_handler()

        with patch(
            "urllib.request.urlopen",
            side_effect=urllib.error.URLError("connection refused"),
        ):
            # Should not raise
            handler._push_batch([record])
