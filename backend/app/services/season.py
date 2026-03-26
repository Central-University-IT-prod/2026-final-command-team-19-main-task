import logging
from datetime import datetime, timedelta

from sqlalchemy import func, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.admin import RatingConfig
from app.models.season import PlayerSeasonHistory, Season
from app.models.user import Player

logger = logging.getLogger(__name__)


def get_league_for_rating(rating: int, config: RatingConfig) -> str:
    if rating >= config.league_diamond_min:
        return "diamond"
    if rating >= config.league_platinum_min:
        return "platinum"
    if rating >= config.league_gold_min:
        return "gold"
    if rating >= config.league_silver_min:
        return "silver"
    return "bronze"


async def bootstrap_season(db: AsyncSession) -> Season | None:
    """Create season #1 if no seasons exist yet. Returns the new season or None if already exists."""
    count = (await db.execute(select(func.count()).select_from(Season))).scalar_one()
    if count > 0:
        return None
    config = await db.get(RatingConfig, 1)
    duration = timedelta(days=config.season_duration_days if config else 30)
    now = datetime.utcnow()
    season = Season(number=1, start_date=now, end_date=now + duration, is_active=True)
    db.add(season)
    await db.commit()
    await db.refresh(season)
    logger.info(
        "season_started number=%d end_date=%s",
        season.number,
        season.end_date.isoformat(),
        extra={
            "event": "season_started",
            "season_number": season.number,
            "end_date": season.end_date.isoformat(),
        },
    )
    return season


async def get_active_season(db: AsyncSession) -> Season | None:
    result = await db.execute(select(Season).where(Season.is_active.is_(True)).limit(1))
    return result.scalar_one_or_none()


async def create_next_season(prev: Season, db: AsyncSession) -> Season:
    config = await db.get(RatingConfig, 1)
    duration = timedelta(days=config.season_duration_days if config else 30)
    next_number = prev.number + 1
    season = Season(
        number=next_number,
        start_date=prev.end_date,  # no gap — starts exactly when previous ended
        end_date=prev.end_date + duration,
        is_active=True,
    )
    db.add(season)
    await db.commit()
    await db.refresh(season)
    logger.info(
        "season_started number=%d end_date=%s",
        season.number,
        season.end_date.isoformat(),
        extra={
            "event": "season_started",
            "season_number": season.number,
            "end_date": season.end_date.isoformat(),
        },
    )
    return season


async def end_season(season: Season, db: AsyncSession) -> None:
    config = await db.get(RatingConfig, 1)

    # Save snapshot in batches to avoid loading all players into memory at once
    BATCH_SIZE = 500  # noqa: N806
    offset = 0
    rank = 1

    while True:
        result = await db.execute(
            select(Player)
            .where(Player.party_rk != 0)
            .order_by(Player.rating.desc())
            .offset(offset)
            .limit(BATCH_SIZE)  # noqa: N806
        )
        players = result.scalars().all()
        if not players:
            break

        db.add_all(
            [
                PlayerSeasonHistory(
                    season_id=season.id,
                    player_id=p.id,
                    rating=p.rating,
                    league=get_league_for_rating(p.rating, config)
                    if config
                    else p.league,
                    rank=rank + idx,
                )
                for idx, p in enumerate(players)
            ]
        )
        await db.flush()

        rank += len(players)
        offset += BATCH_SIZE  # noqa: N806

    # Reset all players (including bot placeholder is fine — party_rk=0 excluded from snapshot)
    await db.execute(update(Player).values(rating=1000, league="bronze"))

    season.is_active = False
    logger.info(
        "season_ended number=%d player_count=%d",
        season.number,
        rank - 1,
        extra={
            "event": "season_ended",
            "season_number": season.number,
            "player_count": rank - 1,
        },
    )
    await db.commit()
