"""Add seasons system, league thresholds; remove season_points

Revision ID: 0007seasons
Revises: 0006friends
Create Date: 2026-03-15
"""

from typing import Union

import sqlalchemy as sa
from alembic import op

revision: str = "0007seasons"
down_revision: Union[str, None] = "0006friends"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # ── Remove season_points from players ────────────────────────────────
    op.drop_column("players", "season_points")

    # ── Remove season points config from rating_config ───────────────────
    op.drop_column("rating_config", "win_season_points")
    op.drop_column("rating_config", "draw_season_points")
    op.drop_column("rating_config", "loss_season_points")

    # ── Add league threshold columns to rating_config ────────────────────
    op.add_column(
        "rating_config",
        sa.Column("league_silver_min", sa.Integer(), nullable=False, server_default="1100"),
    )
    op.add_column(
        "rating_config",
        sa.Column("league_gold_min", sa.Integer(), nullable=False, server_default="1250"),
    )
    op.add_column(
        "rating_config",
        sa.Column("league_platinum_min", sa.Integer(), nullable=False, server_default="1450"),
    )
    op.add_column(
        "rating_config",
        sa.Column("league_diamond_min", sa.Integer(), nullable=False, server_default="1700"),
    )

    # ── Create seasons table ──────────────────────────────────────────────
    op.create_table(
        "seasons",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("name", sa.String(64), nullable=False),
        sa.Column("start_date", sa.DateTime(), nullable=False),
        sa.Column("end_date", sa.DateTime(), nullable=False),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default="false"),
    )

    # ── Create player_season_history table ───────────────────────────────
    op.create_table(
        "player_season_history",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("season_id", sa.Integer(), sa.ForeignKey("seasons.id"), nullable=False),
        sa.Column("player_id", sa.BigInteger(), sa.ForeignKey("players.id"), nullable=False),
        sa.Column("rating", sa.Integer(), nullable=False),
        sa.Column("league", sa.String(32), nullable=False),
        sa.Column("rank", sa.Integer(), nullable=False),
        sa.UniqueConstraint("season_id", "player_id", name="uq_season_player"),
    )


def downgrade() -> None:
    op.drop_table("player_season_history")
    op.drop_table("seasons")

    op.drop_column("rating_config", "league_diamond_min")
    op.drop_column("rating_config", "league_platinum_min")
    op.drop_column("rating_config", "league_gold_min")
    op.drop_column("rating_config", "league_silver_min")

    op.add_column(
        "rating_config",
        sa.Column("loss_season_points", sa.Integer(), nullable=False, server_default="1"),
    )
    op.add_column(
        "rating_config",
        sa.Column("draw_season_points", sa.Integer(), nullable=False, server_default="3"),
    )
    op.add_column(
        "rating_config",
        sa.Column("win_season_points", sa.Integer(), nullable=False, server_default="10"),
    )

    op.add_column(
        "players",
        sa.Column("season_points", sa.Integer(), nullable=False, server_default="0"),
    )
