"""Tests for /api/v1/shop/* endpoints (sets, open, dissolve)."""

import pytest
from sqlalchemy import select

from app.models.card import Card
from app.models.user import Player
from app.models.user_card import UserCard

# Unique party_rk range for this module to avoid state collisions
BASE_RK = 70000

PROMO_CARD_PAYLOAD = {
    "name": "Promo Test Card",
    "top": 9,
    "right": 9,
    "bottom": 9,
    "left": 9,
    "rarity": "legendary",
    "category": "special",
    "season": 1,
    "is_promo": True,
}


async def _login(client, rk: int) -> dict:
    resp = await client.post("/api/v1/auth/login", json={"party_rk": rk})
    assert resp.status_code == 200
    return {"Authorization": f"Bearer {resp.json()['access_token']}"}


async def _set_currency(db_session, party_rk: int, amount: int) -> None:
    result = await db_session.execute(select(Player).where(Player.party_rk == party_rk))
    player = result.scalar_one()
    player.currency = amount
    await db_session.commit()


async def _get_currency(client, headers: dict) -> int:
    resp = await client.get("/api/v1/shop/sets", headers=headers)
    assert resp.status_code == 200
    return resp.json()["currency"]


# ── GET /shop/sets ─────────────────────────────────────────────────────────────


@pytest.mark.asyncio
async def test_get_sets_returns_four_sets(client):
    headers = await _login(client, BASE_RK + 1)
    resp = await client.get("/api/v1/shop/sets", headers=headers)
    assert resp.status_code == 200
    data = resp.json()
    assert len(data["sets"]) == 4


@pytest.mark.asyncio
async def test_get_sets_structure(client):
    headers = await _login(client, BASE_RK + 2)
    resp = await client.get("/api/v1/shop/sets", headers=headers)
    assert resp.status_code == 200
    sets = resp.json()["sets"]
    ids = [s["id"] for s in sets]
    assert ids == [1, 2, 3, 4]
    for s in sets:
        for field in (
            "id",
            "name",
            "price",
            "common_weight",
            "rare_weight",
            "epic_weight",
            "legendary_weight",
        ):
            assert field in s, f"Missing field '{field}' in set {s.get('id')}"
        assert s["price"] > 0
        assert s["common_weight"] > 0


@pytest.mark.asyncio
async def test_get_sets_includes_player_currency(client, db_session):
    rk = BASE_RK + 3
    headers = await _login(client, rk)
    await _set_currency(db_session, rk, 777)
    resp = await client.get("/api/v1/shop/sets", headers=headers)
    assert resp.status_code == 200
    assert resp.json()["currency"] == 777


@pytest.mark.asyncio
async def test_get_sets_unauthenticated_returns_403(client):
    resp = await client.get("/api/v1/shop/sets")
    assert resp.status_code == 403


@pytest.mark.asyncio
async def test_get_sets_prices_increase_by_set(client):
    """Higher-tier sets should cost more than lower-tier ones."""
    headers = await _login(client, BASE_RK + 4)
    resp = await client.get("/api/v1/shop/sets", headers=headers)
    prices = [s["price"] for s in resp.json()["sets"]]
    assert prices == sorted(prices), "Set prices should be in ascending order"


# ── POST /shop/sets/{set_id}/open ──────────────────────────────────────────────


@pytest.mark.asyncio
async def test_open_set_deducts_currency(client, db_session):
    rk = BASE_RK + 10
    headers = await _login(client, rk)
    await _set_currency(db_session, rk, 500)

    resp = await client.post("/api/v1/shop/sets/1/open", headers=headers)
    assert resp.status_code == 200
    data = resp.json()
    assert data["currency_spent"] == 100  # set 1 default price
    assert data["new_balance"] == 400


@pytest.mark.asyncio
async def test_open_set_returns_card(client, db_session):
    rk = BASE_RK + 11
    headers = await _login(client, rk)
    await _set_currency(db_session, rk, 500)

    resp = await client.post("/api/v1/shop/sets/1/open", headers=headers)
    assert resp.status_code == 200
    card = resp.json()["card"]
    for field in ("id", "name", "rarity", "top", "right", "bottom", "left", "is_promo"):
        assert field in card, f"Missing field '{field}' in card response"


@pytest.mark.asyncio
async def test_open_set_never_returns_promo_card(client, db_session, admin_headers):
    rk = BASE_RK + 12
    headers = await _login(client, rk)

    # Create a promo card so it exists in the pool
    await client.post(
        "/api/v1/admin/cards", json=PROMO_CARD_PAYLOAD, headers=admin_headers
    )

    await _set_currency(db_session, rk, 2000)

    # Open multiple sets and confirm no promo card is ever returned
    for _ in range(8):
        resp = await client.post("/api/v1/shop/sets/1/open", headers=headers)
        if resp.status_code == 409:
            break  # player owns all non-promo cards — correct termination
        assert resp.status_code == 200
        assert resp.json()["card"]["is_promo"] is False, (
            "Promo card must never drop from a set"
        )


@pytest.mark.asyncio
async def test_open_set_insufficient_currency_returns_402(client):
    rk = BASE_RK + 13
    headers = await _login(client, rk)
    # New players start with 0 currency — set 1 costs 100
    resp = await client.post("/api/v1/shop/sets/1/open", headers=headers)
    assert resp.status_code == 402


@pytest.mark.asyncio
async def test_open_set_invalid_id_returns_400(client, db_session):
    rk = BASE_RK + 14
    headers = await _login(client, rk)
    await _set_currency(db_session, rk, 1000)

    for bad_id in (0, 5, 99):
        resp = await client.post(f"/api/v1/shop/sets/{bad_id}/open", headers=headers)
        assert resp.status_code == 400, f"Expected 400 for set_id={bad_id}"


@pytest.mark.asyncio
async def test_open_set_all_non_promo_owned_returns_409(client, db_session):
    rk = BASE_RK + 15
    headers = await _login(client, rk)

    # Give the player every non-promo card they don't already own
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

    player.currency = 1000
    await db_session.commit()

    resp = await client.post("/api/v1/shop/sets/1/open", headers=headers)
    assert resp.status_code == 409


@pytest.mark.asyncio
async def test_open_set_unauthenticated_returns_403(client):
    resp = await client.post("/api/v1/shop/sets/1/open")
    assert resp.status_code == 403


@pytest.mark.asyncio
async def test_open_higher_tier_set_uses_correct_price(client, db_session):
    """Set 4 costs 500 by default — opening it must deduct 500."""
    rk = BASE_RK + 16
    headers = await _login(client, rk)
    await _set_currency(db_session, rk, 1000)

    resp = await client.post("/api/v1/shop/sets/4/open", headers=headers)
    assert resp.status_code == 200
    data = resp.json()
    assert data["currency_spent"] == 500
    assert data["new_balance"] == 500


# ── POST /shop/cards/{instance_id}/dissolve ────────────────────────────────────


@pytest.mark.asyncio
async def test_dissolve_card_success(client):
    rk = BASE_RK + 20
    headers = await _login(client, rk)

    # After login the player has 8 cards: 5 in active deck, 3 not
    coll_resp = await client.get("/api/v1/cards/collection", headers=headers)
    assert coll_resp.status_code == 200
    non_deck = [c for c in coll_resp.json() if not c["in_active_deck"]]
    assert len(non_deck) > 0
    instance_id = non_deck[0]["instance_id"]

    initial_currency = await _get_currency(client, headers)

    resp = await client.post(
        f"/api/v1/shop/cards/{instance_id}/dissolve", headers=headers
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["instance_id"] == instance_id
    assert data["currency_earned"] > 0
    assert data["new_balance"] == initial_currency + data["currency_earned"]


@pytest.mark.asyncio
async def test_dissolve_card_in_active_deck_auto_replaces(client):
    # Active-deck cards can now be dissolved; a bench card is auto-assigned as replacement.
    rk = BASE_RK + 21
    headers = await _login(client, rk)

    coll_resp = await client.get("/api/v1/cards/collection", headers=headers)
    collection = coll_resp.json()
    in_deck = [c for c in collection if c["in_active_deck"]]
    not_in_deck = [c for c in collection if not c["in_active_deck"]]
    assert len(in_deck) > 0
    assert len(not_in_deck) > 0  # need a bench card to be the replacement
    instance_id = in_deck[0]["instance_id"]

    resp = await client.post(
        f"/api/v1/shop/cards/{instance_id}/dissolve", headers=headers
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["instance_id"] == instance_id
    assert data["replacement_instance_id"] is not None
    assert data["replacement_instance_id"] in {c["instance_id"] for c in not_in_deck}


@pytest.mark.asyncio
async def test_dissolve_other_players_card_returns_403(client):
    headers_owner = await _login(client, BASE_RK + 22)
    headers_thief = await _login(client, BASE_RK + 23)

    coll_resp = await client.get("/api/v1/cards/collection", headers=headers_owner)
    non_deck = [c for c in coll_resp.json() if not c["in_active_deck"]]
    instance_id = non_deck[0]["instance_id"]

    resp = await client.post(
        f"/api/v1/shop/cards/{instance_id}/dissolve", headers=headers_thief
    )
    assert resp.status_code == 403


@pytest.mark.asyncio
async def test_dissolve_nonexistent_instance_returns_404(client):
    headers = await _login(client, BASE_RK + 24)
    fake_uuid = "00000000-0000-0000-0000-000000000001"
    resp = await client.post(
        f"/api/v1/shop/cards/{fake_uuid}/dissolve", headers=headers
    )
    assert resp.status_code == 404


@pytest.mark.asyncio
async def test_dissolve_unauthenticated_returns_403(client):
    fake_uuid = "00000000-0000-0000-0000-000000000002"
    resp = await client.post(f"/api/v1/shop/cards/{fake_uuid}/dissolve")
    assert resp.status_code == 403


@pytest.mark.asyncio
async def test_dissolve_increases_currency_earned(client, db_session):
    rk = BASE_RK + 25
    headers = await _login(client, rk)

    coll_resp = await client.get("/api/v1/cards/collection", headers=headers)
    non_deck = [c for c in coll_resp.json() if not c["in_active_deck"]]
    instance_id = non_deck[0]["instance_id"]

    player_res = await db_session.execute(select(Player).where(Player.party_rk == rk))
    player = player_res.scalar_one()
    initial_earned = player.currency_earned

    await client.post(f"/api/v1/shop/cards/{instance_id}/dissolve", headers=headers)

    await db_session.refresh(player)
    assert player.currency_earned > initial_earned
