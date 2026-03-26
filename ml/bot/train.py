"""
Triple Triad bot — self-play training script.

Usage:
    python ml/train.py

Creates ml/model.pkl with trained neural network weights.
The weights are then automatically loaded by bot.py when the ML service starts.

Architecture:
    Input (91 features) → Dense(64, ReLU) → Dense(32, ReLU) → Dense(1, tanh)

Training:
    - Self-play: two copies of the current model play against each other
    - Monte Carlo returns: each move gets +1.0 (win) / -1.0 (loss) / 0.0 (draw)
    - Mini-batch SGD on a replay buffer that accumulates across iterations
    - Epsilon-greedy exploration (ε decays from 0.8 → 0.05 over training)
"""
from __future__ import annotations

import copy
import glob
import json
import os
import pickle
import random
import shutil
import time

import numpy as np

# ── Constants ──────────────────────────────────────────────────────────────────

FEATURES_SIZE = 91   # 63 board + 20 hand + 8 move-specific
HIDDEN1 = 64
HIDDEN2 = 32

N_ITERATIONS = 30       # training iterations (self-play → update cycle)
GAMES_PER_ITER = 300     # self-play games per iteration

_BOT_DIR   = os.path.dirname(__file__)
ARCHIVE_DIR = os.path.join(_BOT_DIR, "archive")
MODEL_PATH  = os.path.join(_BOT_DIR, f"model_{N_ITERATIONS}_{GAMES_PER_ITER}.pkl")
LOG_PATH    = os.path.join(_BOT_DIR, "training_log.json")
N_EPOCHS = 10            # gradient descent epochs per iteration
BATCH_SIZE = 64
LR = 0.002
EPSILON_START = 0.80
EPSILON_END = 0.05
MAX_BUFFER = GAMES_PER_ITER * 9 * 10   # ~10 iterations of game data

# Directions: (dr, dc, my_side, opponent_side)
_DIRS = [
    (-1, 0, "top", "bottom"),
    (0, 1, "right", "left"),
    (1, 0, "bottom", "top"),
    (0, -1, "left", "right"),
]

_POSITION_BONUS = {
    (0, 0): 1.0, (0, 2): 1.0, (2, 0): 1.0, (2, 2): 1.0,
    (0, 1): 0.5, (1, 0): 0.5, (1, 2): 0.5, (2, 1): 0.5,
    (1, 1): 0.0,
}


# ── Neural network (pure numpy) ────────────────────────────────────────────────

def init_model(rng: np.random.RandomState | None = None) -> list:
    if rng is None:
        rng = np.random.RandomState(42)
    scale = 0.1
    return [
        rng.randn(FEATURES_SIZE, HIDDEN1).astype(np.float32) * scale,  # W1
        np.zeros(HIDDEN1, dtype=np.float32),                            # b1
        rng.randn(HIDDEN1, HIDDEN2).astype(np.float32) * scale,        # W2
        np.zeros(HIDDEN2, dtype=np.float32),                            # b2
        rng.randn(HIDDEN2, 1).astype(np.float32) * scale,              # W3
        np.zeros(1, dtype=np.float32),                                  # b3
    ]


def forward(model: list, X: np.ndarray) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    W1, b1, W2, b2, W3, b3 = model
    h1 = np.maximum(0.0, X @ W1 + b1)
    h2 = np.maximum(0.0, h1 @ W2 + b2)
    out = np.tanh(h2 @ W3 + b3)
    return out, h1, h2


def train_step(model: list, X: np.ndarray, y: np.ndarray, lr: float) -> float:
    """One mini-batch gradient descent step. Returns MSE loss."""
    W1, b1, W2, b2, W3, b3 = model
    N = X.shape[0]

    # Forward
    h1 = np.maximum(0.0, X @ W1 + b1)
    h2 = np.maximum(0.0, h1 @ W2 + b2)
    out = np.tanh(h2 @ W3 + b3)

    loss = float(np.mean((out - y) ** 2))

    # Backward (MSE + tanh derivative)
    dout = 2.0 * (out - y) / N * (1.0 - out ** 2)

    dW3 = h2.T @ dout
    db3 = dout.sum(axis=0)

    dh2 = (dout @ W3.T) * (h2 > 0)
    dW2 = h1.T @ dh2
    db2 = dh2.sum(axis=0)

    dh1 = (dh2 @ W2.T) * (h1 > 0)
    dW1 = X.T @ dh1
    db1 = dh1.sum(axis=0)

    model[0] -= lr * dW1
    model[1] -= lr * db1
    model[2] -= lr * dW2
    model[3] -= lr * db2
    model[4] -= lr * dW3
    model[5] -= lr * db3

    return loss


def model_score(model: list, x: np.ndarray) -> float:
    """Score a single feature vector."""
    W1, b1, W2, b2, W3, b3 = model
    h1 = np.maximum(0.0, x @ W1 + b1)
    h2 = np.maximum(0.0, h1 @ W2 + b2)
    return np.tanh(h2 @ W3 + b3).item()


# ── Game simulator (mirrors backend/app/services/game.py) ─────────────────────

def _random_card(card_id: int, rng: random.Random) -> dict:
    return {
        "card_id": card_id,
        "top": rng.randint(1, 10),
        "right": rng.randint(1, 10),
        "bottom": rng.randint(1, 10),
        "left": rng.randint(1, 10),
    }


def _random_hand(player_id: int, rng: random.Random, n: int = 5) -> list[dict]:
    return [_random_card(player_id * 100 + i, rng) for i in range(n)]


def _make_state(p1_hand: list, p2_hand: list) -> dict:
    return {
        "board": [[None, None, None] for _ in range(3)],
        "player1_id": 1,
        "player2_id": 2,
        "player1_hand": copy.deepcopy(p1_hand),
        "player2_hand": copy.deepcopy(p2_hand),
        "player1_captured": 0,
        "player2_captured": 0,
        "current_turn": 1,
        "move_number": 0,
        "finished": False,
        "result": None,
    }


def _captures_at(board: list, card: dict, row: int, col: int, owner: int) -> list[tuple[int, int]]:
    result = []
    for dr, dc, my_side, opp_side in _DIRS:
        nr, nc = row + dr, col + dc
        if not (0 <= nr < 3 and 0 <= nc < 3):
            continue
        neighbor = board[nr][nc]
        if neighbor is None or neighbor["owner"] == owner:
            continue
        if card[my_side] > neighbor[opp_side]:
            result.append((nr, nc))
    return result


def _apply_move(state: dict, player_id: int, card_id: int, row: int, col: int) -> dict:
    """Apply a move IN-PLACE (state is already a fresh copy for simulation)."""
    hand_key = "player1_hand" if state["current_turn"] == 1 else "player2_hand"
    hand = state[hand_key]

    card = next(c for c in hand if c["card_id"] == card_id)
    cell = {
        "card_id": card_id, "owner": player_id,
        "top": card["top"], "right": card["right"],
        "bottom": card["bottom"], "left": card["left"],
    }
    state["board"][row][col] = cell
    state[hand_key] = [c for c in hand if c["card_id"] != card_id]

    # Chain captures (same logic as backend)
    captured: list[tuple[int, int]] = []
    frontier = [(row, col, cell)]
    while frontier:
        sr, sc, src_cell = frontier.pop()
        for nr, nc in _captures_at(state["board"], src_cell, sr, sc, player_id):
            if (nr, nc) not in captured:
                captured.append((nr, nc))
                state["board"][nr][nc]["owner"] = player_id
                frontier.append((nr, nc, state["board"][nr][nc]))

    # Score
    p1 = sum(1 for r in range(3) for c in range(3)
             if state["board"][r][c] and state["board"][r][c]["owner"] == 1)
    p2 = sum(1 for r in range(3) for c in range(3)
             if state["board"][r][c] and state["board"][r][c]["owner"] == 2)
    state["player1_captured"] = p1
    state["player2_captured"] = p2

    state["current_turn"] = 2 if state["current_turn"] == 1 else 1
    state["move_number"] += 1

    if state["move_number"] == 9:
        state["finished"] = True
        if p1 > p2:
            state["result"] = "player1_win"
        elif p2 > p1:
            state["result"] = "player2_win"
        else:
            state["result"] = "draw"

    return state


def _valid_moves(state: dict, player_id: int) -> list[dict]:
    hand_key = "player1_hand" if player_id == 1 else "player2_hand"
    moves = []
    for card in state[hand_key]:
        for r in range(3):
            for c in range(3):
                if state["board"][r][c] is None:
                    moves.append({"card_id": card["card_id"], "row": r, "col": c})
    return moves


# ── Feature extraction (same formula as bot.py) ───────────────────────────────

def _count_caps(board: list, card: dict, row: int, col: int, owner: int) -> int:
    count = 0
    for dr, dc, my_side, opp_side in _DIRS:
        nr, nc = row + dr, col + dc
        if not (0 <= nr < 3 and 0 <= nc < 3):
            continue
        n = board[nr][nc]
        if n is None or n["owner"] == owner:
            continue
        if card[my_side] > n[opp_side]:
            count += 1
    return count


def encode_features(state: dict, card: dict, row: int, col: int, player_id: int) -> np.ndarray:
    feats: list[float] = []

    # Board: 9 × 7 = 63
    for r in range(3):
        for c in range(3):
            cell = state["board"][r][c]
            if cell is None:
                feats.extend([1.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0])
            else:
                is_mine = 1.0 if cell["owner"] == player_id else 0.0
                feats.extend([0.0, is_mine, 1.0 - is_mine,
                               cell["top"] / 10.0, cell["right"] / 10.0,
                               cell["bottom"] / 10.0, cell["left"] / 10.0])

    # My hand: 5 × 4 = 20  (opponent hand is never used)
    hand_key = "player1_hand" if player_id == 1 else "player2_hand"
    hand = state[hand_key]
    for i in range(5):
        if i < len(hand):
            h = hand[i]
            feats.extend([h["top"] / 10.0, h["right"] / 10.0,
                          h["bottom"] / 10.0, h["left"] / 10.0])
        else:
            feats.extend([0.0, 0.0, 0.0, 0.0])

    # Move: 8
    caps = _count_caps(state["board"], card, row, col, player_id)
    feats.extend([
        card["top"] / 10.0, card["right"] / 10.0,
        card["bottom"] / 10.0, card["left"] / 10.0,
        row / 2.0, col / 2.0,
        caps / 4.0,
        _POSITION_BONUS.get((row, col), 0.0),
    ])

    return np.array(feats, dtype=np.float32)


# ── Self-play agent ────────────────────────────────────────────────────────────

def _agent_move(
    state: dict,
    player_id: int,
    model: list | None,
    epsilon: float,
    rng: random.Random,
) -> dict | None:
    moves = _valid_moves(state, player_id)
    if not moves:
        return None
    if model is None or rng.random() < epsilon:
        return rng.choice(moves)

    hand_key = "player1_hand" if player_id == 1 else "player2_hand"
    hand = {c["card_id"]: c for c in state[hand_key]}

    best_move, best_score = None, float("-inf")
    for move in moves:
        card = hand[move["card_id"]]
        feats = encode_features(state, card, move["row"], move["col"], player_id)
        score = model_score(model, feats)
        if score > best_score:
            best_score, best_move = score, move
    return best_move


def _play_game(
    model: list | None, epsilon: float, rng: random.Random
) -> tuple[list[tuple[np.ndarray, int]], str | None]:
    """
    Play one self-play game.
    Returns (trajectory, result) where trajectory is list of (features, player_id).
    """
    p1_hand = _random_hand(1, rng)
    p2_hand = _random_hand(2, rng)
    state = _make_state(p1_hand, p2_hand)

    trajectory: list[tuple[np.ndarray, int]] = []

    while not state["finished"]:
        player_id = state["player1_id"] if state["current_turn"] == 1 else state["player2_id"]
        hand_key = "player1_hand" if player_id == 1 else "player2_hand"
        hand = {c["card_id"]: c for c in state[hand_key]}

        move = _agent_move(state, player_id, model, epsilon, rng)
        if move is None:
            break

        card = hand[move["card_id"]]
        feats = encode_features(state, card, move["row"], move["col"], player_id)
        trajectory.append((feats, player_id))

        state = _apply_move(state, player_id, move["card_id"], move["row"], move["col"])

    return trajectory, state.get("result")


# ── Training loop ──────────────────────────────────────────────────────────────

def train() -> None:
    print("=" * 60)
    print("Triple Triad Bot — Self-Play Training")
    print(f"  Iterations : {N_ITERATIONS}")
    print(f"  Games/iter : {GAMES_PER_ITER}")
    print(f"  Epochs/iter: {N_EPOCHS}  |  Batch: {BATCH_SIZE}  |  LR: {LR}")
    print("=" * 60)

    np_rng = np.random.RandomState(42)
    rng = random.Random(42)

    model = init_model(np_rng)

    all_X: list[np.ndarray] = []
    all_y: list[float] = []
    log_entries: list[dict] = []

    t0 = time.time()

    for iteration in range(N_ITERATIONS):
        epsilon = EPSILON_START + (EPSILON_END - EPSILON_START) * iteration / max(N_ITERATIONS - 1, 1)

        # ── Self-play ──────────────────────────────────────────────────────────
        new_X: list[np.ndarray] = []
        new_y: list[float] = []
        wins = draws = losses = 0

        for _ in range(GAMES_PER_ITER):
            trajectory, result = _play_game(model, epsilon, rng)

            if result == "player1_win":
                outcome = {1: 1.0, 2: -1.0}
                wins += 1
            elif result == "player2_win":
                outcome = {1: -1.0, 2: 1.0}
                losses += 1
            else:
                outcome = {1: 0.0, 2: 0.0}
                draws += 1

            for feats, player_id in trajectory:
                new_X.append(feats)
                new_y.append(outcome[player_id])

        # ── Replay buffer ──────────────────────────────────────────────────────
        all_X.extend(new_X)
        all_y.extend(new_y)
        if len(all_X) > MAX_BUFFER:
            all_X = all_X[-MAX_BUFFER:]
            all_y = all_y[-MAX_BUFFER:]

        X = np.array(all_X, dtype=np.float32)
        y = np.array(all_y, dtype=np.float32).reshape(-1, 1)

        # ── Gradient descent ───────────────────────────────────────────────────
        total_loss = 0.0
        n_batches = 0
        for _ in range(N_EPOCHS):
            idx = np_rng.permutation(len(X))
            for start in range(0, len(X), BATCH_SIZE):
                batch = idx[start:start + BATCH_SIZE]
                total_loss += train_step(model, X[batch], y[batch], lr=LR)
                n_batches += 1

        avg_loss = total_loss / max(n_batches, 1)
        elapsed = time.time() - t0
        print(
            f"[{iteration + 1:2d}/{N_ITERATIONS}] "
            f"ε={epsilon:.2f}  W/D/L={wins}/{draws}/{losses}  "
            f"loss={avg_loss:.4f}  buf={len(all_X)}  t={elapsed:.0f}s"
        )

        log_entries.append({
            "iteration": iteration + 1,
            "epsilon": round(float(epsilon), 4),
            "wins": wins,
            "draws": draws,
            "losses": losses,
            "loss": round(float(avg_loss), 6),
            "buf": len(all_X),
            "elapsed_s": round(elapsed, 1),
        })
        with open(LOG_PATH, "w") as _f:
            json.dump(log_entries, _f, indent=2)

    # ── Archive previous models ────────────────────────────────────────────────
    os.makedirs(ARCHIVE_DIR, exist_ok=True)
    for old in glob.glob(os.path.join(_BOT_DIR, "model*.pkl")):
        dest = os.path.join(ARCHIVE_DIR, os.path.basename(old))
        shutil.move(old, dest)
        print(f"[train] Archived → archive/{os.path.basename(old)}")

    # ── Save ───────────────────────────────────────────────────────────────────
    with open(MODEL_PATH, "wb") as f:
        pickle.dump(tuple(model), f)

    print()
    print(f"Model saved → {MODEL_PATH}")
    print(f"Total time  : {time.time() - t0:.1f}s")
    print("Done. Restart the ML service to load the new model.")


if __name__ == "__main__":
    train()
