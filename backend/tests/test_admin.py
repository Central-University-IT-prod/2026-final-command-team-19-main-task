import pytest

CARD_PAYLOAD = {
    "name": "Test Card",
    "top": 5,
    "right": 5,
    "bottom": 5,
    "left": 5,
    "rarity": "common",
    "category": "special",
    "season": 1,
}


# ── Auth tests ────────────────────────────────────────────────────────────────


@pytest.mark.asyncio
async def test_admin_no_header_returns_401(client):
    resp = await client.get("/api/v1/admin/rating-config")
    # HTTPBearer returns 403 when no credentials are provided
    assert resp.status_code in (401, 403)


@pytest.mark.asyncio
async def test_admin_wrong_token_returns_401(client):
    resp = await client.get(
        "/api/v1/admin/rating-config",
        headers={"Authorization": "Bearer invalid.jwt.token"},
    )
    assert resp.status_code == 401


# ── Rating config tests ───────────────────────────────────────────────────────


@pytest.mark.asyncio
async def test_get_rating_config_defaults(client, admin_headers):
    resp = await client.get("/api/v1/admin/rating-config", headers=admin_headers)
    assert resp.status_code == 200
    data = resp.json()
    assert data["k_factor"] == 200
    assert data["league_silver_min"] == 1100
    assert data["league_gold_min"] == 1250
    assert data["league_platinum_min"] == 1450
    assert data["league_diamond_min"] == 1700
    assert "updated_at" in data


@pytest.mark.asyncio
async def test_patch_rating_config_partial(client, admin_headers):
    resp = await client.patch(
        "/api/v1/admin/rating-config",
        json={"k_factor": 40},
        headers=admin_headers,
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["k_factor"] == 40
    assert data["league_silver_min"] == 1100  # unchanged


@pytest.mark.asyncio
async def test_patch_rating_config_full(client, admin_headers):
    resp = await client.patch(
        "/api/v1/admin/rating-config",
        json={"k_factor": 24, "league_silver_min": 1200},
        headers=admin_headers,
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["k_factor"] == 24
    assert data["league_silver_min"] == 1200


@pytest.mark.asyncio
async def test_patch_rating_config_invalid_k_factor(client, admin_headers):
    resp = await client.patch(
        "/api/v1/admin/rating-config",
        json={"k_factor": -1},
        headers=admin_headers,
    )
    assert resp.status_code == 422


# ── Card CRUD tests ───────────────────────────────────────────────────────────


@pytest.mark.asyncio
async def test_create_card_valid(client, admin_headers):
    resp = await client.post(
        "/api/v1/admin/cards",
        json=CARD_PAYLOAD,
        headers=admin_headers,
    )
    assert resp.status_code == 201
    data = resp.json()
    assert "id" in data
    assert data["name"] == "Test Card"
    assert data["top"] == 5
    assert data["rarity"] == "common"


@pytest.mark.asyncio
async def test_create_card_invalid_stat(client, admin_headers):
    payload = {**CARD_PAYLOAD, "top": 11}
    resp = await client.post(
        "/api/v1/admin/cards",
        json=payload,
        headers=admin_headers,
    )
    assert resp.status_code == 422


@pytest.mark.asyncio
async def test_create_card_missing_field(client, admin_headers):
    payload = {k: v for k, v in CARD_PAYLOAD.items() if k != "name"}
    resp = await client.post(
        "/api/v1/admin/cards",
        json=payload,
        headers=admin_headers,
    )
    assert resp.status_code == 422


@pytest.mark.asyncio
async def test_update_card_partial(client, admin_headers):
    create_resp = await client.post(
        "/api/v1/admin/cards",
        json=CARD_PAYLOAD,
        headers=admin_headers,
    )
    assert create_resp.status_code == 201
    card_id = create_resp.json()["id"]

    resp = await client.put(
        f"/api/v1/admin/cards/{card_id}",
        json={"name": "Updated"},
        headers=admin_headers,
    )
    assert resp.status_code == 200
    assert resp.json()["name"] == "Updated"


@pytest.mark.asyncio
async def test_update_card_not_found(client, admin_headers):
    resp = await client.put(
        "/api/v1/admin/cards/9999",
        json={"name": "Ghost"},
        headers=admin_headers,
    )
    assert resp.status_code == 404


@pytest.mark.asyncio
async def test_delete_card_standalone(client, admin_headers):
    create_resp = await client.post(
        "/api/v1/admin/cards",
        json=CARD_PAYLOAD,
        headers=admin_headers,
    )
    assert create_resp.status_code == 201
    card_id = create_resp.json()["id"]

    resp = await client.delete(
        f"/api/v1/admin/cards/{card_id}",
        headers=admin_headers,
    )
    assert resp.status_code == 204


@pytest.mark.asyncio
async def test_delete_card_not_found(client, admin_headers):
    resp = await client.delete(
        "/api/v1/admin/cards/9999",
        headers=admin_headers,
    )
    assert resp.status_code == 404


@pytest.mark.asyncio
async def test_delete_card_in_deck_cascades(client, admin_headers, db_session):
    from sqlalchemy import select

    from app.models.deck import Deck, DeckCard
    from app.models.user import Player
    from app.models.user_card import UserCard

    # Create a player
    player = Player(party_rk=99001, username="deck-test-player")
    db_session.add(player)
    await db_session.commit()
    await db_session.refresh(player)

    # Create a card via admin API
    create_resp = await client.post(
        "/api/v1/admin/cards",
        json=CARD_PAYLOAD,
        headers=admin_headers,
    )
    assert create_resp.status_code == 201
    card_id = create_resp.json()["id"]

    # Give the card to the player
    user_card = UserCard(user_id=player.id, card_id=card_id)
    db_session.add(user_card)
    await db_session.commit()

    # Create a deck for the player
    deck = Deck(player_id=player.id, name="Test Deck")
    db_session.add(deck)
    await db_session.commit()
    await db_session.refresh(deck)

    # Put the card in the deck
    deck_card = DeckCard(deck_id=deck.id, card_id=card_id, slot=0)
    db_session.add(deck_card)
    await db_session.commit()

    # Delete the card — should cascade and return 204
    resp = await client.delete(
        f"/api/v1/admin/cards/{card_id}",
        headers=admin_headers,
    )
    assert resp.status_code == 204

    # Verify cascade: deck_card and user_card are gone
    dc = await db_session.execute(select(DeckCard).where(DeckCard.card_id == card_id))
    assert dc.scalar_one_or_none() is None

    uc = await db_session.execute(select(UserCard).where(UserCard.card_id == card_id))
    assert uc.scalar_one_or_none() is None


# ── Admin management ──────────────────────────────────────────────────────────


@pytest.mark.asyncio
async def test_admin_login_success(client):
    resp = await client.post(
        "/api/v1/admin/auth/login",
        json={"username": "test-admin", "password": "test-password"},
    )
    assert resp.status_code == 200
    data = resp.json()
    assert "access_token" in data
    assert data["token_type"] == "bearer"  # noqa: S105


@pytest.mark.asyncio
async def test_admin_login_wrong_password(client):
    resp = await client.post(
        "/api/v1/admin/auth/login",
        json={"username": "test-admin", "password": "wrong"},
    )
    assert resp.status_code == 401


@pytest.mark.asyncio
async def test_admin_protected_with_player_token(client, make_auth_headers):
    """Regular player JWT must not grant admin access."""
    headers = await make_auth_headers(88881)
    resp = await client.get("/api/v1/admin/rating-config", headers=headers)
    assert resp.status_code == 401


@pytest.mark.asyncio
async def test_create_admin(client, admin_headers):
    resp = await client.post(
        "/api/v1/admin/admins",
        json={"username": "new-admin-x", "password": "newpass123"},
        headers=admin_headers,
    )
    assert resp.status_code == 201
    data = resp.json()
    assert data["username"] == "new-admin-x"
    assert data["is_active"] is True


@pytest.mark.asyncio
async def test_create_admin_duplicate_username(client, admin_headers):
    await client.post(
        "/api/v1/admin/admins",
        json={"username": "dup-admin", "password": "pass123456"},
        headers=admin_headers,
    )
    resp = await client.post(
        "/api/v1/admin/admins",
        json={"username": "dup-admin", "password": "other123"},
        headers=admin_headers,
    )
    assert resp.status_code == 409


@pytest.mark.asyncio
async def test_create_admin_password_too_short(client, admin_headers):
    resp = await client.post(
        "/api/v1/admin/admins",
        json={"username": "short-pass-admin", "password": "12345"},
        headers=admin_headers,
    )
    assert resp.status_code == 422


@pytest.mark.asyncio
async def test_list_admins_contains_bootstrap(client, admin_headers):
    resp = await client.get("/api/v1/admin/admins", headers=admin_headers)
    assert resp.status_code == 200
    usernames = [a["username"] for a in resp.json()]
    assert "test-admin" in usernames


@pytest.mark.asyncio
async def test_new_admin_can_use_token(client, admin_headers):
    await client.post(
        "/api/v1/admin/admins",
        json={"username": "second-admin-y", "password": "second123"},
        headers=admin_headers,
    )
    login = await client.post(
        "/api/v1/admin/auth/login",
        json={"username": "second-admin-y", "password": "second123"},
    )
    assert login.status_code == 200
    token = login.json()["access_token"]
    resp = await client.get(
        "/api/v1/admin/rating-config",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert resp.status_code == 200


# ── Shop config ───────────────────────────────────────────────────────────────


@pytest.mark.asyncio
async def test_get_shop_config_defaults(client, admin_headers):
    resp = await client.get("/api/v1/admin/shop-config", headers=admin_headers)
    assert resp.status_code == 200
    data = resp.json()
    assert "set1" in data and "set2" in data and "set3" in data and "set4" in data
    assert "updated_at" in data
    s1 = data["set1"]
    assert s1["price"] == 100
    assert s1["common_weight"] == pytest.approx(60.0)
    assert s1["rare_weight"] == pytest.approx(25.0)
    assert s1["epic_weight"] == pytest.approx(12.0)
    assert s1["legendary_weight"] == pytest.approx(3.0)
    assert data["set4"]["price"] == 500
    assert data["set4"]["legendary_weight"] == pytest.approx(30.0)


@pytest.mark.asyncio
async def test_patch_shop_config_single_set(client, admin_headers):
    resp = await client.patch(
        "/api/v1/admin/shop-config",
        json={"epic_pack": {"legendary_weight": 50.0}},
        headers=admin_headers,
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["set3"]["legendary_weight"] == pytest.approx(50.0)
    assert data["set1"]["legendary_weight"] == pytest.approx(3.0)  # unchanged

    # Verify persistence
    get_resp = await client.get("/api/v1/admin/shop-config", headers=admin_headers)
    assert get_resp.json()["set3"]["legendary_weight"] == pytest.approx(50.0)

    # Restore
    await client.patch(
        "/api/v1/admin/shop-config",
        json={"epic_pack": {"legendary_weight": 15.0}},
        headers=admin_headers,
    )


@pytest.mark.asyncio
async def test_patch_shop_config_price_and_name(client, admin_headers):
    resp = await client.patch(
        "/api/v1/admin/shop-config",
        json={"leg_pack": {"price": 400, "name": "Супер набор"}},
        headers=admin_headers,
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["set4"]["price"] == 400
    assert data["set4"]["name"] == "Супер набор"
    assert data["set4"]["common_weight"] == pytest.approx(10.0)  # unchanged

    # Restore
    await client.patch(
        "/api/v1/admin/shop-config",
        json={"leg_pack": {"price": 500, "name": "Легендарный набор"}},
        headers=admin_headers,
    )


@pytest.mark.asyncio
async def test_patch_shop_config_multiple_sets(client, admin_headers):
    resp = await client.patch(
        "/api/v1/admin/shop-config",
        json={"common_pack": {"price": 120}, "leg_pack": {"price": 600}},
        headers=admin_headers,
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["set1"]["price"] == 120
    assert data["set4"]["price"] == 600
    assert data["set2"]["price"] == 200  # unchanged

    # Restore
    await client.patch(
        "/api/v1/admin/shop-config",
        json={"common_pack": {"price": 100}, "leg_pack": {"price": 500}},
        headers=admin_headers,
    )


@pytest.mark.asyncio
async def test_patch_shop_config_negative_weight(client, admin_headers):
    resp = await client.patch(
        "/api/v1/admin/shop-config",
        json={"rare_pack": {"common_weight": -1.0}},
        headers=admin_headers,
    )
    assert resp.status_code == 422


@pytest.mark.asyncio
async def test_patch_shop_config_zero_weight(client, admin_headers):
    resp = await client.patch(
        "/api/v1/admin/shop-config",
        json={"epic_pack": {"rare_weight": 0.0}},
        headers=admin_headers,
    )
    assert resp.status_code == 422


@pytest.mark.asyncio
async def test_patch_shop_config_zero_price(client, admin_headers):
    resp = await client.patch(
        "/api/v1/admin/shop-config",
        json={"rare_pack": {"price": 0}},
        headers=admin_headers,
    )
    assert resp.status_code == 422


# ── Card is_promo ──────────────────────────────────────────────────────────────


@pytest.mark.asyncio
async def test_create_card_default_is_promo_false(client, admin_headers):
    resp = await client.post(
        "/api/v1/admin/cards",
        json=CARD_PAYLOAD,
        headers=admin_headers,
    )
    assert resp.status_code == 201
    assert resp.json()["is_promo"] is False


@pytest.mark.asyncio
async def test_create_card_with_is_promo_true(client, admin_headers):
    resp = await client.post(
        "/api/v1/admin/cards",
        json={**CARD_PAYLOAD, "is_promo": True},
        headers=admin_headers,
    )
    assert resp.status_code == 201
    assert resp.json()["is_promo"] is True


@pytest.mark.asyncio
async def test_update_card_is_promo(client, admin_headers):
    create_resp = await client.post(
        "/api/v1/admin/cards",
        json=CARD_PAYLOAD,
        headers=admin_headers,
    )
    assert create_resp.status_code == 201
    card_id = create_resp.json()["id"]

    resp = await client.put(
        f"/api/v1/admin/cards/{card_id}",
        json={"is_promo": True},
        headers=admin_headers,
    )
    assert resp.status_code == 200
    assert resp.json()["is_promo"] is True
