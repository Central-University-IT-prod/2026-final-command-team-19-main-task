from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import desc, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.models.season import Season
from app.schemas.season import SeasonOut
from app.services.admin_auth import require_admin
from app.services.season import create_next_season, end_season, get_active_season

router = APIRouter(
    prefix="/seasons",
    tags=["admin"],
    dependencies=[Depends(require_admin)],
)


@router.get("/", response_model=list[SeasonOut])
async def list_seasons(db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(Season).order_by(desc(Season.start_date)))
    return result.scalars().all()


@router.post("/end", response_model=SeasonOut, status_code=201)
async def force_end_season(db: AsyncSession = Depends(get_db)):
    """Force-end the active season and immediately start the next one."""
    active = await get_active_season(db)
    if not active:
        raise HTTPException(status_code=404, detail="No active season")
    await end_season(active, db)
    next_season = await create_next_season(active, db)
    return next_season
