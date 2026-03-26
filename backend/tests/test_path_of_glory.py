"""Tests for /api/v1/path-of-glory and /api/v1/admin/rewards/* endpoints."""

from unittest.mock import AsyncMock, patch

import pytest
from sqlalchemy import select

from app.models.path_of_glory import PlayerPathReward
from app.models.user import Player

BASE_RK = 95000

REWARD_PAYLOAD = {
    "cluster": "finance_and_administrative",
    "rating_threshold": 1200,
    "title": "Financial Expert",
    "description": "You know your finances",
}


async def _login(client, rk: int) -> dict:
    resp = await client.post("/api/v1/auth/login", json={"party_rk": rk})
    assert resp.status_code == 200
    return {"Authorization": f"Bearer {resp.json()['access_token']}"}


# ── GET /path-of-glory ────────────────────────────────────────────────────────


@pytest.mark.asyncio
async def test_path_of_glory_unauthenticated_returns_403(client):
    resp = await client.get("/api/v1/path-of-glory")
    assert resp.status_code == 403


@pytest.mark.asyncio
async def test_path_of_glory_returns_three_milestones(client):
    with patch(
        "app.services.path_of_glory.get_cluster",
        new=AsyncMock(return_value="finance_and_administrative"),
    ):
        headers = await _login(client, BASE_RK + 1)
        resp = await client.get("/api/v1/path-of-glory", headers=headers)
    assert resp.status_code == 200
    data = resp.json()
    assert "rating" in data
    assert "milestones" in data
    assert len(data["milestones"]) == 3
    thresholds = [m["threshold"] for m in data["milestones"]]
    assert thresholds == [1200, 1400, 1600]


@pytest.mark.asyncio
async def test_path_of_glory_milestones_locked_for_new_player(client):
    with patch(
        "app.services.path_of_glory.get_cluster",
        new=AsyncMock(return_value="travel_and_discovery"),
    ):
        headers = await _login(client, BASE_RK + 2)
        resp = await client.get("/api/v1/path-of-glory", headers=headers)
    assert resp.status_code == 200
    milestones = resp.json()["milestones"]
    # New player has rating 1000, all milestones (1200+) should be locked
    for m in milestones:
        assert m["is_unlocked"] is False


@pytest.mark.asyncio
async def test_path_of_glory_idempotent_cluster_assignment(client, db_session):
    """Calling twice must not create duplicate assignments."""
    rk = BASE_RK + 3
    with patch(
        "app.services.path_of_glory.get_cluster",
        new=AsyncMock(return_value="health_wellness_and_style"),
    ):
        headers = await _login(client, rk)
        resp1 = await client.get("/api/v1/path-of-glory", headers=headers)
        resp2 = await client.get("/api/v1/path-of-glory", headers=headers)

    assert resp1.status_code == 200
    assert resp2.status_code == 200

    result = await db_session.execute(select(Player).where(Player.party_rk == rk))
    player = result.scalar_one()

    count_result = await db_session.execute(
        select(PlayerPathReward).where(PlayerPathReward.player_id == player.id)
    )
    rows = count_result.scalars().all()
    assert len(rows) == 3  # Exactly one per milestone threshold


@pytest.mark.asyncio
async def test_path_of_glory_with_reward_assigned(client, db_session, admin_headers):
    """If a ClusterReward exists, the milestone title/description should be populated."""
    cluster = "leisure_and_growth"
    rk = BASE_RK + 4

    # Create a reward
    await client.post(
        "/api/v1/admin/rewards",
        json={
            "cluster": cluster,
            "rating_threshold": 1200,
            "title": "Leisure Master",
            "description": "Keep growing!",
        },
        headers=admin_headers,
    )

    headers = await _login(client, rk)

    with patch(
        "app.services.path_of_glory.get_cluster",
        new=AsyncMock(return_value=cluster),
    ):
        resp = await client.get("/api/v1/path-of-glory", headers=headers)

    assert resp.status_code == 200
    milestones = resp.json()["milestones"]
    milestone_1200 = next(m for m in milestones if m["threshold"] == 1200)
    assert milestone_1200["title"] == "Leisure Master"
    assert milestone_1200["description"] == "Keep growing!"


@pytest.mark.asyncio
async def test_path_of_glory_milestone_unlocked_when_rating_high(client, db_session):
    """If player rating >= threshold, milestone should be unlocked."""
    rk = BASE_RK + 5
    with patch(
        "app.services.path_of_glory.get_cluster",
        new=AsyncMock(return_value="mobility_and_auto"),
    ):
        headers = await _login(client, rk)

    # Boost player rating above 1200
    result = await db_session.execute(select(Player).where(Player.party_rk == rk))
    player = result.scalar_one()
    player.rating = 1300
    await db_session.commit()

    with patch(
        "app.services.path_of_glory.get_cluster",
        new=AsyncMock(return_value="mobility_and_auto"),
    ):
        resp = await client.get("/api/v1/path-of-glory", headers=headers)

    assert resp.status_code == 200
    milestones = resp.json()["milestones"]
    m1200 = next(m for m in milestones if m["threshold"] == 1200)
    m1400 = next(m for m in milestones if m["threshold"] == 1400)
    assert m1200["is_unlocked"] is True
    assert m1400["is_unlocked"] is False


# ── Admin rewards CRUD ─────────────────────────────────────────────────────────


@pytest.mark.asyncio
async def test_admin_list_rewards_empty(client, admin_headers):
    resp = await client.get("/api/v1/admin/rewards", headers=admin_headers)
    assert resp.status_code == 200
    assert isinstance(resp.json(), list)


@pytest.mark.asyncio
async def test_admin_create_reward(client, admin_headers):
    resp = await client.post(
        "/api/v1/admin/rewards", json=REWARD_PAYLOAD, headers=admin_headers
    )
    assert resp.status_code == 201
    data = resp.json()
    assert data["title"] == "Financial Expert"
    assert data["cluster"] == "finance_and_administrative"
    assert data["rating_threshold"] == 1200
    assert data["is_active"] is True
    assert "id" in data


@pytest.mark.asyncio
async def test_admin_create_reward_without_description(client, admin_headers):
    payload = {
        **REWARD_PAYLOAD,
        "description": None,
        "cluster": "household_and_routine",
    }
    resp = await client.post(
        "/api/v1/admin/rewards", json=payload, headers=admin_headers
    )
    assert resp.status_code == 201
    assert resp.json()["description"] is None


@pytest.mark.asyncio
async def test_admin_list_rewards_filter_by_cluster(client, admin_headers):
    # Create two rewards with different clusters
    await client.post(
        "/api/v1/admin/rewards",
        json={
            **REWARD_PAYLOAD,
            "cluster": "cluster_a_unique",
            "rating_threshold": 1200,
        },
        headers=admin_headers,
    )
    await client.post(
        "/api/v1/admin/rewards",
        json={
            **REWARD_PAYLOAD,
            "cluster": "cluster_b_unique",
            "rating_threshold": 1400,
        },
        headers=admin_headers,
    )

    resp = await client.get(
        "/api/v1/admin/rewards?cluster=cluster_a_unique", headers=admin_headers
    )
    assert resp.status_code == 200
    data = resp.json()
    assert all(r["cluster"] == "cluster_a_unique" for r in data)


@pytest.mark.asyncio
async def test_admin_list_rewards_filter_by_threshold(client, admin_headers):
    cluster = "threshold_test_cluster"
    await client.post(
        "/api/v1/admin/rewards",
        json={**REWARD_PAYLOAD, "cluster": cluster, "rating_threshold": 1200},
        headers=admin_headers,
    )
    await client.post(
        "/api/v1/admin/rewards",
        json={**REWARD_PAYLOAD, "cluster": cluster, "rating_threshold": 1600},
        headers=admin_headers,
    )

    resp = await client.get(
        f"/api/v1/admin/rewards?cluster={cluster}&threshold=1200", headers=admin_headers
    )
    assert resp.status_code == 200
    data = resp.json()
    assert all(r["rating_threshold"] == 1200 for r in data)


@pytest.mark.asyncio
async def test_admin_update_reward(client, admin_headers):
    create_resp = await client.post(
        "/api/v1/admin/rewards", json=REWARD_PAYLOAD, headers=admin_headers
    )
    assert create_resp.status_code == 201
    reward_id = create_resp.json()["id"]

    resp = await client.patch(
        f"/api/v1/admin/rewards/{reward_id}",
        json={"title": "Updated Title"},
        headers=admin_headers,
    )
    assert resp.status_code == 200
    assert resp.json()["title"] == "Updated Title"


@pytest.mark.asyncio
async def test_admin_update_reward_not_found(client, admin_headers):
    resp = await client.patch(
        "/api/v1/admin/rewards/99999",
        json={"title": "Ghost"},
        headers=admin_headers,
    )
    assert resp.status_code == 404


@pytest.mark.asyncio
async def test_admin_delete_reward_soft_deletes(client, admin_headers):
    create_resp = await client.post(
        "/api/v1/admin/rewards", json=REWARD_PAYLOAD, headers=admin_headers
    )
    assert create_resp.status_code == 201
    reward_id = create_resp.json()["id"]

    resp = await client.delete(
        f"/api/v1/admin/rewards/{reward_id}", headers=admin_headers
    )
    assert resp.status_code == 200
    assert resp.json()["is_active"] is False


@pytest.mark.asyncio
async def test_admin_delete_reward_not_found(client, admin_headers):
    resp = await client.delete("/api/v1/admin/rewards/99999", headers=admin_headers)
    assert resp.status_code == 404


@pytest.mark.asyncio
async def test_admin_rewards_requires_auth(client):
    resp = await client.get("/api/v1/admin/rewards")
    assert resp.status_code in (401, 403)
