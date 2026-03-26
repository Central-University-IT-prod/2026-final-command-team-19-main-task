"""Tests for /api/v1/cards/* and deck CRUD endpoints."""

BASE_RK = 40000


async def _login(client, rk: int) -> dict:
    resp = await client.post("/api/v1/auth/login", json={"party_rk": rk})
    assert resp.status_code == 200
    return {"Authorization": f"Bearer {resp.json()['access_token']}"}


async def _card_ids(client) -> list[int]:
    resp = await client.get("/api/v1/cards/")
    assert resp.status_code == 200
    return [c["id"] for c in resp.json()]


async def _collection_card_ids(client, headers: dict) -> list[int]:
    resp = await client.get("/api/v1/cards/collection", headers=headers)
    assert resp.status_code == 200
    return [item["card"]["id"] for item in resp.json()]


async def _create_deck(client, headers: dict, name: str = "Test Deck") -> dict:
    ids = (await _collection_card_ids(client, headers))[:5]
    resp = await client.post(
        "/api/v1/cards/decks",
        json={"name": name, "card_ids": ids},
        headers=headers,
    )
    assert resp.status_code == 201
    return resp.json()


async def test_list_cards_returns_seeded_cards(client):
    resp = await client.get("/api/v1/cards/")
    assert resp.status_code == 200
    cards = resp.json()
    assert len(cards) > 0
    first = cards[0]
    for field in ("id", "name", "top", "right", "bottom", "left", "rarity", "season"):
        assert field in first


async def test_list_cards_filter_by_season(client):
    resp = await client.get("/api/v1/cards/?season=1")
    assert resp.status_code == 200
    cards = resp.json()
    assert len(cards) > 0
    assert all(c["season"] == 1 for c in cards)


async def test_list_cards_filter_nonexistent_season_returns_empty(client):
    resp = await client.get("/api/v1/cards/?season=9999")
    assert resp.status_code == 200
    assert resp.json() == []


async def test_get_card_by_id(client):
    card_id = (await _card_ids(client))[0]
    resp = await client.get(f"/api/v1/cards/{card_id}")
    assert resp.status_code == 200
    assert resp.json()["id"] == card_id


async def test_get_card_not_found(client):
    resp = await client.get("/api/v1/cards/999999")
    assert resp.status_code == 404


async def test_new_player_gets_starter_deck_on_login(client):
    headers = await _login(client, BASE_RK + 1)

    decks_resp = await client.get("/api/v1/cards/decks/my", headers=headers)
    assert decks_resp.status_code == 200
    decks = decks_resp.json()
    assert len(decks) == 1
    assert len(decks[0]["cards"]) == 5

    collection_resp = await client.get("/api/v1/cards/collection", headers=headers)
    assert collection_resp.status_code == 200
    collection = collection_resp.json()
    assert len(collection) == 8
    assert sum(1 for item in collection if item["in_active_deck"]) == 5


async def test_collection_endpoint_returns_all_owned_cards(client):
    headers = await _login(client, BASE_RK + 2)

    resp = await client.get("/api/v1/cards/collection", headers=headers)

    assert resp.status_code == 200
    cards = resp.json()
    assert len(cards) == 8
    assert all("instance_id" in item for item in cards)
    assert all("card" in item for item in cards)


async def test_my_decks_unauthenticated(client):
    resp = await client.get("/api/v1/cards/decks/my")
    assert resp.status_code == 403


async def test_new_player_has_active_starter_deck(client):
    headers = await _login(client, BASE_RK + 3)
    resp = await client.get("/api/v1/cards/decks/active", headers=headers)
    assert resp.status_code == 200
    assert resp.json()["is_active"] is True


async def test_create_deck_success(client):
    headers = await _login(client, BASE_RK + 4)
    ids = (await _collection_card_ids(client, headers))[:5]

    resp = await client.post(
        "/api/v1/cards/decks",
        json={"name": "My Deck", "card_ids": ids},
        headers=headers,
    )
    assert resp.status_code == 201
    data = resp.json()
    assert data["name"] == "My Deck"
    assert len(data["cards"]) == 5


async def test_create_deck_wrong_card_count_returns_400(client):
    headers = await _login(client, BASE_RK + 5)
    ids = (await _collection_card_ids(client, headers))[:3]

    resp = await client.post(
        "/api/v1/cards/decks",
        json={"name": "Short Deck", "card_ids": ids},
        headers=headers,
    )
    assert resp.status_code == 400


async def test_create_deck_rejects_cards_outside_collection(client):
    headers = await _login(client, BASE_RK + 6)

    resp = await client.post(
        "/api/v1/cards/decks",
        json={
            "name": "Ghost Deck",
            "card_ids": [999991, 999992, 999993, 999994, 999995],
        },
        headers=headers,
    )
    assert resp.status_code == 400


async def test_create_deck_unauthenticated(client):
    ids = (await _card_ids(client))[:5]
    resp = await client.post(
        "/api/v1/cards/decks", json={"name": "Deck", "card_ids": ids}
    )
    assert resp.status_code == 403


async def test_update_deck_name(client):
    headers = await _login(client, BASE_RK + 7)
    deck = await _create_deck(client, headers)

    resp = await client.put(
        f"/api/v1/cards/decks/{deck['id']}",
        json={"name": "Renamed"},
        headers=headers,
    )
    assert resp.status_code == 200
    assert resp.json()["name"] == "Renamed"


async def test_update_deck_cards(client):
    headers = await _login(client, BASE_RK + 8)
    all_ids = await _collection_card_ids(client, headers)
    deck = await _create_deck(client, headers)

    new_ids = all_ids[1:6] if len(all_ids) >= 6 else all_ids[:5]
    resp = await client.put(
        f"/api/v1/cards/decks/{deck['id']}",
        json={"card_ids": new_ids},
        headers=headers,
    )
    assert resp.status_code == 200
    returned_card_ids = [dc["card"]["id"] for dc in resp.json()["cards"]]
    assert sorted(returned_card_ids) == sorted(new_ids)


async def test_update_deck_not_owned_returns_404(client):
    headers_owner = await _login(client, BASE_RK + 9)
    headers_other = await _login(client, BASE_RK + 10)
    deck = await _create_deck(client, headers_owner)

    resp = await client.put(
        f"/api/v1/cards/decks/{deck['id']}",
        json={"name": "Stolen"},
        headers=headers_other,
    )
    assert resp.status_code == 404


async def test_activate_deck(client):
    headers = await _login(client, BASE_RK + 11)
    deck = await _create_deck(client, headers)

    resp = await client.post(
        f"/api/v1/cards/decks/{deck['id']}/activate",
        headers=headers,
    )
    assert resp.status_code == 200
    assert resp.json()["is_active"] is True


async def test_activate_deck_makes_active_deck_accessible(client):
    headers = await _login(client, BASE_RK + 12)
    deck = await _create_deck(client, headers)
    await client.post(f"/api/v1/cards/decks/{deck['id']}/activate", headers=headers)

    resp = await client.get("/api/v1/cards/decks/active", headers=headers)
    assert resp.status_code == 200
    assert resp.json()["id"] == deck["id"]


async def test_activate_deck_deactivates_previous(client):
    headers = await _login(client, BASE_RK + 13)
    all_ids = await _collection_card_ids(client, headers)
    deck1 = await _create_deck(client, headers, name="Deck A")
    deck2_ids = all_ids[:5]
    deck2_resp = await client.post(
        "/api/v1/cards/decks",
        json={"name": "Deck B", "card_ids": deck2_ids},
        headers=headers,
    )
    deck2 = deck2_resp.json()

    await client.post(f"/api/v1/cards/decks/{deck1['id']}/activate", headers=headers)
    await client.post(f"/api/v1/cards/decks/{deck2['id']}/activate", headers=headers)

    resp = await client.get("/api/v1/cards/decks/active", headers=headers)
    assert resp.json()["id"] == deck2["id"]


async def test_my_decks_after_creation(client):
    headers = await _login(client, BASE_RK + 14)
    await _create_deck(client, headers)
    await _create_deck(client, headers, name="Second Deck")

    resp = await client.get("/api/v1/cards/decks/my", headers=headers)
    assert resp.status_code == 200
    assert len(resp.json()) == 3


async def test_create_deck_rejects_duplicate_card_ids(client):
    headers = await _login(client, BASE_RK + 15)
    ids = (await _collection_card_ids(client, headers))[:3]
    duped = [ids[0]] * 5

    resp = await client.post(
        "/api/v1/cards/decks",
        json={"name": "Dup Deck", "card_ids": duped},
        headers=headers,
    )
    assert resp.status_code == 422


async def test_update_deck_rejects_duplicate_card_ids(client):
    headers = await _login(client, BASE_RK + 16)
    deck = await _create_deck(client, headers)
    ids = (await _collection_card_ids(client, headers))[:3]
    duped = [ids[0]] * 5

    resp = await client.put(
        f"/api/v1/cards/decks/{deck['id']}",
        json={"card_ids": duped},
        headers=headers,
    )
    assert resp.status_code == 422


async def test_update_deck_cards_no_accumulation(client):
    """PUT twice with different valid card sets must not accumulate rows."""
    headers = await _login(client, BASE_RK + 17)
    all_ids = await _collection_card_ids(client, headers)
    deck = await _create_deck(client, headers)

    first_ids = all_ids[:5]
    second_ids = all_ids[1:6] if len(all_ids) >= 6 else all_ids[:5]

    await client.put(
        f"/api/v1/cards/decks/{deck['id']}",
        json={"card_ids": first_ids},
        headers=headers,
    )
    resp = await client.put(
        f"/api/v1/cards/decks/{deck['id']}",
        json={"card_ids": second_ids},
        headers=headers,
    )
    assert resp.status_code == 200
    assert len(resp.json()["cards"]) == 5
