import enum
from datetime import datetime

from sqlalchemy import Boolean, DateTime, Integer, String, func
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base


class BotAlgorithm(str, enum.Enum):
    ML = "ml"
    GREEDY = "greedy"


class BotConfig(Base):
    """Singleton config (id=1) for bot algorithm selection."""

    __tablename__ = "bot_config"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, default=1)
    use_ml: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, server_default=func.now(), onupdate=func.now()
    )


class BotMatchRecord(Base):
    """Time-series record of each completed bot match result (from the bot's perspective)."""

    __tablename__ = "bot_match_records"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    # "win" = bot won, "loss" = bot lost, "draw"
    result: Mapped[str] = mapped_column(String(16), nullable=False)
    algorithm: Mapped[str] = mapped_column(
        String(16),
        nullable=False,
        default=BotAlgorithm.ML.value,
    )
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())
