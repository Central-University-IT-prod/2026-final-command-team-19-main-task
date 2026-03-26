"""add bot_config and bot_match_records tables

Revision ID: 0017botconfig
Revises: 0016matchmakingcfg
Create Date: 2026-03-17 02:00:00.000000

"""

from typing import Union

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = "0017botconfig"
down_revision: Union[str, None] = "0016matchmakingcfg"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "bot_config",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("use_ml", sa.Boolean(), nullable=False, server_default="true"),
        sa.Column(
            "updated_at",
            sa.DateTime(),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_table(
        "bot_match_records",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("result", sa.String(16), nullable=False),
        sa.Column(
            "algorithm", sa.String(16), nullable=False, server_default="ml"
        ),
        sa.Column(
            "created_at",
            sa.DateTime(),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_bot_match_records_created_at", "bot_match_records", ["created_at"]
    )


def downgrade() -> None:
    op.drop_index(
        "ix_bot_match_records_created_at", table_name="bot_match_records"
    )
    op.drop_table("bot_match_records")
    op.drop_table("bot_config")
