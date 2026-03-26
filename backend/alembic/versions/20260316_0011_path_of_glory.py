"""Create cluster_rewards and player_path_rewards tables

Revision ID: 0011pathofglory
Revises: 0010autorollover
Create Date: 2026-03-16
"""

from typing import Union

import sqlalchemy as sa
from alembic import op

revision: str = "0011pathofglory"
down_revision: Union[str, None] = "e75eaf274f04"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "cluster_rewards",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("cluster", sa.String(64), nullable=False),
        sa.Column("rating_threshold", sa.Integer(), nullable=False),
        sa.Column("title", sa.String(256), nullable=False),
        sa.Column("description", sa.String(512), nullable=True),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("created_at", sa.DateTime(), server_default=sa.func.now()),
    )
    op.create_index(
        "ix_cluster_rewards_cluster_threshold",
        "cluster_rewards",
        ["cluster", "rating_threshold", "is_active"],
    )

    op.create_table(
        "player_path_rewards",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("player_id", sa.BigInteger(), sa.ForeignKey("players.id"), nullable=False),
        sa.Column("rating_threshold", sa.Integer(), nullable=False),
        sa.Column("reward_id", sa.Integer(), sa.ForeignKey("cluster_rewards.id"), nullable=True),
        sa.Column("cluster", sa.String(64), nullable=True),
        sa.Column("assigned_at", sa.DateTime(), server_default=sa.func.now()),
        sa.UniqueConstraint("player_id", "rating_threshold", name="uq_player_path_rewards_player_threshold"),
    )
    op.create_index(
        "ix_player_path_rewards_player_id",
        "player_path_rewards",
        ["player_id"],
    )


def downgrade() -> None:
    op.drop_index("ix_player_path_rewards_player_id", table_name="player_path_rewards")
    op.drop_table("player_path_rewards")
    op.drop_index("ix_cluster_rewards_cluster_threshold", table_name="cluster_rewards")
    op.drop_table("cluster_rewards")
