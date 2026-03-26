"""
Seed the database with a starter set of cards (one per bank category).
Run once on startup if cards table is empty.
"""

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.card import Card, CardCategory, CardRarity
from app.models.path_of_glory import ClusterReward

STARTER_CARDS = [
    # (name, description, image_url, top, right, bottom, left, rarity, category)
    (
        "Депозит Плюс",
        "",
        "https://example.com/images/fcf66b70-a685-4cbf-82e3-8d137c6e7ed1.png",
        1,
        5,
        4,
        1,
        CardRarity.COMMON,
        CardCategory.DEPOSIT,
    ),
    (
        "Инвест Про",
        "",
        "https://example.com/images/a46e0745-2dcd-44e6-944c-de5acf8a393b.png",
        6,
        3,
        2,
        2,
        CardRarity.RARE,
        CardCategory.INVESTMENT,
    ),
    (
        "Кэшбэк Мастер",
        "",
        "https://example.com/images/a3dfd6d4-0134-4d42-acb8-42b2b5a8dd0e.png",
        3,
        3,
        4,
        5,
        CardRarity.RARE,
        CardCategory.CASHBACK,
    ),
    (
        "Перевод Light",
        "",
        "https://example.com/images/d4171156-7013-4099-a6d5-5a74006ad7ae.png",
        2,
        1,
        1,
        6,
        CardRarity.COMMON,
        CardCategory.TRANSFER,
    ),
    (
        "Страховка",
        "",
        "https://example.com/images/396eb11e-4253-47df-807d-46e83186396f.png",
        3,
        1,
        5,
        2,
        CardRarity.COMMON,
        CardCategory.INSURANCE,
    ),
    (
        "Лайфстайл",
        "",
        "https://example.com/images/9b661c7a-ecab-4aaf-9bf2-2f9d5b16baa3.png",
        5,
        2,
        2,
        5,
        CardRarity.RARE,
        CardCategory.LIFESTYLE,
    ),
    (
        "Легендарный вклад",
        "",
        "https://example.com/images/7c5ae7d8-a063-428f-8304-a1e1ab998731.png",
        7,
        4,
        4,
        4,
        CardRarity.LEGENDARY,
        CardCategory.DEPOSIT,
    ),
    (
        "ИИС Элита",
        "",
        "https://example.com/images/639b2e45-cd6b-4e88-95a2-f3a139e26f44.png",
        6,
        2,
        6,
        3,
        CardRarity.EPIC,
        CardCategory.INVESTMENT,
    ),
    (
        "Мультикарта",
        "",
        "https://example.com/images/7382fb1b-1c66-4ef7-9519-5bf5edb91617.png",
        7,
        3,
        1,
        5,
        CardRarity.EPIC,
        CardCategory.SPECIAL,
    ),
    (
        "Автоплатёж",
        "",
        "https://example.com/images/74ce7b41-e4d1-440a-8dc7-215ae6035787.png",
        6,
        2,
        1,
        1,
        CardRarity.COMMON,
        CardCategory.TRANSFER,
    ),
    (
        "Копилка",
        "",
        "https://example.com/images/0cdec754-4add-45f4-ae0b-c79db0649fef.png",
        7,
        1,
        1,
        3,
        CardRarity.RARE,
        CardCategory.DEPOSIT,
    ),
]


_DEFAULT_REWARDS = [
    # (cluster, threshold, title, description)
    (
        "travel_and_discovery",
        1200,
        "Кешбек 20% на Авиасейлс",
        "Получи кешбек 20% при покупке авиабилетов",
    ),
    (
        "travel_and_discovery",
        1400,
        "Скидка 15% на отели Booking",
        "Скидка 15% при бронировании отелей",
    ),
    (
        "travel_and_discovery",
        1600,
        "Lounge-доступ в аэропортах",
        "Бесплатный доступ в бизнес-залы аэропортов",
    ),
    (
        "household_and_routine",
        1200,
        "Кешбек 5% на оплату ЖКХ",
        "Возврат 5% при оплате коммунальных услуг",
    ),
    (
        "household_and_routine",
        1400,
        "Подписка Яндекс Плюс на месяц",
        "Бесплатный месяц подписки Яндекс Плюс",
    ),
    (
        "household_and_routine",
        1600,
        "Кешбек 10% в супермаркетах",
        "Возврат 10% за покупки в супермаркетах",
    ),
    ("mobility_and_auto", 1200, "Кешбек 7% на АЗС", "Возврат 7% при заправке на АЗС"),
    (
        "mobility_and_auto",
        1400,
        "Скидка 10% на каршеринг",
        "Скидка 10% на поездки в каршеринге",
    ),
    (
        "mobility_and_auto",
        1600,
        "Бесплатная парковка на месяц",
        "Бесплатная парковка в партнёрских паркингах на месяц",
    ),
    (
        "health_wellness_and_style",
        1200,
        "Скидка 15% в аптеках",
        "Скидка 15% в аптеках-партнёрах",
    ),
    (
        "health_wellness_and_style",
        1400,
        "Кешбек 10% на спорттовары",
        "Возврат 10% при покупке спортивных товаров",
    ),
    (
        "health_wellness_and_style",
        1600,
        "VIP-карта фитнес-клуба",
        "VIP-карта в сеть фитнес-клубов на месяц",
    ),
    (
        "leisure_and_growth",
        1200,
        "Бесплатный месяц Яндекс Плюс",
        "Бесплатная подписка Яндекс Плюс на месяц",
    ),
    ("leisure_and_growth", 1400, "Кешбек 15% на книги", "Возврат 15% при покупке книг"),
    (
        "leisure_and_growth",
        1600,
        "Скидка 20% на онлайн-курсы",
        "Скидка 20% на обучение у партнёров",
    ),
    (
        "finance_and_administrative",
        1200,
        "Кешбек 3% на все покупки",
        "Возврат 3% на любые покупки по карте",
    ),
    (
        "finance_and_administrative",
        1400,
        "Повышенная ставка по вкладу",
        "Повышенная ставка +1% годовых по вкладу",
    ),
    (
        "finance_and_administrative",
        1600,
        "Бесплатное обслуживание карты",
        "Бесплатное обслуживание карты на 12 месяцев",
    ),
]


async def seed_path_of_glory_rewards(db: AsyncSession) -> None:
    count_result = await db.execute(select(func.count()).select_from(ClusterReward))
    count = count_result.scalar()
    if count and count > 0:
        return

    for cluster, threshold, title, description in _DEFAULT_REWARDS:
        db.add(
            ClusterReward(
                cluster=cluster,
                rating_threshold=threshold,
                title=title,
                description=description,
            )
        )
    await db.commit()
    print(f"[seed] Inserted {len(_DEFAULT_REWARDS)} default path-of-glory rewards.")


async def seed_cards(db: AsyncSession):
    count_result = await db.execute(select(func.count()).select_from(Card))
    count = count_result.scalar()
    if count and count > 0:
        return

    for (
        name,
        desc,
        image_url,
        top,
        right,
        bottom,
        left,
        rarity,
        category,
    ) in STARTER_CARDS:
        db.add(
            Card(
                name=name,
                description=desc,
                image_url=image_url,
                top=top,
                right=right,
                bottom=bottom,
                left=left,
                rarity=rarity,
                category=category,
                season=1,
            )
        )
    await db.commit()
    print(f"[seed] Inserted {len(STARTER_CARDS)} starter cards.")
