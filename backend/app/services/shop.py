"""
Shop service: currency rewards, card drawing, set opening, card dissolving, daily pack.
"""

from __future__ import annotations

import random
import uuid
from datetime import date as _date

from fastapi import HTTPException
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.metrics import game_cards_dissolved_total, game_shop_sets_opened_total
from app.models.admin import RatingConfig, ShopConfig
from app.models.card import Card, CardRarity
from app.models.user import Player
from app.models.user_card import UserCard

# ── Fallback constants ────────────────────────────────────────────────────────
_DEFAULT_CURRENCY_MODIFIER: float = 0.15
_DEFAULT_CURRENCY_MIN: int = 100
_DEFAULT_CURRENCY_MAX: int = 199

_DEFAULT_DISSOLVE: dict[str, int] = {
    CardRarity.COMMON.value: 20,
    CardRarity.RARE.value: 35,
    CardRarity.EPIC.value: 60,
    CardRarity.LEGENDARY.value: 90,
}

_DEFAULT_SET_WEIGHTS: dict[str, float] = {
    CardRarity.COMMON.value: 60.0,
    CardRarity.RARE.value: 25.0,
    CardRarity.EPIC.value: 12.0,
    CardRarity.LEGENDARY.value: 3.0,
}

_DEFAULT_SET_PRICE: int = 100


# ── Config helpers ────────────────────────────────────────────────────────────


async def _get_rating_config(db: AsyncSession) -> RatingConfig | None:
    return await db.get(RatingConfig, 1)


async def _get_shop_config(db: AsyncSession) -> ShopConfig | None:
    return await db.get(ShopConfig, 1)


def compute_currency_reward(
    opponent_rating: int, cfg: RatingConfig | None = None
) -> int:
    """Compute currency to award the winner based on the opponent's rating."""
    modifier = cfg.currency_modifier if cfg else _DEFAULT_CURRENCY_MODIFIER
    min_v = cfg.currency_min if cfg else _DEFAULT_CURRENCY_MIN
    max_v = cfg.currency_max if cfg else _DEFAULT_CURRENCY_MAX
    raw = round(opponent_rating * modifier)
    return max(min_v, min(max_v, raw))


# ── Card drawing algorithm ────────────────────────────────────────────────────


async def draw_random_card(
    player: Player, db: AsyncSession, weights: dict[str, float]
) -> Card:
    """
    Award the player a random non-promo card they don't already own.
    Rarity is chosen using the provided weights dict.
    Raises HTTP 409 if the player already owns every non-promo card.
    """
    owned_res = await db.execute(
        select(UserCard.card_id).where(UserCard.user_id == player.id)
    )
    owned_ids: set[int] = {row[0] for row in owned_res.all()}

    all_cards_res = await db.execute(select(Card).where(Card.is_promo.is_(False)))
    all_cards: list[Card] = all_cards_res.scalars().all()

    available = [c for c in all_cards if c.id not in owned_ids]
    if not available:
        raise HTTPException(
            status_code=409, detail="Player already owns all available cards"
        )

    # Build rarity → available cards mapping
    by_rarity: dict[str, list[Card]] = {}
    for card in available:
        by_rarity.setdefault(card.rarity.value, []).append(card)

    rarity_order = [
        CardRarity.COMMON.value,
        CardRarity.RARE.value,
        CardRarity.EPIC.value,
        CardRarity.LEGENDARY.value,
    ]

    valid_rarities = [r for r in rarity_order if r in by_rarity]
    if not valid_rarities:
        raise HTTPException(
            status_code=409, detail="Player already owns all available cards"
        )

    valid_weights = [weights.get(r, 1.0) for r in valid_rarities]
    chosen_rarity = random.choices(valid_rarities, weights=valid_weights, k=1)[0]  # noqa: S311
    chosen = random.choice(by_rarity[chosen_rarity])  # noqa: S311

    db.add(UserCard(user_id=player.id, card_id=chosen.id))
    return chosen


# ── Set opening ───────────────────────────────────────────────────────────────


async def open_set(player: Player, set_id: int, db: AsyncSession) -> tuple[Card, int]:
    """
    Open a chest set by set_id (1-4).
    Deducts the set's price from player.currency and draws a random non-promo card.
    Returns (card, currency_spent).
    """
    # Re-fetch with row lock to prevent concurrent purchase race condition
    res = await db.execute(
        select(Player).where(Player.id == player.id).with_for_update()
    )
    player = res.scalar_one()

    if set_id not in (1, 2, 3, 4):
        raise HTTPException(
            status_code=400, detail="Invalid set_id: must be 1, 2, 3, or 4"
        )

    cfg = await _get_shop_config(db)

    if cfg is not None:
        price = getattr(cfg, f"set{set_id}_price")
        weights = {
            CardRarity.COMMON.value: getattr(cfg, f"set{set_id}_common_weight"),
            CardRarity.RARE.value: getattr(cfg, f"set{set_id}_rare_weight"),
            CardRarity.EPIC.value: getattr(cfg, f"set{set_id}_epic_weight"),
            CardRarity.LEGENDARY.value: getattr(cfg, f"set{set_id}_legendary_weight"),
        }
    else:
        price = _DEFAULT_SET_PRICE
        weights = _DEFAULT_SET_WEIGHTS

    if player.currency < price:
        raise HTTPException(
            status_code=402,
            detail=f"Insufficient currency: need {price}, have {player.currency}",
        )

    player.currency -= price
    card = await draw_random_card(player, db, weights)
    game_shop_sets_opened_total.labels(set_id=str(set_id)).inc()
    return card, price


# ── Dissolve ──────────────────────────────────────────────────────────────────


async def dissolve_card(
    player: Player, instance_id: uuid.UUID, db: AsyncSession
) -> tuple[UserCard, int, UserCard | None]:
    """
    Remove a card instance from the player's collection and award currency.
    If the dissolved card was in the active deck, a replacement is auto-assigned.
    Returns (user_card, currency_rewarded, replacement_user_card_or_None).
    """
    res = await db.execute(
        select(Player).where(Player.id == player.id).with_for_update()
    )
    player = res.scalar_one()

    uc_res = await db.execute(
        select(UserCard).where(UserCard.instance_id == instance_id)
    )
    user_card: UserCard | None = uc_res.scalar_one_or_none()

    if user_card is None:
        raise HTTPException(status_code=404, detail="Card instance not found")
    if user_card.user_id != player.id:
        raise HTTPException(status_code=403, detail="This card does not belong to you")

    # Проверка минимума: нельзя растворить если <= 5 карт
    count_res = await db.execute(
        select(func.count()).select_from(UserCard).where(UserCard.user_id == player.id)
    )
    total_count: int = count_res.scalar_one()
    if total_count <= 5:
        raise HTTPException(
            status_code=400,
            detail="Cannot dissolve: collection must have more than 5 cards",
        )

    # Автозамена если карта из активной колоды (запрос ДО удаления)
    replacement_card: UserCard | None = None
    if user_card.in_active_deck:
        repl_res = await db.execute(
            select(UserCard)
            .where(
                UserCard.user_id == player.id,
                UserCard.in_active_deck == False,  # noqa: E712
                UserCard.instance_id != instance_id,
            )
            .limit(1)
        )
        replacement_card = repl_res.scalar_one_or_none()
        if replacement_card is not None:
            replacement_card.in_active_deck = True

    cfg = await _get_rating_config(db)
    dissolve_map = {
        CardRarity.COMMON.value: cfg.dissolve_common
        if cfg
        else _DEFAULT_DISSOLVE[CardRarity.COMMON.value],
        CardRarity.RARE.value: cfg.dissolve_rare
        if cfg
        else _DEFAULT_DISSOLVE[CardRarity.RARE.value],
        CardRarity.EPIC.value: cfg.dissolve_epic
        if cfg
        else _DEFAULT_DISSOLVE[CardRarity.EPIC.value],
        CardRarity.LEGENDARY.value: cfg.dissolve_legendary
        if cfg
        else _DEFAULT_DISSOLVE[CardRarity.LEGENDARY.value],
    }
    reward = dissolve_map.get(user_card.card.rarity.value, 20)

    await db.delete(user_card)
    player.currency += reward
    player.currency_earned += reward
    game_cards_dissolved_total.labels(rarity=user_card.card.rarity.value).inc()

    return user_card, reward, replacement_card


# ── Daily free pack ───────────────────────────────────────────────────────────


async def claim_daily_pack(player: Player, db: AsyncSession) -> Card:
    """
    Award the player a free random card once per UTC calendar day.
    Uses set-1 rarity weights. Raises HTTP 429 if already claimed today.
    """
    today = _date.today()
    if player.daily_pack_claimed_at == today:
        raise HTTPException(status_code=429, detail="Daily pack already claimed today")

    # Re-fetch with row lock to guard against concurrent requests
    res = await db.execute(
        select(Player).where(Player.id == player.id).with_for_update()
    )
    player = res.scalar_one()
    if player.daily_pack_claimed_at == today:
        raise HTTPException(status_code=429, detail="Daily pack already claimed today")

    cfg = await _get_shop_config(db)
    if cfg is not None:
        weights = {
            CardRarity.COMMON.value: cfg.set1_common_weight,
            CardRarity.RARE.value: cfg.set1_rare_weight,
            CardRarity.EPIC.value: cfg.set1_epic_weight,
            CardRarity.LEGENDARY.value: cfg.set1_legendary_weight,
        }
    else:
        weights = _DEFAULT_SET_WEIGHTS

    card = await draw_random_card(player, db, weights)
    player.daily_pack_claimed_at = today
    return card
