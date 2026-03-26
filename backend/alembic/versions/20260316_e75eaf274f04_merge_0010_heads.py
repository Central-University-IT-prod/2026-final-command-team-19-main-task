"""merge 0010 heads

Revision ID: e75eaf274f04
Revises: 0010maxrating, 0010autorollover
Create Date: 2026-03-16 14:26:20.454029

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'e75eaf274f04'
down_revision: Union[str, None] = ('0010maxrating', '0010autorollover')
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    pass


def downgrade() -> None:
    pass
