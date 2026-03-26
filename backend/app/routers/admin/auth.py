"""
Admin auth router:
  POST /api/v1/admin/auth/login   — get an admin JWT token
  POST /api/v1/admin/admins       — create a new admin (requires token)
  GET  /api/v1/admin/admins       — list all admins (requires token)
"""

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.models.admin import Admin
from app.schemas.admin import AdminCreate, AdminLogin, AdminOut, AdminTokenResponse
from app.services.admin_auth import (
    create_admin_token,
    get_password_hash,
    require_admin,
    verify_password,
)

router = APIRouter(tags=["admin"])


@router.post("/auth/login", response_model=AdminTokenResponse)
async def admin_login(
    body: AdminLogin,
    db: AsyncSession = Depends(get_db),
):
    """Authenticate with username/password and receive an admin JWT."""
    result = await db.execute(select(Admin).where(Admin.username == body.username))
    admin = result.scalar_one_or_none()
    if (
        not admin
        or not admin.is_active
        or not verify_password(body.password, admin.hashed_password)
    ):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid credentials",
        )
    token = create_admin_token(admin.id)
    return AdminTokenResponse(access_token=token)


@router.post("/admins", response_model=AdminOut, status_code=201)
async def create_admin(
    body: AdminCreate,
    _admin: Admin = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
):
    """Create a new admin account. Requires an existing admin token."""
    existing = await db.execute(select(Admin).where(Admin.username == body.username))
    if existing.scalar_one_or_none():
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Username '{body.username}' already taken",
        )
    new_admin = Admin(
        username=body.username,
        hashed_password=get_password_hash(body.password),
    )
    db.add(new_admin)
    await db.commit()
    await db.refresh(new_admin)
    return new_admin


@router.get("/admins", response_model=list[AdminOut])
async def list_admins(
    _admin: Admin = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
):
    """List all admin accounts."""
    result = await db.execute(select(Admin).order_by(Admin.id))
    return result.scalars().all()
