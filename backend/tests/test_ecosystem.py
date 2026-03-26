"""Tests for POST /api/v1/ecosystem/claim"""

BASE_RK = 100000


async def _login(client, rk: int) -> dict:
    resp = await client.post("/api/v1/auth/login", json={"party_rk": rk})
    assert resp.status_code == 200
    return {"Authorization": f"Bearer {resp.json()['access_token']}"}


async def test_claim_requires_auth(client):
    resp = await client.post("/api/v1/ecosystem/claim", json={"action_code": "salary"})
    assert resp.status_code in (401, 403)


async def test_claim_utility_bill_returns_common_card(client):
    headers = await _login(client, BASE_RK + 1)
    resp = await client.post(
        "/api/v1/ecosystem/claim",
        json={"action_code": "utility_bill"},
        headers=headers,
    )
    assert resp.status_code == 200
    assert resp.json()["rarity"] == "common"


async def test_claim_salary_returns_rare_card(client):
    headers = await _login(client, BASE_RK + 2)
    resp = await client.post(
        "/api/v1/ecosystem/claim",
        json={"action_code": "salary"},
        headers=headers,
    )
    assert resp.status_code == 200
    assert resp.json()["rarity"] == "rare"


async def test_claim_investment_returns_epic_card(client):
    headers = await _login(client, BASE_RK + 3)
    resp = await client.post(
        "/api/v1/ecosystem/claim",
        json={"action_code": "investment"},
        headers=headers,
    )
    assert resp.status_code == 200
    assert resp.json()["rarity"] == "epic"


async def test_claim_unknown_action_defaults_to_common(client):
    headers = await _login(client, BASE_RK + 4)
    resp = await client.post(
        "/api/v1/ecosystem/claim",
        json={"action_code": "unknown_xyz"},
        headers=headers,
    )
    assert resp.status_code == 200
    assert resp.json()["rarity"] == "common"


async def test_claim_response_structure(client):
    headers = await _login(client, BASE_RK + 5)
    resp = await client.post(
        "/api/v1/ecosystem/claim",
        json={"action_code": "transfer"},
        headers=headers,
    )
    assert resp.status_code == 200
    data = resp.json()
    assert "instance_id" in data
    assert "config_id" in data
    assert "name" in data
    assert isinstance(data["power"], list) and len(data["power"]) == 4
    assert "rarity" in data
    assert "transfer" in data["message"]


async def test_claim_adds_card_to_collection(client):
    headers = await _login(client, BASE_RK + 6)
    await client.post(
        "/api/v1/ecosystem/claim",
        json={"action_code": "deposit_open"},
        headers=headers,
    )
    collection_resp = await client.get("/api/v1/cards/collection", headers=headers)
    assert collection_resp.status_code == 200
    assert len(collection_resp.json()) >= 1
