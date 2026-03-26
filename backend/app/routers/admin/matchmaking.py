"""
Admin matchmaking config router:
  GET   /api/v1/admin/matchmaking-config        — get current config (creates default if absent)
  PATCH /api/v1/admin/matchmaking-config        — update one or more fields (hot-reloads matchmaker)
  POST  /api/v1/admin/matchmaking-config/reset  — reset to factory defaults
"""

from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.models.admin import Admin, MatchmakingConfig
from app.schemas.admin import MatchmakingConfigOut, MatchmakingConfigUpdate
from app.services.admin_auth import require_admin
from app.services.matchmaking import MatchmakingParams
from app.socket.events import get_matchmaker

router = APIRouter(tags=["admin"])

_DEFAULTS = {
    "base_range": 50,
    "max_range": 500,
    "expansion_rate": 40,
    "bot_threshold": 10.0,
    "new_player_matches": 5,
    "w_rating": 0.7,
    "w_wait": 0.3,
    "min_quality": 0.3,
    "extreme_low": 800,
    "extreme_high": 1800,
    "extreme_base_range": 100,
    "extreme_expansion_rate": 25,
    "disconnect_grace_seconds": 30,
}


async def _get_or_create(db: AsyncSession) -> MatchmakingConfig:
    result = await db.execute(
        select(MatchmakingConfig).where(MatchmakingConfig.id == 1)
    )
    cfg = result.scalar_one_or_none()
    if cfg is None:
        cfg = MatchmakingConfig(id=1)
        db.add(cfg)
        await db.commit()
        await db.refresh(cfg)
    return cfg


def _apply_to_matchmaker(cfg: MatchmakingConfig) -> None:
    """Push updated config to the running matchmaker (hot-reload)."""
    mm = get_matchmaker()
    if mm is None:
        return
    mm.update_params(
        MatchmakingParams(
            base_range=cfg.base_range,
            max_range=cfg.max_range,
            expansion_rate=cfg.expansion_rate,
            bot_threshold=cfg.bot_threshold,
            new_player_matches=cfg.new_player_matches,
            w_rating=cfg.w_rating,
            w_wait=cfg.w_wait,
            min_quality=cfg.min_quality,
            extreme_low=cfg.extreme_low,
            extreme_high=cfg.extreme_high,
            extreme_base_range=cfg.extreme_base_range,
            extreme_expansion_rate=cfg.extreme_expansion_rate,
            disconnect_grace_seconds=cfg.disconnect_grace_seconds,
        )
    )


@router.get("/matchmaking-config", response_model=MatchmakingConfigOut)
async def get_matchmaking_config(
    _admin: Admin = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
):
    """Return current matchmaking configuration."""
    return await _get_or_create(db)


@router.patch("/matchmaking-config", response_model=MatchmakingConfigOut)
async def update_matchmaking_config(
    body: MatchmakingConfigUpdate,
    _admin: Admin = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
):
    """Update one or more matchmaking configuration fields. Changes take effect immediately."""
    cfg = await _get_or_create(db)
    for field, value in body.model_dump(exclude_none=True).items():
        setattr(cfg, field, value)
    await db.commit()
    await db.refresh(cfg)
    _apply_to_matchmaker(cfg)
    return cfg


@router.post("/matchmaking-config/reset", response_model=MatchmakingConfigOut)
async def reset_matchmaking_config(
    _admin: Admin = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
):
    """Reset matchmaking configuration to factory defaults."""
    cfg = await _get_or_create(db)
    for field, value in _DEFAULTS.items():
        setattr(cfg, field, value)
    await db.commit()
    await db.refresh(cfg)
    _apply_to_matchmaker(cfg)
    return cfg
