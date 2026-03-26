"""fix bot_match_records.algorithm column type to varchar

Revision ID: 0018botalgorithmfix
Revises: 0017botconfig
Create Date: 2026-03-17 07:00:00.000000

"""

from typing import Union

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = "0018botalgorithmfix"
down_revision: Union[str, None] = "0017botconfig"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # Ensure the column is plain VARCHAR — SQLAlchemy Enum would cast it to
    # ::botalgorithm at query time, causing UndefinedObjectError if the
    # PostgreSQL ENUM type was never created (migration 0017 used String).
    op.alter_column(
        "bot_match_records",
        "algorithm",
        type_=sa.String(16),
        existing_type=sa.String(16),
        postgresql_using="algorithm::varchar",
    )
    # Drop the enum type in case it was created by a create_all() call
    # with the old model definition.
    op.execute("DROP TYPE IF EXISTS botalgorithm")


def downgrade() -> None:
    pass
