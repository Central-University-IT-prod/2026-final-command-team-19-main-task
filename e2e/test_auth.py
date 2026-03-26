"""Auth endpoint E2E tests."""

import random

import httpx
import pytest

from conftest import BASE_URL, create_user


@pytest.mark.asyncio
async def test_login_creates_player():
    """POST /api/v1/auth/login with a fresh party_rk → 200, non-empty token, starter deck."""
    async with httpx.AsyncClient() as http:
        user = await create_user(http)

    assert user["access_token"], "access_token should be non-empty"
    player = user["player"]
    assert player["id"] > 0
    assert player["username"]


@pytest.mark.asyncio
async def test_login_idempotent():
    """Same party_rk logged in twice → same player id returned both times."""
    party_rk = random.randint(10_000_000, 99_999_999)
    async with httpx.AsyncClient() as http:
        r1 = await http.post(
            f"{BASE_URL}/api/v1/auth/login", json={"party_rk": party_rk}
        )
        r2 = await http.post(
            f"{BASE_URL}/api/v1/auth/login", json={"party_rk": party_rk}
        )

    assert r1.status_code == 200
    assert r2.status_code == 200
    assert r1.json()["player"]["id"] == r2.json()["player"]["id"]


@pytest.mark.asyncio
async def test_me_returns_player():
    """GET /api/v1/auth/me with a valid Bearer token → player data matching login."""
    async with httpx.AsyncClient() as http:
        user = await create_user(http)
        token = user["access_token"]
        r = await http.get(
            f"{BASE_URL}/api/v1/auth/me",
            headers={"Authorization": f"Bearer {token}"},
        )

    assert r.status_code == 200
    me = r.json()
    assert me["id"] == user["player"]["id"]
    assert me["username"] == user["player"]["username"]
