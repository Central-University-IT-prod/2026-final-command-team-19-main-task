"""
Fair matchmaking service for Triple Triad.

Algorithm: Expanding-window rating match with quality scoring.
Runs a background asyncio task that ticks every TICK_INTERVAL seconds,
scanning the queue and pairing players by skill proximity.
"""

import asyncio
import logging
import time
from dataclasses import dataclass

from app.services import session_store as ss

logger = logging.getLogger(__name__)

# ── Configuration defaults ────────────────────────────────────────────────

BASE_RANGE = 50
MAX_RANGE = 500
EXPANSION_RATE = 40
BOT_THRESHOLD = 10.0
TICK_INTERVAL = 1.0
NEW_PLAYER_MATCHES = 5
W_RATING = 0.7
W_WAIT = 0.3
MIN_QUALITY = 0.3
EXTREME_LOW = 800
EXTREME_HIGH = 1800
EXTREME_BASE_RANGE = 100
EXTREME_EXPANSION_RATE = 25


@dataclass
class MatchmakingParams:
    """Runtime-configurable matchmaking parameters (loaded from DB)."""

    base_range: int = BASE_RANGE
    max_range: int = MAX_RANGE
    expansion_rate: int = EXPANSION_RATE
    bot_threshold: float = BOT_THRESHOLD
    new_player_matches: int = NEW_PLAYER_MATCHES
    w_rating: float = W_RATING
    w_wait: float = W_WAIT
    min_quality: float = MIN_QUALITY
    extreme_low: int = EXTREME_LOW
    extreme_high: int = EXTREME_HIGH
    extreme_base_range: int = EXTREME_BASE_RANGE
    extreme_expansion_rate: int = EXTREME_EXPANSION_RATE
    disconnect_grace_seconds: int = 30


_DEFAULT_PARAMS = MatchmakingParams()


@dataclass
class MatchCandidate:
    player1_entry: dict
    player2_entry: dict
    quality_score: float
    rating_diff: int


def compute_search_range(
    rating: int,
    elapsed_seconds: float,
    total_matches: int,
    params: MatchmakingParams | None = None,
) -> tuple[int, int]:
    """Compute the [min, max] rating range for a player's search."""
    p = params or _DEFAULT_PARAMS
    if total_matches < p.new_player_matches:
        base = p.base_range // 2
        rate = p.expansion_rate // 2
        cap = p.max_range // 2
    elif rating <= p.extreme_low or rating >= p.extreme_high:
        base = p.extreme_base_range
        rate = p.extreme_expansion_rate
        cap = p.max_range
    else:
        base = p.base_range
        rate = p.expansion_rate
        cap = p.max_range

    expanded = min(base + (elapsed_seconds * rate), cap)
    return (
        max(0, int(rating - expanded)),
        int(rating + expanded),
    )


def score_match(
    entry_a: dict,
    entry_b: dict,
    now: float,
    params: MatchmakingParams | None = None,
) -> float:
    """
    Score a potential match on [0.0, 1.0].
    Higher = better match quality.
    """
    p = params or _DEFAULT_PARAMS
    rating_diff = abs(entry_a["rating"] - entry_b["rating"])

    wait_a = now - entry_a.get("enqueue_time", now)
    wait_b = now - entry_b.get("enqueue_time", now)
    max_wait = max(wait_a, wait_b)

    # Use the range of the longer-waiting player
    longer = entry_a if wait_a >= wait_b else entry_b
    total_matches = min(
        entry_a.get("total_matches", 999),
        entry_b.get("total_matches", 999),
    )
    _, range_max = compute_search_range(longer["rating"], max_wait, total_matches, p)
    effective_range = range_max - longer["rating"]
    effective_range = max(effective_range, 1)

    rating_closeness = max(0.0, 1.0 - (rating_diff / effective_range))

    if max_wait > 0:
        wait_balance = min(wait_a, wait_b) / max_wait
    else:
        wait_balance = 1.0

    return p.w_rating * rating_closeness + p.w_wait * wait_balance


class Matchmaker:
    """
    Background matchmaking engine.

    Usage:
        mm = Matchmaker(on_match_found=callback, on_bot_fallback=callback)
        mm.start()
        mm.stop()
    """

    def __init__(
        self,
        on_match_found,
        on_bot_fallback,
        params: MatchmakingParams | None = None,
    ):
        self._on_match_found = on_match_found
        self._on_bot_fallback = on_bot_fallback
        self.params: MatchmakingParams = params or MatchmakingParams()
        self._task: asyncio.Task | None = None
        self._running = False

    def update_params(self, params: MatchmakingParams) -> None:
        """Hot-reload matchmaking parameters (called when admin updates config)."""
        self.params = params
        logger.info("Matchmaking params updated: %s", params)

    def start(self):
        if self._task is None:
            self._running = True
            self._task = asyncio.create_task(self._tick_loop())
            logger.info("Matchmaker started")

    def stop(self):
        self._running = False
        if self._task:
            self._task.cancel()
            self._task = None
            logger.info("Matchmaker stopped")

    async def _tick_loop(self):
        while self._running:
            try:
                await self._tick()
            except Exception:
                logger.exception("Matchmaker tick error")
            await asyncio.sleep(TICK_INTERVAL)

    async def _tick(self):
        """One matchmaking cycle: scan queue, pair best matches, bot-fallback stragglers."""
        entries = await ss.mm_get_all_entries()
        if len(entries) < 1:
            return

        p = self.params
        now = time.time()
        paired: set[int] = set()

        # Sort by enqueue time ascending (longest-waiting players get priority)
        entries.sort(key=lambda e: e.get("enqueue_time", now))

        # Phase 1: Find PvP matches
        for i, entry_a in enumerate(entries):
            if entry_a["player_id"] in paired:
                continue

            elapsed_a = now - entry_a.get("enqueue_time", now)
            min_r, max_r = compute_search_range(
                entry_a["rating"],
                elapsed_a,
                entry_a.get("total_matches", 999),
                p,
            )

            best_match: MatchCandidate | None = None

            for j, entry_b in enumerate(entries):
                if i == j or entry_b["player_id"] in paired:
                    continue
                if entry_b["player_id"] == entry_a["player_id"]:
                    continue

                # Check if B is within A's range
                if not (min_r <= entry_b["rating"] <= max_r):
                    continue

                # Also check if A is within B's range (mutual acceptance)
                elapsed_b = now - entry_b.get("enqueue_time", now)
                min_r_b, max_r_b = compute_search_range(
                    entry_b["rating"],
                    elapsed_b,
                    entry_b.get("total_matches", 999),
                    p,
                )
                if not (min_r_b <= entry_a["rating"] <= max_r_b):
                    continue

                # New player protection
                a_new = entry_a.get("total_matches", 999) < p.new_player_matches
                b_new = entry_b.get("total_matches", 999) < p.new_player_matches
                if a_new != b_new:
                    continue

                quality = score_match(entry_a, entry_b, now, p)
                rating_diff = abs(entry_a["rating"] - entry_b["rating"])

                if quality >= p.min_quality:
                    if best_match is None or quality > best_match.quality_score:
                        best_match = MatchCandidate(
                            entry_a, entry_b, quality, rating_diff
                        )

            if best_match:
                paired.add(best_match.player1_entry["player_id"])
                paired.add(best_match.player2_entry["player_id"])
                await ss.mm_remove_pair(
                    best_match.player1_entry["player_id"],
                    best_match.player2_entry["player_id"],
                )
                await self._on_match_found(
                    best_match.player1_entry,
                    best_match.player2_entry,
                )
                logger.info(
                    "Matched player %s (rating=%d) vs %s (rating=%d) "
                    "quality=%.2f diff=%d",
                    best_match.player1_entry["player_id"],
                    best_match.player1_entry["rating"],
                    best_match.player2_entry["player_id"],
                    best_match.player2_entry["rating"],
                    best_match.quality_score,
                    best_match.rating_diff,
                    extra={
                        "event": "mm_match_found",
                        "player1_id": best_match.player1_entry["player_id"],
                        "player2_id": best_match.player2_entry["player_id"],
                        "player1_rating": best_match.player1_entry["rating"],
                        "player2_rating": best_match.player2_entry["rating"],
                        "rating_diff": best_match.rating_diff,
                        "quality": round(best_match.quality_score, 3),
                    },
                )

        # Phase 2: Bot fallback for long-waiters
        for entry in entries:
            if entry["player_id"] in paired:
                continue
            elapsed = now - entry.get("enqueue_time", now)
            if elapsed >= p.bot_threshold:
                await ss.mm_dequeue(entry["player_id"])
                await self._on_bot_fallback(entry)
                logger.info(
                    "Bot fallback for player %s after %.1fs wait",
                    entry["player_id"],
                    elapsed,
                    extra={
                        "event": "mm_bot_fallback",
                        "player_id": entry["player_id"],
                        "wait_seconds": round(elapsed, 1),
                        "rating": entry.get("rating"),
                    },
                )
