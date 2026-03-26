"""
Admin cards router:
  POST   /api/v1/admin/cards           — create a card
  PUT    /api/v1/admin/cards/{card_id} — update card properties
  DELETE /api/v1/admin/cards/{card_id} — delete a card
"""

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import delete as sa_delete
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.models.admin import Admin
from app.models.card import Card
from app.models.deck import DeckCard
from app.models.match import MatchMove
from app.models.user_card import UserCard
from app.schemas.admin import CardCreate, CardUpdate
from app.schemas.card import CardOut
from app.services.admin_auth import require_admin

router = APIRouter(tags=["admin"])


async def _cascade_delete_card(db: AsyncSession, card_id: int) -> None:
    """Remove all references to card_id before deleting the card row."""
    await db.execute(sa_delete(MatchMove).where(MatchMove.card_id == card_id))
    await db.execute(sa_delete(DeckCard).where(DeckCard.card_id == card_id))
    await db.execute(sa_delete(UserCard).where(UserCard.card_id == card_id))
    await db.flush()


@router.get("/cards", response_model=list[CardOut])
async def list_cards(
    search: str | None = Query(None),
    rarity: str | None = Query(None),
    category: str | None = Query(None),
    season: int | None = Query(None),
    skip: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=200),
    _admin: Admin = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
):
    """List all cards with optional filters."""
    from sqlalchemy import desc

    stmt = select(Card).order_by(desc(Card.id))
    if search:
        stmt = stmt.where(Card.name.ilike(f"%{search}%"))
    if rarity:
        stmt = stmt.where(Card.rarity == rarity)
    if category:
        stmt = stmt.where(Card.category == category)
    if season is not None:
        stmt = stmt.where(Card.season == season)
    stmt = stmt.offset(skip).limit(limit)
    result = await db.execute(stmt)
    return result.scalars().all()


@router.post("/cards", response_model=CardOut, status_code=201)
async def create_card(
    body: CardCreate,
    _admin: Admin = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
):
    """Create a new game card."""
    card = Card(**body.model_dump())
    db.add(card)
    await db.commit()
    await db.refresh(card)
    return card


@router.put("/cards/{card_id}", response_model=CardOut)
async def update_card(
    card_id: int,
    body: CardUpdate,
    _admin: Admin = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
):
    """Update one or more properties of an existing card."""
    result = await db.execute(select(Card).where(Card.id == card_id))
    card = result.scalar_one_or_none()
    if card is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Card not found"
        )
    for field, value in body.model_dump(exclude_none=True).items():
        setattr(card, field, value)
    await db.commit()
    await db.refresh(card)
    return card


@router.delete("/cards/{card_id}", status_code=204)
async def delete_card(
    card_id: int,
    _admin: Admin = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
):
    """Delete a card by ID, removing it from all player collections and decks."""
    result = await db.execute(select(Card).where(Card.id == card_id))
    card = result.scalar_one_or_none()
    if card is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Card not found"
        )

    await _cascade_delete_card(db, card_id)

    await db.delete(card)
    await db.commit()
