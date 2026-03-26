"""add daily_pack_claimed_at to players

Revision ID: 0015dailypack
Revises: 0014cascadedeletes
Create Date: 2026-03-17 00:15:00.000000

"""
from typing import Union

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = "0015dailypack"
down_revision: Union[str, None] = "0014cascadedeletes"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "players",
        sa.Column("daily_pack_claimed_at", sa.Date(), nullable=True),
    )


def downgrade() -> None:
    op.drop_column("players", "daily_pack_claimed_at")
