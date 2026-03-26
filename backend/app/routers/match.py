from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.models.admin import RatingConfig
from app.models.deck import Deck
from app.models.match import Match, MatchMove, MatchResult, MatchStatus, MatchType
from app.models.stats import PlayerStats
from app.models.user import Player
from app.schemas.match import MatchCreate, MatchOut, MoveRequest
from app.services import session_store as ss
from app.services.auth import get_current_player
from app.services.game import (
    apply_move,
    bot_first_move,
    compute_rating_delta,
    initial_game_state,
)
from app.services.ml_client import get_bot_move
from app.services.season import get_league_for_rating
from app.services.shop import compute_currency_reward

router = APIRouter(prefix="/match", tags=["match"])


async def _deck_to_hand(deck: Deck) -> list[dict]:
    return [
        {
            "card_id": dc.card.id,
            "top": dc.card.top,
            "right": dc.card.right,
            "bottom": dc.card.bottom,
            "left": dc.card.left,
        }
        for dc in sorted(deck.cards, key=lambda x: x.slot)
    ]


@router.post("/", response_model=MatchOut, status_code=201)
async def create_match(
    body: MatchCreate,
    current_player: Player = Depends(get_current_player),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(
        select(Deck).where(Deck.id == body.deck_id, Deck.player_id == current_player.id)
    )
    deck = result.scalar_one_or_none()
    if not deck or len(deck.cards) < 5:
        raise HTTPException(
            status_code=400, detail="Invalid or incomplete deck (need 5 cards)"
        )

    p1_hand = await _deck_to_hand(deck)

    if body.vs_bot:
        bot_result = await db.execute(select(Player).where(Player.party_rk == 0))
        bot_player = bot_result.scalar_one_or_none()
        if not bot_player:
            bot_player = Player(party_rk=0, username="BOT")
            db.add(bot_player)
            await db.flush()

        p2_hand = p1_hand.copy()
        state = initial_game_state(current_player.id, bot_player.id, p1_hand, p2_hand)
        state = bot_first_move(state)  # apply bot's opening move if it goes first
        match = Match(
            player1_id=current_player.id,
            player2_id=bot_player.id,
            player1_deck_id=deck.id,
            player2_deck_id=deck.id,
            status=MatchStatus.IN_PROGRESS,
            game_state=state,
            current_turn=state["current_turn"],
            is_bot_match=True,
            match_type=MatchType.BOT,
            is_rated=False,
            started_at=datetime.utcnow(),
        )
    else:
        state = initial_game_state(current_player.id, 0, p1_hand, [])
        match = Match(
            player1_id=current_player.id,
            player1_deck_id=deck.id,
            status=MatchStatus.WAITING,
            game_state=state,
            current_turn=1,
            match_type=MatchType.RANKED,
            is_rated=True,
        )

    db.add(match)
    await db.commit()
    await db.refresh(match)

    # Store active game state in Valkey for fast access (with metadata)
    valkey_state = {**match.game_state}
    valkey_state["_is_bot_match"] = match.is_bot_match
    valkey_state["_match_type"] = match.match_type.value
    valkey_state["_is_rated"] = match.is_rated
    await ss.set_game_state(match.id, valkey_state)

    return match


@router.get("/{match_id}", response_model=MatchOut)
async def get_match(match_id: int, db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(Match).where(Match.id == match_id))
    match = result.scalar_one_or_none()
    if not match:
        raise HTTPException(status_code=404, detail="Match not found")
    return match


@router.post("/{match_id}/move", response_model=MatchOut)
async def make_move(
    match_id: int,
    body: MoveRequest,
    current_player: Player = Depends(get_current_player),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(select(Match).where(Match.id == match_id))
    match = result.scalar_one_or_none()
    if not match:
        raise HTTPException(status_code=404, detail="Match not found")
    if match.status != MatchStatus.IN_PROGRESS:
        raise HTTPException(status_code=400, detail="Match is not in progress")

    # Try Valkey for active game state, fallback to PG
    game_state = await ss.get_game_state(match_id)
    if game_state is None:
        game_state = match.game_state

    # Get card data from the hand in state (avoid SELECT Card)
    all_hand_cards = game_state.get("player1_hand", []) + game_state.get(
        "player2_hand", []
    )
    hand_card = next((c for c in all_hand_cards if c["card_id"] == body.card_id), None)
    if not hand_card:
        raise HTTPException(status_code=404, detail="Card not found in hand")

    card_data = {k: hand_card[k] for k in ("top", "right", "bottom", "left")}

    # Strip any metadata keys before applying move
    clean_state = {k: v for k, v in game_state.items() if not k.startswith("_")}
    new_state, captured, error = apply_move(
        clean_state, current_player.id, body.card_id, body.row, body.col, card_data
    )
    if error:
        raise HTTPException(status_code=400, detail=error)

    db.add(
        MatchMove(
            match_id=match.id,
            player_id=current_player.id,
            move_number=new_state["move_number"],
            card_id=body.card_id,
            board_row=body.row,
            board_col=body.col,
            state_snapshot=new_state,
        )
    )

    # Bot responds immediately
    if match.is_bot_match and not new_state["finished"]:
        bot_action = await get_bot_move(new_state, new_state["player2_id"])
        if bot_action:
            bc_id, br, bc_col = bot_action[0], bot_action[1], bot_action[2]
            bot_hand_card = next(
                (c for c in new_state["player2_hand"] if c["card_id"] == bc_id), None
            )
            if bot_hand_card:
                bc_data = {
                    k: bot_hand_card[k] for k in ("top", "right", "bottom", "left")
                }
                new_state, _, _ = apply_move(
                    new_state, new_state["player2_id"], bc_id, br, bc_col, bc_data
                )
                db.add(
                    MatchMove(
                        match_id=match.id,
                        player_id=match.player2_id,
                        move_number=new_state["move_number"],
                        card_id=bc_id,
                        board_row=br,
                        board_col=bc_col,
                        state_snapshot=new_state,
                    )
                )

    match.game_state = new_state
    match.current_turn = new_state["current_turn"]

    if new_state["finished"]:
        await _finish_match(match, new_state, db)
        # Clean up Valkey
        await ss.cleanup_match(match_id, match.player1_id, match.player2_id)
    else:
        # Update Valkey with metadata
        valkey_state = {**new_state}
        valkey_state["_is_bot_match"] = match.is_bot_match
        valkey_state["_match_type"] = match.match_type.value
        valkey_state["_is_rated"] = match.is_rated
        await ss.set_game_state(match_id, valkey_state)

    await db.commit()
    await db.refresh(match)
    return match


async def _finish_match(match: Match, state: dict, db: AsyncSession):
    match.status = MatchStatus.FINISHED
    match.finished_at = datetime.utcnow()
    match.result = MatchResult(state["result"])

    p1_res = await db.execute(select(Player).where(Player.id == match.player1_id))
    p1: Player = p1_res.scalar_one_or_none()
    p2_res = await db.execute(select(Player).where(Player.id == match.player2_id))
    p2: Player = p2_res.scalar_one_or_none()

    # Load rating config for Elo calculation (falls back to defaults if row missing)
    _cfg = await db.get(RatingConfig, 1)
    _k = _cfg.k_factor if _cfg else 32
    _min_d = _cfg.min_delta if _cfg else -50
    _max_d = _cfg.max_delta if _cfg else 50

    if p1 and p2 and match.match_type == MatchType.RANKED:
        if state["result"] == "player1_win":
            d_w, d_l = compute_rating_delta(p1.rating, p2.rating, _k, _min_d, _max_d)
            p1.rating += d_w
            p1.wins += 1
            p2.rating = max(0, p2.rating + d_l)
            p2.losses += 1
            match.player1_rating_delta = d_w
            match.player2_rating_delta = d_l
        elif state["result"] == "player2_win":
            d_w, d_l = compute_rating_delta(p2.rating, p1.rating, _k, _min_d, _max_d)
            p2.rating += d_w
            p2.wins += 1
            p1.rating = max(0, p1.rating + d_l)
            p1.losses += 1
            match.player1_rating_delta = d_l
            match.player2_rating_delta = d_w
        else:
            p1.draws += 1
            p2.draws += 1
            match.player1_rating_delta = 0
            match.player2_rating_delta = 0
    else:
        match.player1_rating_delta = 0
        match.player2_rating_delta = 0

    # Award currency for bot match wins
    if match.is_bot_match and p1 and state["result"] == "player1_win":
        bot_rating = p1.rating
        reward = compute_currency_reward(bot_rating, _cfg)
        p1.currency += reward
        p1.currency_earned += reward

    # Update league based on current Elo rating
    if _cfg:
        if p1:
            p1.league = get_league_for_rating(p1.rating, _cfg)
        if p2:
            p2.league = get_league_for_rating(p2.rating, _cfg)

    # ── Update PlayerStats ────────────────────────────────────────────────
    if match.match_type != MatchType.FRIENDLY:
        await _update_player_stats(
            db,
            match.player1_id,
            state["result"],
            "player1",
            match.is_bot_match,
            match.player1_rating_delta,
            new_rating=p1.rating if p1 else None,
        )
        if match.player2_id:
            await _update_player_stats(
                db,
                match.player2_id,
                state["result"],
                "player2",
                match.is_bot_match,
                match.player2_rating_delta,
                new_rating=p2.rating if p2 else None,
            )


async def _update_player_stats(
    db: AsyncSession,
    player_id: int,
    result: str,
    as_player: str,
    is_bot: bool,
    rating_delta: int | None,
    new_rating: int | None = None,
):
    res = await db.execute(
        select(PlayerStats).where(PlayerStats.player_id == player_id)
    )
    stats = res.scalar_one_or_none()
    if not stats:
        stats = PlayerStats(
            player_id=player_id,
            total_matches=0,
            pvp_wins=0,
            pvp_losses=0,
            pvp_draws=0,
            bot_wins=0,
            bot_losses=0,
            current_win_streak=0,
            best_win_streak=0,
            max_rating=0,
            avg_rating_delta=0.0,
        )
        db.add(stats)

    stats.total_matches += 1
    stats.last_match_at = datetime.utcnow()

    won = result == f"{as_player}_win"
    lost = result != "draw" and not won

    if is_bot:
        if won:
            stats.bot_wins += 1
        elif lost:
            stats.bot_losses += 1
    else:
        if won:
            stats.pvp_wins += 1
        elif lost:
            stats.pvp_losses += 1
        else:
            stats.pvp_draws += 1

    if won:
        stats.current_win_streak += 1
        if stats.current_win_streak > stats.best_win_streak:
            stats.best_win_streak = stats.current_win_streak
    else:
        stats.current_win_streak = 0

    if new_rating is not None and new_rating > stats.max_rating:
        stats.max_rating = new_rating

    if rating_delta is not None and stats.total_matches > 0:
        prev_total = stats.total_matches - 1
        stats.avg_rating_delta = (
            stats.avg_rating_delta * prev_total + rating_delta
        ) / stats.total_matches
