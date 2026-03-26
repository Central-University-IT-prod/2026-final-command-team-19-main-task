"""Unit tests for season service and ml_client utilities (no DB needed)."""

from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from app.services.season import get_league_for_rating

# ── get_league_for_rating ──────────────────────────────────────────────────────


def _make_config(
    silver=1100,
    gold=1250,
    platinum=1450,
    diamond=1700,
):
    cfg = MagicMock()
    cfg.league_silver_min = silver
    cfg.league_gold_min = gold
    cfg.league_platinum_min = platinum
    cfg.league_diamond_min = diamond
    return cfg


class TestGetLeagueForRating:
    def test_bronze_below_silver(self):
        assert get_league_for_rating(999, _make_config()) == "bronze"

    def test_bronze_at_zero(self):
        assert get_league_for_rating(0, _make_config()) == "bronze"

    def test_silver_at_min(self):
        assert get_league_for_rating(1100, _make_config()) == "silver"

    def test_silver_just_below_gold(self):
        assert get_league_for_rating(1249, _make_config()) == "silver"

    def test_gold_at_min(self):
        assert get_league_for_rating(1250, _make_config()) == "gold"

    def test_gold_just_below_platinum(self):
        assert get_league_for_rating(1449, _make_config()) == "gold"

    def test_platinum_at_min(self):
        assert get_league_for_rating(1450, _make_config()) == "platinum"

    def test_platinum_just_below_diamond(self):
        assert get_league_for_rating(1699, _make_config()) == "platinum"

    def test_diamond_at_min(self):
        assert get_league_for_rating(1700, _make_config()) == "diamond"

    def test_diamond_above_min(self):
        assert get_league_for_rating(2000, _make_config()) == "diamond"

    def test_custom_thresholds_silver(self):
        cfg = _make_config(silver=500, gold=700, platinum=900, diamond=1100)
        assert get_league_for_rating(499, cfg) == "bronze"
        assert get_league_for_rating(500, cfg) == "silver"
        assert get_league_for_rating(699, cfg) == "silver"
        assert get_league_for_rating(700, cfg) == "gold"
        assert get_league_for_rating(1100, cfg) == "diamond"

    def test_boundary_exactly_at_each_league(self):
        cfg = _make_config()
        for rating, expected in [
            (1099, "bronze"),
            (1100, "silver"),
            (1249, "silver"),
            (1250, "gold"),
            (1449, "gold"),
            (1450, "platinum"),
            (1699, "platinum"),
            (1700, "diamond"),
        ]:
            assert get_league_for_rating(rating, cfg) == expected, (
                f"rating={rating} expected={expected}"
            )


# ── get_cluster fallback ───────────────────────────────────────────────────────


class TestGetClusterFallback:
    @pytest.mark.asyncio
    async def test_get_cluster_fallback_on_network_error(self):
        """When the ML service is unavailable, fall back to deterministic local computation."""
        import httpx

        from app.services.ml_client import CLUSTERS, get_cluster

        with patch(
            "httpx.AsyncClient.__aenter__",
            side_effect=httpx.ConnectError("connection refused"),
        ):
            result = await get_cluster(party_rk=7)

        assert result == CLUSTERS[7 % 6]

    @pytest.mark.asyncio
    async def test_get_cluster_uses_ml_response_when_available(self):
        """When ML service returns a valid cluster, it should be used."""
        from app.services.ml_client import get_cluster

        mock_response = MagicMock()
        mock_response.status_code = 200
        mock_response.json.return_value = {"cluster": "travel_and_discovery"}

        mock_client = AsyncMock()
        mock_client.post = AsyncMock(return_value=mock_response)

        with patch("httpx.AsyncClient") as mock_cls:
            mock_cls.return_value.__aenter__ = AsyncMock(return_value=mock_client)
            mock_cls.return_value.__aexit__ = AsyncMock(return_value=False)
            result = await get_cluster(party_rk=42)

        assert result == "travel_and_discovery"

    @pytest.mark.asyncio
    async def test_get_cluster_fallback_deterministic(self):
        """The local fallback must be deterministic for same party_rk."""
        from app.services.ml_client import CLUSTERS, get_cluster

        with patch(
            "httpx.AsyncClient.__aenter__",
            side_effect=Exception("service down"),
        ):
            result1 = await get_cluster(party_rk=13)
            result2 = await get_cluster(party_rk=13)

        assert result1 == result2
        assert result1 == CLUSTERS[13 % 6]

    @pytest.mark.asyncio
    async def test_get_cluster_different_party_rks_give_different_clusters(self):
        """Different party_rks should potentially map to different clusters."""
        from app.services.ml_client import CLUSTERS, get_cluster

        with patch(
            "httpx.AsyncClient.__aenter__",
            side_effect=Exception("service down"),
        ):
            results = [await get_cluster(party_rk=i) for i in range(6)]

        # All 6 clusters should appear once when using 0..5
        assert set(results) == set(CLUSTERS)


# ── Admin rating config seasonal fields ────────────────────────────────────────


@pytest.mark.asyncio
async def test_patch_rating_config_season_duration(client, admin_headers):
    resp = await client.patch(
        "/api/v1/admin/rating-config",
        json={"season_duration_days": 14},
        headers=admin_headers,
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["season_duration_days"] == 14

    # Restore default
    await client.patch(
        "/api/v1/admin/rating-config",
        json={"season_duration_days": 30},
        headers=admin_headers,
    )


@pytest.mark.asyncio
async def test_patch_rating_config_dissolve_values(client, admin_headers):
    resp = await client.patch(
        "/api/v1/admin/rating-config",
        json={"dissolve_common": 15, "dissolve_rare": 40, "dissolve_epic": 100},
        headers=admin_headers,
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["dissolve_common"] == 15
    assert data["dissolve_rare"] == 40
    assert data["dissolve_epic"] == 100
