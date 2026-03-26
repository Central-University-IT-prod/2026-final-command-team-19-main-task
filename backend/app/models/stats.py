from datetime import datetime

from sqlalchemy import BigInteger, DateTime, Float, Integer
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base


class PlayerStats(Base):
    __tablename__ = "player_stats"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    player_id: Mapped[int] = mapped_column(
        BigInteger, unique=True, nullable=False, index=True
    )

    total_matches: Mapped[int] = mapped_column(Integer, default=0)

    pvp_wins: Mapped[int] = mapped_column(Integer, default=0)
    pvp_losses: Mapped[int] = mapped_column(Integer, default=0)
    pvp_draws: Mapped[int] = mapped_column(Integer, default=0)

    bot_wins: Mapped[int] = mapped_column(Integer, default=0)
    bot_losses: Mapped[int] = mapped_column(Integer, default=0)

    current_win_streak: Mapped[int] = mapped_column(Integer, default=0)
    best_win_streak: Mapped[int] = mapped_column(Integer, default=0)
    max_rating: Mapped[int] = mapped_column(Integer, default=0)

    avg_rating_delta: Mapped[float] = mapped_column(Float, default=0.0)

    last_match_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
