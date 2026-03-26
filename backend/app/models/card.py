import enum
from datetime import datetime

from sqlalchemy import BigInteger, Boolean, DateTime, Enum, Integer, String, Text, func
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base


class CardRarity(str, enum.Enum):
    COMMON = "common"
    RARE = "rare"
    EPIC = "epic"
    LEGENDARY = "legendary"


class CardCategory(str, enum.Enum):
    """Tied to bank ecosystem actions"""

    DEPOSIT = "deposit"
    CREDIT = "credit"
    INVESTMENT = "investment"
    CASHBACK = "cashback"
    TRANSFER = "transfer"
    INSURANCE = "insurance"
    LIFESTYLE = "lifestyle"
    SPECIAL = "special"


class Card(Base):
    """
    Game card. Values on 4 sides (top, right, bottom, left) used for Triple Triad captures.
    Cards are linked to bank ecosystem categories to reinforce product connection.
    """

    __tablename__ = "cards"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(128), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    image_url: Mapped[str | None] = mapped_column(String(256), nullable=True)

    # Triple Triad sides: values 1-10
    top: Mapped[int] = mapped_column(Integer, nullable=False)
    right: Mapped[int] = mapped_column(Integer, nullable=False)
    bottom: Mapped[int] = mapped_column(Integer, nullable=False)
    left: Mapped[int] = mapped_column(Integer, nullable=False)

    rarity: Mapped[CardRarity] = mapped_column(
        Enum(CardRarity, values_callable=lambda e: [x.value for x in e]),
        nullable=False,
        default=CardRarity.COMMON,
    )
    category: Mapped[CardCategory] = mapped_column(
        Enum(CardCategory, values_callable=lambda e: [x.value for x in e]),
        nullable=False,
        default=CardCategory.SPECIAL,
    )

    # Season when this card was introduced
    season: Mapped[int] = mapped_column(Integer, default=1)

    # Promo cards are obtained via special mechanics, not from shop sets
    is_promo: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)

    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())
