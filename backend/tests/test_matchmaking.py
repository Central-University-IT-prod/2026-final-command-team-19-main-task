"""Unit tests for the matchmaking algorithm (no DB or Valkey needed)."""

import time

import pytest

from app.services.matchmaking import (
    BASE_RANGE,
    BOT_THRESHOLD,
    EXPANSION_RATE,
    EXTREME_BASE_RANGE,
    EXTREME_EXPANSION_RATE,
    MAX_RANGE,
    NEW_PLAYER_MATCHES,
    compute_search_range,
    score_match,
)

# ── compute_search_range ─────────────────────────────────────────────────


class TestComputeSearchRange:
    def test_initial_range_is_base(self):
        lo, hi = compute_search_range(1000, 0.0, total_matches=10)
        assert lo == 1000 - BASE_RANGE
        assert hi == 1000 + BASE_RANGE

    def test_range_expands_over_time(self):
        lo, hi = compute_search_range(1000, 5.0, total_matches=10)
        expected = BASE_RANGE + 5 * EXPANSION_RATE
        assert lo == 1000 - expected
        assert hi == 1000 + expected

    def test_range_caps_at_max(self):
        lo, hi = compute_search_range(1000, 100.0, total_matches=10)
        assert lo == 1000 - MAX_RANGE
        assert hi == 1000 + MAX_RANGE

    def test_range_floor_at_zero(self):
        lo, hi = compute_search_range(30, 100.0, total_matches=10)
        assert lo == 0

    def test_new_player_narrower_range(self):
        lo, hi = compute_search_range(1000, 0.0, total_matches=2)
        half_base = BASE_RANGE // 2
        assert hi - lo == half_base * 2

    def test_new_player_expands_slower(self):
        lo_new, hi_new = compute_search_range(1000, 5.0, total_matches=2)
        lo_vet, hi_vet = compute_search_range(1000, 5.0, total_matches=10)
        assert (hi_new - lo_new) < (hi_vet - lo_vet)

    def test_extreme_low_rating_wider_range(self):
        lo, hi = compute_search_range(700, 0.0, total_matches=50)
        assert hi - lo == EXTREME_BASE_RANGE * 2

    def test_extreme_high_rating_wider_range(self):
        lo, hi = compute_search_range(1900, 0.0, total_matches=50)
        assert hi - lo == EXTREME_BASE_RANGE * 2

    def test_extreme_rating_expands_faster(self):
        lo, hi = compute_search_range(700, 5.0, total_matches=50)
        expected = EXTREME_BASE_RANGE + 5 * EXTREME_EXPANSION_RATE
        assert hi - lo == expected * 2


# ── score_match ──────────────────────────────────────────────────────────


class TestScoreMatch:
    def test_perfect_match_scores_high(self):
        now = time.time()
        a = {"rating": 1000, "enqueue_time": now - 3, "total_matches": 10}
        b = {"rating": 1005, "enqueue_time": now - 2, "total_matches": 10}
        score = score_match(a, b, now)
        assert score > 0.8

    def test_identical_ratings_max_rating_closeness(self):
        now = time.time()
        a = {"rating": 1000, "enqueue_time": now - 1, "total_matches": 10}
        b = {"rating": 1000, "enqueue_time": now - 1, "total_matches": 10}
        score = score_match(a, b, now)
        assert score > 0.95

    def test_wide_rating_gap_scores_low(self):
        now = time.time()
        a = {"rating": 1000, "enqueue_time": now - 1, "total_matches": 10}
        b = {"rating": 1400, "enqueue_time": now - 1, "total_matches": 10}
        score = score_match(a, b, now)
        assert score < 0.5

    def test_balanced_wait_times_score_higher(self):
        now = time.time()
        a1 = {"rating": 1000, "enqueue_time": now - 5, "total_matches": 10}
        b1 = {"rating": 1020, "enqueue_time": now - 5, "total_matches": 10}
        score_balanced = score_match(a1, b1, now)

        a2 = {"rating": 1000, "enqueue_time": now - 10, "total_matches": 10}
        b2 = {"rating": 1020, "enqueue_time": now - 1, "total_matches": 10}
        score_unbalanced = score_match(a2, b2, now)

        assert score_balanced > score_unbalanced

    def test_score_in_valid_range(self):
        now = time.time()
        a = {"rating": 500, "enqueue_time": now - 8, "total_matches": 3}
        b = {"rating": 1800, "enqueue_time": now - 1, "total_matches": 100}
        score = score_match(a, b, now)
        assert 0.0 <= score <= 1.0

    def test_simultaneous_enqueue(self):
        now = time.time()
        a = {"rating": 1000, "enqueue_time": now, "total_matches": 10}
        b = {"rating": 1000, "enqueue_time": now, "total_matches": 10}
        score = score_match(a, b, now)
        assert score > 0.9


# ── Integration-level algorithm tests ─────────────────────────────────────


class TestMatchmakingLogic:
    def test_new_player_protection(self):
        """New players should not be in range of veterans at t=0 if gap enforced."""
        lo_new, hi_new = compute_search_range(1000, 0.0, total_matches=2)
        lo_vet, hi_vet = compute_search_range(1000, 0.0, total_matches=50)
        # New player has narrower window
        assert (hi_new - lo_new) < (hi_vet - lo_vet)

    def test_bot_threshold_timing(self):
        """After BOT_THRESHOLD seconds, range should be wide enough."""
        lo, hi = compute_search_range(1000, BOT_THRESHOLD, total_matches=10)
        expected = BASE_RANGE + BOT_THRESHOLD * EXPANSION_RATE
        assert hi - lo == int(expected) * 2

    def test_league_crossing_after_delay(self):
        """Rating window should cross league boundaries (~150 pts) after a few seconds."""
        # League gap is ~150 points. With BASE=50, EXPANSION=15/s,
        # need (150-50)/15 = ~6.7 seconds to reach 150 range
        lo, hi = compute_search_range(1100, 7.0, total_matches=10)
        assert (hi - lo) >= 300  # +-150 covers adjacent leagues

    @pytest.mark.parametrize(
        "matches",
        [0, 1, 2, 3, 4],
    )
    def test_all_new_player_thresholds(self, matches):
        """All players below NEW_PLAYER_MATCHES get the narrow range."""
        lo, hi = compute_search_range(1000, 0.0, total_matches=matches)
        assert hi - lo == (BASE_RANGE // 2) * 2

    def test_veteran_gets_normal_range(self):
        lo, hi = compute_search_range(1000, 0.0, total_matches=NEW_PLAYER_MATCHES)
        assert hi - lo == BASE_RANGE * 2
