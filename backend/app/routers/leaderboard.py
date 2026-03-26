from fastapi import APIRouter, Depends, Query
from sqlalchemy import desc, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.models.user import Player
from app.schemas.match import LeaderboardEntry

router = APIRouter(prefix="/leaderboard", tags=["leaderboard"])


@router.get("/", response_model=list[LeaderboardEntry])
async def get_leaderboard(
    limit: int = Query(50, le=200),
    offset: int = Query(0),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(
        select(Player)
        .where(Player.party_rk != 0)  # exclude bot
        .order_by(desc(Player.rating))
        .offset(offset)
        .limit(limit)
    )
    players = result.scalars().all()
    return [
        LeaderboardEntry(
            rank=offset + idx + 1,
            player_id=p.id,
            party_rk=p.party_rk,
            username=p.username,
            rating=p.rating,
            wins=p.wins,
            losses=p.losses,
            league=p.league,
        )
        for idx, p in enumerate(players)
    ]
