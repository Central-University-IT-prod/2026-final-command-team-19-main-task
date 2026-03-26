"""
Admin shop config router:
  GET   /api/v1/admin/shop-config  — get current set configs
  PATCH /api/v1/admin/shop-config  — update one or more set configs
"""

from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.models.admin import Admin, ShopConfig
from app.schemas.admin import SetConfigOut, ShopConfigOut, ShopConfigUpdate
from app.services.admin_auth import require_admin

router = APIRouter(tags=["admin"])


async def _get_or_create_shop_config(db: AsyncSession) -> ShopConfig:
    result = await db.execute(select(ShopConfig).where(ShopConfig.id == 1))
    cfg = result.scalar_one_or_none()
    if cfg is None:
        cfg = ShopConfig(id=1)
        db.add(cfg)
        await db.commit()
        await db.refresh(cfg)
    return cfg


def _cfg_to_out(cfg: ShopConfig) -> ShopConfigOut:
    return ShopConfigOut(
        set1=SetConfigOut(
            name=cfg.set1_name,
            price=cfg.set1_price,
            common_weight=cfg.set1_common_weight,
            rare_weight=cfg.set1_rare_weight,
            epic_weight=cfg.set1_epic_weight,
            legendary_weight=cfg.set1_legendary_weight,
        ),
        set2=SetConfigOut(
            name=cfg.set2_name,
            price=cfg.set2_price,
            common_weight=cfg.set2_common_weight,
            rare_weight=cfg.set2_rare_weight,
            epic_weight=cfg.set2_epic_weight,
            legendary_weight=cfg.set2_legendary_weight,
        ),
        set3=SetConfigOut(
            name=cfg.set3_name,
            price=cfg.set3_price,
            common_weight=cfg.set3_common_weight,
            rare_weight=cfg.set3_rare_weight,
            epic_weight=cfg.set3_epic_weight,
            legendary_weight=cfg.set3_legendary_weight,
        ),
        set4=SetConfigOut(
            name=cfg.set4_name,
            price=cfg.set4_price,
            common_weight=cfg.set4_common_weight,
            rare_weight=cfg.set4_rare_weight,
            epic_weight=cfg.set4_epic_weight,
            legendary_weight=cfg.set4_legendary_weight,
        ),
        updated_at=cfg.updated_at,
    )


@router.get("/shop-config", response_model=ShopConfigOut)
async def get_shop_config(
    _admin: Admin = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
):
    """Return current shop set configurations."""
    cfg = await _get_or_create_shop_config(db)
    return _cfg_to_out(cfg)


@router.patch("/shop-config", response_model=ShopConfigOut)
async def update_shop_config(
    body: ShopConfigUpdate,
    _admin: Admin = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
):
    """Update one or more set configurations (name, price, rarity weights)."""
    cfg = await _get_or_create_shop_config(db)
    pack_to_set = {"common_pack": 1, "rare_pack": 2, "epic_pack": 3, "leg_pack": 4}
    for pack_field, set_num in pack_to_set.items():
        set_update = getattr(body, pack_field)
        if set_update is None:
            continue
        for field, value in set_update.model_dump(exclude_none=True).items():
            setattr(cfg, f"set{set_num}_{field}", value)
    await db.commit()
    await db.refresh(cfg)
    return _cfg_to_out(cfg)


@router.post("/shop-config/reset", response_model=ShopConfigOut)
async def reset_shop_config(
    _admin: Admin = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
):
    """Reset shop configuration to factory defaults."""
    cfg = await _get_or_create_shop_config(db)
    defaults = {
        "set1_name": "Базовый набор",
        "set1_price": 100,
        "set1_common_weight": 60.0,
        "set1_rare_weight": 25.0,
        "set1_epic_weight": 12.0,
        "set1_legendary_weight": 3.0,
        "set2_name": "Редкий набор",
        "set2_price": 200,
        "set2_common_weight": 40.0,
        "set2_rare_weight": 35.0,
        "set2_epic_weight": 18.0,
        "set2_legendary_weight": 7.0,
        "set3_name": "Эпический набор",
        "set3_price": 350,
        "set3_common_weight": 20.0,
        "set3_rare_weight": 35.0,
        "set3_epic_weight": 30.0,
        "set3_legendary_weight": 15.0,
        "set4_name": "Легендарный набор",
        "set4_price": 500,
        "set4_common_weight": 10.0,
        "set4_rare_weight": 25.0,
        "set4_epic_weight": 35.0,
        "set4_legendary_weight": 30.0,
    }
    for field, value in defaults.items():
        setattr(cfg, field, value)
    await db.commit()
    await db.refresh(cfg)
    return _cfg_to_out(cfg)
