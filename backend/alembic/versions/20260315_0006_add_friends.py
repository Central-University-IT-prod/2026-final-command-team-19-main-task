"""Add friends tables and match type fields

Revision ID: 0006friends
Revises: 0005admintables
Create Date: 2026-03-15
"""

from typing import Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0006friends"
down_revision: Union[str, None] = "0001initial"
branch_labels = None
depends_on = None


def upgrade() -> None:
    bind = op.get_bind()
    # Create enum types only if they don't exist yet
    sa.Enum("ranked", "bot", "friendly", name="matchtype").create(bind, checkfirst=True)
    sa.Enum("pending", "accepted", "declined", "canceled", name="friendrequeststatus").create(bind, checkfirst=True)
    sa.Enum("pending", "accepted", "declined", "canceled", "expired", name="friendchallengestatus").create(bind, checkfirst=True)

    # Use create_type=False so create_table doesn't try to CREATE TYPE again
    match_type_col = postgresql.ENUM("ranked", "bot", "friendly", name="matchtype", create_type=False)
    friend_request_status_col = postgresql.ENUM("pending", "accepted", "declined", "canceled", name="friendrequeststatus", create_type=False)
    friend_challenge_status_col = postgresql.ENUM("pending", "accepted", "declined", "canceled", "expired", name="friendchallengestatus", create_type=False)

    op.add_column(
        "matches",
        sa.Column(
            "match_type",
            match_type_col,
            nullable=False,
            server_default="ranked",
        ),
    )
    op.add_column(
        "matches",
        sa.Column("is_rated", sa.Boolean(), nullable=False, server_default="true"),
    )

    op.execute("UPDATE matches SET match_type = 'bot', is_rated = false WHERE is_bot_match = true")
    op.execute("UPDATE matches SET match_type = 'ranked' WHERE is_bot_match = false")

    op.create_table(
        "friendships",
        sa.Column("id", sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column("player1_id", sa.BigInteger(), nullable=False),
        sa.Column("player2_id", sa.BigInteger(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(["player1_id"], ["players.id"]),
        sa.ForeignKeyConstraint(["player2_id"], ["players.id"]),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("player1_id", "player2_id", name="uq_friendships_pair"),
    )
    op.create_index("ix_friendships_player1_id", "friendships", ["player1_id"])
    op.create_index("ix_friendships_player2_id", "friendships", ["player2_id"])

    op.create_table(
        "friend_requests",
        sa.Column("id", sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column("sender_id", sa.BigInteger(), nullable=False),
        sa.Column("receiver_id", sa.BigInteger(), nullable=False),
        sa.Column(
            "status",
            friend_request_status_col,
            nullable=False,
            server_default="pending",
        ),
        sa.Column(
            "created_at",
            sa.DateTime(),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("responded_at", sa.DateTime(), nullable=True),
        sa.ForeignKeyConstraint(["sender_id"], ["players.id"]),
        sa.ForeignKeyConstraint(["receiver_id"], ["players.id"]),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_friend_requests_sender_id", "friend_requests", ["sender_id"])
    op.create_index(
        "ix_friend_requests_receiver_id", "friend_requests", ["receiver_id"]
    )

    op.create_table(
        "friend_challenges",
        sa.Column("id", sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column("challenger_id", sa.BigInteger(), nullable=False),
        sa.Column("challenged_id", sa.BigInteger(), nullable=False),
        sa.Column("match_id", sa.BigInteger(), nullable=True),
        sa.Column(
            "status",
            friend_challenge_status_col,
            nullable=False,
            server_default="pending",
        ),
        sa.Column(
            "created_at",
            sa.DateTime(),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("responded_at", sa.DateTime(), nullable=True),
        sa.Column("expires_at", sa.DateTime(), nullable=True),
        sa.ForeignKeyConstraint(["challenger_id"], ["players.id"]),
        sa.ForeignKeyConstraint(["challenged_id"], ["players.id"]),
        sa.ForeignKeyConstraint(["match_id"], ["matches.id"]),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_friend_challenges_challenger_id", "friend_challenges", ["challenger_id"]
    )
    op.create_index(
        "ix_friend_challenges_challenged_id", "friend_challenges", ["challenged_id"]
    )


def downgrade() -> None:
    op.drop_index("ix_friend_challenges_challenged_id", table_name="friend_challenges")
    op.drop_index("ix_friend_challenges_challenger_id", table_name="friend_challenges")
    op.drop_table("friend_challenges")

    op.drop_index("ix_friend_requests_receiver_id", table_name="friend_requests")
    op.drop_index("ix_friend_requests_sender_id", table_name="friend_requests")
    op.drop_table("friend_requests")

    op.drop_index("ix_friendships_player2_id", table_name="friendships")
    op.drop_index("ix_friendships_player1_id", table_name="friendships")
    op.drop_table("friendships")

    op.drop_column("matches", "is_rated")
    op.drop_column("matches", "match_type")

    bind = op.get_bind()
    sa.Enum(name="friendchallengestatus").drop(bind, checkfirst=True)
    sa.Enum(name="friendrequeststatus").drop(bind, checkfirst=True)
    sa.Enum(name="matchtype").drop(bind, checkfirst=True)
