import uuid

from fastapi import APIRouter, Depends, HTTPException, Response
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.models.user import Player
from app.models.user_card import UserCard
from app.services.auth import get_current_player

router = APIRouter(prefix="/decks", tags=["decks"])

DECK_SIZE = 5


class DeckResponse(BaseModel):
    card_instance_ids: list[uuid.UUID]


class DeckUpdateRequest(BaseModel):
    card_instance_ids: list[uuid.UUID]


@router.get("/active", response_model=DeckResponse)
async def get_active_deck(
    current_player: Player = Depends(get_current_player),
    db: AsyncSession = Depends(get_db),
):
    """Return the 5 card instance UUIDs in the active deck."""
    result = await db.execute(
        select(UserCard).where(
            UserCard.user_id == current_player.id,
            UserCard.in_active_deck == True,  # noqa: E712
        )
    )
    deck_cards = result.scalars().all()
    return DeckResponse(card_instance_ids=[uc.instance_id for uc in deck_cards])


@router.put("/active", status_code=204)
async def set_active_deck(
    body: DeckUpdateRequest,
    current_player: Player = Depends(get_current_player),
    db: AsyncSession = Depends(get_db),
):
    """Replace the active deck with exactly 5 cards (must be owned by the player)."""
    if len(body.card_instance_ids) != DECK_SIZE:
        raise HTTPException(
            status_code=400, detail=f"Deck must contain exactly {DECK_SIZE} cards"
        )

    # Verify ownership of all cards
    result = await db.execute(
        select(UserCard).where(
            UserCard.user_id == current_player.id,
            UserCard.instance_id.in_(body.card_instance_ids),
        )
    )
    owned = result.scalars().all()
    if len(owned) != DECK_SIZE:
        raise HTTPException(
            status_code=400, detail="One or more cards not found in your collection"
        )

    # Clear current active deck
    all_result = await db.execute(
        select(UserCard).where(
            UserCard.user_id == current_player.id,
            UserCard.in_active_deck == True,  # noqa: E712
        )
    )
    for uc in all_result.scalars().all():
        uc.in_active_deck = False

    # Mark new deck
    for uc in owned:
        uc.in_active_deck = True

    await db.commit()
    return Response(status_code=204)
