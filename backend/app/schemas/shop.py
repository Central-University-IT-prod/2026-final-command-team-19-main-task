import uuid
from datetime import datetime

from pydantic import BaseModel

from app.schemas.card import CardOut


class SetOut(BaseModel):
    id: int
    name: str
    price: int
    common_weight: float
    rare_weight: float
    epic_weight: float
    legendary_weight: float


class SetsListOut(BaseModel):
    sets: list[SetOut]
    currency: int


class OpenSetResult(BaseModel):
    card: CardOut
    currency_spent: int
    new_balance: int


class DissolveResult(BaseModel):
    instance_id: uuid.UUID
    card_id: int
    currency_earned: int
    new_balance: int
    replacement_instance_id: uuid.UUID | None


class DissolveConfigOut(BaseModel):
    common: int
    rare: int
    epic: int
    legendary: int


class DailyPackStatus(BaseModel):
    claimed_today: bool
    next_claim_at: datetime


class DailyPackResult(BaseModel):
    card: CardOut
    next_claim_at: datetime
