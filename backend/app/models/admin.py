from datetime import datetime

from sqlalchemy import BigInteger, Boolean, DateTime, Float, Integer, String, func
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base


class Admin(Base):
    """Administrator account with username/password auth."""

    __tablename__ = "admins"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    username: Mapped[str] = mapped_column(String(64), unique=True, nullable=False)
    hashed_password: Mapped[str] = mapped_column(String(256), nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())


class RatingConfig(Base):
    """
    Singleton config (id=1) for all rating-related parameters.
    Created with defaults on first access.
    """

    __tablename__ = "rating_config"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, default=1)

    # Elo
    k_factor: Mapped[int] = mapped_column(Integer, default=200, nullable=False)
    min_delta: Mapped[int] = mapped_column(Integer, default=-200, nullable=False)
    max_delta: Mapped[int] = mapped_column(Integer, default=200, nullable=False)

    # League Elo thresholds
    league_silver_min: Mapped[int] = mapped_column(
        Integer, default=1100, nullable=False
    )
    league_gold_min: Mapped[int] = mapped_column(Integer, default=1250, nullable=False)
    league_platinum_min: Mapped[int] = mapped_column(
        Integer, default=1450, nullable=False
    )
    league_diamond_min: Mapped[int] = mapped_column(
        Integer, default=1700, nullable=False
    )

    # Currency reward for winning a match
    currency_modifier: Mapped[float] = mapped_column(
        Float, default=0.15, nullable=False
    )
    currency_min: Mapped[int] = mapped_column(Integer, default=100, nullable=False)
    currency_max: Mapped[int] = mapped_column(Integer, default=199, nullable=False)

    # Dissolve rewards by rarity
    dissolve_common: Mapped[int] = mapped_column(Integer, default=20, nullable=False)
    dissolve_rare: Mapped[int] = mapped_column(Integer, default=35, nullable=False)
    dissolve_epic: Mapped[int] = mapped_column(Integer, default=60, nullable=False)
    dissolve_legendary: Mapped[int] = mapped_column(Integer, default=90, nullable=False)

    # Season autorollover
    season_duration_days: Mapped[int] = mapped_column(
        Integer, default=30, nullable=False
    )

    updated_at: Mapped[datetime] = mapped_column(
        DateTime, server_default=func.now(), onupdate=func.now()
    )


class ShopConfig(Base):
    """
    Singleton config (id=1) for 4 card sets (chests).
    Each set has its own rarity weights and price.
    Weights are relative — normalised to probabilities at draw time.
    """

    __tablename__ = "shop_config"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, default=1)

    # Set 1
    set1_name: Mapped[str] = mapped_column(
        String(64), default="Базовый набор", nullable=False
    )
    set1_price: Mapped[int] = mapped_column(Integer, default=100, nullable=False)
    set1_common_weight: Mapped[float] = mapped_column(
        Float, default=60.0, nullable=False
    )
    set1_rare_weight: Mapped[float] = mapped_column(Float, default=25.0, nullable=False)
    set1_epic_weight: Mapped[float] = mapped_column(Float, default=12.0, nullable=False)
    set1_legendary_weight: Mapped[float] = mapped_column(
        Float, default=3.0, nullable=False
    )

    # Set 2
    set2_name: Mapped[str] = mapped_column(
        String(64), default="Редкий набор", nullable=False
    )
    set2_price: Mapped[int] = mapped_column(Integer, default=200, nullable=False)
    set2_common_weight: Mapped[float] = mapped_column(
        Float, default=40.0, nullable=False
    )
    set2_rare_weight: Mapped[float] = mapped_column(Float, default=35.0, nullable=False)
    set2_epic_weight: Mapped[float] = mapped_column(Float, default=18.0, nullable=False)
    set2_legendary_weight: Mapped[float] = mapped_column(
        Float, default=7.0, nullable=False
    )

    # Set 3
    set3_name: Mapped[str] = mapped_column(
        String(64), default="Эпический набор", nullable=False
    )
    set3_price: Mapped[int] = mapped_column(Integer, default=350, nullable=False)
    set3_common_weight: Mapped[float] = mapped_column(
        Float, default=20.0, nullable=False
    )
    set3_rare_weight: Mapped[float] = mapped_column(Float, default=35.0, nullable=False)
    set3_epic_weight: Mapped[float] = mapped_column(Float, default=30.0, nullable=False)
    set3_legendary_weight: Mapped[float] = mapped_column(
        Float, default=15.0, nullable=False
    )

    # Set 4
    set4_name: Mapped[str] = mapped_column(
        String(64), default="Легендарный набор", nullable=False
    )
    set4_price: Mapped[int] = mapped_column(Integer, default=500, nullable=False)
    set4_common_weight: Mapped[float] = mapped_column(
        Float, default=10.0, nullable=False
    )
    set4_rare_weight: Mapped[float] = mapped_column(Float, default=25.0, nullable=False)
    set4_epic_weight: Mapped[float] = mapped_column(Float, default=35.0, nullable=False)
    set4_legendary_weight: Mapped[float] = mapped_column(
        Float, default=30.0, nullable=False
    )

    updated_at: Mapped[datetime] = mapped_column(
        DateTime, server_default=func.now(), onupdate=func.now()
    )


class MatchmakingConfig(Base):
    """
    Singleton config (id=1) for matchmaking algorithm parameters.
    Created with defaults on first access.
    """

    __tablename__ = "matchmaking_config"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, default=1)

    # Rating search window
    base_range: Mapped[int] = mapped_column(Integer, default=50, nullable=False)
    max_range: Mapped[int] = mapped_column(Integer, default=500, nullable=False)
    expansion_rate: Mapped[int] = mapped_column(Integer, default=40, nullable=False)

    # Bot fallback
    bot_threshold: Mapped[float] = mapped_column(Float, default=10.0, nullable=False)

    # New-player protection: matches before entering general pool
    new_player_matches: Mapped[int] = mapped_column(Integer, default=5, nullable=False)

    # Quality scoring weights (must sum to 1.0)
    w_rating: Mapped[float] = mapped_column(Float, default=0.7, nullable=False)
    w_wait: Mapped[float] = mapped_column(Float, default=0.3, nullable=False)
    min_quality: Mapped[float] = mapped_column(Float, default=0.3, nullable=False)

    # Extreme-rating thresholds (wider search window for outliers)
    extreme_low: Mapped[int] = mapped_column(Integer, default=800, nullable=False)
    extreme_high: Mapped[int] = mapped_column(Integer, default=1800, nullable=False)
    extreme_base_range: Mapped[int] = mapped_column(
        Integer, default=100, nullable=False
    )
    extreme_expansion_rate: Mapped[int] = mapped_column(
        Integer, default=25, nullable=False
    )

    # Disconnect grace period (seconds before match is abandoned)
    disconnect_grace_seconds: Mapped[int] = mapped_column(
        Integer, default=30, nullable=False
    )

    updated_at: Mapped[datetime] = mapped_column(
        DateTime, server_default=func.now(), onupdate=func.now()
    )
