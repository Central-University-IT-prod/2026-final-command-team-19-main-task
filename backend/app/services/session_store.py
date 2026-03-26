"""
Session and match state store backed by Valkey.

Encapsulates all Valkey key construction and provides an async API
for the socket event handlers.
"""

import functools
import json
import logging

from app.valkey import get_valkey

logger = logging.getLogger(__name__)

# TTLs in seconds
_SID_TTL = 86_400  # 24 hours
_MATCH_TTL = 7_200  # 2 hours
_PLAYER_MATCH_TTL = 3_600  # 1 hour


# ── Resilience decorator ────────────────────────────────────────────────────


def _valkey_safe(default_factory):
    """Decorator: if Valkey read fails, log and return default."""

    def decorator(fn):
        @functools.wraps(fn)
        async def wrapper(*args, **kwargs):
            try:
                return await fn(*args, **kwargs)
            except Exception:
                logger.exception("Valkey operation failed in %s", fn.__name__)
                return default_factory()

        return wrapper

    return decorator


# ── SID <-> Player mapping ──────────────────────────────────────────────────


async def register_sid(sid: str, player_id: int) -> None:
    vk = await get_valkey()
    pipe = vk.pipeline()
    pipe.set(f"sess:sid:{sid}", player_id, ex=_SID_TTL)
    pipe.sadd(f"sess:player:{player_id}:sids", sid)
    pipe.expire(f"sess:player:{player_id}:sids", _SID_TTL)
    await pipe.execute()


async def unregister_sid(sid: str) -> int | None:
    vk = await get_valkey()
    player_id_str = await vk.get(f"sess:sid:{sid}")
    if player_id_str is None:
        return None
    player_id = int(player_id_str)
    pipe = vk.pipeline()
    pipe.delete(f"sess:sid:{sid}")
    pipe.srem(f"sess:player:{player_id}:sids", sid)
    await pipe.execute()
    return player_id


@_valkey_safe(lambda: None)
async def get_player_id(sid: str) -> int | None:
    vk = await get_valkey()
    val = await vk.get(f"sess:sid:{sid}")
    return int(val) if val else None


@_valkey_safe(list)
async def get_player_sids(player_id: int) -> list[str]:
    vk = await get_valkey()
    members = await vk.smembers(f"sess:player:{player_id}:sids")
    return list(members)


# ── SID <-> Match mapping ──────────────────────────────────────────────────


async def set_sid_match(sid: str, match_id: int) -> None:
    vk = await get_valkey()
    await vk.set(f"sess:sid_match:{sid}", match_id, ex=_SID_TTL)


@_valkey_safe(lambda: None)
async def get_sid_match(sid: str) -> int | None:
    vk = await get_valkey()
    val = await vk.get(f"sess:sid_match:{sid}")
    return int(val) if val else None


async def remove_sid_match(sid: str) -> int | None:
    vk = await get_valkey()
    val = await vk.getdel(f"sess:sid_match:{sid}")
    return int(val) if val else None


# ── Player <-> Match mapping (survives reconnects) ──────────────────────────


async def set_player_match(player_id: int, match_id: int) -> None:
    vk = await get_valkey()
    await vk.set(f"sess:player_match:{player_id}", match_id, ex=_PLAYER_MATCH_TTL)


@_valkey_safe(lambda: None)
async def get_player_match(player_id: int) -> int | None:
    vk = await get_valkey()
    val = await vk.get(f"sess:player_match:{player_id}")
    return int(val) if val else None


async def remove_player_match(player_id: int) -> None:
    vk = await get_valkey()
    await vk.delete(f"sess:player_match:{player_id}")


# ── Match rooms ─────────────────────────────────────────────────────────────


async def add_to_match_room(match_id: int, sid: str) -> None:
    vk = await get_valkey()
    await vk.sadd(f"match:room:{match_id}", sid)
    await vk.expire(f"match:room:{match_id}", _MATCH_TTL)


async def remove_from_match_room(match_id: int, sid: str) -> None:
    vk = await get_valkey()
    await vk.srem(f"match:room:{match_id}", sid)


@_valkey_safe(set)
async def get_match_room_sids(match_id: int) -> set[str]:
    vk = await get_valkey()
    return await vk.smembers(f"match:room:{match_id}")


async def delete_match_room(match_id: int) -> None:
    vk = await get_valkey()
    await vk.delete(f"match:room:{match_id}")


# ── Active game state ───────────────────────────────────────────────────────


async def set_game_state(match_id: int, state: dict) -> None:
    vk = await get_valkey()
    await vk.set(f"match:state:{match_id}", json.dumps(state), ex=_MATCH_TTL)


@_valkey_safe(lambda: None)
async def get_game_state(match_id: int) -> dict | None:
    vk = await get_valkey()
    val = await vk.get(f"match:state:{match_id}")
    return json.loads(val) if val else None


async def delete_game_state(match_id: int) -> None:
    vk = await get_valkey()
    await vk.delete(f"match:state:{match_id}")


# ── Move buffer (batch audit log) ────────────────────────────────────────────


async def buffer_move(match_id: int, move_data: dict) -> None:
    """Append a move record to the match's Valkey buffer (written to PG on finish)."""
    vk = await get_valkey()
    await vk.rpush(f"match:moves:{match_id}", json.dumps(move_data))
    await vk.expire(f"match:moves:{match_id}", _MATCH_TTL)


@_valkey_safe(list)
async def flush_move_buffer(match_id: int) -> list[dict]:
    """Pop all buffered moves and delete the key. Returns list of move dicts."""
    vk = await get_valkey()
    moves = await vk.lrange(f"match:moves:{match_id}", 0, -1)
    if moves:
        await vk.delete(f"match:moves:{match_id}")
    return [json.loads(m) for m in moves]


async def delete_move_buffer(match_id: int) -> None:
    vk = await get_valkey()
    await vk.delete(f"match:moves:{match_id}")


# ── Matchmaking queue (sorted-set based) ───────────────────────────────────

_QUEUE_ENTRY_TTL = 120  # 2 minutes max queue lifetime


async def mm_enqueue(entry: dict) -> None:
    """Add player to the matchmaking sorted set, scored by rating."""
    vk = await get_valkey()
    player_id = entry["player_id"]
    entry_json = json.dumps(entry)
    await vk.zadd("mm:ratings", {str(player_id): entry["rating"]})
    await vk.set(f"mm:entry:{player_id}", entry_json, ex=_QUEUE_ENTRY_TTL)
    await vk.sadd("mm:active", str(player_id))


async def mm_dequeue(player_id: int) -> dict | None:
    """Remove a player from the matchmaking queue. Returns entry or None."""
    vk = await get_valkey()
    entry_json = await vk.get(f"mm:entry:{player_id}")
    await vk.zrem("mm:ratings", str(player_id))
    await vk.delete(f"mm:entry:{player_id}")
    await vk.srem("mm:active", str(player_id))
    return json.loads(entry_json) if entry_json else None


@_valkey_safe(lambda: False)
async def mm_is_queued(player_id: int) -> bool:
    """O(1) check if player is in queue."""
    vk = await get_valkey()
    return await vk.sismember("mm:active", str(player_id))


@_valkey_safe(list)
async def mm_find_in_range(
    min_rating: int, max_rating: int, exclude_player_id: int
) -> list[dict]:
    """Find all queue entries within a rating range, excluding a player."""
    vk = await get_valkey()
    members = await vk.zrangebyscore("mm:ratings", min_rating, max_rating)
    entries = []
    for pid_str in members:
        if int(pid_str) == exclude_player_id:
            continue
        raw = await vk.get(f"mm:entry:{pid_str}")
        if raw:
            entries.append(json.loads(raw))
    return entries


@_valkey_safe(list)
async def mm_get_all_entries() -> list[dict]:
    """Get all queue entries (for the background tick)."""
    vk = await get_valkey()
    members = await vk.zrangebyscore("mm:ratings", "-inf", "+inf")
    entries = []
    for pid_str in members:
        raw = await vk.get(f"mm:entry:{pid_str}")
        if raw:
            entries.append(json.loads(raw))
    return entries


async def mm_remove_pair(
    player1_id: int, player2_id: int
) -> tuple[dict | None, dict | None]:
    """Remove two players from the queue."""
    e1 = await mm_dequeue(player1_id)
    e2 = await mm_dequeue(player2_id)
    return e1, e2


# ── Timer metadata ──────────────────────────────────────────────────────────


async def set_bot_timer_flag(sid: str, ttl: int) -> None:
    vk = await get_valkey()
    await vk.set(f"timer:bot:{sid}", "1", ex=ttl)


async def remove_bot_timer_flag(sid: str) -> None:
    vk = await get_valkey()
    await vk.delete(f"timer:bot:{sid}")


async def set_disconnect_timer_flag(player_id: int, match_id: int, ttl: int) -> None:
    vk = await get_valkey()
    await vk.set(f"timer:disconnect:{player_id}", str(match_id), ex=ttl)


@_valkey_safe(lambda: None)
async def get_disconnect_timer_flag(player_id: int) -> int | None:
    vk = await get_valkey()
    val = await vk.get(f"timer:disconnect:{player_id}")
    return int(val) if val else None


async def remove_disconnect_timer_flag(player_id: int) -> None:
    vk = await get_valkey()
    await vk.delete(f"timer:disconnect:{player_id}")


# ── Match cleanup helper ───────────────────────────────────────────────────


async def cleanup_match(match_id: int, player1_id: int, player2_id: int | None) -> None:
    """Remove all Valkey state for a finished/abandoned match."""
    await delete_game_state(match_id)
    await delete_match_room(match_id)
    await delete_move_buffer(match_id)
    await remove_player_match(player1_id)
    if player2_id:
        await remove_player_match(player2_id)
