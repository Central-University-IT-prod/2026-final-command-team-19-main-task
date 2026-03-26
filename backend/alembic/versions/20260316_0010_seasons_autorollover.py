"""Add season_duration_days to rating_config; add number, drop name from seasons

Revision ID: 0010autorollover
Revises: 0010maxrating
Create Date: 2026-03-16
"""

from typing import Union

import sqlalchemy as sa
from alembic import op

revision: str = "0010autorollover"
down_revision: Union[str, None] = "0010maxrating"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # ── rating_config: add season_duration_days ───────────────────────────
    op.add_column(
        "rating_config",
        sa.Column(
            "season_duration_days",
            sa.Integer(),
            nullable=False,
            server_default="30",
        ),
    )

    # ── seasons: add number ───────────────────────────────────────────────
    op.add_column(
        "seasons",
        sa.Column(
            "number",
            sa.Integer(),
            nullable=False,
            server_default="1",
        ),
    )
    op.create_unique_constraint("uq_seasons_number", "seasons", ["number"])

    # ── seasons: drop name ────────────────────────────────────────────────
    op.drop_column("seasons", "name")


def downgrade() -> None:
    # ── seasons: restore name ─────────────────────────────────────────────
    op.add_column(
        "seasons",
        sa.Column("name", sa.String(64), nullable=False, server_default=""),
    )

    # ── seasons: drop number ──────────────────────────────────────────────
    op.drop_constraint("uq_seasons_number", "seasons", type_="unique")
    op.drop_column("seasons", "number")

    # ── rating_config: drop season_duration_days ──────────────────────────
    op.drop_column("rating_config", "season_duration_days")
