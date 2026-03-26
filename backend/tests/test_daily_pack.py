"""Tests for /api/v1/shop/daily-pack endpoints."""

from datetime import date, timedelta
from unittest.mock import patch

import pytest
from sqlalchemy import select

from app.models.card import Card
from app.models.user import Player
from app.models.user_card import UserCard

BASE_RK = 90000


async def _login(client, rk: int) -> dict:
    resp = await client.post("/api/v1/auth/login", json={"party_rk": rk})
    assert resp.status_code == 200
    return {"Authorization": f"Bearer {resp.json()['access_token']}"}


# ── POST /shop/daily-pack ──────────────────────────────────────────────────────


@pytest.mark.asyncio
async def test_claim_daily_pack_success(client):
    headers = await _login(client, BASE_RK + 1)
    resp = await client.post("/api/v1/shop/daily-pack", headers=headers)
    assert resp.status_code == 200
    data = resp.json()
    assert "card" in data
    assert "next_claim_at" in data


@pytest.mark.asyncio
async def test_claim_daily_pack_returns_correct_fields(client):
    headers = await _login(client, BASE_RK + 2)
    resp = await client.post("/api/v1/shop/daily-pack", headers=headers)
    assert resp.status_code == 200
    card = resp.json()["card"]
    for field in ("id", "name", "rarity", "top", "right", "bottom", "left", "is_promo"):
        assert field in card, f"Missing field '{field}' in card response"
    assert card["is_promo"] is False


@pytest.mark.asyncio
async def test_claim_daily_pack_second_time_same_day_returns_429(client):
    headers = await _login(client, BASE_RK + 3)
    first = await client.post("/api/v1/shop/daily-pack", headers=headers)
    assert first.status_code == 200
    second = await client.post("/api/v1/shop/daily-pack", headers=headers)
    assert second.status_code == 429


@pytest.mark.asyncio
async def test_claim_daily_pack_unauthenticated_returns_403(client):
    resp = await client.post("/api/v1/shop/daily-pack")
    assert resp.status_code == 403


@pytest.mark.asyncio
async def test_claim_daily_pack_next_claim_at_is_tomorrow_midnight(client):
    headers = await _login(client, BASE_RK + 4)
    resp = await client.post("/api/v1/shop/daily-pack", headers=headers)
    assert resp.status_code == 200
    next_claim = resp.json()["next_claim_at"]
    # next_claim_at must be tomorrow UTC midnight (starts with tomorrow's date)
    tomorrow = (date.today() + timedelta(days=1)).isoformat()
    assert next_claim.startswith(tomorrow)


@pytest.mark.asyncio
async def test_claim_daily_pack_resets_next_day(client):
    """After claiming today, claiming with a mocked tomorrow date succeeds."""
    headers = await _login(client, BASE_RK + 5)
    first = await client.post("/api/v1/shop/daily-pack", headers=headers)
    assert first.status_code == 200

    tomorrow = date.today() + timedelta(days=1)
    with patch("app.services.shop._date") as mock_date:
        mock_date.today.return_value = tomorrow
        second = await client.post("/api/v1/shop/daily-pack", headers=headers)
    assert second.status_code == 200


@pytest.mark.asyncio
async def test_claim_daily_pack_all_cards_owned_returns_409(client, db_session):
    """Returns 409 when the player owns every non-promo card."""
    rk = BASE_RK + 6
    headers = await _login(client, rk)

    player_res = await db_session.execute(select(Player).where(Player.party_rk == rk))
    player = player_res.scalar_one()

    owned_res = await db_session.execute(
        select(UserCard.card_id).where(UserCard.user_id == player.id)
    )
    owned_ids = {row[0] for row in owned_res.all()}

    all_non_promo_res = await db_session.execute(
        select(Card).where(Card.is_promo.is_(False))
    )
    for card in all_non_promo_res.scalars().all():
        if card.id not in owned_ids:
            db_session.add(UserCard(user_id=player.id, card_id=card.id))
    await db_session.commit()

    resp = await client.post("/api/v1/shop/daily-pack", headers=headers)
    assert resp.status_code == 409


# ── GET /shop/daily-pack/status ────────────────────────────────────────────────


@pytest.mark.asyncio
async def test_daily_pack_status_unclaimed(client):
    headers = await _login(client, BASE_RK + 10)
    resp = await client.get("/api/v1/shop/daily-pack/status", headers=headers)
    assert resp.status_code == 200
    data = resp.json()
    assert data["claimed_today"] is False
    assert "next_claim_at" in data


@pytest.mark.asyncio
async def test_daily_pack_status_after_claim(client):
    headers = await _login(client, BASE_RK + 11)
    await client.post("/api/v1/shop/daily-pack", headers=headers)
    resp = await client.get("/api/v1/shop/daily-pack/status", headers=headers)
    assert resp.status_code == 200
    assert resp.json()["claimed_today"] is True


@pytest.mark.asyncio
async def test_daily_pack_status_unauthenticated_returns_403(client):
    resp = await client.get("/api/v1/shop/daily-pack/status")
    assert resp.status_code == 403
