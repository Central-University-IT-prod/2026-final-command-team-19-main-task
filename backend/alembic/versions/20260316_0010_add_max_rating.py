"""Add max_rating to player_stats

Revision ID: 0010maxrating
Revises: 0009indexes
Create Date: 2026-03-16
"""

from typing import Union

import sqlalchemy as sa
from alembic import op

revision: str = "0010maxrating"
down_revision: Union[str, None] = "0009indexes"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "player_stats",
        sa.Column("max_rating", sa.Integer(), nullable=False, server_default="0"),
    )
    # Backfill: set max_rating to the player's current rating
    op.execute(
        """
        UPDATE player_stats
        SET max_rating = players.rating
        FROM players
        WHERE player_stats.player_id = players.id
        """
    )


def downgrade() -> None:
    op.drop_column("player_stats", "max_rating")
