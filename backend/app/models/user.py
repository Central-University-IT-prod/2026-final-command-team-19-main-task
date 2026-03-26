from datetime import date, datetime

from sqlalchemy import BigInteger, Date, DateTime, Integer, String, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base


class Player(Base):
    """
    Bank user mapped by party_rk.
    party_rk is the primary identifier provided by the bank.
    """

    __tablename__ = "players"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    party_rk: Mapped[int] = mapped_column(
        BigInteger, unique=True, nullable=False, index=True
    )
    username: Mapped[str] = mapped_column(String(64), nullable=False, default="")
    password: Mapped[str | None] = mapped_column(String(128), nullable=True)
    avatar_url: Mapped[str | None] = mapped_column(String(256), nullable=True)

    # Game stats
    rating: Mapped[int] = mapped_column(Integer, default=1000, index=True)
    wins: Mapped[int] = mapped_column(Integer, default=0)
    losses: Mapped[int] = mapped_column(Integer, default=0)
    draws: Mapped[int] = mapped_column(Integer, default=0)

    # Season / progression
    league: Mapped[str] = mapped_column(String(32), default="bronze")

    # Shop / currency
    currency: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    currency_earned: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    daily_pack_claimed_at: Mapped[date | None] = mapped_column(Date, nullable=True)

    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())
    last_active_at: Mapped[datetime] = mapped_column(
        DateTime, server_default=func.now(), onupdate=func.now()
    )

    # Relationships
    decks = relationship("Deck", back_populates="player", lazy="selectin")
    matches_as_player1 = relationship(
        "Match", foreign_keys="Match.player1_id", back_populates="player1"
    )
    matches_as_player2 = relationship(
        "Match", foreign_keys="Match.player2_id", back_populates="player2"
    )
