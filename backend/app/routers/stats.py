from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.models.match import Match, MatchResult, MatchStatus, MatchType
from app.models.stats import PlayerStats
from app.models.user import Player
from app.schemas.stats import MatchHistoryEntry, PlayerStatsOut
from app.services.auth import get_current_player

router = APIRouter(prefix="/stats", tags=["stats"])

EMPTY_STATS = PlayerStatsOut(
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
    last_match_at=None,
)


@router.get("/me", response_model=PlayerStatsOut)
async def get_my_stats(
    player: Player = Depends(get_current_player),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(
        select(PlayerStats).where(PlayerStats.player_id == player.id)
    )
    stats = result.scalar_one_or_none()
    if not stats:
        return EMPTY_STATS
    return stats


@router.get("/me/history", response_model=list[MatchHistoryEntry])
async def get_my_match_history(
    limit: int = Query(20, ge=1, le=100),
    offset: int = Query(0, ge=0),
    player: Player = Depends(get_current_player),
    db: AsyncSession = Depends(get_db),
):
    return await _get_match_history(db, player.id, limit, offset)


@router.get("/{party_rk}", response_model=PlayerStatsOut)
async def get_player_stats(
    party_rk: int,
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(select(Player).where(Player.party_rk == party_rk))
    player = result.scalar_one_or_none()
    if not player:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Player not found"
        )

    result = await db.execute(
        select(PlayerStats).where(PlayerStats.player_id == player.id)
    )
    stats = result.scalar_one_or_none()
    if not stats:
        return EMPTY_STATS
    return stats


@router.get("/{party_rk}/history", response_model=list[MatchHistoryEntry])
async def get_player_match_history(
    party_rk: int,
    limit: int = Query(20, ge=1, le=100),
    offset: int = Query(0, ge=0),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(select(Player).where(Player.party_rk == party_rk))
    player = result.scalar_one_or_none()
    if not player:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Player not found"
        )
    return await _get_match_history(db, player.id, limit, offset)


async def _get_match_history(
    db: AsyncSession, player_id: int, limit: int, offset: int
) -> list[MatchHistoryEntry]:
    result = await db.execute(
        select(Match)
        .where(
            Match.status == MatchStatus.FINISHED,
            Match.match_type != MatchType.FRIENDLY,
            or_(Match.player1_id == player_id, Match.player2_id == player_id),
        )
        .order_by(Match.finished_at.desc())
        .offset(offset)
        .limit(limit)
    )
    matches = result.scalars().all()

    opponent_ids = set()
    for m in matches:
        opponent_ids.add(m.player2_id if m.player1_id == player_id else m.player1_id)

    opp_result = await db.execute(select(Player).where(Player.id.in_(opponent_ids)))
    opponents = {p.id: p for p in opp_result.scalars().all()}

    entries = []
    for m in matches:
        is_p1 = m.player1_id == player_id
        opp_id = m.player2_id if is_p1 else m.player1_id
        opp = opponents.get(opp_id)
        rating_delta = (
            m.player1_rating_delta if is_p1 else m.player2_rating_delta
        ) or 0

        if m.result == MatchResult.DRAW:
            player_result = MatchResult.DRAW
        elif (m.result == MatchResult.PLAYER1_WIN and is_p1) or (
            m.result == MatchResult.PLAYER2_WIN and not is_p1
        ):
            player_result = MatchResult.PLAYER1_WIN
        else:
            player_result = MatchResult.PLAYER2_WIN

        entries.append(
            MatchHistoryEntry(
                match_id=m.id,
                opponent_username=opp.username if opp else "Unknown",
                opponent_party_rk=opp.party_rk if opp else 0,
                result=player_result,
                rating_delta=rating_delta,
                is_bot_match=m.is_bot_match,
                finished_at=m.finished_at,
            )
        )
    return entries
