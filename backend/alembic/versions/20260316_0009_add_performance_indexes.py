"""Add performance indexes on FK and hot-path columns

Revision ID: 0009indexes
Revises: 0008shopsets
Create Date: 2026-03-16
"""

from typing import Union

import sqlalchemy as sa
from alembic import op

revision: str = "0009indexes"
down_revision: Union[str, None] = "0008shopsets"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # ── matches ───────────────────────────────────────────────────────────────
    op.create_index("ix_matches_p1_status", "matches", ["player1_id", "status"])
    op.create_index("ix_matches_p2_status", "matches", ["player2_id", "status"])
    op.create_index("ix_matches_status_finished_at", "matches", ["status", "finished_at"])

    # ── match_moves ───────────────────────────────────────────────────────────
    op.create_index("ix_match_moves_match_id", "match_moves", ["match_id"])

    # ── players (leaderboard sort) ────────────────────────────────────────────
    op.create_index("ix_players_rating", "players", ["rating"])

    # ── player_season_history ─────────────────────────────────────────────────
    op.create_index(
        "ix_season_history_season_rank", "player_season_history", ["season_id", "rank"]
    )

    # ── user_cards ────────────────────────────────────────────────────────────
    # Replace standalone user_id index with composite (user_id, in_active_deck)
    op.drop_index("ix_user_cards_user_id", table_name="user_cards", if_exists=True)
    op.create_index("ix_user_cards_user_active", "user_cards", ["user_id", "in_active_deck"])
    op.create_index("ix_user_cards_card_id", "user_cards", ["card_id"])

    # ── decks ─────────────────────────────────────────────────────────────────
    op.create_index("ix_decks_player_active", "decks", ["player_id", "is_active"])

    # ── friend_requests ───────────────────────────────────────────────────────
    # Replace standalone sender_id / receiver_id indexes with composites including status
    op.drop_index("ix_friend_requests_sender_id", table_name="friend_requests", if_exists=True)
    op.drop_index("ix_friend_requests_receiver_id", table_name="friend_requests", if_exists=True)
    op.create_index(
        "ix_friend_req_receiver_status", "friend_requests", ["receiver_id", "status"]
    )
    op.create_index(
        "ix_friend_req_sender_status", "friend_requests", ["sender_id", "status"]
    )

    # ── friend_challenges ─────────────────────────────────────────────────────
    op.drop_index(
        "ix_friend_challenges_challenger_id", table_name="friend_challenges", if_exists=True
    )
    op.drop_index(
        "ix_friend_challenges_challenged_id", table_name="friend_challenges", if_exists=True
    )
    op.create_index(
        "ix_friend_challenge_challenger_status",
        "friend_challenges",
        ["challenger_id", "status"],
    )
    op.create_index(
        "ix_friend_challenge_challenged_status",
        "friend_challenges",
        ["challenged_id", "status"],
    )


def downgrade() -> None:
    # ── friend_challenges ─────────────────────────────────────────────────────
    op.drop_index("ix_friend_challenge_challenged_status", table_name="friend_challenges")
    op.drop_index("ix_friend_challenge_challenger_status", table_name="friend_challenges")
    op.create_index(
        "ix_friend_challenges_challenged_id", "friend_challenges", ["challenged_id"]
    )
    op.create_index(
        "ix_friend_challenges_challenger_id", "friend_challenges", ["challenger_id"]
    )

    # ── friend_requests ───────────────────────────────────────────────────────
    op.drop_index("ix_friend_req_sender_status", table_name="friend_requests")
    op.drop_index("ix_friend_req_receiver_status", table_name="friend_requests")
    op.create_index("ix_friend_requests_receiver_id", "friend_requests", ["receiver_id"])
    op.create_index("ix_friend_requests_sender_id", "friend_requests", ["sender_id"])

    # ── decks ─────────────────────────────────────────────────────────────────
    op.drop_index("ix_decks_player_active", table_name="decks")

    # ── user_cards ────────────────────────────────────────────────────────────
    op.drop_index("ix_user_cards_card_id", table_name="user_cards")
    op.drop_index("ix_user_cards_user_active", table_name="user_cards")
    op.create_index("ix_user_cards_user_id", "user_cards", ["user_id"])

    # ── player_season_history ─────────────────────────────────────────────────
    op.drop_index("ix_season_history_season_rank", table_name="player_season_history")

    # ── players ───────────────────────────────────────────────────────────────
    op.drop_index("ix_players_rating", table_name="players")

    # ── match_moves ───────────────────────────────────────────────────────────
    op.drop_index("ix_match_moves_match_id", table_name="match_moves")

    # ── matches ───────────────────────────────────────────────────────────────
    op.drop_index("ix_matches_status_finished_at", table_name="matches")
    op.drop_index("ix_matches_p2_status", table_name="matches")
    op.drop_index("ix_matches_p1_status", table_name="matches")
