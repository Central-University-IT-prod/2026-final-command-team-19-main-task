from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.models.season import PlayerSeasonHistory, Season
from app.models.user import Player
from app.schemas.season import SeasonHistoryEntry, SeasonOut
from app.services.season import get_active_season

router = APIRouter(prefix="/seasons", tags=["seasons"])


@router.get("/current", response_model=SeasonOut)
async def get_current_season(db: AsyncSession = Depends(get_db)):
    season = await get_active_season(db)
    if not season:
        raise HTTPException(status_code=404, detail="No active season")
    return season


@router.get("/{season_id}/leaderboard", response_model=list[SeasonHistoryEntry])
async def get_season_leaderboard(
    season_id: int,
    limit: int = Query(50, le=200),
    offset: int = Query(0),
    db: AsyncSession = Depends(get_db),
):
    season = await db.get(Season, season_id)
    if not season:
        raise HTTPException(status_code=404, detail="Season not found")

    if season.is_active:
        raise HTTPException(status_code=400, detail="Season is not finished yet")

    result = await db.execute(
        select(PlayerSeasonHistory, Player)
        .join(Player, Player.id == PlayerSeasonHistory.player_id)
        .where(PlayerSeasonHistory.season_id == season_id)
        .order_by(PlayerSeasonHistory.rank)
        .offset(offset)
        .limit(limit)
    )
    rows = result.all()
    return [
        SeasonHistoryEntry(
            rank=history.rank,
            player_id=history.player_id,
            username=player.username,
            rating=history.rating,
            league=history.league,
        )
        for history, player in rows
    ]
