"""
Async client for the ML bot microservice.
Falls back to the local greedy bot_move() if the service is unavailable.
"""

from __future__ import annotations

import asyncio
import logging

import httpx

from app.config import settings
from app.metrics import game_ml_request_duration_seconds
from app.services.game import best_player_move, bot_move

logger = logging.getLogger(__name__)

BOT_MOVE_MIN_SECONDS = 1.0

# In-memory flag: True = use ML service, False = use greedy bot only.
# Updated at startup (from BotConfig) and on admin PATCH /bot-config.
_bot_use_ml: bool = True


def set_bot_use_ml(value: bool) -> None:
    """Hot-reload the bot algorithm flag. Called by the admin router."""
    global _bot_use_ml
    _bot_use_ml = value
    logger.info("Bot algorithm switched to: %s", "ML" if value else "greedy")


def get_bot_use_ml() -> bool:
    """Return the current bot algorithm flag (True = ML, False = greedy)."""
    return _bot_use_ml


CLUSTERS = [
    "travel_and_discovery",
    "household_and_routine",
    "mobility_and_auto",
    "health_wellness_and_style",
    "leisure_and_growth",
    "finance_and_administrative",
]

# Shared httpx client — reuses TCP connections instead of opening one per request.
# Initialized lazily; closed via close_ml_client() during app shutdown.
_client: httpx.AsyncClient | None = None


def _get_client() -> httpx.AsyncClient:
    global _client
    if _client is None or _client.is_closed:
        _client = httpx.AsyncClient(
            base_url=settings.ml_bot_url,
            timeout=2.0,
        )
    return _client


async def close_ml_client() -> None:
    """Call during app shutdown to release the connection pool."""
    global _client
    if _client is not None:
        await _client.aclose()
        _client = None


async def get_bot_move(state: dict, bot_player_id: int) -> tuple[int, int, int] | None:
    """
    Ask the ML service for the next bot move.
    Returns (card_id, row, col) or None if no moves available.
    Falls back to greedy bot if ML is disabled or the service is unavailable.
    Always takes at least BOT_MOVE_MIN_SECONDS to respond (non-blocking sleep).
    """
    t_start = asyncio.get_event_loop().time()

    result: tuple[int, int, int] | None = None
    if _bot_use_ml:
        try:
            with game_ml_request_duration_seconds.time():
                resp = await _get_client().post(
                    "/predict",
                    json={"state": state, "bot_player_id": bot_player_id},
                )
                if resp.status_code == 200:
                    data = resp.json()
                    if data:
                        result = data["card_id"], data["row"], data["col"]
        except Exception as exc:
            logger.warning(
                "ML bot service unavailable (%s), using greedy fallback", exc
            )

    if result is None:
        # Greedy fallback — run in thread pool to avoid blocking the event loop
        result = await asyncio.to_thread(bot_move, state)

    wait = BOT_MOVE_MIN_SECONDS - (asyncio.get_event_loop().time() - t_start)
    if wait > 0:
        await asyncio.sleep(wait)

    return result


async def get_hint_move(state: dict, player_id: int) -> tuple[int, int, int] | None:
    """
    Ask the ML service for the best move for player_id (used for in-game hints).
    Returns (card_id, row, col) or None if no moves available.
    Falls back to greedy best_player_move on any error.
    No artificial delay — hints should feel instant.
    """
    result: tuple[int, int, int] | None = None
    try:
        with game_ml_request_duration_seconds.time():
            resp = await _get_client().post(
                "/predict",
                json={"state": state, "bot_player_id": player_id},
            )
            if resp.status_code == 200:
                data = resp.json()
                if data:
                    result = data["card_id"], data["row"], data["col"]
    except Exception as exc:
        logger.warning("ML hint service unavailable (%s), using greedy fallback", exc)

    if result is None:
        result = await asyncio.to_thread(best_player_move, state, player_id)

    return result


async def get_cluster(party_rk: int) -> str:
    """
    Ask the ML service for the player's cluster.
    Falls back to deterministic local computation on any error.
    """
    try:
        resp = await _get_client().get(
            "/cluster",
            params={"party_rk": party_rk},
        )
        if resp.status_code == 200:
            data = resp.json()
            return data["cluster"]
    except Exception as exc:
        logger.warning("ML cluster service unavailable (%s), using local fallback", exc)

    return CLUSTERS[party_rk % 6]
