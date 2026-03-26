"""Admin authentication utilities: password hashing and JWT token management."""

from datetime import datetime, timedelta

import bcrypt as _bcrypt
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from jose import JWTError, jwt
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings
from app.database import get_db
from app.models.admin import Admin

_ADMIN_TOKEN_EXPIRE_HOURS = 24

bearer_scheme = HTTPBearer()


# ── Password helpers ──────────────────────────────────────────────────────────


def get_password_hash(password: str) -> str:
    return _bcrypt.hashpw(password.encode(), _bcrypt.gensalt()).decode()


def verify_password(plain: str, hashed: str) -> bool:
    return _bcrypt.checkpw(plain.encode(), hashed.encode())


# ── Token helpers ─────────────────────────────────────────────────────────────


def create_admin_token(admin_id: int) -> str:
    expire = datetime.utcnow() + timedelta(hours=_ADMIN_TOKEN_EXPIRE_HOURS)
    payload = {"sub": str(admin_id), "exp": expire, "role": "admin"}
    return jwt.encode(payload, settings.admin_secret, algorithm=settings.algorithm)


def decode_admin_token(token: str) -> int:
    try:
        payload = jwt.decode(
            token, settings.admin_secret, algorithms=[settings.algorithm]
        )
        if payload.get("role") != "admin":
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid admin token",
            )
        return int(payload["sub"])
    except (JWTError, KeyError, ValueError):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired admin token",
        ) from None


# ── FastAPI dependency ────────────────────────────────────────────────────────


async def require_admin(
    credentials: HTTPAuthorizationCredentials = Depends(bearer_scheme),
    db: AsyncSession = Depends(get_db),
) -> Admin:
    """Dependency: validate admin JWT and return the Admin ORM object."""
    admin_id = decode_admin_token(credentials.credentials)
    result = await db.execute(select(Admin).where(Admin.id == admin_id))
    admin = result.scalar_one_or_none()
    if not admin or not admin.is_active:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Admin not found or inactive",
        )
    return admin
