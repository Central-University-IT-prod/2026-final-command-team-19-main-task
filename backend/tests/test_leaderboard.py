"""Tests for /api/v1/leaderboard/ endpoint."""

# party_rk range 30001–30099 reserved for this module
BASE_RK = 30000


# ── GET /api/v1/leaderboard/ ─────────────────────────────────────────────────


async def test_leaderboard_returns_list(client):
    resp = await client.get("/api/v1/leaderboard/")
    assert resp.status_code == 200
    assert isinstance(resp.json(), list)


async def test_leaderboard_excludes_bot_player(client):
    """player with party_rk=0 (bot) must not appear in leaderboard."""
    resp = await client.get("/api/v1/leaderboard/")
    party_rks = [e["party_rk"] for e in resp.json()]
    assert 0 not in party_rks


async def test_leaderboard_includes_registered_player(client):
    rk = BASE_RK + 1
    await client.post("/api/v1/auth/login", json={"party_rk": rk})

    resp = await client.get("/api/v1/leaderboard/")
    party_rks = [e["party_rk"] for e in resp.json()]
    assert rk in party_rks


async def test_leaderboard_sorted_by_rating_descending(client):
    resp = await client.get("/api/v1/leaderboard/")
    ratings = [e["rating"] for e in resp.json()]
    assert ratings == sorted(ratings, reverse=True)


async def test_leaderboard_entry_has_required_fields(client):
    await client.post("/api/v1/auth/login", json={"party_rk": BASE_RK + 2})
    resp = await client.get("/api/v1/leaderboard/")
    assert len(resp.json()) > 0
    entry = resp.json()[0]
    for field in (
        "rank",
        "player_id",
        "party_rk",
        "username",
        "rating",
        "wins",
        "losses",
        "league",
    ):
        assert field in entry


async def test_leaderboard_ranks_start_at_one_and_are_sequential(client):
    await client.post("/api/v1/auth/login", json={"party_rk": BASE_RK + 3})
    resp = await client.get("/api/v1/leaderboard/")
    ranks = [e["rank"] for e in resp.json()]
    assert ranks[0] == 1
    assert ranks == list(range(1, len(ranks) + 1))


async def test_leaderboard_limit_param(client):
    for i in range(BASE_RK + 10, BASE_RK + 16):
        await client.post("/api/v1/auth/login", json={"party_rk": i})

    resp = await client.get("/api/v1/leaderboard/?limit=3")
    assert resp.status_code == 200
    assert len(resp.json()) <= 3


async def test_leaderboard_offset_param(client):
    for i in range(BASE_RK + 20, BASE_RK + 26):
        await client.post("/api/v1/auth/login", json={"party_rk": i})

    resp_full = await client.get("/api/v1/leaderboard/?limit=10&offset=0")
    resp_offset = await client.get("/api/v1/leaderboard/?limit=10&offset=1")

    full = resp_full.json()
    offset = resp_offset.json()

    if len(full) >= 2:
        assert full[1]["party_rk"] == offset[0]["party_rk"]


async def test_leaderboard_default_limit_is_at_most_50(client):
    resp = await client.get("/api/v1/leaderboard/")
    assert len(resp.json()) <= 50
