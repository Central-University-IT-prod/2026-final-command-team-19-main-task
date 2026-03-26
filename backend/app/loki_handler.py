"""
Loki logging handler — non-blocking, structured JSON output.

Each log record is serialised as a JSON object so Grafana can parse
individual fields via the LogQL `| json` pipeline:

    {service="backend"} | json | level="error"

Usage (will be wired into main.py later):

    from app.loki_handler import make_loki_handler

    handler = make_loki_handler(
        url="http://loki:3100",
        labels={"service": "backend", "env": "dev"},
    )
    logging.getLogger().addHandler(handler)

Extra context fields can be attached per call-site:

    logger.info("match started", extra={"match_id": 42, "user_id": 7})
    logger.error("payment failed", extra={"amount": 100, "reason": "timeout"})
"""

from __future__ import annotations

import json
import logging
import queue
import threading
import time
import traceback
import urllib.error
import urllib.request
from typing import Any

# Standard LogRecord attrs that are internal bookkeeping, not business context.
_STDLIB_ATTRS: frozenset[str] = frozenset(
    {
        "args",
        "asctime",
        "created",
        "exc_info",
        "exc_text",
        "filename",
        "funcName",
        "levelname",
        "levelno",
        "lineno",
        "message",
        "module",
        "msecs",
        "msg",
        "name",
        "pathname",
        "process",
        "processName",
        "relativeCreated",
        "stack_info",
        "taskName",
        "thread",
        "threadName",
    }
)


class LokiHandler(logging.Handler):
    """
    Logging handler that pushes structured JSON records to Loki.

    Design decisions:
    - emit() enqueues the record and returns immediately — callers never block.
    - A daemon thread drains the queue and POSTs to Loki over plain HTTP.
    - Records are batched (up to 50 per POST, or flushed after 2 s of accumulation).
    - If Loki is unreachable the record is silently dropped (no cascading failure).
    - No third-party dependencies; only stdlib is used.
    """

    def __init__(
        self,
        url: str,
        labels: dict[str, str] | None = None,
        timeout: int = 5,
        queue_size: int = 2_000,
        drain_timeout: int = 30,
    ) -> None:
        super().__init__()
        self._push_url = url.rstrip("/") + "/loki/api/v1/push"
        self._labels: dict[str, str] = labels or {}
        self._timeout = timeout
        self._drain_timeout = drain_timeout

        self._queue: queue.Queue[logging.LogRecord] = queue.Queue(maxsize=queue_size)
        self._stop = threading.Event()
        self._worker = threading.Thread(
            target=self._drain,
            name="loki-handler",
            daemon=True,  # won't block process shutdown
        )
        self._worker.start()

    # ── logging.Handler interface ────────────────────────────────────────────

    def emit(self, record: logging.LogRecord) -> None:
        """Enqueue record; silently drop if the queue is full (never block)."""
        try:
            self._queue.put_nowait(record)
        except queue.Full:
            pass

    def close(self) -> None:
        # log before stopping so operators can see the shutdown in Loki
        logging.getLogger(__name__).debug(
            "LokiHandler shutting down, draining queue (%d records).",
            self._queue.qsize(),
        )
        self._stop.set()
        self._worker.join(timeout=self._drain_timeout)
        super().close()

    # ── Background worker ────────────────────────────────────────────────────

    def _drain(self) -> None:
        while not self._stop.is_set():
            self._drain_batch()
        # flush remaining records on shutdown
        while not self._queue.empty():
            self._drain_batch()

    def _drain_batch(self) -> None:
        """
        Accumulate records from the queue and send them as a single batched POST.
        Stops accumulating when:
          - 50 records are collected, OR
          - 2 seconds have elapsed since the first record arrived (non-blocking poll)
        Never calls time.sleep() — uses non-blocking queue.get_nowait() after the
        first blocking get to avoid sleeping inside the loop.
        """
        batch: list[logging.LogRecord] = []
        deadline = None

        # First record — blocking get (up to 1s so _stop can be checked)
        try:
            record = self._queue.get(timeout=1.0)
            batch.append(record)
            deadline = time.monotonic() + 2.0
        except queue.Empty:
            return  # nothing to send

        # Accumulate more records non-blocking until limit or deadline
        while len(batch) < 50 and time.monotonic() < deadline:
            try:
                batch.append(self._queue.get_nowait())
            except queue.Empty:
                break

        try:
            self._push_batch(batch)
        except Exception:  # noqa: S110
            pass  # never crash the worker — Loki failures must not affect the app

    def _push_batch(self, records: list[logging.LogRecord]) -> None:
        """Send a list of records to Loki in one HTTP POST, grouped by level."""
        # Group by level so each Loki stream has the correct label
        streams: dict[str, list] = {}
        for record in records:
            key = record.levelname.lower()
            if key not in streams:
                streams[key] = []
            line = _build_line(record)
            ts = str(int(record.created * 1e9))  # Bug 1 fix: event time, not send time
            streams[key].append([ts, json.dumps(line, ensure_ascii=False, default=str)])

        payload = {
            "streams": [
                {"stream": {"level": lvl, **self._labels}, "values": vals}
                for lvl, vals in streams.items()
            ]
        }
        body = json.dumps(payload).encode()
        req = urllib.request.Request(  # noqa: S310
            self._push_url,
            data=body,
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        try:
            with urllib.request.urlopen(req, timeout=self._timeout):  # noqa: S310
                pass
        except urllib.error.URLError:
            pass


# ── Helpers ──────────────────────────────────────────────────────────────────


def _build_line(record: logging.LogRecord) -> dict[str, Any]:
    """
    Convert a LogRecord into a flat dict that Grafana can parse with `| json`.

    Fields present in every record:
      ts, level, logger, message, module, func, line

    Optional fields (when present):
      exception  — formatted traceback string
      <key>      — any key passed via extra={} at the call-site
    """
    line: dict[str, Any] = {
        "ts": record.created,  # unix float, sortable
        "level": record.levelname,
        "logger": record.name,
        "message": record.getMessage(),
        "module": record.module,
        "func": record.funcName,
        "line": record.lineno,
    }

    if record.exc_info:
        line["exception"] = "".join(traceback.format_exception(*record.exc_info))

    # Merge extra={} fields the caller attached, skip stdlib internals
    for key, val in record.__dict__.items():
        if key not in _STDLIB_ATTRS and not key.startswith("_"):
            line[key] = val

    return line


def make_loki_handler(
    url: str = "http://loki:3100",
    labels: dict[str, str] | None = None,
    level: int = logging.DEBUG,
    drain_timeout: int = 30,
) -> LokiHandler:
    """
    Factory — returns a ready-to-use LokiHandler.

    Args:
        url:           Base Loki URL (no path needed).
        labels:        Static stream labels applied to every record.
                       Low-cardinality values only (service name, env, etc.).
        level:         Minimum log level forwarded to Loki.
        drain_timeout: Seconds to wait for the worker to finish draining on close().
    """
    handler = LokiHandler(
        url=url,
        labels=labels or {"service": "backend"},
        drain_timeout=drain_timeout,
    )
    handler.setLevel(level)
    return handler
