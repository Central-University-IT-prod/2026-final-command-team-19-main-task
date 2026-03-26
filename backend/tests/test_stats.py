"""Tests for /api/v1/stats/* endpoints."""

import pytest

from app.models.stats import PlayerStats
from app.models.user import Player

BASE_RK = 90000


async def _login(client, rk: int) -> dict:
    resp = await client.post("/api/v1/auth/login", json={"party_rk": rk})
    assert resp.status_code == 200
    return {"Authorization": f"Bearer {resp.json()['access_token']}"}


# ── GET /stats/me ──────────────────────────────────────────────────────────────


@pytest.mark.asyncio
async def test_stats_me_new_player_returns_empty(client):
    headers = await _login(client, BASE_RK + 1)
    resp = await client.get("/api/v1/stats/me", headers=headers)
    assert resp.status_code == 200
    data = resp.json()
    assert data["total_matches"] == 0
    assert data["pvp_wins"] == 0
    assert data["pvp_losses"] == 0
    assert data["pvp_draws"] == 0
    assert data["bot_wins"] == 0
    assert data["bot_losses"] == 0
    assert data["current_win_streak"] == 0
    assert data["best_win_streak"] == 0
    assert data["max_rating"] == 0
    assert data["avg_rating_delta"] == 0.0
    assert data["last_match_at"] is None


@pytest.mark.asyncio
async def test_stats_me_with_stats(client, db_session):
    from datetime import datetime

    rk = BASE_RK + 2
    headers = await _login(client, rk)

    from sqlalchemy import select

    result = await db_session.execute(select(Player).where(Player.party_rk == rk))
    player = result.scalar_one()

    stats = PlayerStats(
        player_id=player.id,
        total_matches=10,
        pvp_wins=6,
        pvp_losses=3,
        pvp_draws=1,
        bot_wins=5,
        bot_losses=2,
        current_win_streak=3,
        best_win_streak=5,
        max_rating=1200,
        avg_rating_delta=12.5,
        last_match_at=datetime(2026, 3, 1, 12, 0, 0),
    )
    db_session.add(stats)
    await db_session.commit()

    resp = await client.get("/api/v1/stats/me", headers=headers)
    assert resp.status_code == 200
    data = resp.json()
    assert data["total_matches"] == 10
    assert data["pvp_wins"] == 6
    assert data["pvp_losses"] == 3
    assert data["pvp_draws"] == 1
    assert data["bot_wins"] == 5
    assert data["bot_losses"] == 2
    assert data["current_win_streak"] == 3
    assert data["best_win_streak"] == 5
    assert data["max_rating"] == 1200
    assert data["avg_rating_delta"] == pytest.approx(12.5)
    assert data["last_match_at"] is not None


@pytest.mark.asyncio
async def test_stats_me_unauthenticated_returns_403(client):
    resp = await client.get("/api/v1/stats/me")
    assert resp.status_code == 403


# ── GET /stats/me/history ──────────────────────────────────────────────────────


@pytest.mark.asyncio
async def test_stats_me_history_empty(client):
    headers = await _login(client, BASE_RK + 3)
    resp = await client.get("/api/v1/stats/me/history", headers=headers)
    assert resp.status_code == 200
    assert resp.json() == []


@pytest.mark.asyncio
async def test_stats_me_history_unauthenticated(client):
    resp = await client.get("/api/v1/stats/me/history")
    assert resp.status_code == 403


@pytest.mark.asyncio
async def test_stats_me_history_limit_param(client):
    headers = await _login(client, BASE_RK + 4)
    resp = await client.get("/api/v1/stats/me/history?limit=5", headers=headers)
    assert resp.status_code == 200
    assert isinstance(resp.json(), list)


@pytest.mark.asyncio
async def test_stats_me_history_invalid_limit(client):
    headers = await _login(client, BASE_RK + 5)
    resp = await client.get("/api/v1/stats/me/history?limit=0", headers=headers)
    assert resp.status_code == 422


@pytest.mark.asyncio
async def test_stats_me_history_invalid_offset(client):
    headers = await _login(client, BASE_RK + 6)
    resp = await client.get("/api/v1/stats/me/history?offset=-1", headers=headers)
    assert resp.status_code == 422


# ── GET /stats/{party_rk} ──────────────────────────────────────────────────────


@pytest.mark.asyncio
async def test_stats_by_party_rk_player_not_found(client):
    resp = await client.get("/api/v1/stats/9999999")
    assert resp.status_code == 404


@pytest.mark.asyncio
async def test_stats_by_party_rk_no_stats_returns_empty(client):
    rk = BASE_RK + 10
    await _login(client, rk)  # create the player
    resp = await client.get(f"/api/v1/stats/{rk}")
    assert resp.status_code == 200
    data = resp.json()
    assert data["total_matches"] == 0
    assert data["pvp_wins"] == 0


@pytest.mark.asyncio
async def test_stats_by_party_rk_with_stats(client, db_session):
    rk = BASE_RK + 11
    await _login(client, rk)

    from sqlalchemy import select

    result = await db_session.execute(select(Player).where(Player.party_rk == rk))
    player = result.scalar_one()

    stats = PlayerStats(
        player_id=player.id,
        total_matches=5,
        pvp_wins=3,
        pvp_losses=2,
        pvp_draws=0,
        best_win_streak=3,
        max_rating=1050,
    )
    db_session.add(stats)
    await db_session.commit()

    resp = await client.get(f"/api/v1/stats/{rk}")
    assert resp.status_code == 200
    data = resp.json()
    assert data["total_matches"] == 5
    assert data["pvp_wins"] == 3
    assert data["max_rating"] == 1050


# ── GET /stats/{party_rk}/history ─────────────────────────────────────────────


@pytest.mark.asyncio
async def test_stats_history_by_party_rk_player_not_found(client):
    resp = await client.get("/api/v1/stats/9999998/history")
    assert resp.status_code == 404


@pytest.mark.asyncio
async def test_stats_history_by_party_rk_empty(client):
    rk = BASE_RK + 20
    await _login(client, rk)
    resp = await client.get(f"/api/v1/stats/{rk}/history")
    assert resp.status_code == 200
    assert resp.json() == []


@pytest.mark.asyncio
async def test_stats_history_by_party_rk_limit(client):
    rk = BASE_RK + 21
    await _login(client, rk)
    resp = await client.get(f"/api/v1/stats/{rk}/history?limit=5")
    assert resp.status_code == 200
    assert isinstance(resp.json(), list)
