from datetime import datetime

from pydantic import BaseModel


class PlayerLogin(BaseModel):
    party_rk: int


class CredentialsLogin(BaseModel):
    username: str
    password: str


class PartyRkResponse(BaseModel):
    party_rk: int


class UsernameResponse(BaseModel):
    username: str


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"  # noqa: S105
    player: "PlayerOut"


class PlayerOut(BaseModel):
    id: int
    party_rk: int
    username: str
    avatar_url: str | None
    rating: int
    wins: int
    losses: int
    draws: int
    league: str
    created_at: datetime
    last_active_at: datetime

    # Shop / currency
    currency: int
    currency_earned: int

    class Config:
        from_attributes = True
