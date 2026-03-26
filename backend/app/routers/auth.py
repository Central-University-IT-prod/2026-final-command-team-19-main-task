import logging
import random

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.database import get_db
from app.metrics import game_logins_total
from app.models.card import Card
from app.models.deck import DECK_SIZE, Deck, DeckCard
from app.models.user import Player
from app.models.user_card import UserCard
from app.schemas.user import (
    CredentialsLogin,
    PartyRkResponse,
    PlayerLogin,
    PlayerOut,
    TokenResponse,
    UsernameResponse,
)
from app.services.auth import (
    create_access_token,
    get_current_player,
    get_or_create_player,
)

router = APIRouter(prefix="/auth", tags=["auth"])
logger = logging.getLogger(__name__)

STARTER_COLLECTION_SIZE = 8


async def _ensure_starter_collection_and_deck(
    player: Player,
    db: AsyncSession,
) -> None:
    """Ensure a player has 8 owned starter cards and an active starter deck of 5."""
    cards_result = await db.execute(select(Card))
    all_cards = cards_result.scalars().all()
    if not all_cards:
        return

    owned_result = await db.execute(
        select(UserCard).where(UserCard.user_id == player.id)
    )
    owned_cards = owned_result.scalars().all()

    deck_result = await db.execute(
        select(Deck)
        .options(selectinload(Deck.cards).selectinload(DeckCard.card))
        .where(Deck.player_id == player.id)
    )
    decks = deck_result.scalars().all()

    if not owned_cards:
        active_deck = next((deck for deck in decks if deck.is_active), None)
        base_cards = (
            [
                dc.card
                for dc in sorted(
                    active_deck.cards, key=lambda deck_card: deck_card.slot
                )
            ]
            if active_deck and len(active_deck.cards) >= DECK_SIZE
            else []
        )
        if len(base_cards) < DECK_SIZE:
            base_cards = random.sample(all_cards, min(DECK_SIZE, len(all_cards)))

        chosen_ids = {card.id for card in base_cards}
        extra_pool = [card for card in all_cards if card.id not in chosen_ids]
        extra_count = min(STARTER_COLLECTION_SIZE - len(base_cards), len(extra_pool))
        extra_cards = random.sample(extra_pool, extra_count) if extra_count > 0 else []

        for index, card in enumerate(base_cards + extra_cards):
            db.add(
                UserCard(
                    user_id=player.id,
                    card_id=card.id,
                    in_active_deck=index < DECK_SIZE,
                )
            )

        owned_result = await db.execute(
            select(UserCard).where(UserCard.user_id == player.id)
        )
        owned_cards = owned_result.scalars().all()

    if len(owned_cards) < STARTER_COLLECTION_SIZE:
        owned_card_ids = {user_card.card_id for user_card in owned_cards}
        extra_pool = [card for card in all_cards if card.id not in owned_card_ids]
        extra_count = min(STARTER_COLLECTION_SIZE - len(owned_cards), len(extra_pool))
        extra_cards = random.sample(extra_pool, extra_count) if extra_count > 0 else []

        for card in extra_cards:
            user_card = UserCard(
                user_id=player.id, card_id=card.id, in_active_deck=False
            )
            db.add(user_card)
            owned_cards.append(user_card)

    if not decks:
        active_owned_cards = [uc for uc in owned_cards if uc.in_active_deck]
        if len(active_owned_cards) < DECK_SIZE:
            active_owned_cards = owned_cards[:DECK_SIZE]
            active_owned_ids = {
                user_card.instance_id for user_card in active_owned_cards
            }
            for user_card in owned_cards:
                user_card.in_active_deck = user_card.instance_id in active_owned_ids

        if len(active_owned_cards) < DECK_SIZE:
            return

        deck = Deck(player_id=player.id, name="Стартовая колода", is_active=True)
        db.add(deck)
        await db.flush()

        for slot, user_card in enumerate(active_owned_cards[:DECK_SIZE]):
            db.add(DeckCard(deck_id=deck.id, card_id=user_card.card_id, slot=slot))
    elif not any(deck.is_active for deck in decks):
        decks[0].is_active = True

    await db.commit()


@router.post("/login", response_model=TokenResponse)
async def login(body: PlayerLogin, db: AsyncSession = Depends(get_db)):
    """
    Authenticate by party_rk (bank user ID).
    Creates a player profile and starter deck on first login.
    """
    player = await get_or_create_player(body.party_rk, db)
    is_new = player.wins == 0 and player.losses == 0 and player.currency == 0
    game_logins_total.labels(is_new=str(is_new).lower()).inc()
    await _ensure_starter_collection_and_deck(player, db)
    token = create_access_token(body.party_rk)
    logger.info(
        "player_login party_rk=%s is_new=%s player_id=%s",
        body.party_rk,
        is_new,
        player.id,
        extra={
            "event": "player_login",
            "player_id": player.id,
            "party_rk": str(body.party_rk),
            "is_new": is_new,
        },
    )
    return TokenResponse(access_token=token, player=PlayerOut.model_validate(player))


@router.get("/me", response_model=PlayerOut)
async def me(current_player: Player = Depends(get_current_player)):
    return current_player


@router.post("/login-credentials", response_model=PartyRkResponse)
async def login_credentials(body: CredentialsLogin, db: AsyncSession = Depends(get_db)):
    result = await db.execute(
        select(Player).where(
            Player.username == body.username, Player.password == body.password
        )
    )
    player = result.scalar_one_or_none()
    if not player:
        raise HTTPException(status_code=401, detail="Invalid credentials")
    return PartyRkResponse(party_rk=player.party_rk)


@router.get("/party-rk/{username}", response_model=PartyRkResponse)
async def get_party_rk_by_username(username: str, db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(Player).where(Player.username == username))
    player = result.scalar_one_or_none()
    if not player:
        raise HTTPException(status_code=404, detail="Player not found")
    return PartyRkResponse(party_rk=player.party_rk)


@router.get("/username/{party_rk}", response_model=UsernameResponse)
async def get_username_by_party_rk(party_rk: int, db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(Player).where(Player.party_rk == party_rk))
    player = result.scalar_one_or_none()
    if not player:
        raise HTTPException(status_code=404, detail="Player not found")
    return UsernameResponse(username=player.username)
