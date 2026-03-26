"""cascade deletes for match_moves, deck_cards, user_cards

Revision ID: 0014cascadedeletes
Revises: 0013deckcardsuniqueslot
Create Date: 2026-03-17 00:14:00.000000

"""
from typing import Union

from alembic import op

# revision identifiers, used by Alembic.
revision: str = "0014cascadedeletes"
down_revision: Union[str, None] = "0013deckcardsuniqueslot"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # match_moves.match_id → matches.id
    op.drop_constraint("match_moves_match_id_fkey", "match_moves", type_="foreignkey")
    op.create_foreign_key(
        "match_moves_match_id_fkey",
        "match_moves",
        "matches",
        ["match_id"],
        ["id"],
        ondelete="CASCADE",
    )

    # match_moves.card_id → cards.id
    op.drop_constraint("match_moves_card_id_fkey", "match_moves", type_="foreignkey")
    op.create_foreign_key(
        "match_moves_card_id_fkey",
        "match_moves",
        "cards",
        ["card_id"],
        ["id"],
        ondelete="CASCADE",
    )

    # deck_cards.card_id → cards.id
    op.drop_constraint("deck_cards_card_id_fkey", "deck_cards", type_="foreignkey")
    op.create_foreign_key(
        "deck_cards_card_id_fkey",
        "deck_cards",
        "cards",
        ["card_id"],
        ["id"],
        ondelete="CASCADE",
    )

    # user_cards.card_id → cards.id
    op.drop_constraint("user_cards_card_id_fkey", "user_cards", type_="foreignkey")
    op.create_foreign_key(
        "user_cards_card_id_fkey",
        "user_cards",
        "cards",
        ["card_id"],
        ["id"],
        ondelete="CASCADE",
    )


def downgrade() -> None:
    op.drop_constraint("user_cards_card_id_fkey", "user_cards", type_="foreignkey")
    op.create_foreign_key(
        "user_cards_card_id_fkey", "user_cards", "cards", ["card_id"], ["id"]
    )

    op.drop_constraint("deck_cards_card_id_fkey", "deck_cards", type_="foreignkey")
    op.create_foreign_key(
        "deck_cards_card_id_fkey", "deck_cards", "cards", ["card_id"], ["id"]
    )

    op.drop_constraint("match_moves_card_id_fkey", "match_moves", type_="foreignkey")
    op.create_foreign_key(
        "match_moves_card_id_fkey", "match_moves", "cards", ["card_id"], ["id"]
    )

    op.drop_constraint("match_moves_match_id_fkey", "match_moves", type_="foreignkey")
    op.create_foreign_key(
        "match_moves_match_id_fkey", "match_moves", "matches", ["match_id"], ["id"]
    )
