from datetime import datetime

from pydantic import BaseModel, Field

from app.models.match import MatchResult, MatchStatus, MatchType


class MatchCreate(BaseModel):
    deck_id: int
    vs_bot: bool = False


class MoveRequest(BaseModel):
    card_id: int
    row: int = Field(ge=0, le=2)
    col: int = Field(ge=0, le=2)


class BoardCell(BaseModel):
    card_id: int | None = None
    owner: int | None = None  # player_id
    top: int | None = None
    right: int | None = None
    bottom: int | None = None
    left: int | None = None


class GameStateOut(BaseModel):
    board: list[list[BoardCell]]  # 3x3
    player1_hand: list[int]  # remaining card ids
    player2_hand: list[int]
    player1_captured: int
    player2_captured: int
    current_turn: int  # 1 or 2 (player number in match)
    move_number: int


class MatchOut(BaseModel):
    id: int
    player1_id: int
    player2_id: int | None
    status: MatchStatus
    result: MatchResult | None
    game_state: dict
    current_turn: int
    is_bot_match: bool
    match_type: MatchType
    is_rated: bool
    started_at: datetime | None
    finished_at: datetime | None
    created_at: datetime

    class Config:
        from_attributes = True


class MatchResultOut(BaseModel):
    match_id: int
    result: MatchResult
    player1_captured: int
    player2_captured: int
    player1_rating_delta: int
    player2_rating_delta: int


class LeaderboardEntry(BaseModel):
    rank: int
    player_id: int
    party_rk: int
    username: str
    rating: int
    wins: int
    losses: int
    league: str

    class Config:
        from_attributes = True
