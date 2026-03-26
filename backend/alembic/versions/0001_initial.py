"""Full initial schema (squashed from 0001-0006)

Revision ID: 0001initial
Revises:
Create Date: 2026-03-15
"""
from typing import Union

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql
from alembic import op

revision: str = "0001initial"
down_revision: Union[str, None] = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    # ── Enums ──────────────────────────────────────────────────────────────────
    op.execute("DO $$ BEGIN CREATE TYPE cardrarity AS ENUM ('common','rare','epic','legendary'); EXCEPTION WHEN duplicate_object THEN null; END $$;")
    op.execute("DO $$ BEGIN CREATE TYPE cardcategory AS ENUM ('deposit','credit','investment','cashback','transfer','insurance','lifestyle','special'); EXCEPTION WHEN duplicate_object THEN null; END $$;")
    op.execute("DO $$ BEGIN CREATE TYPE matchstatus AS ENUM ('waiting','in_progress','finished','abandoned'); EXCEPTION WHEN duplicate_object THEN null; END $$;")
    op.execute("DO $$ BEGIN CREATE TYPE matchresult AS ENUM ('player1_win','player2_win','draw'); EXCEPTION WHEN duplicate_object THEN null; END $$;")

    # ── players ────────────────────────────────────────────────────────────────
    op.create_table(
        "players",
        sa.Column("id", sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column("party_rk", sa.BigInteger(), nullable=False),
        sa.Column("username", sa.String(64), nullable=False, server_default=""),
        sa.Column("avatar_url", sa.String(256), nullable=True),
        sa.Column("rating", sa.Integer(), nullable=False, server_default="1000"),
        sa.Column("wins", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("losses", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("draws", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("season_points", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("league", sa.String(32), nullable=False, server_default="bronze"),
        sa.Column("currency", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("currency_earned", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("created_at", sa.DateTime(), server_default=sa.text("now()"), nullable=False),
        sa.Column("last_active_at", sa.DateTime(), server_default=sa.text("now()"), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_players_party_rk", "players", ["party_rk"], unique=True)

    # ── cards ──────────────────────────────────────────────────────────────────
    op.create_table(
        "cards",
        sa.Column("id", sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column("name", sa.String(128), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("image_url", sa.String(256), nullable=True),
        sa.Column("top", sa.Integer(), nullable=False),
        sa.Column("right", sa.Integer(), nullable=False),
        sa.Column("bottom", sa.Integer(), nullable=False),
        sa.Column("left", sa.Integer(), nullable=False),
        sa.Column("rarity", postgresql.ENUM("common", "rare", "epic", "legendary", name="cardrarity", create_type=False), nullable=False),
        sa.Column("category", postgresql.ENUM(
            "deposit", "credit", "investment", "cashback",
            "transfer", "insurance", "lifestyle", "special",
            name="cardcategory", create_type=False,
        ), nullable=False),
        sa.Column("season", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("created_at", sa.DateTime(), server_default=sa.text("now()"), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )

    # ── decks ──────────────────────────────────────────────────────────────────
    op.create_table(
        "decks",
        sa.Column("id", sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column("player_id", sa.BigInteger(), nullable=False),
        sa.Column("name", sa.String(64), nullable=False, server_default="My Deck"),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default="false"),
        sa.Column("created_at", sa.DateTime(), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["player_id"], ["players.id"]),
        sa.PrimaryKeyConstraint("id"),
    )

    # ── deck_cards ─────────────────────────────────────────────────────────────
    op.create_table(
        "deck_cards",
        sa.Column("id", sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column("deck_id", sa.BigInteger(), nullable=False),
        sa.Column("card_id", sa.BigInteger(), nullable=False),
        sa.Column("slot", sa.Integer(), nullable=False),
        sa.ForeignKeyConstraint(["deck_id"], ["decks.id"]),
        sa.ForeignKeyConstraint(["card_id"], ["cards.id"]),
        sa.PrimaryKeyConstraint("id"),
    )

    # ── matches ────────────────────────────────────────────────────────────────
    op.create_table(
        "matches",
        sa.Column("id", sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column("player1_id", sa.BigInteger(), nullable=False),
        sa.Column("player2_id", sa.BigInteger(), nullable=True),
        sa.Column("player1_deck_id", sa.BigInteger(), nullable=False),
        sa.Column("player2_deck_id", sa.BigInteger(), nullable=True),
        sa.Column("status", postgresql.ENUM(
            "waiting", "in_progress", "finished", "abandoned", name="matchstatus", create_type=False,
        ), nullable=False),
        sa.Column("result", postgresql.ENUM(
            "player1_win", "player2_win", "draw", name="matchresult", create_type=False,
        ), nullable=True),
        sa.Column("game_state", postgresql.JSON(astext_type=sa.Text()), nullable=False, server_default="{}"),
        sa.Column("current_turn", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("player1_rating_delta", sa.Integer(), nullable=True),
        sa.Column("player2_rating_delta", sa.Integer(), nullable=True),
        sa.Column("is_bot_match", sa.Boolean(), nullable=False, server_default="false"),
        sa.Column("started_at", sa.DateTime(), nullable=True),
        sa.Column("finished_at", sa.DateTime(), nullable=True),
        sa.Column("created_at", sa.DateTime(), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["player1_id"], ["players.id"]),
        sa.ForeignKeyConstraint(["player2_id"], ["players.id"]),
        sa.ForeignKeyConstraint(["player1_deck_id"], ["decks.id"]),
        sa.ForeignKeyConstraint(["player2_deck_id"], ["decks.id"]),
        sa.PrimaryKeyConstraint("id"),
    )

    # ── match_moves ────────────────────────────────────────────────────────────
    op.create_table(
        "match_moves",
        sa.Column("id", sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column("match_id", sa.BigInteger(), nullable=False),
        sa.Column("player_id", sa.BigInteger(), nullable=False),
        sa.Column("move_number", sa.Integer(), nullable=False),
        sa.Column("card_id", sa.BigInteger(), nullable=False),
        sa.Column("board_row", sa.Integer(), nullable=False),
        sa.Column("board_col", sa.Integer(), nullable=False),
        sa.Column("state_snapshot", postgresql.JSON(astext_type=sa.Text()), nullable=False, server_default="{}"),
        sa.Column("created_at", sa.DateTime(), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["match_id"], ["matches.id"]),
        sa.ForeignKeyConstraint(["player_id"], ["players.id"]),
        sa.ForeignKeyConstraint(["card_id"], ["cards.id"]),
        sa.PrimaryKeyConstraint("id"),
    )

    # ── user_cards ─────────────────────────────────────────────────────────────
    op.create_table(
        "user_cards",
        sa.Column("instance_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("user_id", sa.BigInteger(), nullable=False),
        sa.Column("card_id", sa.BigInteger(), nullable=False),
        sa.Column("in_active_deck", sa.Boolean(), nullable=False, server_default="false"),
        sa.Column("acquired_at", sa.DateTime(), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["user_id"], ["players.id"]),
        sa.ForeignKeyConstraint(["card_id"], ["cards.id"]),
        sa.PrimaryKeyConstraint("instance_id"),
    )
    op.create_index("ix_user_cards_user_id", "user_cards", ["user_id"])

    # ── player_stats ───────────────────────────────────────────────────────────
    op.create_table(
        "player_stats",
        sa.Column("id", sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column("player_id", sa.BigInteger(), nullable=False),
        sa.Column("total_matches", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("pvp_wins", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("pvp_losses", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("pvp_draws", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("bot_wins", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("bot_losses", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("current_win_streak", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("best_win_streak", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("avg_rating_delta", sa.Float(), nullable=False, server_default="0.0"),
        sa.Column("last_match_at", sa.DateTime(), nullable=True),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_player_stats_player_id", "player_stats", ["player_id"], unique=True)

    # ── basket_items ───────────────────────────────────────────────────────────
    op.create_table(
        "basket_items",
        sa.Column("id", sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column("player_id", sa.BigInteger(), nullable=False),
        sa.Column("card_id", sa.BigInteger(), nullable=True),
        sa.Column("created_at", sa.DateTime(), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["card_id"], ["cards.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["player_id"], ["players.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_basket_items_player_id", "basket_items", ["player_id"])

    # ── rating_config ──────────────────────────────────────────────────────────
    op.create_table(
        "rating_config",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("k_factor", sa.Integer(), nullable=False, server_default="32"),
        sa.Column("min_delta", sa.Integer(), nullable=False, server_default="-50"),
        sa.Column("max_delta", sa.Integer(), nullable=False, server_default="50"),
        sa.Column("win_season_points", sa.Integer(), nullable=False, server_default="10"),
        sa.Column("draw_season_points", sa.Integer(), nullable=False, server_default="3"),
        sa.Column("loss_season_points", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("currency_modifier", sa.Float(), nullable=False, server_default="0.15"),
        sa.Column("currency_min", sa.Integer(), nullable=False, server_default="100"),
        sa.Column("currency_max", sa.Integer(), nullable=False, server_default="199"),
        sa.Column("dissolve_common", sa.Integer(), nullable=False, server_default="20"),
        sa.Column("dissolve_rare", sa.Integer(), nullable=False, server_default="35"),
        sa.Column("dissolve_epic", sa.Integer(), nullable=False, server_default="60"),
        sa.Column("dissolve_legendary", sa.Integer(), nullable=False, server_default="90"),
        sa.Column("updated_at", sa.DateTime(), server_default=sa.text("now()"), nullable=False),
        sa.CheckConstraint("id = 1", name="rating_config_singleton"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.execute("INSERT INTO rating_config (id) VALUES (1)")

    # ── shop_config ────────────────────────────────────────────────────────────
    op.create_table(
        "shop_config",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("common_weight", sa.Float(), nullable=False, server_default="60.0"),
        sa.Column("rare_weight", sa.Float(), nullable=False, server_default="25.0"),
        sa.Column("epic_weight", sa.Float(), nullable=False, server_default="12.0"),
        sa.Column("legendary_weight", sa.Float(), nullable=False, server_default="3.0"),
        sa.Column("updated_at", sa.DateTime(), server_default=sa.text("now()"), nullable=False),
        sa.CheckConstraint("id = 1", name="shop_config_singleton"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.execute("INSERT INTO shop_config (id) VALUES (1)")

    # ── admins ─────────────────────────────────────────────────────────────────
    op.create_table(
        "admins",
        sa.Column("id", sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column("username", sa.String(64), nullable=False),
        sa.Column("hashed_password", sa.String(256), nullable=False),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default="true"),
        sa.Column("created_at", sa.DateTime(), server_default=sa.text("now()"), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("username", name="uq_admins_username"),
    )


def downgrade() -> None:
    op.drop_table("admins")
    op.drop_table("shop_config")
    op.drop_table("rating_config")
    op.drop_index("ix_basket_items_player_id", table_name="basket_items")
    op.drop_table("basket_items")
    op.drop_index("ix_player_stats_player_id", table_name="player_stats")
    op.drop_table("player_stats")
    op.drop_index("ix_user_cards_user_id", table_name="user_cards")
    op.drop_table("user_cards")
    op.drop_table("match_moves")
    op.drop_table("matches")
    op.drop_table("deck_cards")
    op.drop_table("decks")
    op.drop_table("cards")
    op.drop_index("ix_players_party_rk", table_name="players")
    op.drop_table("players")
    op.execute("DROP TYPE IF EXISTS matchresult")
    op.execute("DROP TYPE IF EXISTS matchstatus")
    op.execute("DROP TYPE IF EXISTS cardcategory")
    op.execute("DROP TYPE IF EXISTS cardrarity")
