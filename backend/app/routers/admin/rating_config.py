from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.models.rating_config import RatingConfig
from app.schemas.admin import RatingConfigOut, RatingConfigUpdate
from app.services.admin_auth import require_admin

router = APIRouter(
    prefix="/admin", tags=["admin"], dependencies=[Depends(require_admin)]
)


@router.get("/rating-config", response_model=RatingConfigOut)
async def get_rating_config(db: AsyncSession = Depends(get_db)):
    config = await db.get(RatingConfig, 1)
    if config is None:
        raise HTTPException(status_code=404, detail="Rating config not found")
    return config


@router.patch("/rating-config", response_model=RatingConfigOut)
async def update_rating_config(
    body: RatingConfigUpdate,
    db: AsyncSession = Depends(get_db),
):
    config = await db.get(RatingConfig, 1)
    if config is None:
        raise HTTPException(status_code=404, detail="Rating config not found")

    if body.k_factor is not None:
        config.k_factor = body.k_factor
    if body.min_delta is not None:
        config.min_delta = body.min_delta
    if body.max_delta is not None:
        config.max_delta = body.max_delta
    if body.league_silver_min is not None:
        config.league_silver_min = body.league_silver_min
    if body.league_gold_min is not None:
        config.league_gold_min = body.league_gold_min
    if body.league_platinum_min is not None:
        config.league_platinum_min = body.league_platinum_min
    if body.league_diamond_min is not None:
        config.league_diamond_min = body.league_diamond_min
    if body.currency_modifier is not None:
        config.currency_modifier = body.currency_modifier
    if body.currency_min is not None:
        config.currency_min = body.currency_min
    if body.currency_max is not None:
        config.currency_max = body.currency_max
    if body.dissolve_common is not None:
        config.dissolve_common = body.dissolve_common
    if body.dissolve_rare is not None:
        config.dissolve_rare = body.dissolve_rare
    if body.dissolve_epic is not None:
        config.dissolve_epic = body.dissolve_epic
    if body.dissolve_legendary is not None:
        config.dissolve_legendary = body.dissolve_legendary
    if body.season_duration_days is not None:
        config.season_duration_days = body.season_duration_days

    await db.commit()
    await db.refresh(config)
    return config


@router.post("/rating-config/reset", response_model=RatingConfigOut)
async def reset_rating_config(db: AsyncSession = Depends(get_db)):
    config = await db.get(RatingConfig, 1)
    if config is None:
        raise HTTPException(status_code=404, detail="Rating config not found")

    config.k_factor = 200
    config.min_delta = -200
    config.max_delta = 200
    config.league_silver_min = 1100
    config.league_gold_min = 1250
    config.league_platinum_min = 1450
    config.league_diamond_min = 1700
    config.currency_modifier = 0.15
    config.currency_min = 100
    config.currency_max = 199
    config.dissolve_common = 20
    config.dissolve_rare = 35
    config.dissolve_epic = 60
    config.dissolve_legendary = 90
    config.season_duration_days = 30

    await db.commit()
    await db.refresh(config)
    return config
