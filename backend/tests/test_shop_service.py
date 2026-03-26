"""Unit tests for app.services.shop pure functions."""

from app.services.shop import (
    _DEFAULT_CURRENCY_MAX,
    _DEFAULT_CURRENCY_MIN,
    compute_currency_reward,
)


def test_no_config_uses_defaults_midrange():
    result = compute_currency_reward(1000, cfg=None)
    # 1000 * 0.15 = 150, within [100, 199]
    assert result == 150


def test_no_config_clamps_to_min():
    result = compute_currency_reward(0, cfg=None)
    assert result == _DEFAULT_CURRENCY_MIN


def test_no_config_clamps_to_max():
    result = compute_currency_reward(99999, cfg=None)
    assert result == _DEFAULT_CURRENCY_MAX


def test_no_config_returns_within_range():
    result = compute_currency_reward(500, cfg=None)
    assert _DEFAULT_CURRENCY_MIN <= result <= _DEFAULT_CURRENCY_MAX


def test_custom_config_midrange():
    class Cfg:
        currency_modifier = 0.10
        currency_min = 50
        currency_max = 300

    assert compute_currency_reward(1000, Cfg()) == 100


def test_custom_config_clamps_low():
    class Cfg:
        currency_modifier = 0.01
        currency_min = 200
        currency_max = 500

    assert compute_currency_reward(100, Cfg()) == 200  # clamped to min


def test_custom_config_clamps_high():
    class Cfg:
        currency_modifier = 2.0
        currency_min = 50
        currency_max = 300

    assert compute_currency_reward(1000, Cfg()) == 300  # clamped to max
