import uuid
from datetime import datetime

from sqlalchemy import BigInteger, Boolean, DateTime, ForeignKey, Index, func
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base


class UserCard(Base):
    """
    Card instance owned by a player (user_cards).
    instance_id is UUID — used as the game identifier in matches.
    """

    __tablename__ = "user_cards"
    __table_args__ = (
        Index("ix_user_cards_user_active", "user_id", "in_active_deck"),
        Index("ix_user_cards_card_id", "card_id"),
    )

    instance_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    user_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("players.id"), nullable=False
    )
    card_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("cards.id", ondelete="CASCADE"), nullable=False
    )
    in_active_deck: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    acquired_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())

    player = relationship("Player")
    card = relationship("Card", lazy="selectin")
