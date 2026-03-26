"""add player password

Revision ID: 0012playerpassword
Revises: 0011pathofglory
Create Date: 2026-03-16 00:12:00.000000

"""
from typing import Union

import sqlalchemy as sa
from alembic import op

revision: str = "0012playerpassword"
down_revision: Union[str, None] = "0011pathofglory"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("players", sa.Column("password", sa.String(128), nullable=True))


def downgrade() -> None:
    op.drop_column("players", "password")
