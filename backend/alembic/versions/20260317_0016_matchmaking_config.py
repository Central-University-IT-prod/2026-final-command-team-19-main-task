"""add matchmaking_config table

Revision ID: 0016matchmakingcfg
Revises: 0015dailypack
Create Date: 2026-03-17 00:16:00.000000

"""

from typing import Union

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = "0016matchmakingcfg"
down_revision: Union[str, None] = "0015dailypack"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "matchmaking_config",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("base_range", sa.Integer(), nullable=False, server_default="50"),
        sa.Column("max_range", sa.Integer(), nullable=False, server_default="500"),
        sa.Column("expansion_rate", sa.Integer(), nullable=False, server_default="40"),
        sa.Column("bot_threshold", sa.Float(), nullable=False, server_default="10.0"),
        sa.Column("new_player_matches", sa.Integer(), nullable=False, server_default="5"),
        sa.Column("w_rating", sa.Float(), nullable=False, server_default="0.7"),
        sa.Column("w_wait", sa.Float(), nullable=False, server_default="0.3"),
        sa.Column("min_quality", sa.Float(), nullable=False, server_default="0.3"),
        sa.Column("extreme_low", sa.Integer(), nullable=False, server_default="800"),
        sa.Column("extreme_high", sa.Integer(), nullable=False, server_default="1800"),
        sa.Column("extreme_base_range", sa.Integer(), nullable=False, server_default="100"),
        sa.Column("extreme_expansion_rate", sa.Integer(), nullable=False, server_default="25"),
        sa.Column("disconnect_grace_seconds", sa.Integer(), nullable=False, server_default="30"),
        sa.Column("updated_at", sa.DateTime(), server_default=sa.text("now()"), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )


def downgrade() -> None:
    op.drop_table("matchmaking_config")
