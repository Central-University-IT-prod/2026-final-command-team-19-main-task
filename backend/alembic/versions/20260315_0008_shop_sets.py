"""Replace basket mechanic with shop sets; add is_promo to cards

Revision ID: 0008shopsets
Revises: 0007seasons
Create Date: 2026-03-15
"""

from typing import Union

import sqlalchemy as sa
from alembic import op

revision: str = "0008shopsets"
down_revision: Union[str, None] = "0007seasons"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # ── Drop basket_items table ───────────────────────────────────────────────
    op.drop_table("basket_items")

    # ── Add is_promo to cards ─────────────────────────────────────────────────
    op.add_column(
        "cards",
        sa.Column("is_promo", sa.Boolean(), nullable=False, server_default="false"),
    )

    # ── Drop old ShopConfig single-set columns ────────────────────────────────
    op.drop_column("shop_config", "common_weight")
    op.drop_column("shop_config", "rare_weight")
    op.drop_column("shop_config", "epic_weight")
    op.drop_column("shop_config", "legendary_weight")

    # ── Add new ShopConfig columns for 4 sets ────────────────────────────────
    # Set 1
    op.add_column("shop_config", sa.Column("set1_name", sa.String(64), nullable=False, server_default="Базовый набор"))
    op.add_column("shop_config", sa.Column("set1_price", sa.Integer(), nullable=False, server_default="100"))
    op.add_column("shop_config", sa.Column("set1_common_weight", sa.Float(), nullable=False, server_default="60.0"))
    op.add_column("shop_config", sa.Column("set1_rare_weight", sa.Float(), nullable=False, server_default="25.0"))
    op.add_column("shop_config", sa.Column("set1_epic_weight", sa.Float(), nullable=False, server_default="12.0"))
    op.add_column("shop_config", sa.Column("set1_legendary_weight", sa.Float(), nullable=False, server_default="3.0"))
    # Set 2
    op.add_column("shop_config", sa.Column("set2_name", sa.String(64), nullable=False, server_default="Редкий набор"))
    op.add_column("shop_config", sa.Column("set2_price", sa.Integer(), nullable=False, server_default="200"))
    op.add_column("shop_config", sa.Column("set2_common_weight", sa.Float(), nullable=False, server_default="40.0"))
    op.add_column("shop_config", sa.Column("set2_rare_weight", sa.Float(), nullable=False, server_default="35.0"))
    op.add_column("shop_config", sa.Column("set2_epic_weight", sa.Float(), nullable=False, server_default="18.0"))
    op.add_column("shop_config", sa.Column("set2_legendary_weight", sa.Float(), nullable=False, server_default="7.0"))
    # Set 3
    op.add_column("shop_config", sa.Column("set3_name", sa.String(64), nullable=False, server_default="Эпический набор"))
    op.add_column("shop_config", sa.Column("set3_price", sa.Integer(), nullable=False, server_default="350"))
    op.add_column("shop_config", sa.Column("set3_common_weight", sa.Float(), nullable=False, server_default="20.0"))
    op.add_column("shop_config", sa.Column("set3_rare_weight", sa.Float(), nullable=False, server_default="35.0"))
    op.add_column("shop_config", sa.Column("set3_epic_weight", sa.Float(), nullable=False, server_default="30.0"))
    op.add_column("shop_config", sa.Column("set3_legendary_weight", sa.Float(), nullable=False, server_default="15.0"))
    # Set 4
    op.add_column("shop_config", sa.Column("set4_name", sa.String(64), nullable=False, server_default="Легендарный набор"))
    op.add_column("shop_config", sa.Column("set4_price", sa.Integer(), nullable=False, server_default="500"))
    op.add_column("shop_config", sa.Column("set4_common_weight", sa.Float(), nullable=False, server_default="10.0"))
    op.add_column("shop_config", sa.Column("set4_rare_weight", sa.Float(), nullable=False, server_default="25.0"))
    op.add_column("shop_config", sa.Column("set4_epic_weight", sa.Float(), nullable=False, server_default="35.0"))
    op.add_column("shop_config", sa.Column("set4_legendary_weight", sa.Float(), nullable=False, server_default="30.0"))


def downgrade() -> None:
    # ── Remove new ShopConfig columns ────────────────────────────────────────
    for i in (1, 2, 3, 4):
        op.drop_column("shop_config", f"set{i}_legendary_weight")
        op.drop_column("shop_config", f"set{i}_epic_weight")
        op.drop_column("shop_config", f"set{i}_rare_weight")
        op.drop_column("shop_config", f"set{i}_common_weight")
        op.drop_column("shop_config", f"set{i}_price")
        op.drop_column("shop_config", f"set{i}_name")

    # ── Restore old ShopConfig columns ───────────────────────────────────────
    op.add_column("shop_config", sa.Column("legendary_weight", sa.Float(), nullable=False, server_default="3.0"))
    op.add_column("shop_config", sa.Column("epic_weight", sa.Float(), nullable=False, server_default="12.0"))
    op.add_column("shop_config", sa.Column("rare_weight", sa.Float(), nullable=False, server_default="25.0"))
    op.add_column("shop_config", sa.Column("common_weight", sa.Float(), nullable=False, server_default="60.0"))

    # ── Remove is_promo from cards ────────────────────────────────────────────
    op.drop_column("cards", "is_promo")

    # ── Recreate basket_items table ───────────────────────────────────────────
    op.create_table(
        "basket_items",
        sa.Column("id", sa.BigInteger(), primary_key=True, autoincrement=True),
        sa.Column("player_id", sa.BigInteger(), sa.ForeignKey("players.id"), nullable=False, index=True),
        sa.Column("card_id", sa.BigInteger(), sa.ForeignKey("cards.id"), nullable=True),
        sa.Column("created_at", sa.DateTime(), server_default=sa.func.now()),
    )
