from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.models.user import Player
from app.schemas.user import PlayerOut
from app.services.auth import get_current_player

router = APIRouter(prefix="/profile", tags=["profile"])


@router.get("/", response_model=PlayerOut)
async def get_profile(current_player: Player = Depends(get_current_player)):
    return current_player


@router.get("/{party_rk}", response_model=PlayerOut)
async def get_player_profile(party_rk: int, db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(Player).where(Player.party_rk == party_rk))
    player = result.scalar_one_or_none()
    if not player:
        raise HTTPException(status_code=404, detail="Player not found")
    return player


@router.patch("/username", response_model=PlayerOut)
async def update_username(
    username: str,
    current_player: Player = Depends(get_current_player),
    db: AsyncSession = Depends(get_db),
):
    if not username.strip():
        raise HTTPException(status_code=400, detail="Username cannot be empty")
    current_player.username = username.strip()[:64]
    await db.commit()
    await db.refresh(current_player)
    return current_player
