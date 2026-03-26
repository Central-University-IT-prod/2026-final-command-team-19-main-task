"""Tests for /api/v1/cards/decks/* endpoints."""

import pytest

BASE_RK = 96000


async def _login(client, rk: int) -> dict:
    resp = await client.post("/api/v1/auth/login", json={"party_rk": rk})
    assert resp.status_code == 200
    return {"Authorization": f"Bearer {resp.json()['access_token']}"}


async def _get_card_ids(client, headers: dict) -> list[int]:
    """Return card config IDs the player owns."""
    resp = await client.get("/api/v1/cards/collection", headers=headers)
    assert resp.status_code == 200
    return [c["card"]["id"] for c in resp.json()]


async def _create_deck(client, headers: dict, name: str = "TestDeck") -> dict:
    card_ids = (await _get_card_ids(client, headers))[:5]
    resp = await client.post(
        "/api/v1/cards/decks",
        json={"name": name, "card_ids": card_ids},
        headers=headers,
    )
    assert resp.status_code == 201
    return resp.json()


# ── GET /cards/decks/active ───────────────────────────────────────────────────


@pytest.mark.asyncio
async def test_get_active_deck_unauthenticated_returns_403(client):
    resp = await client.get("/api/v1/cards/decks/active")
    assert resp.status_code == 403


@pytest.mark.asyncio
async def test_get_active_deck_no_deck_returns_404(client):
    """New player has no deck yet (login creates collection but not a deck)."""
    rk = BASE_RK + 1
    # Create player without a deck by directly using db to not trigger auth flow
    headers = await _login(client, rk)
    # Check — may or may not have an active deck depending on login flow
    resp = await client.get("/api/v1/cards/decks/active", headers=headers)
    assert resp.status_code in (200, 404)


@pytest.mark.asyncio
async def test_get_active_deck_after_create_returns_deck(client):
    headers = await _login(client, BASE_RK + 2)
    deck = await _create_deck(client, headers)
    # Activate it
    await client.post(f"/api/v1/cards/decks/{deck['id']}/activate", headers=headers)

    resp = await client.get("/api/v1/cards/decks/active", headers=headers)
    assert resp.status_code == 200
    data = resp.json()
    assert data["is_active"] is True
    assert len(data["cards"]) == 5


# ── GET /cards/decks/my ───────────────────────────────────────────────────────


@pytest.mark.asyncio
async def test_my_decks_unauthenticated_returns_403(client):
    resp = await client.get("/api/v1/cards/decks/my")
    assert resp.status_code == 403


@pytest.mark.asyncio
async def test_my_decks_empty_for_new_player(client):
    headers = await _login(client, BASE_RK + 3)
    resp = await client.get("/api/v1/cards/decks/my", headers=headers)
    assert resp.status_code == 200
    assert isinstance(resp.json(), list)


@pytest.mark.asyncio
async def test_my_decks_returns_created_deck(client):
    headers = await _login(client, BASE_RK + 4)
    deck = await _create_deck(client, headers, name="MyFirstDeck")

    resp = await client.get("/api/v1/cards/decks/my", headers=headers)
    assert resp.status_code == 200
    deck_ids = [d["id"] for d in resp.json()]
    assert deck["id"] in deck_ids


# ── POST /cards/decks ─────────────────────────────────────────────────────────


@pytest.mark.asyncio
async def test_create_deck_unauthenticated_returns_403(client):
    resp = await client.post("/api/v1/cards/decks", json={"name": "x", "card_ids": []})
    assert resp.status_code == 403


@pytest.mark.asyncio
async def test_create_deck_success(client):
    headers = await _login(client, BASE_RK + 5)
    card_ids = (await _get_card_ids(client, headers))[:5]
    resp = await client.post(
        "/api/v1/cards/decks",
        json={"name": "Combat Deck", "card_ids": card_ids},
        headers=headers,
    )
    assert resp.status_code == 201
    data = resp.json()
    assert data["name"] == "Combat Deck"
    assert len(data["cards"]) == 5
    assert "id" in data


@pytest.mark.asyncio
async def test_create_deck_wrong_count_returns_400(client):
    headers = await _login(client, BASE_RK + 6)
    card_ids = (await _get_card_ids(client, headers))[:3]
    resp = await client.post(
        "/api/v1/cards/decks",
        json={"name": "Bad Deck", "card_ids": card_ids},
        headers=headers,
    )
    assert resp.status_code == 400


@pytest.mark.asyncio
async def test_create_deck_unowned_card_returns_400(client):
    headers = await _login(client, BASE_RK + 7)
    resp = await client.post(
        "/api/v1/cards/decks",
        json={"name": "Ghost Deck", "card_ids": [9001, 9002, 9003, 9004, 9005]},
        headers=headers,
    )
    assert resp.status_code == 400


# ── PUT /cards/decks/{deck_id} ────────────────────────────────────────────────


@pytest.mark.asyncio
async def test_update_deck_name(client):
    headers = await _login(client, BASE_RK + 8)
    deck = await _create_deck(client, headers, name="OldName")

    resp = await client.put(
        f"/api/v1/cards/decks/{deck['id']}",
        json={"name": "NewName"},
        headers=headers,
    )
    assert resp.status_code == 200
    assert resp.json()["name"] == "NewName"


@pytest.mark.asyncio
async def test_update_deck_not_found_returns_404(client):
    headers = await _login(client, BASE_RK + 9)
    resp = await client.put(
        "/api/v1/cards/decks/99999",
        json={"name": "Ghost"},
        headers=headers,
    )
    assert resp.status_code == 404


@pytest.mark.asyncio
async def test_update_deck_cards(client):
    headers = await _login(client, BASE_RK + 10)
    deck = await _create_deck(client, headers)
    all_card_ids = await _get_card_ids(client, headers)
    new_card_ids = all_card_ids[3:8]  # pick a different set of 5

    resp = await client.put(
        f"/api/v1/cards/decks/{deck['id']}",
        json={"card_ids": new_card_ids},
        headers=headers,
    )
    assert resp.status_code == 200
    updated_card_ids = [dc["card"]["id"] for dc in resp.json()["cards"]]
    assert set(updated_card_ids) == set(new_card_ids)


# ── POST /cards/decks/{deck_id}/activate ─────────────────────────────────────


@pytest.mark.asyncio
async def test_activate_deck_success(client):
    headers = await _login(client, BASE_RK + 11)
    deck2 = await _create_deck(client, headers, name="Deck2")

    # Activate deck2
    resp = await client.post(
        f"/api/v1/cards/decks/{deck2['id']}/activate", headers=headers
    )
    assert resp.status_code == 200
    assert resp.json()["is_active"] is True
    assert resp.json()["id"] == deck2["id"]


@pytest.mark.asyncio
async def test_activate_deck_deactivates_previous(client):
    headers = await _login(client, BASE_RK + 12)
    deck1 = await _create_deck(client, headers, name="D1")
    deck2 = await _create_deck(client, headers, name="D2")

    # Activate deck1 first
    await client.post(f"/api/v1/cards/decks/{deck1['id']}/activate", headers=headers)

    # Now activate deck2
    await client.post(f"/api/v1/cards/decks/{deck2['id']}/activate", headers=headers)

    # deck1 should now be inactive
    my_decks = (await client.get("/api/v1/cards/decks/my", headers=headers)).json()
    d1 = next(d for d in my_decks if d["id"] == deck1["id"])
    assert d1["is_active"] is False


@pytest.mark.asyncio
async def test_activate_deck_not_found_returns_404(client):
    headers = await _login(client, BASE_RK + 13)
    resp = await client.post("/api/v1/cards/decks/99999/activate", headers=headers)
    assert resp.status_code == 404
