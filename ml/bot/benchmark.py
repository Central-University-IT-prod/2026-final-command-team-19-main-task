"""
Triple Triad — Bot Benchmark

Measures win rate of the NN bot against Random and Greedy agents.

Usage:
    python ml/benchmark.py --games 500
    python ml/benchmark.py --games 200 --vs greedy
    python ml/benchmark.py --games 100 --seed 0
"""
from __future__ import annotations

import argparse
import math
import os
import random
import sys

import numpy as np

# ── Imports from sibling modules ──────────────────────────────────────────────

sys.path.insert(0, os.path.dirname(__file__))

from train import (
    _make_state,
    _apply_move,
    _valid_moves,
    _random_hand,
    encode_features,
    model_score,
)
import bot  # bot._nn_predict, bot._greedy_predict, bot.random_move, bot._model


# ── Check model availability ──────────────────────────────────────────────────

def _require_model() -> None:
    if bot._model is None:
        raise FileNotFoundError(
            f"model.pkl not found at {bot.MODEL_PATH}\n"
            "Train the model first:  python ml/train.py"
        )


# ── Agent definitions ─────────────────────────────────────────────────────────

def nn_agent(state: dict, player_id: int) -> dict | None:
    """Neural network agent (uses bot._nn_predict)."""
    return bot._nn_predict(state, player_id)


def greedy_agent(state: dict, player_id: int) -> dict | None:
    """Greedy heuristic agent (uses bot._greedy_predict)."""
    return bot._greedy_predict(state, player_id)


def make_random_agent(rng):
    """Returns a random agent that uses a seeded RNG for reproducibility."""
    def random_agent(state: dict, player_id: int) -> dict | None:
        moves = _valid_moves(state, player_id)
        return rng.choice(moves) if moves else None
    return random_agent


# ── Game loop ─────────────────────────────────────────────────────────────────

def play_one_game(agent1, agent2, rng) -> str:
    """
    Play one game. agent1 = player_id 1, agent2 = player_id 2.
    Returns "player1_win" / "player2_win" / "draw".
    """
    p1_hand = _random_hand(1, rng)
    p2_hand = _random_hand(2, rng)
    state = _make_state(p1_hand, p2_hand)

    agents = {1: agent1, 2: agent2}

    while not state["finished"]:
        current = state["current_turn"]
        agent = agents[current]
        move = agent(state, current)
        if move is None:
            break
        state = _apply_move(state, current, move["card_id"], move["row"], move["col"])

    return state.get("result") or "draw"


# ── Matchup runner ────────────────────────────────────────────────────────────

def _wilson_ci(wins: int, n: int, z: float = 1.96) -> tuple[float, float]:
    """Wilson score interval for a proportion."""
    if n == 0:
        return 0.0, 0.0
    p = wins / n
    denom = 1 + z * z / n
    centre = (p + z * z / (2 * n)) / denom
    margin = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / denom
    lo = max(0.0, centre - margin)
    hi = min(1.0, centre + margin)
    return lo, hi


def run_matchup(agent1, agent2, n_games: int, name: str, rng) -> dict:
    """
    Run n_games games between agent1 (p1) and agent2 (p2).
    Returns stats dict: wins, losses, draws, win_rate, ci_lo, ci_hi.
    """
    wins = losses = draws = 0
    for _ in range(n_games):
        result = play_one_game(agent1, agent2, rng)
        if result == "player1_win":
            wins += 1
        elif result == "player2_win":
            losses += 1
        else:
            draws += 1

    n = wins + losses + draws
    win_rate = wins / n if n else 0.0
    ci_lo, ci_hi = _wilson_ci(wins, n)

    return {
        "name": name,
        "wins": wins,
        "losses": losses,
        "draws": draws,
        "win_rate": win_rate,
        "ci_lo": ci_lo,
        "ci_hi": ci_hi,
    }


# ── Output formatting ─────────────────────────────────────────────────────────

def _fmt_row(r: dict) -> str:
    return (
        f"{r['name']:<35s}: "
        f"W={r['wins']:<4d} D={r['draws']:<4d} L={r['losses']:<4d} | "
        f"WR={r['win_rate']*100:.1f}%  "
        f"[{r['ci_lo']*100:.1f}%–{r['ci_hi']*100:.1f}%]"
    )


# ── Main ──────────────────────────────────────────────────────────────────────

def main() -> None:
    parser = argparse.ArgumentParser(description="Triple Triad — Bot Benchmark")
    parser.add_argument("--games", type=int, default=500, help="Games per matchup")
    parser.add_argument("--seed", type=int, default=42, help="Random seed")
    parser.add_argument(
        "--vs", choices=["random", "greedy", "all"], default="all",
        help="Which opponent(s) to benchmark against"
    )
    args = parser.parse_args()

    _require_model()

    rng = random.Random(args.seed)

    print("=" * 60)
    print("Triple Triad — Bot Benchmark")
    print(f"Games per matchup : {args.games}")
    print("=" * 60)
    print()

    results = []

    if args.vs in ("random", "all"):
        rand_agent = make_random_agent(rng)
        r1 = run_matchup(nn_agent, rand_agent, args.games, "NN (p1) vs Random (p2)", rng)
        r2 = run_matchup(rand_agent, nn_agent, args.games, "NN (p2) vs Random (p1)", rng)
        # Reinterpret r2 from NN's perspective: NN is p2, so NN wins = losses in r2
        r2_nn = {
            "name": r2["name"],
            "wins": r2["losses"],
            "losses": r2["wins"],
            "draws": r2["draws"],
            "win_rate": r2["losses"] / (r2["wins"] + r2["losses"] + r2["draws"]) if (r2["wins"] + r2["losses"] + r2["draws"]) else 0.0,
            "ci_lo": 0.0,
            "ci_hi": 0.0,
        }
        n2 = r2["wins"] + r2["losses"] + r2["draws"]
        r2_nn["ci_lo"], r2_nn["ci_hi"] = _wilson_ci(r2_nn["wins"], n2)
        print(_fmt_row(r1))
        print(_fmt_row(r2_nn))
        results.append(("NN vs Random", r1, r2_nn))

    if args.vs in ("greedy", "all"):
        r3 = run_matchup(nn_agent, greedy_agent, args.games, "NN (p1) vs Greedy (p2)", rng)
        r4 = run_matchup(greedy_agent, nn_agent, args.games, "NN (p2) vs Greedy (p1)", rng)
        r4_nn = {
            "name": r4["name"],
            "wins": r4["losses"],
            "losses": r4["wins"],
            "draws": r4["draws"],
            "win_rate": r4["losses"] / (r4["wins"] + r4["losses"] + r4["draws"]) if (r4["wins"] + r4["losses"] + r4["draws"]) else 0.0,
            "ci_lo": 0.0,
            "ci_hi": 0.0,
        }
        n4 = r4["wins"] + r4["losses"] + r4["draws"]
        r4_nn["ci_lo"], r4_nn["ci_hi"] = _wilson_ci(r4_nn["wins"], n4)
        print(_fmt_row(r3))
        print(_fmt_row(r4_nn))
        results.append(("NN vs Greedy", r3, r4_nn))

    print()
    print("Summary (NN perspective, both sides averaged):")
    for label, ra, rb in results:
        avg_wr = (ra["win_rate"] + rb["win_rate"]) / 2.0
        print(f"  {label:<18s}: WR={avg_wr*100:.1f}%")
    print("=" * 60)


if __name__ == "__main__":
    main()
