"""deck_cards unique(deck_id, slot)

Revision ID: 0013deckcardsuniqueslot
Revises: 0012playerpassword
Create Date: 2026-03-17 00:13:00.000000

"""
from typing import Union

import sqlalchemy as sa

from alembic import op

# revision identifiers, used by Alembic.
revision: str = "0013deckcardsuniqueslot"
down_revision: Union[str, None] = "0012playerpassword"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_unique_constraint(
        "uq_deck_cards_deck_id_slot", "deck_cards", ["deck_id", "slot"]
    )


def downgrade() -> None:
    op.drop_constraint("uq_deck_cards_deck_id_slot", "deck_cards", type_="unique")
