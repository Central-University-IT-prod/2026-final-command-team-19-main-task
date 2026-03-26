from datetime import datetime

from pydantic import BaseModel

from app.models.match import MatchResult


class PlayerStatsOut(BaseModel):
    total_matches: int
    pvp_wins: int
    pvp_losses: int
    pvp_draws: int
    bot_wins: int
    bot_losses: int
    current_win_streak: int
    best_win_streak: int
    max_rating: int
    avg_rating_delta: float
    last_match_at: datetime | None

    class Config:
        from_attributes = True


class MatchHistoryEntry(BaseModel):
    match_id: int
    opponent_username: str
    opponent_party_rk: int
    result: MatchResult
    rating_delta: int
    is_bot_match: bool
    finished_at: datetime

    class Config:
        from_attributes = True
