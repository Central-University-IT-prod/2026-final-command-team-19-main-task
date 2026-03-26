from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, field_validator

from app.models.card import CardCategory, CardRarity


class CardOut(BaseModel):
    id: int
    name: str
    description: str | None
    image_url: str | None
    top: int
    right: int
    bottom: int
    left: int
    rarity: CardRarity
    category: CardCategory
    season: int
    is_promo: bool

    class Config:
        from_attributes = True


class DeckCardOut(BaseModel):
    slot: int
    card: CardOut

    class Config:
        from_attributes = True


class DeckOut(BaseModel):
    id: int
    name: str
    is_active: bool
    cards: list[DeckCardOut]

    class Config:
        from_attributes = True


class DeckCreate(BaseModel):
    name: str
    card_ids: list[int]  # exactly 5

    @field_validator("card_ids")
    @classmethod
    def no_duplicate_cards(cls, v: list[int]) -> list[int]:
        if len(set(v)) != len(v):
            raise ValueError("Deck cannot contain duplicate cards")
        return v


class DeckUpdate(BaseModel):
    name: str | None = None
    card_ids: list[int] | None = None  # exactly 5 if provided

    @field_validator("card_ids")
    @classmethod
    def no_duplicate_cards(cls, v: list[int] | None) -> list[int] | None:
        if v is not None and len(set(v)) != len(v):
            raise ValueError("Deck cannot contain duplicate cards")
        return v


class CollectionCardOut(BaseModel):
    instance_id: UUID
    in_active_deck: bool
    acquired_at: datetime
    card: CardOut

    class Config:
        from_attributes = True
