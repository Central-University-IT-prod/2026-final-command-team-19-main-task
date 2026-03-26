import random
import uuid

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.models.card import Card, CardRarity
from app.models.user import Player
from app.models.user_card import UserCard
from app.services.auth import get_current_player

router = APIRouter(prefix="/ecosystem", tags=["ecosystem"])

# Mapping of bank action codes to card rarity
ACTION_RARITY_MAP: dict[str, CardRarity] = {
    "utility_bill": CardRarity.COMMON,
    "salary": CardRarity.RARE,
    "investment": CardRarity.EPIC,
    "deposit_open": CardRarity.COMMON,
    "transfer": CardRarity.COMMON,
    "insurance_buy": CardRarity.RARE,
    "credit_payment": CardRarity.COMMON,
}
DEFAULT_RARITY = CardRarity.COMMON


class ClaimRequest(BaseModel):
    action_code: str


class ClaimResponse(BaseModel):
    instance_id: uuid.UUID
    config_id: int
    name: str
    power: list[int]
    rarity: str
    message: str


@router.post("/claim", response_model=ClaimResponse)
async def claim_reward(
    body: ClaimRequest,
    current_player: Player = Depends(get_current_player),
    db: AsyncSession = Depends(get_db),
):
    """
    Claim a card reward for a bank ecosystem action.
    action_code maps to a card rarity. A random card of that rarity is awarded.
    """
    rarity = ACTION_RARITY_MAP.get(body.action_code, DEFAULT_RARITY)

    result = await db.execute(select(Card).where(Card.rarity == rarity))
    available = result.scalars().all()
    if not available:
        raise HTTPException(
            status_code=404, detail="No cards available for this reward"
        )

    config = random.choice(available)  # noqa: S311
    new_card = UserCard(user_id=current_player.id, card_id=config.id)
    db.add(new_card)
    await db.commit()
    await db.refresh(new_card)

    return ClaimResponse(
        instance_id=new_card.instance_id,
        config_id=config.id,
        name=config.name,
        power=[
            config.top,
            config.right,
            config.bottom,
            config.left,
        ],
        rarity=config.rarity.value,
        message=f"You received '{config.name}' for action '{body.action_code}'!",
    )
