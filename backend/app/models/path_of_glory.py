from datetime import datetime

from sqlalchemy import (
    BigInteger,
    Boolean,
    DateTime,
    ForeignKey,
    Integer,
    String,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base


class ClusterReward(Base):
    __tablename__ = "cluster_rewards"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    cluster: Mapped[str] = mapped_column(String(64), nullable=False)
    rating_threshold: Mapped[int] = mapped_column(Integer, nullable=False)
    title: Mapped[str] = mapped_column(String(256), nullable=False)
    description: Mapped[str | None] = mapped_column(String(512), nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())


class PlayerPathReward(Base):
    __tablename__ = "player_path_rewards"

    __table_args__ = (
        UniqueConstraint(
            "player_id",
            "rating_threshold",
            name="uq_player_path_rewards_player_threshold",
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    player_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("players.id"), nullable=False
    )
    rating_threshold: Mapped[int] = mapped_column(Integer, nullable=False)
    reward_id: Mapped[int | None] = mapped_column(
        Integer, ForeignKey("cluster_rewards.id"), nullable=True
    )
    cluster: Mapped[str | None] = mapped_column(String(64), nullable=True)
    assigned_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())
