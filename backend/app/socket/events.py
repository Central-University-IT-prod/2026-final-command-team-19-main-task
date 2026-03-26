"""
Socket.IO event handlers — matchmaking + Triple Triad game loop.

Client → Server events:
  search_match          {}                            — join matchmaking queue
  cancel_search         {}                            — leave queue before match found
  make_move             {match_id, card_id, row, col} — place a card on the board
  request_state         {match_id}                    — re-sync full game state
  request_hint          {match_id}                    — get best move hint (bot matches only)
  send_friend_request   {username}                    — send friend request in real-time
  accept_friend_request {request_id}                  — accept incoming friend request
  decline_friend_request {request_id}                 — decline incoming friend request
  cancel_friend_request {request_id}                  — cancel outgoing friend request

Server → Client events:
  searching               {}                                    — queued, waiting for opponent
  match_found             {match_id, opponent, my_hand,         — match is ready
                            opponent_hand_count, board,
                            my_turn, current_turn_player_id}
  move_result             {new_state, captured, is_finished}   — after every move (both players)
  match_finished          {result, player1_id, player2_id,      — game over
                            player1_score, player2_score,
                            player1_rating_delta, player2_rating_delta}
  hint                    {card_id, row, col}                  — suggested best move (bot matches only)
  opponent_disconnected   {}                                    — opponent left mid-game
  friend_request_received {FriendRequestOut}                   — incoming friend request (push)
  friend_request_updated  {FriendRequestOut}                   — request status changed
  error                   {message}
"""

import asyncio
import logging
import random
import time
from datetime import datetime, timedelta

import socketio
from fastapi import HTTPException
from sqlalchemy import and_, or_, select

from app.config import settings
from app.database import AsyncSessionLocal
from app.metrics import (
    game_active_matches,
    game_connected_players,
    game_match_duration_seconds,
    game_matches_total,
    game_matchmaking_bot_fallback_total,
    game_matchmaking_queue_size,
    game_matchmaking_wait_seconds,
    game_moves_total,
)
from app.models.bot import BotMatchRecord
from app.models.card import Card
from app.models.deck import Deck
from app.models.friend import (
    FriendChallenge,
    FriendChallengeStatus,
    FriendRequest,
)
from app.models.match import Match, MatchMove, MatchResult, MatchStatus, MatchType
from app.models.rating_config import RatingConfig
from app.models.stats import PlayerStats
from app.models.user import Player
from app.services import friends as friends_svc
from app.services import session_store as ss
from app.services.auth import decode_token
from app.services.friends import ensure_are_friends
from app.services.game import (
    apply_move,
    bot_first_move,
    compute_rating_delta,
    initial_game_state,
)
from app.services.matchmaking import (
    Matchmaker,
    MatchmakingParams,
    compute_search_range,
    score_match,
)
from app.services.ml_client import get_bot_move, get_bot_use_ml, get_hint_move
from app.services.season import get_league_for_rating
from app.services.shop import compute_currency_reward

logger = logging.getLogger(__name__)

sio = socketio.AsyncServer(
    async_mode="asgi",
    cors_allowed_origins=settings.cors_origins,
    logger=False,
    engineio_logger=False,
)

# ── Process-local asyncio.Task dicts (cannot be serialized to Valkey) ────────

# player_id → asyncio.Task (grace-period timer before abandoning match)
_disconnect_timers: dict[int, asyncio.Task] = {}

# Matchmaker instance (initialized via init_matchmaker)
_matchmaker: Matchmaker | None = None

BOT_WAIT_SECONDS = (
    10  # kept for legacy reference; actual value comes from _matchmaker.params
)
DISCONNECT_GRACE_SECONDS = 30  # fallback when matchmaker not yet initialized
FRIEND_CHALLENGE_TTL_SECONDS = 900


def _grace_seconds() -> int:
    """Return the current disconnect grace period from matchmaker config."""
    return (
        _matchmaker.params.disconnect_grace_seconds
        if _matchmaker
        else DISCONNECT_GRACE_SECONDS
    )


# ── Helpers ──────────────────────────────────────────────────────────────────


def _card_to_hand_entry(card: Card) -> dict:
    return {
        "card_id": card.id,
        "name": card.name,
        "top": card.top,
        "right": card.right,
        "bottom": card.bottom,
        "left": card.left,
        "rarity": card.rarity.value,
        "category": card.category.value,
        "image_url": card.image_url,
        "description": card.description,
    }


async def _active_sids_for_player(player_id: int) -> list[str]:
    return await ss.get_player_sids(player_id)


def _entry_sids(entry: dict) -> list[str]:
    sids = entry.get("sids")
    if sids is not None:
        return [sid for sid in sids if sid]
    sid = entry.get("sid")
    return [sid] if sid else []


async def _emit_to_player(player_id: int, event: str, payload: dict) -> None:
    for sid in await _active_sids_for_player(player_id):
        await sio.emit(event, payload, to=sid)


def _player_payload(player: Player) -> dict:
    return {
        "id": player.id,
        "party_rk": player.party_rk,
        "username": player.username,
        "avatar_url": player.avatar_url,
        "rating": player.rating,
        "league": player.league,
    }


def _challenge_payload(
    challenge: FriendChallenge, challenger: Player, challenged: Player
) -> dict:
    return {
        "id": challenge.id,
        "status": challenge.status.value,
        "match_id": challenge.match_id,
        "created_at": challenge.created_at.isoformat()
        if challenge.created_at
        else None,
        "responded_at": (
            challenge.responded_at.isoformat() if challenge.responded_at else None
        ),
        "expires_at": challenge.expires_at.isoformat()
        if challenge.expires_at
        else None,
        "challenger": _player_payload(challenger),
        "challenged": _player_payload(challenged),
    }


def _request_payload(request: FriendRequest, sender: Player, receiver: Player) -> dict:
    return {
        "id": request.id,
        "status": request.status.value,
        "created_at": request.created_at.isoformat() if request.created_at else None,
        "responded_at": (
            request.responded_at.isoformat() if request.responded_at else None
        ),
        "sender": _player_payload(sender),
        "receiver": _player_payload(receiver),
    }


async def _load_player_and_hand(
    player_id: int, db
) -> tuple[Player | None, int | None, list[dict] | None]:
    """Return (player, deck_id, hand_list) or (player, None, None) if no active deck."""
    p_res = await db.execute(select(Player).where(Player.id == player_id))
    player = p_res.scalar_one_or_none()
    if not player:
        return None, None, None

    deck_res = await db.execute(
        select(Deck).where(Deck.player_id == player_id, Deck.is_active == True)  # noqa: E712
    )
    deck = deck_res.scalar_one_or_none()
    if not deck or len(deck.cards) < 5:
        return player, None, None

    hand = [
        _card_to_hand_entry(dc.card) for dc in sorted(deck.cards, key=lambda x: x.slot)
    ]
    return player, deck.id, hand


async def _create_and_announce_match(
    p1: dict,
    p2: dict,
    db,
    is_bot: bool = False,
    match_type: MatchType = MatchType.RANKED,
    announce_event: str = "match_found",
) -> Match:
    """Create Match row, join both sids to a room, emit match_found."""
    state = initial_game_state(p1["player_id"], p2["player_id"], p1["hand"], p2["hand"])

    # If bot goes first — apply its opening move so the player always acts next
    if is_bot and state["current_turn"] == 2:
        state = await asyncio.to_thread(bot_first_move, state)

    p1_goes_first = state["current_turn"] == 1

    match = Match(
        player1_id=p1["player_id"],
        player2_id=p2["player_id"] if not is_bot else None,
        player1_deck_id=p1["deck_id"],
        player2_deck_id=p2["deck_id"] if not is_bot else None,
        status=MatchStatus.IN_PROGRESS,
        game_state=state,
        current_turn=state["current_turn"],
        is_bot_match=is_bot,
        match_type=match_type,
        is_rated=match_type == MatchType.RANKED,
        started_at=datetime.utcnow(),
    )
    db.add(match)
    await db.commit()
    await db.refresh(match)
    logger.info(
        "match_started match_id=%s p1=%s p2=%s type=%s is_bot=%s",
        match.id,
        p1["player_id"],
        p2["player_id"],
        match_type.value,
        is_bot,
        extra={
            "event": "match_started",
            "match_id": match.id,
            "player1_id": p1["player_id"],
            "player2_id": p2["player_id"] if not is_bot else None,
            "match_type": match_type.value,
            "is_bot": is_bot,
        },
    )
    game_active_matches.inc()

    # Store game state + metadata in Valkey for fast access during gameplay
    state["_is_bot_match"] = is_bot
    state["_match_type"] = match_type.value
    state["_is_rated"] = match_type == MatchType.RANKED
    await ss.set_game_state(match.id, state)

    # Set player→match mappings in Valkey
    await ss.set_player_match(p1["player_id"], match.id)
    if not is_bot:
        await ss.set_player_match(p2["player_id"], match.id)

    room = f"match_{match.id}"
    # Always fetch fresh sids from Valkey — entry sids may be stale if the
    # player reconnected (e.g. page navigation) since they were enqueued.
    p1_sids = await _active_sids_for_player(p1["player_id"]) or _entry_sids(p1)
    p2_sids = (
        []
        if is_bot
        else (await _active_sids_for_player(p2["player_id"]) or _entry_sids(p2))
    )

    for player_sid in p1_sids:
        await sio.enter_room(player_sid, room)
        await ss.set_sid_match(player_sid, match.id)
        await ss.add_to_match_room(match.id, player_sid)
    for player_sid in p2_sids:
        await sio.enter_room(player_sid, room)
        await ss.set_sid_match(player_sid, match.id)
        await ss.add_to_match_room(match.id, player_sid)

    first_player_id = p1["player_id"] if p1_goes_first else p2["player_id"]
    base = {
        "match_id": match.id,
        "board": state["board"],
        "opponent_hand_count": 5,
        "current_turn_player_id": first_player_id,
        "match_type": match.match_type.value,
        "is_rated": match.is_rated,
    }

    player1_payload = {
        **base,
        "my_hand": state["player1_hand"],
        "my_turn": p1_goes_first,
        "opponent": {
            "party_rk": str(p2["party_rk"]),
            "username": p2["username"],
            "rating": p2["rating"],
        },
    }
    for player_sid in p1_sids:
        await sio.emit(announce_event, player1_payload, to=player_sid)

    if not is_bot:
        player2_payload = {
            **base,
            "my_hand": state["player2_hand"],
            "my_turn": not p1_goes_first,
            "opponent": {
                "party_rk": str(p1["party_rk"]),
                "username": p1["username"],
                "rating": p1["rating"],
            },
        }
        for player_sid in p2_sids:
            await sio.emit(announce_event, player2_payload, to=player_sid)

    return match


async def _on_match_found(entry1: dict, entry2: dict) -> None:
    """Callback when the matchmaker pairs two players."""
    now = time.time()
    for entry in (entry1, entry2):
        wait = now - entry.get("enqueue_time", now)
        game_matchmaking_wait_seconds.observe(wait)
    game_matchmaking_queue_size.dec()
    game_matchmaking_queue_size.dec()
    async with AsyncSessionLocal() as db:
        await _create_and_announce_match(entry1, entry2, db, is_bot=False)


async def _on_bot_fallback(entry: dict) -> None:
    """Callback when the matchmaker decides a player should face a bot."""
    wait = time.time() - entry.get("enqueue_time", time.time())
    game_matchmaking_wait_seconds.observe(wait)
    game_matchmaking_bot_fallback_total.inc()
    game_matchmaking_queue_size.dec()
    sids = _entry_sids(entry)
    if not sids:
        sids = await _active_sids_for_player(entry["player_id"])
    sid = sids[0] if sids else None
    if not sid:
        return

    async with AsyncSessionLocal() as db:
        cards_res = await db.execute(select(Card))
        all_cards = cards_res.scalars().all()
        if not all_cards:
            await sio.emit("error", {"message": "No cards available for bot"}, to=sid)
            return

        bot_cards = random.sample(all_cards, min(5, len(all_cards)))
        bot_hand = [_card_to_hand_entry(c) for c in bot_cards]

        bot_entry = {
            "sid": "",
            "player_id": 0,
            "party_rk": "BOT",
            "username": "\u0411\u043e\u0442",
            "rating": entry.get("rating", 1000),
            "deck_id": None,
            "hand": bot_hand,
        }

        await _create_and_announce_match(entry, bot_entry, db, is_bot=True)


async def init_bot_config() -> None:
    """Load BotConfig from DB on startup and apply the use_ml flag."""
    from app.models.bot import BotConfig
    from app.services.ml_client import set_bot_use_ml

    async with AsyncSessionLocal() as db:
        cfg = await db.get(BotConfig, 1)
    if cfg is not None:
        set_bot_use_ml(cfg.use_ml)
        logger.info(
            "Bot algorithm loaded from DB: %s", "ML" if cfg.use_ml else "greedy"
        )


async def init_matchmaker() -> Matchmaker:
    """Create and start the global matchmaker instance, loading config from DB."""
    from app.models.admin import MatchmakingConfig

    global _matchmaker
    async with AsyncSessionLocal() as db:
        cfg = await db.get(MatchmakingConfig, 1)
    params = (
        MatchmakingParams(
            base_range=cfg.base_range,
            max_range=cfg.max_range,
            expansion_rate=cfg.expansion_rate,
            bot_threshold=cfg.bot_threshold,
            new_player_matches=cfg.new_player_matches,
            w_rating=cfg.w_rating,
            w_wait=cfg.w_wait,
            min_quality=cfg.min_quality,
            extreme_low=cfg.extreme_low,
            extreme_high=cfg.extreme_high,
            extreme_base_range=cfg.extreme_base_range,
            extreme_expansion_rate=cfg.extreme_expansion_rate,
            disconnect_grace_seconds=cfg.disconnect_grace_seconds,
        )
        if cfg
        else MatchmakingParams()
    )
    _matchmaker = Matchmaker(
        on_match_found=_on_match_found,
        on_bot_fallback=_on_bot_fallback,
        params=params,
    )
    _matchmaker.start()
    return _matchmaker


def get_matchmaker() -> Matchmaker | None:
    """Return the running matchmaker instance (for admin config hot-reload)."""
    return _matchmaker


def stop_matchmaker() -> None:
    """Stop the global matchmaker instance."""
    global _matchmaker
    if _matchmaker:
        _matchmaker.stop()
        _matchmaker = None


async def _finish_match(match: Match, state: dict, db) -> tuple[int, int, int, int]:
    """
    Update match status, result, player ratings and award currency to the winner.
    Returns (p1_rating_delta, p2_rating_delta, p1_currency_reward, p2_currency_reward).
    """
    match.status = MatchStatus.FINISHED
    match.finished_at = datetime.utcnow()
    match.result = MatchResult(state["result"])

    p1_delta = 0
    p2_delta = 0
    p1_currency = 0
    p2_currency = 0

    if match.match_type == MatchType.RANKED and match.player2_id:
        p1_res = await db.execute(select(Player).where(Player.id == match.player1_id))
        p1: Player = p1_res.scalar_one_or_none()
        p2_res = await db.execute(select(Player).where(Player.id == match.player2_id))
        p2: Player = p2_res.scalar_one_or_none()

        if p1 and p2:
            _cfg = await db.get(RatingConfig, 1)
            _k = _cfg.k_factor if _cfg else 32.0
            _min_d = _cfg.min_delta if _cfg else -50
            _max_d = _cfg.max_delta if _cfg else 50
            if state["result"] == "player1_win":
                d_w, d_l = compute_rating_delta(
                    p1.rating, p2.rating, _k, _min_d, _max_d
                )
                p1.rating += d_w
                p1.wins += 1
                p2.rating = max(0, p2.rating + d_l)
                p2.losses += 1
                p1_delta, p2_delta = d_w, d_l
                # Award currency to winner based on loser's rating
                p1_currency = compute_currency_reward(p2.rating)
                p1.currency += p1_currency
                p1.currency_earned += p1_currency
            elif state["result"] == "player2_win":
                d_w, d_l = compute_rating_delta(
                    p2.rating, p1.rating, _k, _min_d, _max_d
                )
                p2.rating += d_w
                p2.wins += 1
                p1.rating = max(0, p1.rating + d_l)
                p1.losses += 1
                p1_delta, p2_delta = d_l, d_w
                # Award currency to winner based on loser's rating
                p2_currency = compute_currency_reward(p1.rating)
                p2.currency += p2_currency
                p2.currency_earned += p2_currency
            else:
                p1.draws += 1
                p2.draws += 1

            if _cfg:
                p1.league = get_league_for_rating(p1.rating, _cfg)
                p2.league = get_league_for_rating(p2.rating, _cfg)

            # Update max_rating in PlayerStats for both players
            await _update_max_rating(db, p1.id, p1.rating)
            await _update_max_rating(db, p2.id, p2.rating)

    elif match.is_bot_match:
        # Award currency for bot match wins (no rating change)
        p1_res = await db.execute(select(Player).where(Player.id == match.player1_id))
        p1: Player = p1_res.scalar_one_or_none()
        if p1 and state["result"] == "player1_win":
            _cfg = await db.get(RatingConfig, 1)
            bot_rating = p1.rating  # use player's own rating as base
            p1_currency = compute_currency_reward(bot_rating, _cfg)
            p1.currency += p1_currency
            p1.currency_earned += p1_currency

        # Record bot match result for admin winrate tracking
        # Bot is always player2; player1_win → bot lost, player2_win → bot won
        _bot_result = state["result"]
        if _bot_result == "player2_win":
            _record_result = "win"
        elif _bot_result == "player1_win":
            _record_result = "loss"
        else:
            _record_result = "draw"
        _algorithm = "ml" if get_bot_use_ml() else "greedy"
        db.add(BotMatchRecord(result=_record_result, algorithm=_algorithm))

    match.player1_rating_delta = p1_delta
    match.player2_rating_delta = p2_delta

    # Prometheus metrics
    if match.started_at:
        duration = (datetime.utcnow() - match.started_at).total_seconds()
        game_match_duration_seconds.observe(duration)
    mode = "bot" if match.is_bot_match else "pvp"
    game_matches_total.labels(result=state["result"], mode=mode).inc()
    game_active_matches.dec()

    # Log match outcome for Grafana / ML training data
    wait_time = (
        (match.finished_at - match.started_at).total_seconds()
        if match.finished_at and match.started_at
        else 0
    )
    logger.info(
        "match_finished match_id=%s result=%s p1_delta=%+d p2_delta=%+d duration=%.1fs",
        match.id,
        state["result"],
        p1_delta,
        p2_delta,
        wait_time,
        extra={
            "event": "match_finished",
            "match_id": match.id,
            "result": state["result"],
            "match_type": match.match_type.value,
            "player1_id": match.player1_id,
            "player2_id": match.player2_id,
            "player1_delta": p1_delta,
            "player2_delta": p2_delta,
            "player1_score": state["player1_captured"],
            "player2_score": state["player2_captured"],
            "player1_currency": p1_currency,
            "player2_currency": p2_currency,
            "duration_seconds": round(wait_time, 1),
        },
    )

    return p1_delta, p2_delta, p1_currency, p2_currency


async def _update_max_rating(db, player_id: int, new_rating: int) -> None:
    res = await db.execute(
        select(PlayerStats).where(PlayerStats.player_id == player_id)
    )
    stats = res.scalar_one_or_none()
    if stats is None:
        stats = PlayerStats(player_id=player_id, max_rating=new_rating)
        db.add(stats)
    elif new_rating > stats.max_rating:
        stats.max_rating = new_rating


def _strip_metadata(state: dict) -> dict:
    """Return a copy of state without internal _-prefixed metadata keys."""
    return {k: v for k, v in state.items() if not k.startswith("_")}


# ── Connection lifecycle ─────────────────────────────────────────────────────


@sio.event
async def connect(sid: str, environ: dict, auth: dict | None = None):
    token = (auth or {}).get("token")
    if not token:
        # Also try query string (for clients that can't set auth headers)
        qs = environ.get("QUERY_STRING", "")
        for part in qs.split("&"):
            if part.startswith("token="):
                token = part[6:]
                break
    if not token:
        logger.warning("WS connect rejected: no token (sid=%s)", sid)
        return False

    try:
        party_rk = decode_token(token)
    except Exception:
        return False

    async with AsyncSessionLocal() as db:
        result = await db.execute(select(Player).where(Player.party_rk == party_rk))
        player = result.scalar_one_or_none()

    if not player:
        return False

    await ss.register_sid(sid, player.id)

    # Cancel pending abandon timer if this player is reconnecting
    timer = _disconnect_timers.pop(player.id, None)
    if timer:
        timer.cancel()
        await ss.remove_disconnect_timer_flag(player.id)
        logger.info(
            "WS reconnect: cancelled abandon timer for player_id=%s",
            player.id,
            extra={"event": "ws_reconnect", "player_id": player.id},
        )

    # Always restore sid→match mapping so new connections (e.g. page
    # navigation in SPA) join the match room even when the old socket
    # is still alive and no disconnect timer exists.
    match_id = await ss.get_player_match(player.id)
    if match_id:
        await ss.set_sid_match(sid, match_id)
        await ss.add_to_match_room(match_id, sid)
        await sio.enter_room(sid, f"match_{match_id}")

    game_connected_players.inc()
    logger.info(
        "WS connect: player_id=%s party_rk=%s sid=%s",
        player.id,
        party_rk,
        sid,
        extra={
            "event": "ws_connect",
            "player_id": player.id,
            "party_rk": str(party_rk),
        },
    )


async def _abandon_match_after_grace(player_id: int, sid: str, match_id: int) -> None:
    """Called after disconnect grace period if the player never reconnected."""
    await asyncio.sleep(_grace_seconds())
    await asyncio.sleep(0)  # yield: let connect handler cancel us if player reconnected
    _disconnect_timers.pop(player_id, None)
    await ss.remove_disconnect_timer_flag(player_id)

    # Notify opponent and clean up
    await sio.emit("opponent_disconnected", {}, room=f"match_{match_id}")

    async with AsyncSessionLocal() as db:
        res = await db.execute(select(Match).where(Match.id == match_id))
        match = res.scalar_one_or_none()
        if match and match.status == MatchStatus.IN_PROGRESS:
            # Persist final state from Valkey to PG before marking abandoned
            valkey_state = await ss.get_game_state(match_id)
            if valkey_state:
                match.game_state = _strip_metadata(valkey_state)
            match.status = MatchStatus.ABANDONED
            match.finished_at = datetime.utcnow()

            # Flush buffered moves from mid-game
            buffered = await ss.flush_move_buffer(match_id)
            for m in buffered:
                db.add(MatchMove(match_id=match_id, **m))
            await db.commit()

    # Clean up Valkey state for both players (not just the one who disconnected)
    p1_id = match.player1_id if match else player_id
    p2_id = match.player2_id if match else None
    await ss.cleanup_match(match_id, p1_id, p2_id)

    logger.info(
        "Match %s abandoned after grace period (player_id=%s)",
        match_id,
        player_id,
        extra={
            "event": "match_abandoned",
            "match_id": match_id,
            "player_id": player_id,
        },
    )


@sio.event
async def disconnect(sid: str):
    game_connected_players.dec()
    player_id = await ss.unregister_sid(sid)

    # Remove from matchmaking queue only if the player has no other active
    # connections — otherwise a stale sid disconnecting (e.g. SPA page
    # navigation) would silently pull the player out of the queue.
    if player_id:
        remaining_sids = await _active_sids_for_player(player_id)
        if not remaining_sids:
            await ss.mm_dequeue(player_id)

    match_id = await ss.remove_sid_match(sid)
    if match_id:
        await ss.remove_from_match_room(match_id, sid)
        if player_id:
            # Check if player still has other active connections (e.g. page
            # navigation: game socket connects before friends socket disconnects)
            other_sids = await _active_sids_for_player(player_id)
            if other_sids:
                # Player still online via another socket — transfer match mapping
                for other_sid in other_sids:
                    if not await ss.get_sid_match(other_sid):
                        await ss.set_sid_match(other_sid, match_id)
                        await ss.add_to_match_room(match_id, other_sid)
                        await sio.enter_room(other_sid, f"match_{match_id}")
                logger.info(
                    "WS disconnect: player_id=%s match_id=%s — "
                    "skipped grace (other sids active)",
                    player_id,
                    match_id,
                    extra={
                        "event": "ws_disconnect",
                        "player_id": player_id,
                        "match_id": match_id,
                        "grace_period": False,
                    },
                )
            else:
                # Remember player→match for reconnect
                await ss.set_player_match(player_id, match_id)
                await ss.set_disconnect_timer_flag(
                    player_id, match_id, _grace_seconds() + 5
                )
                # Start grace period — abandon only if player doesn't come back
                timer = asyncio.create_task(
                    _abandon_match_after_grace(player_id, sid, match_id)
                )
                _disconnect_timers[player_id] = timer
                logger.info(
                    "WS disconnect: player_id=%s match_id=%s — grace period started",
                    player_id,
                    match_id,
                    extra={
                        "event": "ws_disconnect",
                        "player_id": player_id,
                        "match_id": match_id,
                        "grace_period": True,
                    },
                )
        else:
            # Unknown player (e.g. never authenticated) — abandon immediately
            await ss.delete_match_room(match_id)
            await sio.emit("opponent_disconnected", {}, room=f"match_{match_id}")
            async with AsyncSessionLocal() as db:
                res = await db.execute(select(Match).where(Match.id == match_id))
                match = res.scalar_one_or_none()
                if match and match.status == MatchStatus.IN_PROGRESS:
                    match.status = MatchStatus.ABANDONED
                    match.finished_at = datetime.utcnow()
                    await db.commit()
            await ss.delete_game_state(match_id)

    logger.info(
        "WS disconnect sid=%s player_id=%s",
        sid,
        player_id,
        extra={"event": "ws_disconnect", "player_id": player_id},
    )


# ── Matchmaking ──────────────────────────────────────────────────────────────


@sio.event
async def search_match(sid: str, data: dict):
    """Enter the matchmaking queue. Pair with a similar-skill opponent or wait."""
    player_id = await ss.get_player_id(sid)
    if not player_id:
        await sio.emit("error", {"message": "Unauthorized"}, to=sid)
        return

    # Prevent duplicate queue entries
    if await ss.mm_is_queued(player_id):
        await sio.emit("error", {"message": "Already searching"}, to=sid)
        return

    async with AsyncSessionLocal() as db:
        player, deck_id, hand = await _load_player_and_hand(player_id, db)

        # Fetch total_matches for new-player detection
        from app.models.stats import PlayerStats

        stats_res = await db.execute(
            select(PlayerStats).where(PlayerStats.player_id == player_id)
        )
        stats = stats_res.scalar_one_or_none()
        total_matches = stats.total_matches if stats else 0

    if not player:
        await sio.emit("error", {"message": "Player not found"}, to=sid)
        return
    if hand is None:
        await sio.emit("error", {"message": "No active deck with 5 cards"}, to=sid)
        return

    entry = {
        "sid": sid,
        "player_id": player_id,
        "party_rk": player.party_rk,
        "username": player.username,
        "rating": player.rating,
        "deck_id": deck_id,
        "hand": hand,
        "enqueue_time": time.time(),
        "total_matches": total_matches,
        "sids": await _active_sids_for_player(player_id),
    }

    # vs_bot: skip queue, create bot match immediately
    if data.get("vs_bot"):
        async with AsyncSessionLocal() as db:
            cards_res = await db.execute(select(Card))
            all_cards = cards_res.scalars().all()
            if not all_cards:
                await sio.emit(
                    "error", {"message": "No cards available for bot"}, to=sid
                )
                return
            bot_cards = random.sample(all_cards, min(5, len(all_cards)))
            bot_hand = [_card_to_hand_entry(c) for c in bot_cards]
            bot_entry = {
                "sid": "",
                "player_id": 0,
                "party_rk": "BOT",
                "username": "\u0411\u043e\u0442",
                "rating": 1000,
                "deck_id": None,
                "hand": bot_hand,
            }
            await _create_and_announce_match(entry, bot_entry, db, is_bot=True)
        return

    # Try instant match: find opponent within tight range (BASE_RANGE)
    _mm_params = _matchmaker.params if _matchmaker else None
    min_r, max_r = compute_search_range(player.rating, 0.0, total_matches, _mm_params)
    candidates = await ss.mm_find_in_range(min_r, max_r, player_id)
    if candidates:
        now = time.time()
        best = max(candidates, key=lambda c: score_match(entry, c, now, _mm_params))
        quality = score_match(entry, best, now, _mm_params)
        if quality >= 0.5:  # Higher threshold for instant match
            await ss.mm_dequeue(best["player_id"])
            async with AsyncSessionLocal() as db:
                await _create_and_announce_match(best, entry, db, is_bot=False)
            return

    # No instant match — enqueue and let background matchmaker handle it
    await ss.mm_enqueue(entry)
    game_matchmaking_queue_size.inc()
    logger.info(
        "mm_search player_id=%s rating=%d total_matches=%d",
        player_id,
        player.rating,
        total_matches,
        extra={
            "event": "mm_search",
            "player_id": player_id,
            "rating": player.rating,
            "total_matches": total_matches,
        },
    )
    await sio.emit("searching", {}, to=sid)


@sio.event
async def cancel_search(sid: str, data: dict):
    """Leave the matchmaking queue before a match is found."""
    player_id = await ss.get_player_id(sid)
    if player_id:
        was_queued = await ss.mm_is_queued(player_id)
        await ss.mm_dequeue(player_id)
        if was_queued:
            game_matchmaking_queue_size.dec()


async def _get_pending_challenge(db, challenge_id: int) -> FriendChallenge | None:
    challenge = await db.get(FriendChallenge, challenge_id)
    if not challenge:
        return None
    if (
        challenge.status == FriendChallengeStatus.PENDING
        and challenge.expires_at
        and challenge.expires_at <= datetime.utcnow()
    ):
        challenge.status = FriendChallengeStatus.EXPIRED
        challenge.responded_at = datetime.utcnow()
        await db.commit()
    return challenge


@sio.event
async def send_friend_challenge(sid: str, data: dict):
    player_id = await ss.get_player_id(sid)
    if not player_id:
        await sio.emit("error", {"message": "Unauthorized"}, to=sid)
        return

    friend_party_rk = data.get("friend_party_rk")
    if friend_party_rk is None:
        await sio.emit("error", {"message": "friend_party_rk is required"}, to=sid)
        return

    async with AsyncSessionLocal() as db:
        challenger = await db.get(Player, player_id)
        friend_res = await db.execute(
            select(Player).where(Player.party_rk == friend_party_rk)
        )
        challenged = friend_res.scalar_one_or_none()
        if not challenger or not challenged:
            await sio.emit("error", {"message": "Player not found"}, to=sid)
            return

        try:
            await ensure_are_friends(db, challenger.id, challenged.id)
        except HTTPException as exc:
            await sio.emit("error", {"message": exc.detail}, to=sid)
            return

        _, deck_id, hand = await _load_player_and_hand(challenger.id, db)
        if hand is None or deck_id is None:
            await sio.emit("error", {"message": "No active deck with 5 cards"}, to=sid)
            return

        existing_res = await db.execute(
            select(FriendChallenge).where(
                or_(
                    and_(
                        FriendChallenge.challenger_id == challenger.id,
                        FriendChallenge.challenged_id == challenged.id,
                    ),
                    and_(
                        FriendChallenge.challenger_id == challenged.id,
                        FriendChallenge.challenged_id == challenger.id,
                    ),
                ),
                FriendChallenge.status == FriendChallengeStatus.PENDING,
            )
        )
        existing = existing_res.scalar_one_or_none()
        if (
            existing
            and existing.expires_at
            and existing.expires_at <= datetime.utcnow()
        ):
            existing.status = FriendChallengeStatus.EXPIRED
            existing.responded_at = datetime.utcnow()
            await db.commit()
            existing = None
        if existing:
            await sio.emit(
                "error", {"message": "Friend challenge already exists"}, to=sid
            )
            return

        challenge = FriendChallenge(
            challenger_id=challenger.id,
            challenged_id=challenged.id,
            status=FriendChallengeStatus.PENDING,
            expires_at=datetime.utcnow()
            + timedelta(seconds=FRIEND_CHALLENGE_TTL_SECONDS),
        )
        db.add(challenge)
        await db.commit()
        await db.refresh(challenge)

        payload = _challenge_payload(challenge, challenger, challenged)

    await sio.emit("friend_challenge_updated", payload, to=sid)
    await _emit_to_player(challenged.id, "friend_challenge_received", payload)


@sio.event
async def list_friend_challenges(sid: str, data: dict):
    player_id = await ss.get_player_id(sid)
    if not player_id:
        await sio.emit("error", {"message": "Unauthorized"}, to=sid)
        return

    async with AsyncSessionLocal() as db:
        result = await db.execute(
            select(FriendChallenge)
            .where(
                or_(
                    FriendChallenge.challenger_id == player_id,
                    FriendChallenge.challenged_id == player_id,
                )
            )
            .order_by(FriendChallenge.created_at.desc())
        )
        challenges = result.scalars().all()
        payload = []
        for challenge in challenges:
            if (
                challenge.status == FriendChallengeStatus.PENDING
                and challenge.expires_at
                and challenge.expires_at <= datetime.utcnow()
            ):
                challenge.status = FriendChallengeStatus.EXPIRED
                challenge.responded_at = datetime.utcnow()
            challenger = await db.get(Player, challenge.challenger_id)
            challenged = await db.get(Player, challenge.challenged_id)
            if challenger and challenged:
                payload.append(_challenge_payload(challenge, challenger, challenged))
        await db.commit()

    await sio.emit("friend_challenges", payload, to=sid)


@sio.event
async def accept_friend_challenge(sid: str, data: dict):
    player_id = await ss.get_player_id(sid)
    if not player_id:
        await sio.emit("error", {"message": "Unauthorized"}, to=sid)
        return

    challenge_id = data.get("challenge_id")
    if challenge_id is None:
        await sio.emit("error", {"message": "challenge_id is required"}, to=sid)
        return

    async with AsyncSessionLocal() as db:
        challenge = await _get_pending_challenge(db, challenge_id)
        if not challenge:
            await sio.emit("error", {"message": "Friend challenge not found"}, to=sid)
            return
        if challenge.challenged_id != player_id:
            await sio.emit("error", {"message": "Cannot accept this challenge"}, to=sid)
            return
        if challenge.status != FriendChallengeStatus.PENDING:
            await sio.emit(
                "error", {"message": "Friend challenge is not pending"}, to=sid
            )
            return

        challenger, challenger_deck_id, challenger_hand = await _load_player_and_hand(
            challenge.challenger_id, db
        )
        challenged, challenged_deck_id, challenged_hand = await _load_player_and_hand(
            challenge.challenged_id, db
        )
        if not challenger or not challenged:
            await sio.emit("error", {"message": "Player not found"}, to=sid)
            return
        if challenged_hand is None or challenged_deck_id is None:
            await sio.emit("error", {"message": "No active deck with 5 cards"}, to=sid)
            return
        if challenger_hand is None or challenger_deck_id is None:
            challenge.status = FriendChallengeStatus.CANCELED
            challenge.responded_at = datetime.utcnow()
            await db.commit()
            await sio.emit(
                "error",
                {"message": "Challenger has no active deck with 5 cards"},
                to=sid,
            )
            return

        match = await _create_and_announce_match(
            {
                "sid": "",
                "sids": await _active_sids_for_player(challenger.id),
                "player_id": challenger.id,
                "party_rk": challenger.party_rk,
                "username": challenger.username,
                "rating": challenger.rating,
                "deck_id": challenger_deck_id,
                "hand": challenger_hand,
            },
            {
                "sid": "",
                "sids": await _active_sids_for_player(challenged.id),
                "player_id": challenged.id,
                "party_rk": challenged.party_rk,
                "username": challenged.username,
                "rating": challenged.rating,
                "deck_id": challenged_deck_id,
                "hand": challenged_hand,
            },
            db,
            is_bot=False,
            match_type=MatchType.FRIENDLY,
            announce_event="friend_match_found",
        )
        challenge.status = FriendChallengeStatus.ACCEPTED
        challenge.responded_at = datetime.utcnow()
        challenge.match_id = match.id
        await db.commit()
        payload = _challenge_payload(challenge, challenger, challenged)

    await _emit_to_player(challenger.id, "friend_challenge_updated", payload)
    await _emit_to_player(challenged.id, "friend_challenge_updated", payload)


@sio.event
async def decline_friend_challenge(sid: str, data: dict):
    player_id = await ss.get_player_id(sid)
    if not player_id:
        await sio.emit("error", {"message": "Unauthorized"}, to=sid)
        return

    challenge_id = data.get("challenge_id")
    if challenge_id is None:
        await sio.emit("error", {"message": "challenge_id is required"}, to=sid)
        return

    async with AsyncSessionLocal() as db:
        challenge = await _get_pending_challenge(db, challenge_id)
        if not challenge:
            await sio.emit("error", {"message": "Friend challenge not found"}, to=sid)
            return
        if challenge.challenged_id != player_id:
            await sio.emit(
                "error", {"message": "Cannot decline this challenge"}, to=sid
            )
            return
        if challenge.status != FriendChallengeStatus.PENDING:
            await sio.emit(
                "error", {"message": "Friend challenge is not pending"}, to=sid
            )
            return

        challenge.status = FriendChallengeStatus.DECLINED
        challenge.responded_at = datetime.utcnow()
        challenger = await db.get(Player, challenge.challenger_id)
        challenged = await db.get(Player, challenge.challenged_id)
        await db.commit()
        payload = _challenge_payload(challenge, challenger, challenged)

    await _emit_to_player(challenger.id, "friend_challenge_updated", payload)
    await _emit_to_player(challenged.id, "friend_challenge_updated", payload)


@sio.event
async def cancel_friend_challenge(sid: str, data: dict):
    player_id = await ss.get_player_id(sid)
    if not player_id:
        await sio.emit("error", {"message": "Unauthorized"}, to=sid)
        return

    challenge_id = data.get("challenge_id")
    if challenge_id is None:
        await sio.emit("error", {"message": "challenge_id is required"}, to=sid)
        return

    async with AsyncSessionLocal() as db:
        challenge = await _get_pending_challenge(db, challenge_id)
        if not challenge:
            await sio.emit("error", {"message": "Friend challenge not found"}, to=sid)
            return
        if challenge.challenger_id != player_id:
            await sio.emit("error", {"message": "Cannot cancel this challenge"}, to=sid)
            return
        if challenge.status != FriendChallengeStatus.PENDING:
            await sio.emit(
                "error", {"message": "Friend challenge is not pending"}, to=sid
            )
            return

        challenge.status = FriendChallengeStatus.CANCELED
        challenge.responded_at = datetime.utcnow()
        challenger = await db.get(Player, challenge.challenger_id)
        challenged = await db.get(Player, challenge.challenged_id)
        await db.commit()
        payload = _challenge_payload(challenge, challenger, challenged)

    await _emit_to_player(challenger.id, "friend_challenge_updated", payload)
    await _emit_to_player(challenged.id, "friend_challenge_updated", payload)


# ── Friend Requests ───────────────────────────────────────────────────────────


@sio.event
async def send_friend_request(sid: str, data: dict):
    player_id = await ss.get_player_id(sid)
    if not player_id:
        await sio.emit("error", {"message": "Unauthorized"}, to=sid)
        return

    username = data.get("username")
    if not username:
        await sio.emit("error", {"message": "username is required"}, to=sid)
        return

    async with AsyncSessionLocal() as db:
        sender = await db.get(Player, player_id)
        receiver_res = await db.execute(
            select(Player).where(Player.username == username)
        )
        receiver = receiver_res.scalar_one_or_none()
        if not sender or not receiver:
            await sio.emit("error", {"message": "Player not found"}, to=sid)
            return

        try:
            request = await friends_svc.create_friend_request(db, sender, receiver)
        except HTTPException as exc:
            await sio.emit("error", {"message": exc.detail}, to=sid)
            return

        payload = _request_payload(request, sender, receiver)

    await sio.emit("friend_request_updated", payload, to=sid)
    await _emit_to_player(receiver.id, "friend_request_received", payload)


@sio.event
async def accept_friend_request(sid: str, data: dict):
    player_id = await ss.get_player_id(sid)
    if not player_id:
        await sio.emit("error", {"message": "Unauthorized"}, to=sid)
        return

    request_id = data.get("request_id")
    if request_id is None:
        await sio.emit("error", {"message": "request_id is required"}, to=sid)
        return

    async with AsyncSessionLocal() as db:
        current_player = await db.get(Player, player_id)
        request = await db.get(FriendRequest, request_id)
        if not request:
            await sio.emit("error", {"message": "Friend request not found"}, to=sid)
            return

        sender = await db.get(Player, request.sender_id)
        receiver = await db.get(Player, request.receiver_id)

        try:
            await friends_svc.accept_friend_request(db, request, current_player)
        except HTTPException as exc:
            await sio.emit("error", {"message": exc.detail}, to=sid)
            return

        payload = _request_payload(request, sender, receiver)

    await _emit_to_player(sender.id, "friend_request_updated", payload)
    await _emit_to_player(receiver.id, "friend_request_updated", payload)


@sio.event
async def decline_friend_request(sid: str, data: dict):
    player_id = await ss.get_player_id(sid)
    if not player_id:
        await sio.emit("error", {"message": "Unauthorized"}, to=sid)
        return

    request_id = data.get("request_id")
    if request_id is None:
        await sio.emit("error", {"message": "request_id is required"}, to=sid)
        return

    async with AsyncSessionLocal() as db:
        current_player = await db.get(Player, player_id)
        request = await db.get(FriendRequest, request_id)
        if not request:
            await sio.emit("error", {"message": "Friend request not found"}, to=sid)
            return

        sender = await db.get(Player, request.sender_id)
        receiver = await db.get(Player, request.receiver_id)

        try:
            await friends_svc.decline_friend_request(db, request, current_player)
        except HTTPException as exc:
            await sio.emit("error", {"message": exc.detail}, to=sid)
            return

        payload = _request_payload(request, sender, receiver)

    await _emit_to_player(sender.id, "friend_request_updated", payload)
    await _emit_to_player(receiver.id, "friend_request_updated", payload)


@sio.event
async def cancel_friend_request(sid: str, data: dict):
    player_id = await ss.get_player_id(sid)
    if not player_id:
        await sio.emit("error", {"message": "Unauthorized"}, to=sid)
        return

    request_id = data.get("request_id")
    if request_id is None:
        await sio.emit("error", {"message": "request_id is required"}, to=sid)
        return

    async with AsyncSessionLocal() as db:
        current_player = await db.get(Player, player_id)
        request = await db.get(FriendRequest, request_id)
        if not request:
            await sio.emit("error", {"message": "Friend request not found"}, to=sid)
            return

        sender = await db.get(Player, request.sender_id)
        receiver = await db.get(Player, request.receiver_id)

        try:
            await friends_svc.cancel_friend_request(db, request, current_player)
        except HTTPException as exc:
            await sio.emit("error", {"message": exc.detail}, to=sid)
            return

        payload = _request_payload(request, sender, receiver)

    await _emit_to_player(sender.id, "friend_request_updated", payload)
    await _emit_to_player(receiver.id, "friend_request_updated", payload)


# ── Game ─────────────────────────────────────────────────────────────────────


@sio.event
async def make_move(sid: str, data: dict):
    match_id = data.get("match_id")
    card_id = data.get("card_id")
    row = data.get("row")
    col = data.get("col")

    player_id = await ss.get_player_id(sid)
    if not player_id:
        await sio.emit("error", {"message": "Unauthorized"}, to=sid)
        return

    if None in (match_id, card_id, row, col):
        await sio.emit(
            "error", {"message": "match_id, card_id, row, col are required"}, to=sid
        )
        return

    room = f"match_{match_id}"

    # ── Read game state from Valkey (fast path) ─────────────────────────────
    state = await ss.get_game_state(match_id)
    if state is None:
        # Fallback: try PostgreSQL (match may have been created via REST API)
        async with AsyncSessionLocal() as db:
            res = await db.execute(select(Match).where(Match.id == match_id))
            match_obj = res.scalar_one_or_none()
            if not match_obj or match_obj.status != MatchStatus.IN_PROGRESS:
                await sio.emit("error", {"message": "Match not available"}, to=sid)
                return
            state = match_obj.game_state
            state["_is_bot_match"] = match_obj.is_bot_match
            state["_match_type"] = match_obj.match_type.value
            state["_is_rated"] = match_obj.is_rated

    is_bot_match = state.get("_is_bot_match", False)
    match_type = state.get("_match_type", "ranked")
    is_rated = state.get("_is_rated", True)

    # Get card_data from the hand in state (avoid SELECT Card)
    all_hand_cards = state.get("player1_hand", []) + state.get("player2_hand", [])
    hand_card = next((c for c in all_hand_cards if c["card_id"] == card_id), None)
    if not hand_card:
        await sio.emit("error", {"message": "Card not found in hand"}, to=sid)
        return

    card_data = {k: hand_card[k] for k in ("top", "right", "bottom", "left")}

    # ── Apply player move ───────────────────────────────────────────────────
    new_state, captured, error = await asyncio.to_thread(
        apply_move, _strip_metadata(state), player_id, card_id, row, col, card_data
    )
    if error:
        await sio.emit("error", {"message": error}, to=sid)
        return
    game_moves_total.inc()

    # Preserve metadata in new state for Valkey
    new_state["_is_bot_match"] = is_bot_match
    new_state["_match_type"] = match_type
    new_state["_is_rated"] = is_rated

    p1_delta = 0
    p2_delta = 0
    p1_currency = 0
    p2_currency = 0

    if new_state["finished"]:
        # Persist final state to PostgreSQL and calculate ratings
        async with AsyncSessionLocal() as db:
            res = await db.execute(select(Match).where(Match.id == match_id))
            match_obj = res.scalar_one_or_none()
            if match_obj:
                match_obj.game_state = _strip_metadata(new_state)
                match_obj.current_turn = new_state["current_turn"]
                try:
                    p1_delta, p2_delta, p1_currency, p2_currency = await _finish_match(
                        match_obj, new_state, db
                    )
                except Exception:
                    logger.exception(
                        "make_move: _finish_match failed for match_id=%s", match_id
                    )
                    await db.rollback()
                    match_obj.status = MatchStatus.FINISHED
                    match_obj.finished_at = datetime.utcnow()
                    match_obj.result = MatchResult(new_state["result"])

                # Flush buffered moves + current finishing move
                buffered = await ss.flush_move_buffer(match_id)
                for m in buffered:
                    db.add(MatchMove(match_id=match_id, **m))
                db.add(
                    MatchMove(
                        match_id=match_id,
                        player_id=player_id,
                        move_number=new_state["move_number"],
                        card_id=card_id,
                        board_row=row,
                        board_col=col,
                        state_snapshot=_strip_metadata(new_state),
                    )
                )
                await db.commit()

        # Clean up Valkey
        await ss.cleanup_match(
            match_id,
            new_state.get("player1_id", 0),
            new_state.get("player2_id"),
        )
    else:
        # Update Valkey state (no PG write for mid-game moves)
        await ss.set_game_state(match_id, new_state)

        # Buffer MatchMove in Valkey (batch-written to PG on game finish)
        await ss.buffer_move(
            match_id,
            {
                "player_id": player_id,
                "move_number": new_state["move_number"],
                "card_id": card_id,
                "board_row": row,
                "board_col": col,
                "state_snapshot": _strip_metadata(new_state),
            },
        )

    # Emit player's move result right away
    await sio.emit(
        "move_result",
        {
            "new_state": _strip_metadata(new_state),
            "captured": captured,
            "is_finished": new_state["finished"],
        },
        room=room,
    )

    if new_state["finished"]:
        await sio.emit(
            "match_finished",
            {
                "result": new_state["result"],
                "player1_id": new_state["player1_id"],
                "player2_id": new_state["player2_id"],
                "match_type": match_type,
                "is_rated": is_rated,
                "player1_score": new_state["player1_captured"],
                "player2_score": new_state["player2_captured"],
                "player1_rating_delta": p1_delta,
                "player2_rating_delta": p2_delta,
                "player1_currency_reward": p1_currency,
                "player2_currency_reward": p2_currency,
            },
            room=room,
        )
        return

    if not is_bot_match:
        return

    # ── Bot thinks, then applies its move ────────────────────────────────────
    bot_action = await get_bot_move(_strip_metadata(new_state), new_state["player2_id"])
    if not bot_action:
        return

    bc_id, br, bc_col = bot_action
    bot_hand_card = next(
        (c for c in new_state["player2_hand"] if c["card_id"] == bc_id), None
    )
    if not bot_hand_card:
        return

    bc_data = {k: bot_hand_card[k] for k in ("top", "right", "bottom", "left")}
    bot_state, _, _ = await asyncio.to_thread(
        apply_move,
        _strip_metadata(new_state),
        new_state["player2_id"],
        bc_id,
        br,
        bc_col,
        bc_data,
    )

    # Preserve metadata
    bot_state["_is_bot_match"] = is_bot_match
    bot_state["_match_type"] = match_type
    bot_state["_is_rated"] = is_rated

    if bot_state["finished"]:
        # Persist to PostgreSQL
        async with AsyncSessionLocal() as db:
            res = await db.execute(select(Match).where(Match.id == match_id))
            match_obj = res.scalar_one_or_none()
            if match_obj:
                match_obj.game_state = _strip_metadata(bot_state)
                match_obj.current_turn = bot_state["current_turn"]
                try:
                    p1_delta, p2_delta, p1_currency, p2_currency = await _finish_match(
                        match_obj, bot_state, db
                    )
                except Exception:
                    logger.exception(
                        "make_move (bot): _finish_match failed for match_id=%s",
                        match_id,
                    )
                    await db.rollback()
                    match_obj.status = MatchStatus.FINISHED
                    match_obj.finished_at = datetime.utcnow()
                    match_obj.result = MatchResult(bot_state["result"])

                # Flush buffered moves from mid-game
                buffered = await ss.flush_move_buffer(match_id)
                for m in buffered:
                    db.add(MatchMove(match_id=match_id, **m))
                await db.commit()

        await ss.cleanup_match(
            match_id,
            bot_state.get("player1_id", 0),
            bot_state.get("player2_id"),
        )
    else:
        # Update Valkey
        await ss.set_game_state(match_id, bot_state)

    # Emit bot's move
    await sio.emit(
        "move_result",
        {
            "new_state": _strip_metadata(bot_state),
            "captured": [],
            "is_finished": bot_state["finished"],
        },
        room=room,
    )

    if bot_state["finished"]:
        await sio.emit(
            "match_finished",
            {
                "result": bot_state["result"],
                "player1_id": bot_state["player1_id"],
                "player2_id": bot_state["player2_id"],
                "match_type": match_type,
                "is_rated": False,
                "player1_score": bot_state["player1_captured"],
                "player2_score": bot_state["player2_captured"],
                "player1_rating_delta": p1_delta,
                "player2_rating_delta": p2_delta,
                "player1_currency_reward": p1_currency,
                "player2_currency_reward": p2_currency,
            },
            room=room,
        )


@sio.event
async def request_state(sid: str, data: dict):
    match_id = data.get("match_id")
    if not match_id:
        return
    player_id = await ss.get_player_id(sid)

    # Cancel any pending abandon timer (player navigated to a new page but is
    # still in the match — e.g. friends → game page transition)
    if player_id:
        timer = _disconnect_timers.pop(player_id, None)
        if timer:
            timer.cancel()
            await ss.remove_disconnect_timer_flag(player_id)

    # Try Valkey first (active match)
    state = await ss.get_game_state(match_id)
    if state:
        if player_id in (state.get("player1_id"), state.get("player2_id")):
            await sio.enter_room(sid, f"match_{match_id}")
            await ss.set_sid_match(sid, match_id)
            await ss.add_to_match_room(match_id, sid)
        await sio.emit("match_state", _strip_metadata(state), to=sid)
        return

    # Fall back to PG (finished/abandoned matches or not in Valkey)
    async with AsyncSessionLocal() as db:
        res = await db.execute(select(Match).where(Match.id == match_id))
        match = res.scalar_one_or_none()
        if match and match.status == MatchStatus.IN_PROGRESS:
            # Re-join room on reconnect (new sid, same player)
            if player_id in (match.player1_id, match.player2_id):
                await sio.enter_room(sid, f"match_{match_id}")
                await ss.set_sid_match(sid, match_id)
                await ss.add_to_match_room(match_id, sid)
            await sio.emit("match_state", match.game_state, to=sid)
        elif match and match.status == MatchStatus.FINISHED:
            # Match already finished — send result so the client can show the screen
            state = match.game_state
            await sio.emit(
                "match_finished",
                {
                    "result": match.result.value
                    if match.result
                    else state.get("result", "draw"),
                    "player1_id": state.get("player1_id"),
                    "player2_id": state.get("player2_id"),
                    "match_type": match.match_type.value,
                    "is_rated": match.is_rated,
                    "player1_score": state.get("player1_captured", 0),
                    "player2_score": state.get("player2_captured", 0),
                    "player1_rating_delta": match.player1_rating_delta or 0,
                    "player2_rating_delta": match.player2_rating_delta or 0,
                    "player1_currency_reward": 0,
                    "player2_currency_reward": 0,
                },
                to=sid,
            )
        else:
            # Match abandoned, canceled, or not found — tell client to give up
            await sio.emit("rejoin_failed", {}, to=sid)


@sio.event
async def surrender(sid: str, data: dict):
    """Concede the current match. The surrendering player loses immediately."""
    match_id = data.get("match_id")
    if not match_id:
        await sio.emit("error", {"message": "match_id is required"}, to=sid)
        return

    player_id = await ss.get_player_id(sid)
    if not player_id:
        await sio.emit("error", {"message": "Unauthorized"}, to=sid)
        return

    # Read state from Valkey first, fallback to PG
    state = await ss.get_game_state(match_id)

    async with AsyncSessionLocal() as db:
        res = await db.execute(select(Match).where(Match.id == match_id))
        match = res.scalar_one_or_none()
        if not match or match.status != MatchStatus.IN_PROGRESS:
            await sio.emit("error", {"message": "Match not available"}, to=sid)
            return
        if player_id not in (match.player1_id, match.player2_id):
            await sio.emit("error", {"message": "You are not in this match"}, to=sid)
            return

        if state is None:
            state = match.game_state

        state["finished"] = True
        state["result"] = (
            "player2_win" if player_id == match.player1_id else "player1_win"
        )
        match.game_state = _strip_metadata(state)

        p1_delta, p2_delta, p1_currency, p2_currency = await _finish_match(
            match, state, db
        )

        # Flush buffered moves from mid-game
        buffered = await ss.flush_move_buffer(match_id)
        for m in buffered:
            db.add(MatchMove(match_id=match_id, **m))
        await db.commit()

    # Clean up Valkey
    await ss.cleanup_match(match_id, match.player1_id, match.player2_id)

    room = f"match_{match_id}"
    await sio.emit(
        "match_finished",
        {
            "result": state["result"],
            "surrendered_by": player_id,
            "player1_id": state["player1_id"],
            "player2_id": state["player2_id"],
            "match_type": match.match_type.value,
            "is_rated": match.is_rated,
            "player1_score": state["player1_captured"],
            "player2_score": state["player2_captured"],
            "player1_rating_delta": p1_delta,
            "player2_rating_delta": p2_delta,
            "player1_currency_reward": p1_currency,
            "player2_currency_reward": p2_currency,
        },
        room=room,
    )


@sio.event
async def request_hint(sid: str, data: dict):
    """Return the greedy-best move for the player. Only works in bot matches on player's turn."""
    match_id = data.get("match_id")
    if not match_id:
        await sio.emit("error", {"message": "match_id is required"}, to=sid)
        return

    player_id = await ss.get_player_id(sid)
    if not player_id:
        await sio.emit("error", {"message": "Unauthorized"}, to=sid)
        return

    # Read state from Valkey first, fallback to PG
    state = await ss.get_game_state(match_id)
    if state is None:
        async with AsyncSessionLocal() as db:
            res = await db.execute(select(Match).where(Match.id == match_id))
            match_obj = res.scalar_one_or_none()
            if not match_obj or match_obj.status != MatchStatus.IN_PROGRESS:
                await sio.emit("error", {"message": "Match not available"}, to=sid)
                return
            state = match_obj.game_state
            state["_is_bot_match"] = match_obj.is_bot_match

    # Hints are only available in bot matches
    if not state.get("_is_bot_match", False):
        await sio.emit(
            "error", {"message": "Hints are only available in bot matches"}, to=sid
        )
        return

    # Check it's the player's turn
    turn_player_id = (
        state["player1_id"] if state["current_turn"] == 1 else state["player2_id"]
    )
    if player_id != turn_player_id:
        await sio.emit("error", {"message": "Not your turn"}, to=sid)
        return

    # Compute best move via ML service (falls back to greedy if unavailable)
    move = await get_hint_move(_strip_metadata(state), player_id)
    if not move:
        await sio.emit("error", {"message": "No moves available"}, to=sid)
        return

    card_id, row, col = move
    await sio.emit("hint", {"card_id": card_id, "row": row, "col": col}, to=sid)
