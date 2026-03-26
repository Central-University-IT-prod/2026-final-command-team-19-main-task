from datetime import datetime, timedelta

from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from jose import JWTError, jwt
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings
from app.database import get_db
from app.models.user import Player

bearer_scheme = HTTPBearer()


def create_access_token(party_rk: int) -> str:
    expire = datetime.utcnow() + timedelta(minutes=settings.access_token_expire_minutes)
    payload = {"sub": str(party_rk), "exp": expire}
    return jwt.encode(payload, settings.secret_key, algorithm=settings.algorithm)


def decode_token(token: str) -> int:
    try:
        payload = jwt.decode(
            token, settings.secret_key, algorithms=[settings.algorithm]
        )
        party_rk = int(payload["sub"])
        return party_rk
    except (JWTError, KeyError, ValueError):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired token",
        ) from None


async def get_or_create_player(party_rk: int, db: AsyncSession) -> Player:
    result = await db.execute(select(Player).where(Player.party_rk == party_rk))
    player = result.scalar_one_or_none()
    if not player:
        player = Player(
            party_rk=party_rk,
            username=f"Player_{party_rk}",
        )
        db.add(player)
        await db.commit()
        await db.refresh(player)
    return player


async def seed_pregen_users(db: AsyncSession) -> None:
    from app.config import PREGEN_USERS

    for user in PREGEN_USERS:
        result = await db.execute(
            select(Player).where(Player.party_rk == user["party_rk"])
        )
        player = result.scalar_one_or_none()
        if player is None:
            db.add(
                Player(
                    party_rk=user["party_rk"],
                    username=user["username"],
                    password=user["password"],
                )
            )
        else:
            player.username = user["username"]
            player.password = user["password"]
    await db.commit()


async def get_current_player(
    credentials: HTTPAuthorizationCredentials = Depends(bearer_scheme),
    db: AsyncSession = Depends(get_db),
) -> Player:
    party_rk = decode_token(credentials.credentials)
    result = await db.execute(select(Player).where(Player.party_rk == party_rk))
    player = result.scalar_one_or_none()
    if not player:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED, detail="Player not found"
        )
    return player
