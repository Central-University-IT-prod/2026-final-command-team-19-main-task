"""
Shop router: sets listing, set opening, and card dissolving.

Endpoints:
  GET  /api/v1/shop/sets                        — list all 4 sets with prices
  POST /api/v1/shop/sets/{set_id}/open          — open a set for a random card
  POST /api/v1/shop/cards/{instance_id}/dissolve — dissolve a card for currency
"""

import logging
import uuid
from datetime import UTC, date, datetime, timedelta

from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.models.admin import RatingConfig, ShopConfig
from app.models.card import CardRarity
from app.models.user import Player
from app.schemas.shop import (
    DailyPackResult,
    DailyPackStatus,
    DissolveConfigOut,
    DissolveResult,
    OpenSetResult,
    SetOut,
    SetsListOut,
)
from app.services.auth import get_current_player
from app.services.shop import (
    _DEFAULT_DISSOLVE,
    claim_daily_pack,
    dissolve_card,
    open_set,
)

router = APIRouter(prefix="/shop", tags=["shop"])
logger = logging.getLogger(__name__)


def _next_midnight_utc() -> datetime:
    tomorrow = date.today() + timedelta(days=1)
    return datetime(tomorrow.year, tomorrow.month, tomorrow.day, tzinfo=UTC)


# Defaults used when ShopConfig row is absent
_DEFAULT_SETS = [
    SetOut(
        id=1,
        name="Базовый набор",
        price=100,
        common_weight=60.0,
        rare_weight=25.0,
        epic_weight=12.0,
        legendary_weight=3.0,
    ),
    SetOut(
        id=2,
        name="Редкий набор",
        price=200,
        common_weight=40.0,
        rare_weight=35.0,
        epic_weight=18.0,
        legendary_weight=7.0,
    ),
    SetOut(
        id=3,
        name="Эпический набор",
        price=350,
        common_weight=20.0,
        rare_weight=35.0,
        epic_weight=30.0,
        legendary_weight=15.0,
    ),
    SetOut(
        id=4,
        name="Легендарный набор",
        price=500,
        common_weight=10.0,
        rare_weight=25.0,
        epic_weight=35.0,
        legendary_weight=30.0,
    ),
]


def _sets_from_config(cfg: ShopConfig) -> list[SetOut]:
    return [
        SetOut(
            id=i,
            name=getattr(cfg, f"set{i}_name"),
            price=getattr(cfg, f"set{i}_price"),
            common_weight=getattr(cfg, f"set{i}_common_weight"),
            rare_weight=getattr(cfg, f"set{i}_rare_weight"),
            epic_weight=getattr(cfg, f"set{i}_epic_weight"),
            legendary_weight=getattr(cfg, f"set{i}_legendary_weight"),
        )
        for i in range(1, 5)
    ]


@router.get("/sets", response_model=SetsListOut)
async def get_sets(
    player: Player = Depends(get_current_player),
    db: AsyncSession = Depends(get_db),
):
    """Return all 4 available sets with their prices and rarity weights."""
    cfg = await db.get(ShopConfig, 1)
    sets = _sets_from_config(cfg) if cfg else _DEFAULT_SETS
    return SetsListOut(sets=sets, currency=player.currency)


@router.post("/sets/{set_id}/open", response_model=OpenSetResult)
async def open_set_endpoint(
    set_id: int,
    player: Player = Depends(get_current_player),
    db: AsyncSession = Depends(get_db),
):
    """Open a set by ID (1-4). Deducts the set price and returns a random non-promo card."""
    card, currency_spent = await open_set(player, set_id, db)
    await db.commit()
    await db.refresh(player)
    logger.info(
        "set_opened player_id=%s set_id=%s card_id=%s rarity=%s spent=%d balance=%d",
        player.id,
        set_id,
        card.id,
        card.rarity.value,
        currency_spent,
        player.currency,
        extra={
            "event": "set_opened",
            "player_id": player.id,
            "set_id": set_id,
            "card_id": card.id,
            "card_rarity": card.rarity.value,
            "currency_spent": currency_spent,
            "new_balance": player.currency,
        },
    )
    return OpenSetResult(
        card=card,
        currency_spent=currency_spent,
        new_balance=player.currency,
    )


@router.post("/cards/{instance_id}/dissolve", response_model=DissolveResult)
async def dissolve(
    instance_id: uuid.UUID,
    player: Player = Depends(get_current_player),
    db: AsyncSession = Depends(get_db),
):
    """
    Dissolve a card from the collection and receive currency based on rarity.
    The card must not be in the active deck.
    """
    user_card, reward, replacement_card = await dissolve_card(player, instance_id, db)
    await db.commit()
    await db.refresh(player)
    logger.info(
        "card_dissolved player_id=%s card_id=%s reward=%d balance=%d",
        player.id,
        user_card.card_id,
        reward,
        player.currency,
        extra={
            "event": "card_dissolved",
            "player_id": player.id,
            "card_id": user_card.card_id,
            "currency_earned": reward,
            "new_balance": player.currency,
        },
    )
    return DissolveResult(
        instance_id=user_card.instance_id,
        card_id=user_card.card_id,
        currency_earned=reward,
        new_balance=player.currency,
        replacement_instance_id=replacement_card.instance_id
        if replacement_card
        else None,
    )


@router.get("/dissolve-config", response_model=DissolveConfigOut)
async def get_dissolve_config(db: AsyncSession = Depends(get_db)):
    """Return current dissolve rewards per rarity (from admin RatingConfig)."""
    cfg = await db.get(RatingConfig, 1)
    if cfg is not None:
        return DissolveConfigOut(
            common=cfg.dissolve_common,
            rare=cfg.dissolve_rare,
            epic=cfg.dissolve_epic,
            legendary=cfg.dissolve_legendary,
        )
    return DissolveConfigOut(
        common=_DEFAULT_DISSOLVE[CardRarity.COMMON.value],
        rare=_DEFAULT_DISSOLVE[CardRarity.RARE.value],
        epic=_DEFAULT_DISSOLVE[CardRarity.EPIC.value],
        legendary=_DEFAULT_DISSOLVE[CardRarity.LEGENDARY.value],
    )


@router.get("/daily-pack/status", response_model=DailyPackStatus)
async def daily_pack_status(
    player: Player = Depends(get_current_player),
):
    """Return whether the player has already claimed today's free pack and when the next one is."""
    today = date.today()
    return DailyPackStatus(
        claimed_today=player.daily_pack_claimed_at == today,
        next_claim_at=_next_midnight_utc(),
    )


@router.post("/daily-pack", response_model=DailyPackResult)
async def claim_daily_pack_endpoint(
    player: Player = Depends(get_current_player),
    db: AsyncSession = Depends(get_db),
):
    """Claim a free daily pack (once per UTC calendar day). Returns 429 if already claimed today."""
    card = await claim_daily_pack(player, db)
    await db.commit()
    logger.info(
        "daily_pack_claimed player_id=%s card_id=%s rarity=%s",
        player.id,
        card.id,
        card.rarity.value,
        extra={
            "event": "daily_pack_claimed",
            "player_id": player.id,
            "card_id": card.id,
            "card_rarity": card.rarity.value,
        },
    )
    return DailyPackResult(card=card, next_claim_at=_next_midnight_utc())
