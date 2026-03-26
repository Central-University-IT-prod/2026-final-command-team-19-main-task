"""
Admin rating config router:
  GET   /api/v1/admin/rating-config  — get current config (creates default if absent)
  PATCH /api/v1/admin/rating-config  — update one or more fields
"""

from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.models.admin import Admin, RatingConfig
from app.schemas.admin import RatingConfigOut, RatingConfigUpdate
from app.services.admin_auth import require_admin

router = APIRouter(tags=["admin"])


async def _get_or_create_rating_config(db: AsyncSession) -> RatingConfig:
    result = await db.execute(select(RatingConfig).where(RatingConfig.id == 1))
    cfg = result.scalar_one_or_none()
    if cfg is None:
        cfg = RatingConfig(id=1)
        db.add(cfg)
        await db.commit()
        await db.refresh(cfg)
    return cfg


@router.get("/rating-config", response_model=RatingConfigOut)
async def get_rating_config(
    _admin: Admin = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
):
    """Return current rating configuration."""
    return await _get_or_create_rating_config(db)


@router.patch("/rating-config", response_model=RatingConfigOut)
async def update_rating_config(
    body: RatingConfigUpdate,
    _admin: Admin = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
):
    """Update one or more rating configuration fields."""
    cfg = await _get_or_create_rating_config(db)
    for field, value in body.model_dump(exclude_none=True).items():
        setattr(cfg, field, value)
    await db.commit()
    await db.refresh(cfg)
    return cfg


@router.post("/rating-config/reset", response_model=RatingConfigOut)
async def reset_rating_config(
    _admin: Admin = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
):
    """Reset rating configuration to factory defaults."""
    cfg = await _get_or_create_rating_config(db)
    defaults = {
        "k_factor": 200,
        "min_delta": -200,
        "max_delta": 200,
        "league_silver_min": 1100,
        "league_gold_min": 1250,
        "league_platinum_min": 1450,
        "league_diamond_min": 1700,
        "currency_modifier": 0.15,
        "currency_min": 100,
        "currency_max": 199,
        "dissolve_common": 20,
        "dissolve_rare": 35,
        "dissolve_epic": 60,
        "dissolve_legendary": 90,
        "season_duration_days": 30,
    }
    for field, value in defaults.items():
        setattr(cfg, field, value)
    await db.commit()
    await db.refresh(cfg)
    return cfg
