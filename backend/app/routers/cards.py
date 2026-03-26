from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.database import get_db
from app.models.card import Card
from app.models.deck import DECK_SIZE, Deck, DeckCard
from app.models.user import Player
from app.models.user_card import UserCard
from app.schemas.card import (
    CardOut,
    CollectionCardOut,
    DeckCreate,
    DeckOut,
    DeckUpdate,
)
from app.services.auth import get_current_player

router = APIRouter(prefix="/cards", tags=["cards"])


@router.get("/", response_model=list[CardOut])
async def list_cards(
    season: int | None = Query(None),
    db: AsyncSession = Depends(get_db),
):
    """Return all available cards, optionally filtered by season."""
    q = select(Card)
    if season is not None:
        q = q.where(Card.season == season)
    result = await db.execute(q.order_by(Card.id))
    return result.scalars().all()


@router.get("/collection", response_model=list[CollectionCardOut])
async def get_collection(
    current_player: Player = Depends(get_current_player),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(
        select(UserCard)
        .options(selectinload(UserCard.card))
        .where(UserCard.user_id == current_player.id)
        .order_by(UserCard.acquired_at.asc(), UserCard.instance_id.asc())
    )
    return result.scalars().all()


@router.get("/{card_id}", response_model=CardOut)
async def get_card(card_id: int, db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(Card).where(Card.id == card_id))
    card = result.scalar_one_or_none()
    if not card:
        raise HTTPException(status_code=404, detail="Card not found")
    return card


# ── Deck endpoints ──────────────────────────────────────────────────────────


@router.get("/decks/my", response_model=list[DeckOut])
async def my_decks(
    current_player: Player = Depends(get_current_player),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(select(Deck).where(Deck.player_id == current_player.id))
    return result.scalars().all()


@router.get("/decks/active", response_model=DeckOut)
async def active_deck(
    current_player: Player = Depends(get_current_player),
    db: AsyncSession = Depends(get_db),
):
    """Return the player's currently active deck with full card details."""
    from fastapi import HTTPException

    result = await db.execute(
        select(Deck).where(Deck.player_id == current_player.id, Deck.is_active == True)  # noqa: E712
    )
    deck = result.scalar_one_or_none()
    if not deck:
        raise HTTPException(status_code=404, detail="No active deck found")
    return deck


@router.post("/decks", response_model=DeckOut, status_code=201)
async def create_deck(
    body: DeckCreate,
    current_player: Player = Depends(get_current_player),
    db: AsyncSession = Depends(get_db),
):
    if len(body.card_ids) != DECK_SIZE:
        raise HTTPException(
            status_code=400, detail=f"Deck must contain exactly {DECK_SIZE} cards"
        )

    owned_result = await db.execute(
        select(UserCard.card_id).where(UserCard.user_id == current_player.id).distinct()
    )
    owned_card_ids = {card_id for (card_id,) in owned_result.all()}
    missing = [card_id for card_id in body.card_ids if card_id not in owned_card_ids]
    if missing:
        raise HTTPException(
            status_code=400,
            detail="One or more cards are not in your collection",
        )

    deck = Deck(player_id=current_player.id, name=body.name)
    db.add(deck)
    await db.flush()

    for slot, card_id in enumerate(body.card_ids):
        db.add(DeckCard(deck_id=deck.id, card_id=card_id, slot=slot))

    await db.commit()
    await db.refresh(deck)
    return deck


@router.put("/decks/{deck_id}", response_model=DeckOut)
async def update_deck(
    deck_id: int,
    body: DeckUpdate,
    current_player: Player = Depends(get_current_player),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(
        select(Deck)
        .options(selectinload(Deck.cards))
        .where(Deck.id == deck_id, Deck.player_id == current_player.id)
    )
    deck = result.scalar_one_or_none()
    if not deck:
        raise HTTPException(status_code=404, detail="Deck not found")

    if body.name is not None:
        deck.name = body.name

    if body.card_ids is not None:
        if len(body.card_ids) != DECK_SIZE:
            raise HTTPException(
                status_code=400, detail=f"Deck must contain exactly {DECK_SIZE} cards"
            )
        owned_result = await db.execute(
            select(UserCard.card_id)
            .where(UserCard.user_id == current_player.id)
            .distinct()
        )
        owned_card_ids = {card_id for (card_id,) in owned_result.all()}
        missing = [
            card_id for card_id in body.card_ids if card_id not in owned_card_ids
        ]
        if missing:
            raise HTTPException(
                status_code=400,
                detail="One or more cards are not in your collection",
            )
        for dc in deck.cards:
            await db.delete(dc)
        await db.flush()
        for slot, card_id in enumerate(body.card_ids):
            db.add(DeckCard(deck_id=deck.id, card_id=card_id, slot=slot))

    await db.commit()
    await db.refresh(deck)
    return deck


@router.post("/decks/{deck_id}/activate", response_model=DeckOut)
async def activate_deck(
    deck_id: int,
    current_player: Player = Depends(get_current_player),
    db: AsyncSession = Depends(get_db),
):
    # Deactivate all
    all_decks = await db.execute(
        select(Deck).where(Deck.player_id == current_player.id)
    )
    for d in all_decks.scalars().all():
        d.is_active = False

    result = await db.execute(
        select(Deck).where(Deck.id == deck_id, Deck.player_id == current_player.id)
    )
    deck = result.scalar_one_or_none()
    if not deck:
        raise HTTPException(status_code=404, detail="Deck not found")
    deck.is_active = True

    await db.commit()
    await db.refresh(deck)
    return deck
