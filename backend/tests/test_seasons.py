"""Tests for /api/v1/seasons/* and /api/v1/admin/seasons/* endpoints."""

from datetime import datetime, timedelta

import pytest
import pytest_asyncio
from sqlalchemy import select

from app.models.season import PlayerSeasonHistory, Season
from app.models.user import Player

BASE_RK = 80000


async def _login(client, rk: int) -> dict:
    resp = await client.post("/api/v1/auth/login", json={"party_rk": rk})
    assert resp.status_code == 200
    return {"Authorization": f"Bearer {resp.json()['access_token']}"}


@pytest_asyncio.fixture(autouse=True)
async def ensure_active_season(db_session):
    """Guarantee at least one active season exists for each season test."""
    result = await db_session.execute(select(Season).where(Season.is_active.is_(True)))
    if result.scalar_one_or_none() is None:
        now = datetime.utcnow()
        season = Season(
            number=1,
            start_date=now,
            end_date=now + timedelta(days=30),
            is_active=True,
        )
        db_session.add(season)
        await db_session.commit()


# ── GET /seasons/current ───────────────────────────────────────────────────────


@pytest.mark.asyncio
async def test_get_current_season_returns_active_season(client):
    resp = await client.get("/api/v1/seasons/current")
    assert resp.status_code == 200
    data = resp.json()
    assert data["is_active"] is True
    assert "number" in data
    assert "start_date" in data
    assert "end_date" in data
    assert data["name"].startswith("Сезон")


@pytest.mark.asyncio
async def test_get_current_season_no_active_returns_404(client, db_session):
    # Deactivate all seasons
    result = await db_session.execute(select(Season).where(Season.is_active.is_(True)))
    seasons = result.scalars().all()
    for s in seasons:
        s.is_active = False
    await db_session.commit()

    resp = await client.get("/api/v1/seasons/current")
    assert resp.status_code == 404

    # Restore
    for s in seasons:
        s.is_active = True
    await db_session.commit()


# ── GET /seasons/{id}/leaderboard ─────────────────────────────────────────────


@pytest.mark.asyncio
async def test_season_leaderboard_not_found(client):
    resp = await client.get("/api/v1/seasons/99999/leaderboard")
    assert resp.status_code == 404


@pytest.mark.asyncio
async def test_season_leaderboard_active_season_returns_400(client, db_session):
    result = await db_session.execute(select(Season).where(Season.is_active.is_(True)))
    season = result.scalar_one_or_none()
    assert season is not None
    resp = await client.get(f"/api/v1/seasons/{season.id}/leaderboard")
    assert resp.status_code == 400


@pytest.mark.asyncio
async def test_season_leaderboard_finished_season_returns_entries(client, db_session):
    # Create a finished season with some history entries
    from datetime import datetime, timedelta

    now = datetime.utcnow()
    finished = Season(
        number=999,
        start_date=now - timedelta(days=60),
        end_date=now - timedelta(days=30),
        is_active=False,
    )
    db_session.add(finished)
    await db_session.flush()

    # Create a couple of players with history
    p1 = Player(party_rk=BASE_RK + 100, username="SeasonPlayer1")
    p2 = Player(party_rk=BASE_RK + 101, username="SeasonPlayer2")
    db_session.add_all([p1, p2])
    await db_session.flush()

    db_session.add_all(
        [
            PlayerSeasonHistory(
                season_id=finished.id,
                player_id=p1.id,
                rating=1500,
                league="gold",
                rank=1,
            ),
            PlayerSeasonHistory(
                season_id=finished.id,
                player_id=p2.id,
                rating=1100,
                league="silver",
                rank=2,
            ),
        ]
    )
    await db_session.commit()

    resp = await client.get(f"/api/v1/seasons/{finished.id}/leaderboard")
    assert resp.status_code == 200
    data = resp.json()
    assert len(data) == 2
    assert data[0]["rank"] == 1
    assert data[0]["username"] == "SeasonPlayer1"
    assert data[0]["rating"] == 1500
    assert data[0]["league"] == "gold"


@pytest.mark.asyncio
async def test_season_leaderboard_pagination(client, db_session):
    from datetime import datetime, timedelta

    now = datetime.utcnow()
    finished = Season(
        number=998,
        start_date=now - timedelta(days=90),
        end_date=now - timedelta(days=60),
        is_active=False,
    )
    db_session.add(finished)
    await db_session.flush()

    players = []
    for i in range(5):
        p = Player(party_rk=BASE_RK + 200 + i, username=f"PagePlayer{i}")
        db_session.add(p)
        players.append(p)
    await db_session.flush()

    db_session.add_all(
        [
            PlayerSeasonHistory(
                season_id=finished.id,
                player_id=p.id,
                rating=1000 + i,
                league="bronze",
                rank=i + 1,
            )
            for i, p in enumerate(players)
        ]
    )
    await db_session.commit()

    resp = await client.get(
        f"/api/v1/seasons/{finished.id}/leaderboard?limit=2&offset=0"
    )
    assert resp.status_code == 200
    data = resp.json()
    assert len(data) == 2
    assert data[0]["rank"] == 1

    resp2 = await client.get(
        f"/api/v1/seasons/{finished.id}/leaderboard?limit=2&offset=2"
    )
    assert resp2.status_code == 200
    data2 = resp2.json()
    assert len(data2) == 2
    assert data2[0]["rank"] == 3


# ── Admin seasons ──────────────────────────────────────────────────────────────


@pytest.mark.asyncio
async def test_admin_list_seasons_returns_list(client, admin_headers):
    resp = await client.get("/api/v1/admin/seasons/", headers=admin_headers)
    assert resp.status_code == 200
    data = resp.json()
    assert isinstance(data, list)
    assert len(data) >= 1
    # Should be ordered desc by start_date; first element is most recent
    assert data[0]["is_active"] is True


@pytest.mark.asyncio
async def test_admin_list_seasons_requires_auth(client):
    resp = await client.get("/api/v1/admin/seasons/")
    assert resp.status_code in (401, 403)


@pytest.mark.asyncio
async def test_admin_end_season_creates_next(client, admin_headers, db_session):
    # Get current active season number
    result = await db_session.execute(select(Season).where(Season.is_active.is_(True)))
    active = result.scalar_one()
    prev_number = active.number

    resp = await client.post("/api/v1/admin/seasons/end", headers=admin_headers)
    assert resp.status_code == 201
    new_season = resp.json()
    assert new_season["number"] == prev_number + 1
    assert new_season["is_active"] is True

    # Old season should now be inactive
    await db_session.refresh(active)
    assert active.is_active is False


@pytest.mark.asyncio
async def test_admin_end_season_no_active_returns_404(
    client, admin_headers, db_session
):
    # Deactivate all seasons first
    result = await db_session.execute(select(Season).where(Season.is_active.is_(True)))
    seasons = result.scalars().all()
    for s in seasons:
        s.is_active = False
    await db_session.commit()

    resp = await client.post("/api/v1/admin/seasons/end", headers=admin_headers)
    assert resp.status_code == 404

    # Restore one active season
    if seasons:
        seasons[0].is_active = True
    await db_session.commit()


@pytest.mark.asyncio
async def test_admin_end_season_requires_auth(client):
    resp = await client.post("/api/v1/admin/seasons/end")
    assert resp.status_code in (401, 403)
