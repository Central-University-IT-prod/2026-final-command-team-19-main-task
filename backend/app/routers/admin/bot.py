"""
Admin bot router:
  GET   /api/v1/admin/bot-config  — current use_ml flag + aggregated stats + history
  PATCH /api/v1/admin/bot-config  — toggle use_ml (hot-reloads ml_client flag)
"""

from collections import defaultdict
from datetime import datetime, timedelta

from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.models.admin import Admin
from app.models.bot import BotConfig, BotMatchRecord
from app.schemas.admin import BotConfigUpdate, BotStatPoint, BotStatsOut
from app.services.admin_auth import require_admin
from app.services.ml_client import set_bot_use_ml

router = APIRouter(tags=["admin"])


async def _get_or_create_cfg(db: AsyncSession) -> BotConfig:
    result = await db.execute(select(BotConfig).where(BotConfig.id == 1))
    cfg = result.scalar_one_or_none()
    if cfg is None:
        cfg = BotConfig(id=1, use_ml=True)
        db.add(cfg)
        await db.commit()
        await db.refresh(cfg)
    return cfg


async def _build_stats(cfg: BotConfig, db: AsyncSession) -> BotStatsOut:
    all_res = await db.execute(select(BotMatchRecord))
    records = all_res.scalars().all()

    total_wins = sum(1 for r in records if r.result == "win")
    total_losses = sum(1 for r in records if r.result == "loss")
    total_draws = sum(1 for r in records if r.result == "draw")
    total_matches = len(records)
    overall_winrate = total_wins / total_matches if total_matches > 0 else 0.0

    # Last 30 days grouped by day
    cutoff = datetime.utcnow() - timedelta(days=30)
    recent_res = await db.execute(
        select(BotMatchRecord)
        .where(BotMatchRecord.created_at >= cutoff)
        .order_by(BotMatchRecord.created_at)
    )
    recent = recent_res.scalars().all()

    daily: dict[str, dict[str, int]] = defaultdict(
        lambda: {"wins": 0, "losses": 0, "draws": 0}
    )
    for r in recent:
        day = r.created_at.strftime("%Y-%m-%d")
        if r.result == "win":
            daily[day]["wins"] += 1
        elif r.result == "loss":
            daily[day]["losses"] += 1
        else:
            daily[day]["draws"] += 1

    history = []
    for day in sorted(daily.keys()):
        d = daily[day]
        t = d["wins"] + d["losses"] + d["draws"]
        history.append(
            BotStatPoint(
                date=day,
                wins=d["wins"],
                losses=d["losses"],
                draws=d["draws"],
                total=t,
                winrate=d["wins"] / t if t > 0 else 0.0,
            )
        )

    return BotStatsOut(
        use_ml=cfg.use_ml,
        total_wins=total_wins,
        total_losses=total_losses,
        total_draws=total_draws,
        total_matches=total_matches,
        overall_winrate=overall_winrate,
        history=history,
    )


@router.get("/bot-config", response_model=BotStatsOut)
async def get_bot_config(
    _admin: Admin = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
) -> BotStatsOut:
    """Return current bot config and winrate statistics."""
    cfg = await _get_or_create_cfg(db)
    return await _build_stats(cfg, db)


@router.patch("/bot-config", response_model=BotStatsOut)
async def update_bot_config(
    body: BotConfigUpdate,
    _admin: Admin = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
) -> BotStatsOut:
    """Switch bot algorithm between ML and greedy. Takes effect immediately."""
    cfg = await _get_or_create_cfg(db)
    cfg.use_ml = body.use_ml
    await db.commit()
    await db.refresh(cfg)
    set_bot_use_ml(cfg.use_ml)
    return await _build_stats(cfg, db)
