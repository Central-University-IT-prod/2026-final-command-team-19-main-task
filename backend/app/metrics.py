"""
Prometheus metric definitions for the Triple Triad backend.
All metrics are module-level singletons — import and use directly.
"""

from prometheus_client import Counter, Gauge, Histogram

# ── Counters ──────────────────────────────────────────────────────────────────

game_logins_total = Counter(
    "game_logins_total",
    "Player login events",
    ["is_new"],
)

game_matches_total = Counter(
    "game_matches_total",
    "Completed matches",
    ["result", "mode"],  # result: player1_win/player2_win/draw  mode: pvp/bot
)

game_moves_total = Counter(
    "game_moves_total",
    "Total card moves played",
)

game_shop_sets_opened_total = Counter(
    "game_shop_sets_opened_total",
    "Shop sets opened",
    ["set_id"],
)

game_cards_dissolved_total = Counter(
    "game_cards_dissolved_total",
    "Cards dissolved",
    ["rarity"],
)

game_matchmaking_bot_fallback_total = Counter(
    "game_matchmaking_bot_fallback_total",
    "Times bot fallback was triggered in matchmaking",
)

# ── Gauges ────────────────────────────────────────────────────────────────────

game_active_matches = Gauge(
    "game_active_matches",
    "Currently active (in-progress) matches",
)

game_matchmaking_queue_size = Gauge(
    "game_matchmaking_queue_size",
    "Players currently waiting in matchmaking queue",
)

game_connected_players = Gauge(
    "game_connected_players",
    "WebSocket-connected players",
)

# ── Histograms ────────────────────────────────────────────────────────────────

game_match_duration_seconds = Histogram(
    "game_match_duration_seconds",
    "Duration of a match from start to finish in seconds",
    buckets=[30, 60, 120, 180, 300, 600, 900],
)

game_matchmaking_wait_seconds = Histogram(
    "game_matchmaking_wait_seconds",
    "Time a player spent waiting in the matchmaking queue",
    buckets=[1, 2, 5, 10, 15, 20, 30, 60],
)

game_ml_request_duration_seconds = Histogram(
    "game_ml_request_duration_seconds",
    "ML bot HTTP call duration (wall time, before greedy fallback)",
    buckets=[0.05, 0.1, 0.25, 0.5, 1.0, 2.0],
)
