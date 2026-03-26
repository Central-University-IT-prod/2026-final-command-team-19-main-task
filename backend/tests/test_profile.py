"""Tests for /api/v1/profile/* endpoints."""

# party_rk range 20001–20099 reserved for this module
BASE_RK = 20000


async def _login(client, rk: int) -> dict:
    resp = await client.post("/api/v1/auth/login", json={"party_rk": rk})
    assert resp.status_code == 200
    return {"Authorization": f"Bearer {resp.json()['access_token']}"}


# ── GET /api/v1/profile/ ─────────────────────────────────────────────────────


async def test_get_own_profile(client):
    headers = await _login(client, BASE_RK + 1)
    resp = await client.get("/api/v1/profile/", headers=headers)
    assert resp.status_code == 200
    data = resp.json()
    assert data["party_rk"] == BASE_RK + 1
    assert "rating" in data
    assert "wins" in data


async def test_get_own_profile_unauthenticated(client):
    resp = await client.get("/api/v1/profile/")
    assert resp.status_code == 403


async def test_get_own_profile_invalid_token(client):
    resp = await client.get(
        "/api/v1/profile/", headers={"Authorization": "Bearer invalid"}
    )
    assert resp.status_code == 401


# ── GET /api/v1/profile/{party_rk} ───────────────────────────────────────────


async def test_get_player_profile_by_party_rk(client):
    await client.post("/api/v1/auth/login", json={"party_rk": BASE_RK + 2})
    resp = await client.get(f"/api/v1/profile/{BASE_RK + 2}")
    assert resp.status_code == 200
    assert resp.json()["party_rk"] == BASE_RK + 2


async def test_get_player_profile_not_found(client):
    resp = await client.get("/api/v1/profile/999999999")
    assert resp.status_code == 404


async def test_get_player_profile_returns_public_fields(client):
    await client.post("/api/v1/auth/login", json={"party_rk": BASE_RK + 3})
    resp = await client.get(f"/api/v1/profile/{BASE_RK + 3}")
    data = resp.json()
    for field in ("party_rk", "username", "rating", "wins", "losses", "league"):
        assert field in data


# ── PATCH /api/v1/profile/username ───────────────────────────────────────────


async def test_update_username_success(client):
    headers = await _login(client, BASE_RK + 4)
    resp = await client.patch(
        "/api/v1/profile/username",
        params={"username": "CoolPlayer"},
        headers=headers,
    )
    assert resp.status_code == 200
    assert resp.json()["username"] == "CoolPlayer"


async def test_update_username_strips_whitespace(client):
    headers = await _login(client, BASE_RK + 5)
    resp = await client.patch(
        "/api/v1/profile/username",
        params={"username": "  Hero  "},
        headers=headers,
    )
    assert resp.status_code == 200
    assert resp.json()["username"] == "Hero"


async def test_update_username_truncates_to_64_chars(client):
    headers = await _login(client, BASE_RK + 6)
    long_name = "A" * 100
    resp = await client.patch(
        "/api/v1/profile/username",
        params={"username": long_name},
        headers=headers,
    )
    assert resp.status_code == 200
    assert len(resp.json()["username"]) <= 64


async def test_update_username_empty_raises_400(client):
    headers = await _login(client, BASE_RK + 7)
    resp = await client.patch(
        "/api/v1/profile/username",
        params={"username": "   "},
        headers=headers,
    )
    assert resp.status_code == 400


async def test_update_username_unauthenticated(client):
    resp = await client.patch("/api/v1/profile/username", params={"username": "Hacker"})
    assert resp.status_code == 403


async def test_update_username_persists(client):
    """Updated username is visible via profile lookup."""
    headers = await _login(client, BASE_RK + 8)
    await client.patch(
        "/api/v1/profile/username", params={"username": "Persistent"}, headers=headers
    )

    resp = await client.get(f"/api/v1/profile/{BASE_RK + 8}")
    assert resp.json()["username"] == "Persistent"
