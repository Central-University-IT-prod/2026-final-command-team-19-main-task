"""
Triple Triad — Training Report Generator

Reads training_log.json (written by train.py) and model.pkl,
generates a 2×2 PNG report (loss, win-rate, benchmark, weight distribution)
plus a compact ASCII summary in the terminal.

Usage:
    python ml/report.py
    python ml/report.py --benchmark-games 200
    python ml/report.py --skip-benchmark
    python ml/report.py --output ml/my_report.png
"""
from __future__ import annotations

import argparse
import json
import os
import pickle
import random
import sys

import numpy as np

try:
    import matplotlib
    matplotlib.use("Agg")          # headless — no DISPLAY required
    import matplotlib.pyplot as plt
    import matplotlib.patches as mpatches
    HAS_MATPLOTLIB = True
except ImportError:
    HAS_MATPLOTLIB = False

sys.path.insert(0, os.path.dirname(__file__))

DEFAULT_LOG_PATH   = os.path.join(os.path.dirname(__file__), "training_log.json")
DEFAULT_MODEL_PATH = os.path.join(os.path.dirname(__file__), "model.pkl")
DEFAULT_OUT_PATH   = os.path.join(os.path.dirname(__file__), "report.png")


# ── Data loading ──────────────────────────────────────────────────────────────

def load_training_log(path: str) -> list[dict]:
    if not os.path.exists(path):
        raise FileNotFoundError(
            f"training_log.json not found at {path}\n"
            "Run training first:  python ml/train.py"
        )
    with open(path) as f:
        data = json.load(f)
    if not data:
        raise ValueError("training_log.json is empty — training may not have completed any iteration.")
    return data


def load_model_weights(path: str) -> np.ndarray:
    if not os.path.exists(path):
        raise FileNotFoundError(
            f"model.pkl not found at {path}\n"
            "Run training first:  python ml/train.py"
        )
    with open(path, "rb") as f:
        model = pickle.load(f)
    # model is a tuple of numpy arrays (W1, b1, W2, b2, W3, b3)
    return np.concatenate([w.flatten() for w in model])


# ── Benchmark ─────────────────────────────────────────────────────────────────

def run_benchmark(n_games: int, seed: int) -> dict | None:
    try:
        from benchmark import run_matchup, nn_agent, greedy_agent, make_random_agent
        import bot
        if bot._model is None:
            print("[report] model not loaded in bot — skipping benchmark")
            return None
    except Exception as exc:
        print(f"[report] benchmark import failed: {exc} — skipping")
        return None

    rng = random.Random(seed)
    print(f"[report] Running benchmark ({n_games} games each)…")

    rand_agent = make_random_agent(rng)
    r_vs_rand  = run_matchup(nn_agent, rand_agent,  n_games, "NN (p1) vs Random", rng)

    rand_agent2 = make_random_agent(rng)
    r_vs_rand2  = run_matchup(rand_agent2, nn_agent, n_games, "Random vs NN (p2)", rng)
    # flip to NN perspective
    n2 = r_vs_rand2["wins"] + r_vs_rand2["losses"] + r_vs_rand2["draws"]
    from benchmark import _wilson_ci
    nn_wins2 = r_vs_rand2["losses"]
    wr2, (ci_lo2, ci_hi2) = nn_wins2 / n2 if n2 else 0.0, _wilson_ci(nn_wins2, n2)
    r_vs_rand_p2 = {**r_vs_rand2, "name": "NN (p2) vs Random",
                    "wins": nn_wins2, "losses": r_vs_rand2["wins"],
                    "win_rate": wr2, "ci_lo": ci_lo2, "ci_hi": ci_hi2}

    r_vs_greedy  = run_matchup(nn_agent, greedy_agent, n_games, "NN (p1) vs Greedy", rng)

    r_vs_greedy2 = run_matchup(greedy_agent, nn_agent, n_games, "Greedy vs NN (p2)", rng)
    n4 = r_vs_greedy2["wins"] + r_vs_greedy2["losses"] + r_vs_greedy2["draws"]
    nn_wins4 = r_vs_greedy2["losses"]
    wr4, (ci_lo4, ci_hi4) = nn_wins4 / n4 if n4 else 0.0, _wilson_ci(nn_wins4, n4)
    r_vs_greedy_p2 = {**r_vs_greedy2, "name": "NN (p2) vs Greedy",
                      "wins": nn_wins4, "losses": r_vs_greedy2["wins"],
                      "win_rate": wr4, "ci_lo": ci_lo4, "ci_hi": ci_hi4}

    return {
        "vs_random":   [r_vs_rand, r_vs_rand_p2],
        "vs_greedy":   [r_vs_greedy, r_vs_greedy_p2],
    }


# ── ASCII helpers ─────────────────────────────────────────────────────────────

_SPARKS = "▁▂▃▄▅▆▇█"

def _sparkline(values: list[float], width: int = 40) -> str:
    if not values:
        return ""
    lo, hi = min(values), max(values)
    rng = hi - lo or 1.0
    idxs = [int((v - lo) / rng * (len(_SPARKS) - 1)) for v in values]
    chars = [_SPARKS[i] for i in idxs]
    # subsample to width
    if len(chars) > width:
        step = len(chars) / width
        chars = [chars[int(i * step)] for i in range(width)]
    return "".join(chars)


def render_ascii(log: list[dict], bench: dict | None) -> None:
    losses   = [e["loss"] for e in log]
    wr_self  = [e["wins"] / max(e["wins"] + e["draws"] + e["losses"], 1) for e in log]

    print()
    print("─" * 60)
    print(f"  Loss      {_sparkline(losses)}  {losses[0]:.4f} → {losses[-1]:.4f}")
    print(f"  Win rate  {_sparkline(wr_self)}  {wr_self[0]*100:.0f}% → {wr_self[-1]*100:.0f}%")
    print("─" * 60)

    if bench:
        print("  Benchmark:")
        for r in bench["vs_random"] + bench["vs_greedy"]:
            print(f"    {r['name']:<22s}  WR={r['win_rate']*100:.1f}%  "
                  f"[{r['ci_lo']*100:.1f}%–{r['ci_hi']*100:.1f}%]")
        print("─" * 60)


# ── Matplotlib rendering ──────────────────────────────────────────────────────

def render_matplotlib(
    log: list[dict],
    weights: np.ndarray,
    bench: dict | None,
    out_path: str,
) -> None:
    iters    = [e["iteration"] for e in log]
    losses   = [e["loss"] for e in log]
    wr_self  = [e["wins"] / max(e["wins"] + e["draws"] + e["losses"], 1) * 100
                for e in log]

    fig, axes = plt.subplots(2, 2, figsize=(12, 8))
    fig.suptitle("Triple Triad — Training Report", fontsize=14, fontweight="bold")

    # ── Plot 1: Loss ─────────────────────────────────────────────────────────
    ax = axes[0, 0]
    ax.plot(iters, losses, color="#e74c3c", linewidth=2, marker="o", markersize=3)
    ax.set_title("Training Loss")
    ax.set_xlabel("Iteration")
    ax.set_ylabel("MSE Loss")
    ax.grid(True, alpha=0.3)
    ax.annotate(f"{losses[-1]:.4f}", xy=(iters[-1], losses[-1]),
                xytext=(-30, 8), textcoords="offset points", fontsize=8,
                color="#e74c3c")

    # ── Plot 2: Self-play win rate ────────────────────────────────────────────
    ax = axes[0, 1]
    ax.plot(iters, wr_self, color="#2ecc71", linewidth=2, marker="o", markersize=3)
    ax.axhline(50, color="gray", linestyle="--", linewidth=1, alpha=0.6, label="50% baseline")
    ax.set_title("Self-Play Win Rate (p1 perspective)")
    ax.set_xlabel("Iteration")
    ax.set_ylabel("Win Rate (%)")
    ax.set_ylim(0, 100)
    ax.grid(True, alpha=0.3)
    ax.legend(fontsize=8)
    ax.annotate(f"{wr_self[-1]:.1f}%", xy=(iters[-1], wr_self[-1]),
                xytext=(-30, 8), textcoords="offset points", fontsize=8,
                color="#2ecc71")

    # ── Plot 3: Benchmark ─────────────────────────────────────────────────────
    ax = axes[1, 0]
    if bench:
        all_results = bench["vs_random"] + bench["vs_greedy"]
        names    = [r["name"] for r in all_results]
        wr_vals  = [r["win_rate"] * 100 for r in all_results]
        ci_lo    = [r["ci_lo"] * 100 for r in all_results]
        ci_hi    = [r["ci_hi"] * 100 for r in all_results]
        yerr_lo  = [wr - lo for wr, lo in zip(wr_vals, ci_lo)]
        yerr_hi  = [hi - wr for wr, hi in zip(wr_vals, ci_hi)]
        colors   = ["#3498db", "#85c1e9", "#e67e22", "#f0b27a"]

        y_pos = range(len(names))
        bars = ax.barh(list(y_pos), wr_vals, xerr=[yerr_lo, yerr_hi],
                       color=colors[:len(names)], capsize=4, height=0.5)
        ax.axvline(50, color="gray", linestyle="--", linewidth=1, alpha=0.6)
        ax.set_yticks(list(y_pos))
        ax.set_yticklabels(names, fontsize=8)
        ax.set_xlabel("Win Rate (%)")
        ax.set_title("Benchmark vs Random & Greedy")
        ax.set_xlim(0, 100)
        ax.grid(True, alpha=0.3, axis="x")
        for bar, val in zip(bars, wr_vals):
            ax.text(val + 1.5, bar.get_y() + bar.get_height() / 2,
                    f"{val:.1f}%", va="center", fontsize=8)
    else:
        ax.text(0.5, 0.5, "Benchmark skipped\n(use --benchmark-games N)",
                ha="center", va="center", transform=ax.transAxes, fontsize=10,
                color="gray")
        ax.set_title("Benchmark vs Random & Greedy")
        ax.axis("off")

    # ── Plot 4: Weight distribution ───────────────────────────────────────────
    ax = axes[1, 1]
    ax.hist(weights, bins=60, color="#9b59b6", alpha=0.75, edgecolor="none")
    ax.axvline(0, color="gray", linestyle="--", linewidth=1, alpha=0.6)
    ax.set_title(f"Model Weight Distribution  (n={len(weights):,})")
    ax.set_xlabel("Weight value")
    ax.set_ylabel("Count")
    ax.grid(True, alpha=0.3)
    stats = f"μ={weights.mean():.3f}  σ={weights.std():.3f}"
    ax.text(0.97, 0.95, stats, transform=ax.transAxes, ha="right", va="top",
            fontsize=8, color="#9b59b6")

    plt.tight_layout()
    plt.savefig(out_path, dpi=150, bbox_inches="tight")
    plt.close(fig)


# ── Main ──────────────────────────────────────────────────────────────────────

def main() -> None:
    parser = argparse.ArgumentParser(description="Triple Triad — Training Report")
    parser.add_argument("--log",              default=DEFAULT_LOG_PATH,   help="Path to training_log.json")
    parser.add_argument("--model",            default=DEFAULT_MODEL_PATH, help="Path to model.pkl")
    parser.add_argument("--output",           default=DEFAULT_OUT_PATH,   help="Output PNG path")
    parser.add_argument("--benchmark-games",  type=int, default=100,      help="Games per benchmark matchup")
    parser.add_argument("--skip-benchmark",   action="store_true",        help="Skip benchmark (faster)")
    parser.add_argument("--seed",             type=int, default=42,       help="RNG seed for benchmark")
    args = parser.parse_args()

    print("=" * 60)
    print("Triple Triad — Training Report")
    print("=" * 60)

    # Load data
    log     = load_training_log(args.log)
    weights = load_model_weights(args.model)
    print(f"Log   : {args.log}  ({len(log)} iterations)")
    print(f"Model : {args.model}  ({len(weights):,} parameters)")

    # Benchmark
    bench = None
    if not args.skip_benchmark:
        bench = run_benchmark(args.benchmark_games, args.seed)

    # ASCII summary (always printed)
    render_ascii(log, bench)

    # PNG
    if HAS_MATPLOTLIB:
        render_matplotlib(log, weights, bench, args.output)
        print(f"Report saved → {args.output}")
    else:
        print("matplotlib not installed — PNG skipped.")
        print("Install:  pip install matplotlib")


if __name__ == "__main__":
    main()
