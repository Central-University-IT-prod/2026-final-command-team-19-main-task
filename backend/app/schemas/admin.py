from datetime import datetime
from typing import Annotated

from pydantic import BaseModel, Field

from app.models.card import CardCategory, CardRarity

# ── Admin Auth ────────────────────────────────────────────────────────────────


class AdminLogin(BaseModel):
    username: str
    password: str


class AdminTokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"  # noqa: S105


class AdminCreate(BaseModel):
    username: str = Field(..., min_length=1, max_length=64)
    password: str = Field(..., min_length=6)


class AdminOut(BaseModel):
    id: int
    username: str
    is_active: bool
    created_at: datetime

    model_config = {"from_attributes": True}


# ── Rating Config ─────────────────────────────────────────────────────────────

PositiveInt = Annotated[int, Field(gt=0)]
PositiveFloat = Annotated[float, Field(gt=0)]


class RatingConfigOut(BaseModel):
    k_factor: int
    min_delta: int
    max_delta: int
    league_silver_min: int
    league_gold_min: int
    league_platinum_min: int
    league_diamond_min: int
    currency_modifier: float
    currency_min: int
    currency_max: int
    dissolve_common: int
    dissolve_rare: int
    dissolve_epic: int
    dissolve_legendary: int
    season_duration_days: int
    updated_at: datetime

    model_config = {"from_attributes": True}


class RatingConfigUpdate(BaseModel):
    k_factor: PositiveInt | None = None
    min_delta: int | None = None
    max_delta: int | None = None
    league_silver_min: PositiveInt | None = None
    league_gold_min: PositiveInt | None = None
    league_platinum_min: PositiveInt | None = None
    league_diamond_min: PositiveInt | None = None
    currency_modifier: PositiveFloat | None = None
    currency_min: PositiveInt | None = None
    currency_max: PositiveInt | None = None
    dissolve_common: PositiveInt | None = None
    dissolve_rare: PositiveInt | None = None
    dissolve_epic: PositiveInt | None = None
    dissolve_legendary: PositiveInt | None = None
    season_duration_days: PositiveInt | None = None


# ── Shop Config ───────────────────────────────────────────────────────────────


class SetConfigOut(BaseModel):
    name: str
    price: int
    common_weight: float
    rare_weight: float
    epic_weight: float
    legendary_weight: float


class ShopConfigOut(BaseModel):
    set1: SetConfigOut
    set2: SetConfigOut
    set3: SetConfigOut
    set4: SetConfigOut
    updated_at: datetime

    model_config = {"from_attributes": True}


class SetConfigUpdate(BaseModel):
    name: str | None = None
    price: PositiveInt | None = None
    common_weight: PositiveFloat | None = None
    rare_weight: PositiveFloat | None = None
    epic_weight: PositiveFloat | None = None
    legendary_weight: PositiveFloat | None = None


class ShopConfigUpdate(BaseModel):
    rare_pack: SetConfigUpdate | None = None
    epic_pack: SetConfigUpdate | None = None
    leg_pack: SetConfigUpdate | None = None
    common_pack: SetConfigUpdate | None = None


# ── Matchmaking Config ────────────────────────────────────────────────────────


class MatchmakingConfigOut(BaseModel):
    base_range: int
    max_range: int
    expansion_rate: int
    bot_threshold: float
    new_player_matches: int
    w_rating: float
    w_wait: float
    min_quality: float
    extreme_low: int
    extreme_high: int
    extreme_base_range: int
    extreme_expansion_rate: int
    disconnect_grace_seconds: int
    updated_at: datetime

    model_config = {"from_attributes": True}


class MatchmakingConfigUpdate(BaseModel):
    base_range: PositiveInt | None = None
    max_range: PositiveInt | None = None
    expansion_rate: PositiveInt | None = None
    bot_threshold: PositiveFloat | None = None
    new_player_matches: PositiveInt | None = None
    w_rating: PositiveFloat | None = None
    w_wait: PositiveFloat | None = None
    min_quality: PositiveFloat | None = None
    extreme_low: PositiveInt | None = None
    extreme_high: PositiveInt | None = None
    extreme_base_range: PositiveInt | None = None
    extreme_expansion_rate: PositiveInt | None = None
    disconnect_grace_seconds: PositiveInt | None = None


# ── Cards ─────────────────────────────────────────────────────────────────────

CardSide = Annotated[int, Field(ge=1, le=10)]


class CardCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=128)
    rarity: CardRarity
    category: CardCategory
    top: CardSide
    right: CardSide
    bottom: CardSide
    left: CardSide
    description: str | None = None
    image_url: str | None = None
    season: int = Field(default=1, ge=1)
    is_promo: bool = False


class CardUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=128)
    rarity: CardRarity | None = None
    category: CardCategory | None = None
    top: CardSide | None = None
    right: CardSide | None = None
    bottom: CardSide | None = None
    left: CardSide | None = None
    description: str | None = None
    image_url: str | None = None
    season: int | None = Field(default=None, ge=1)
    is_promo: bool | None = None


# ── Bot Config ────────────────────────────────────────────────────────────────


class BotStatPoint(BaseModel):
    date: str  # "YYYY-MM-DD"
    wins: int
    losses: int
    draws: int
    total: int
    winrate: float  # 0.0 – 1.0


class BotStatsOut(BaseModel):
    use_ml: bool
    total_wins: int
    total_losses: int
    total_draws: int
    total_matches: int
    overall_winrate: float
    history: list[BotStatPoint]


class BotConfigUpdate(BaseModel):
    use_ml: bool
