"""
Fallback chain:
  1. Neural network (model.pkl found and loaded)
  2. Greedy heuristic (max captures + position bonus)
  3. random_move() — always returns a valid move

The bot never reads the opponent's hand from state — only:
  - The board (placed cards with owners)
  - Its own hand
"""
from __future__ import annotations

import glob
import os
import pickle
import random

import numpy as np

_BOT_DIR = os.path.dirname(__file__)


def _find_model_path() -> str | None:
    candidates = glob.glob(os.path.join(_BOT_DIR, "model*.pkl"))
    if not candidates:
        return None
    return max(candidates, key=os.path.getmtime)


MODEL_PATH: str = _find_model_path() or os.path.join(_BOT_DIR, "model.pkl")

# Directions: (dr, dc, my_side, opponent_side)
_DIRS = [
    (-1, 0, "top", "bottom"),
    (0, 1, "right", "left"),
    (1, 0, "bottom", "top"),
    (0, -1, "left", "right"),
]

_POSITION_BONUS = {
    (0, 0): 1.0, (0, 2): 1.0, (2, 0): 1.0, (2, 2): 1.0,  # corners
    (0, 1): 0.5, (1, 0): 0.5, (1, 2): 0.5, (2, 1): 0.5,  # edges
    (1, 1): 0.0,                                            # center
}


# ── Model loading (once at service startup) ────────────────────────────────────

_model: tuple | None = None


def _load_model() -> None:
    global _model, MODEL_PATH
    path = _find_model_path()
    if path:
        MODEL_PATH = path
        try:
            with open(MODEL_PATH, "rb") as f:
                _model = pickle.load(f)
            print(f"[bot] Model loaded from {MODEL_PATH}")
        except Exception as exc:
            print(f"[bot] Failed to load model: {exc} — using greedy fallback")
            _model = None
    else:
        print(f"[bot] No model*.pkl found in {_BOT_DIR} — using greedy fallback")


_load_model()


# ── Helpers ────────────────────────────────────────────────────────────────────

def _count_captures(board: list, card: dict, row: int, col: int, owner_id: int) -> int:
    count = 0
    for dr, dc, my_side, opp_side in _DIRS:
        nr, nc = row + dr, col + dc
        if not (0 <= nr < 3 and 0 <= nc < 3):
            continue
        neighbor = board[nr][nc]
        if neighbor is None or neighbor["owner"] == owner_id:
            continue
        if card[my_side] > neighbor[opp_side]:
            count += 1
    return count


def _hand_key(state: dict, bot_player_id: int) -> str:
    return "player2_hand" if state.get("player2_id") == bot_player_id else "player1_hand"


# ── Feature extraction (91 features, bot's perspective only) ──────────────────

def _encode_features(
    state: dict, card: dict, row: int, col: int, bot_player_id: int
) -> "np.ndarray":
    feats: list[float] = []

    # Board: 9 cells × 7 features = 63
    for r in range(3):
        for c in range(3):
            cell = state["board"][r][c]
            if cell is None:
                feats.extend([1.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0])
            else:
                is_mine = 1.0 if cell["owner"] == bot_player_id else 0.0
                feats.extend([
                    0.0,
                    is_mine,
                    1.0 - is_mine,
                    cell["top"] / 10.0,
                    cell["right"] / 10.0,
                    cell["bottom"] / 10.0,
                    cell["left"] / 10.0,
                ])

    # My hand: 5 slots × 4 features = 20  (bot never reads opponent hand)
    hand = state.get(_hand_key(state, bot_player_id), [])
    for i in range(5):
        if i < len(hand):
            h = hand[i]
            feats.extend([h["top"] / 10.0, h["right"] / 10.0,
                          h["bottom"] / 10.0, h["left"] / 10.0])
        else:
            feats.extend([0.0, 0.0, 0.0, 0.0])


    # Move-specific: 8
    caps = _count_captures(state["board"], card, row, col, bot_player_id)
    feats.extend([
        card["top"] / 10.0,
        card["right"] / 10.0,
        card["bottom"] / 10.0,
        card["left"] / 10.0,
        row / 2.0,
        col / 2.0,
        caps / 4.0,
        _POSITION_BONUS.get((row, col), 0.0),
    ])

    return np.array(feats, dtype=np.float32)  # shape (91,)


# ── Neural network forward pass ────────────────────────────────────────────────

def _nn_forward(model: tuple, x: "np.ndarray") -> float:
    W1, b1, W2, b2, W3, b3 = model
    h1 = np.maximum(0.0, x @ W1 + b1)
    h2 = np.maximum(0.0, h1 @ W2 + b2)
    return np.tanh(h2 @ W3 + b3).item()


# ── Prediction strategies ──────────────────────────────────────────────────────

def get_valid_moves(state: dict, bot_player_id: int) -> list[dict]:
    hand = state.get(_hand_key(state, bot_player_id), [])
    moves = []
    for card in hand:
        for r in range(3):
            for c in range(3):
                if state["board"][r][c] is None:
                    moves.append({"card_id": card["card_id"], "row": r, "col": c})
    return moves


def random_move(state: dict, bot_player_id: int) -> dict | None:
    """Pick a random valid move."""
    moves = get_valid_moves(state, bot_player_id)
    return random.choice(moves) if moves else None


def _greedy_predict(state: dict, bot_player_id: int) -> dict | None:
    """Max captures + position bonus. No opponent hand needed."""
    moves = get_valid_moves(state, bot_player_id)
    if not moves:
        return None
    hand = {c["card_id"]: c for c in state.get(_hand_key(state, bot_player_id), [])}
    best_move, best_score = None, float("-inf")
    for move in moves:
        card = hand[move["card_id"]]
        caps = _count_captures(state["board"], card, move["row"], move["col"], bot_player_id)
        score = caps * 10.0 + _POSITION_BONUS.get((move["row"], move["col"]), 0.0)
        if score > best_score:
            best_score, best_move = score, move
    return best_move


def _nn_predict(state: dict, bot_player_id: int) -> dict | None:
    """Neural network inference — highest score move wins."""
    moves = get_valid_moves(state, bot_player_id)
    if not moves:
        return None
    hand = {c["card_id"]: c for c in state.get(_hand_key(state, bot_player_id), [])}
    best_move, best_score = None, float("-inf")
    for move in moves:
        card = hand[move["card_id"]]
        feats = _encode_features(state, card, move["row"], move["col"], bot_player_id)
        score = _nn_forward(_model, feats)
        if score > best_score:
            best_score, best_move = score, move
    return best_move


# ── Main entry point ───────────────────────────────────────────────────────────

def predict(state: dict, bot_player_id: int) -> dict | None:
    """
    Fallback chain:
      neural net → greedy heuristic → random move
    The service timeout is 2 s; all paths complete well within that.
    """
    try:
        if _model is not None:
            return _nn_predict(state, bot_player_id)
    except Exception as exc:
        print(f"[bot] nn_predict error: {exc} — falling back to greedy")

    try:
        return _greedy_predict(state, bot_player_id)
    except Exception as exc:
        print(f"[bot] greedy_predict error: {exc} — falling back to random")

    return random_move(state, bot_player_id)
