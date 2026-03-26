import enum
from datetime import datetime

from sqlalchemy import (
    JSON,
    BigInteger,
    DateTime,
    Enum,
    ForeignKey,
    Index,
    Integer,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base


class MatchStatus(str, enum.Enum):
    WAITING = "waiting"  # waiting for second player
    IN_PROGRESS = "in_progress"
    FINISHED = "finished"
    ABANDONED = "abandoned"


class MatchResult(str, enum.Enum):
    PLAYER1_WIN = "player1_win"
    PLAYER2_WIN = "player2_win"
    DRAW = "draw"


class MatchType(str, enum.Enum):
    RANKED = "ranked"
    BOT = "bot"
    FRIENDLY = "friendly"


class Match(Base):
    """
    A single game match between two players.
    State is stored as JSON for full reproducibility (restoration on reconnect).
    """

    __tablename__ = "matches"
    __table_args__ = (
        Index("ix_matches_p1_status", "player1_id", "status"),
        Index("ix_matches_p2_status", "player2_id", "status"),
        Index("ix_matches_status_finished_at", "status", "finished_at"),
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    player1_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("players.id"), nullable=False
    )
    player2_id: Mapped[int | None] = mapped_column(
        BigInteger, ForeignKey("players.id"), nullable=True
    )

    player1_deck_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("decks.id"), nullable=False
    )
    player2_deck_id: Mapped[int | None] = mapped_column(
        BigInteger, ForeignKey("decks.id"), nullable=True
    )

    status: Mapped[MatchStatus] = mapped_column(
        Enum(MatchStatus, values_callable=lambda e: [x.value for x in e]),
        nullable=False,
        default=MatchStatus.WAITING,
    )
    result: Mapped[MatchResult | None] = mapped_column(
        Enum(MatchResult, values_callable=lambda e: [x.value for x in e]),
        nullable=True,
    )

    # Full serialized game state (board, hands, captured counts, current turn)
    # This allows restoring the match on reconnect
    game_state: Mapped[dict] = mapped_column(JSON, nullable=False, default=dict)

    current_turn: Mapped[int] = mapped_column(Integer, default=1)  # player 1 or 2

    # Rating change after match
    player1_rating_delta: Mapped[int | None] = mapped_column(Integer, nullable=True)
    player2_rating_delta: Mapped[int | None] = mapped_column(Integer, nullable=True)

    # For bot matches
    is_bot_match: Mapped[bool] = mapped_column(default=False)
    match_type: Mapped[MatchType] = mapped_column(
        Enum(MatchType, values_callable=lambda e: [x.value for x in e]),
        nullable=False,
        default=MatchType.RANKED,
    )
    is_rated: Mapped[bool] = mapped_column(default=True, nullable=False)

    started_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    finished_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())

    player1 = relationship(
        "Player", foreign_keys=[player1_id], back_populates="matches_as_player1"
    )
    player2 = relationship(
        "Player", foreign_keys=[player2_id], back_populates="matches_as_player2"
    )
    moves = relationship(
        "MatchMove",
        back_populates="match",
        lazy="selectin",
        order_by="MatchMove.move_number",
        cascade="all, delete-orphan",
        passive_deletes=True,
    )


class MatchMove(Base):
    """Audit log of every move — enables full replay and state reconstruction."""

    __tablename__ = "match_moves"
    __table_args__ = (Index("ix_match_moves_match_id", "match_id"),)

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    match_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("matches.id", ondelete="CASCADE"), nullable=False
    )
    player_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("players.id"), nullable=False
    )
    move_number: Mapped[int] = mapped_column(Integer, nullable=False)

    card_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("cards.id", ondelete="CASCADE"), nullable=False
    )
    board_row: Mapped[int] = mapped_column(Integer, nullable=False)  # 0-2
    board_col: Mapped[int] = mapped_column(Integer, nullable=False)  # 0-2

    # Snapshot after this move
    state_snapshot: Mapped[dict] = mapped_column(JSON, nullable=False, default=dict)

    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())

    match = relationship("Match", back_populates="moves")
