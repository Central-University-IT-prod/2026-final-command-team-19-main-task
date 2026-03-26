import pytest
from fastapi import HTTPException
from sqlalchemy import select

from app.models.card import Card
from app.models.user import Player
from app.models.user_card import UserCard
from app.services.auth import create_access_token, decode_token

# ── Unit tests (no DB) ───────────────────────────────────────────────────────


def test_create_token_returns_string():
    token = create_access_token(12345)
    assert isinstance(token, str) and len(token) > 0


def test_decode_token_roundtrip():
    token = create_access_token(42)
    assert decode_token(token) == 42


def test_decode_invalid_token_raises():
    with pytest.raises(HTTPException) as exc_info:
        decode_token("not.a.valid.token")
    assert exc_info.value.status_code == 401


# ── API tests ────────────────────────────────────────────────────────────────


async def test_login_creates_player(client):
    resp = await client.post("/api/v1/auth/login", json={"party_rk": 10001})
    assert resp.status_code == 200
    data = resp.json()
    assert "access_token" in data
    assert data["player"]["party_rk"] == 10001


async def test_login_idempotent(client):
    """Second login with same party_rk returns the same player."""
    await client.post("/api/v1/auth/login", json={"party_rk": 10002})
    resp = await client.post("/api/v1/auth/login", json={"party_rk": 10002})
    assert resp.status_code == 200
    assert resp.json()["player"]["party_rk"] == 10002


async def test_login_backfills_starter_collection_to_eight_cards(client, db_session):
    player = Player(party_rk=10020, username="LegacyPlayer")
    db_session.add(player)
    await db_session.flush()

    cards = (await db_session.execute(select(Card).order_by(Card.id))).scalars().all()
    for card in cards[:5]:
        db_session.add(
            UserCard(user_id=player.id, card_id=card.id, in_active_deck=True)
        )
    await db_session.commit()

    resp = await client.post("/api/v1/auth/login", json={"party_rk": 10020})
    assert resp.status_code == 200

    token = resp.json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}
    collection_resp = await client.get("/api/v1/cards/collection", headers=headers)
    assert collection_resp.status_code == 200

    collection = collection_resp.json()
    assert len(collection) == 8
    assert sum(1 for item in collection if item["in_active_deck"]) == 5


async def test_me_returns_current_player(client):
    login = await client.post("/api/v1/auth/login", json={"party_rk": 10003})
    token = login.json()["access_token"]

    resp = await client.get(
        "/api/v1/auth/me", headers={"Authorization": f"Bearer {token}"}
    )
    assert resp.status_code == 200
    assert resp.json()["party_rk"] == 10003


async def test_me_unauthorized_without_token(client):
    resp = await client.get("/api/v1/auth/me")
    assert resp.status_code == 403


async def test_me_invalid_token(client):
    resp = await client.get(
        "/api/v1/auth/me", headers={"Authorization": "Bearer invalid"}
    )
    assert resp.status_code == 401
