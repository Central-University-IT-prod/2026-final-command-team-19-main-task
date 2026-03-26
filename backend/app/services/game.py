"""
Core Triple Triad game engine.
Board is 3x3. Each card has top/right/bottom/left values (1-10).
On placement, adjacent opponent cards are captured if the new card's
touching side value > the opponent's opposite side value.
Chain captures (combo rule) are supported.
"""

from __future__ import annotations

import copy
import random

DIRECTIONS = {
    "top": (-1, 0, "top", "bottom"),
    "right": (0, 1, "right", "left"),
    "bottom": (1, 0, "bottom", "top"),
    "left": (0, -1, "left", "right"),
}


def make_empty_board() -> list[list[dict | None]]:
    return [[None, None, None] for _ in range(3)]


def make_cell(
    card_id: int, owner: int, top: int, right: int, bottom: int, left: int
) -> dict:
    return {
        "card_id": card_id,
        "owner": owner,
        "top": top,
        "right": right,
        "bottom": bottom,
        "left": left,
    }


def initial_game_state(
    player1_id: int,
    player2_id: int,
    player1_hand: list[dict],  # list of {card_id, top, right, bottom, left}
    player2_hand: list[dict],
) -> dict:
    return {
        "board": make_empty_board(),
        "player1_id": player1_id,
        "player2_id": player2_id,
        "player1_hand": player1_hand,
        "player2_hand": player2_hand,
        "player1_captured": 0,
        "player2_captured": 0,
        "current_turn": random.randint(1, 2),  # random first mover  # noqa: S311
        "move_number": 0,
        "finished": False,
        "result": None,
    }


def _captures(
    board: list[list], row: int, col: int, cell: dict, owner_id: int
) -> list[tuple[int, int]]:
    """Return list of (row, col) positions captured by placing cell at (row, col)."""
    captured = []
    for _direction, (dr, dc, my_side, opp_side) in DIRECTIONS.items():
        nr, nc = row + dr, col + dc
        if not (0 <= nr < 3 and 0 <= nc < 3):
            continue
        neighbor = board[nr][nc]
        if neighbor is None or neighbor["owner"] == owner_id:
            continue
        if cell[my_side] > neighbor[opp_side]:
            captured.append((nr, nc))
    return captured


def apply_move(
    state: dict,
    player_id: int,
    card_id: int,
    row: int,
    col: int,
    card_data: dict,  # {top, right, bottom, left}
    chain_capture: bool = True,
) -> tuple[dict, list[tuple[int, int]], str | None]:
    """
    Apply a move to the state (immutable — returns new state).
    Returns (new_state, captured_positions, error_message).
    """
    state = copy.deepcopy(state)

    # Validate coordinates
    if not (0 <= row < 3 and 0 <= col < 3):
        return state, [], "Invalid position"

    # Validate turn
    turn_player_id = (
        state["player1_id"] if state["current_turn"] == 1 else state["player2_id"]
    )
    if player_id != turn_player_id:
        return state, [], "Not your turn"

    # Validate cell is empty
    if state["board"][row][col] is not None:
        return state, [], "Cell is already occupied"

    # Validate card is in hand
    player_key = "player1_hand" if state["current_turn"] == 1 else "player2_hand"
    hand = state[player_key]
    card_in_hand = next((c for c in hand if c["card_id"] == card_id), None)
    if card_in_hand is None:
        return state, [], "Card not in hand"

    # Place card
    cell = make_cell(
        card_id,
        player_id,
        card_data["top"],
        card_data["right"],
        card_data["bottom"],
        card_data["left"],
    )
    state["board"][row][col] = cell

    # Remove from hand
    state[player_key] = [c for c in hand if c["card_id"] != card_id]

    # Capture
    all_captured = []
    frontier = [(row, col, cell)]
    while frontier:
        src_row, src_col, src_cell = frontier.pop()
        newly = _captures(state["board"], src_row, src_col, src_cell, player_id)
        for nr, nc in newly:
            if (nr, nc) not in all_captured:
                all_captured.append((nr, nc))
                state["board"][nr][nc]["owner"] = player_id
                if chain_capture:
                    frontier.append((nr, nc, state["board"][nr][nc]))

    # Update captured counts
    p1_cells = sum(
        1
        for r in range(3)
        for c in range(3)
        if state["board"][r][c] and state["board"][r][c]["owner"] == state["player1_id"]
    )
    p2_cells = sum(
        1
        for r in range(3)
        for c in range(3)
        if state["board"][r][c] and state["board"][r][c]["owner"] == state["player2_id"]
    )
    state["player1_captured"] = p1_cells
    state["player2_captured"] = p2_cells

    # Advance turn
    state["current_turn"] = 2 if state["current_turn"] == 1 else 1
    state["move_number"] += 1

    # Check if finished (9 cells filled)
    filled = sum(
        1 for r in range(3) for c in range(3) if state["board"][r][c] is not None
    )
    if filled == 9:
        state["finished"] = True
        if p1_cells > p2_cells:
            state["result"] = "player1_win"
        elif p2_cells > p1_cells:
            state["result"] = "player2_win"
        else:
            state["result"] = "draw"

    return state, all_captured, None


def compute_rating_delta(
    winner_rating: int,
    loser_rating: int,
    k_factor: float = 200.0,
    min_delta: int = -200,
    max_delta: int = 200,
) -> tuple[int, int]:
    """Simple Elo rating change with configurable K-factor and delta clamping."""
    expected_winner = 1 / (1 + 10 ** ((loser_rating - winner_rating) / 400))
    delta = round(k_factor * (1 - expected_winner))
    delta = max(min_delta, min(max_delta, delta))
    return delta, -delta  # loser delta is always -winner_delta; sum is always zero


def bot_first_move(state: dict) -> dict:
    """If it's the bot's (player2) turn at game start, apply one move immediately.
    Returns the updated state (unchanged if it's player1's turn)."""
    if state["current_turn"] != 2:
        return state
    action = bot_move(state)
    if not action:
        return state
    bc_id, br, bc_col = action
    hand_card = next((c for c in state["player2_hand"] if c["card_id"] == bc_id), None)
    if not hand_card:
        return state
    bc_data = {k: hand_card[k] for k in ("top", "right", "bottom", "left")}
    new_state, _, _ = apply_move(state, state["player2_id"], bc_id, br, bc_col, bc_data)
    return new_state


def bot_move(state: dict) -> tuple[int, int, int] | None:
    """
    Simple greedy bot: pick the move that maximises captures.
    Returns (card_id, row, col) or None if no move possible.
    """
    bot_player_id = state["player2_id"]
    hand = state["player2_hand"]
    if not hand:
        return None

    best_score = -1
    best_move = None

    for card in hand:
        for r in range(3):
            for c in range(3):
                if state["board"][r][c] is not None:
                    continue
                cell = make_cell(
                    card["card_id"],
                    bot_player_id,
                    card["top"],
                    card["right"],
                    card["bottom"],
                    card["left"],
                )
                caps = _captures(state["board"], r, c, cell, bot_player_id)
                if len(caps) > best_score:
                    best_score = len(caps)
                    best_move = (card["card_id"], r, c, card)

    if best_move is None:
        return None
    return best_move[0], best_move[1], best_move[2]


def best_player_move(state: dict, player_id: int) -> tuple[int, int, int] | None:
    """
    Greedy hint: pick the move for player_id that maximises captures.
    Works for any player (player1 or player2).
    Returns (card_id, row, col) or None if no move possible.
    """
    if player_id == state["player1_id"]:
        hand = state["player1_hand"]
    elif player_id == state["player2_id"]:
        hand = state["player2_hand"]
    else:
        return None

    if not hand:
        return None

    best_score = -1
    best_move = None

    for card in hand:
        for r in range(3):
            for c in range(3):
                if state["board"][r][c] is not None:
                    continue
                cell = make_cell(
                    card["card_id"],
                    player_id,
                    card["top"],
                    card["right"],
                    card["bottom"],
                    card["left"],
                )
                caps = _captures(state["board"], r, c, cell, player_id)
                if len(caps) > best_score:
                    best_score = len(caps)
                    best_move = (card["card_id"], r, c)

    return best_move
