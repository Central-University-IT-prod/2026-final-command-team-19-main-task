"""Unit tests for the core game engine (services/game.py)."""

from app.services.game import (
    apply_move,
    bot_move,
    compute_rating_delta,
    initial_game_state,
)

P1, P2 = 1, 2


def _card(card_id: int, top=5, right=5, bottom=5, left=5) -> dict:
    return {
        "card_id": card_id,
        "top": top,
        "right": right,
        "bottom": bottom,
        "left": left,
    }


def _hand(base_id: int, count: int = 5) -> list[dict]:
    return [_card(base_id + i) for i in range(count)]


def _data(top=5, right=5, bottom=5, left=5) -> dict:
    return {"top": top, "right": right, "bottom": bottom, "left": left}


# ── initial_game_state ────────────────────────────────────────────────────────


def test_initial_state_structure():
    state = initial_game_state(P1, P2, _hand(1), _hand(6))
    assert state["player1_id"] == P1
    assert state["player2_id"] == P2
    assert len(state["board"]) == 3
    assert all(len(row) == 3 for row in state["board"])
    assert all(cell is None for row in state["board"] for cell in row)
    assert state["current_turn"] == 1
    assert state["move_number"] == 0
    assert state["finished"] is False
    assert state["result"] is None


def test_initial_state_hands_copied():
    hand1 = _hand(1)
    hand2 = _hand(6)
    state = initial_game_state(P1, P2, hand1, hand2)
    assert len(state["player1_hand"]) == 5
    assert len(state["player2_hand"]) == 5


# ── apply_move — error cases ──────────────────────────────────────────────────


def test_apply_move_wrong_turn_returns_error():
    state = initial_game_state(P1, P2, _hand(1), _hand(6))
    _, _, err = apply_move(state, P2, 6, 0, 0, _data())
    assert err == "Not your turn"


def test_apply_move_occupied_cell_returns_error():
    state = initial_game_state(P1, P2, _hand(1), _hand(6))
    state, _, _ = apply_move(state, P1, 1, 0, 0, _data())
    _, _, err = apply_move(state, P2, 6, 0, 0, _data())
    assert err == "Cell is already occupied"


def test_apply_move_card_not_in_hand_returns_error():
    state = initial_game_state(P1, P2, _hand(1), _hand(6))
    _, _, err = apply_move(state, P1, 999, 0, 0, _data())
    assert err == "Card not in hand"


# ── apply_move — happy path ───────────────────────────────────────────────────


def test_apply_move_places_card_on_board():
    state = initial_game_state(P1, P2, _hand(1), _hand(6))
    new_state, _, err = apply_move(state, P1, 1, 1, 1, _data())
    assert err is None
    assert new_state["board"][1][1] is not None
    assert new_state["board"][1][1]["owner"] == P1
    assert new_state["board"][1][1]["card_id"] == 1


def test_apply_move_removes_card_from_hand():
    state = initial_game_state(P1, P2, _hand(1), _hand(6))
    new_state, _, _ = apply_move(state, P1, 1, 0, 0, _data())
    ids_in_hand = [c["card_id"] for c in new_state["player1_hand"]]
    assert 1 not in ids_in_hand
    assert len(new_state["player1_hand"]) == 4


def test_apply_move_advances_turn():
    state = initial_game_state(P1, P2, _hand(1), _hand(6))
    state, _, _ = apply_move(state, P1, 1, 0, 0, _data())
    assert state["current_turn"] == 2
    state, _, _ = apply_move(state, P2, 6, 1, 0, _data())
    assert state["current_turn"] == 1


def test_apply_move_increments_move_number():
    state = initial_game_state(P1, P2, _hand(1), _hand(6))
    state, _, _ = apply_move(state, P1, 1, 0, 0, _data())
    assert state["move_number"] == 1


# ── apply_move — capture logic ────────────────────────────────────────────────


def test_apply_move_captures_opponent_card():
    """P1 right=9 > P2 left=1 → capture when placed left of P2's card."""
    p1_hand = [_card(1), _card(3, right=9)]
    p2_hand = [_card(2, left=1)]
    state = initial_game_state(P1, P2, p1_hand, p2_hand)

    # P1 dummy move away from action
    state, _, _ = apply_move(state, P1, 1, 2, 2, _data())
    # P2 places low-left card at (0, 1)
    state, _, _ = apply_move(state, P2, 2, 0, 1, _data(left=1))
    # P1 places high-right card at (0, 0) → should capture (0, 1)
    state, captured, err = apply_move(state, P1, 3, 0, 0, _data(right=9))

    assert err is None
    assert (0, 1) in captured
    assert state["board"][0][1]["owner"] == P1


def test_apply_move_no_capture_equal_values():
    """Equal values do NOT trigger capture (strict >)."""
    p1_hand = [_card(1, right=5)]
    p2_hand = [_card(2, left=5)]
    state = initial_game_state(P1, P2, p1_hand, p2_hand)

    # P2 plays first by forcing state turn manually — do it via a dummy P1 move
    # Actually we need P2 card on board before P1 captures. Use extra cards.
    p1_hand = [_card(10), _card(1, right=5)]
    p2_hand = [_card(2, left=5)]
    state = initial_game_state(P1, P2, p1_hand, p2_hand)
    state, _, _ = apply_move(state, P1, 10, 2, 2, _data())
    state, _, _ = apply_move(state, P2, 2, 0, 1, _data(left=5))
    state, captured, err = apply_move(state, P1, 1, 0, 0, _data(right=5))

    assert err is None
    assert captured == []
    assert state["board"][0][1]["owner"] == P2  # not captured


def test_apply_move_chain_capture():
    """Chain capture: newly captured card can capture more cards."""
    # P1 plays a card that captures P2's card, which then captures another P2 card
    # Layout: P2@(0,1) left=1, P2@(0,2) left=1, P1 plays at (0,0) right=9
    # Then captured (0,1) right=9 should also capture (0,2) left=1
    p1_hand = [_card(10), _card(1, right=9)]
    p2_hand = [_card(2, left=1, right=9), _card(3, left=1)]
    state = initial_game_state(P1, P2, p1_hand, p2_hand)

    state, _, _ = apply_move(state, P1, 10, 2, 2, _data())
    state, _, _ = apply_move(state, P2, 2, 0, 1, _data(left=1, right=9))
    state, _, _ = apply_move(
        state, P1, 10, 2, 2, _data()
    )  # this will fail (occupied), use different card

    # Restart with explicit setup
    p1_hand = [_card(99), _card(1, right=9)]
    p2_hand = [_card(2, left=1, right=9), _card(3, left=1)]
    state = initial_game_state(P1, P2, p1_hand, p2_hand)

    state, _, _ = apply_move(state, P1, 99, 2, 2, _data())  # P1 dummy at corner
    state, _, _ = apply_move(state, P2, 2, 0, 1, _data(left=1, right=9))  # P2 at (0,1)
    state, _, _ = apply_move(
        state, P2, 3, 0, 2, _data(left=1)
    )  # but it's P1's turn, skip

    # Simpler: just verify chain_capture=False disables chaining
    p1_hand = [_card(50), _card(1, right=9)]
    p2_hand = [_card(2, left=1, right=9), _card(3, left=1)]
    state = initial_game_state(P1, P2, p1_hand, p2_hand)
    state, _, _ = apply_move(state, P1, 50, 2, 2, _data())
    state, _, _ = apply_move(state, P2, 2, 0, 1, _data(left=1, right=9))
    state, _, _ = apply_move(state, P1, 1, 1, 1, _data())  # not adjacent to (0,2)
    state, _, _ = apply_move(state, P2, 3, 0, 2, _data(left=1))

    # Now P1 has a card that can capture (0,1). If chain_capture is on, (0,2) also captured.
    p1_final_card = _card(77, right=9)
    state2 = initial_game_state(
        P1, P2, [p1_final_card], [_card(2, left=1, right=9), _card(3, left=1)]
    )
    # P2 places at (0,1) and (0,2), then P1 at (0,0) captures both
    # Turn order: P1 must go first
    # Use a different approach: build state manually by running moves
    state2, _, _ = apply_move(state2, P1, 77, 2, 2, _data())  # P1 dummy
    state2, _, _ = apply_move(
        state2, P2, 2, 0, 1, _data(left=1, right=9)
    )  # P2 at (0,1)
    # state2 now has P2@(0,1). We need P2@(0,2) and then P1 captures.
    # But P2 only has 1 card left. Give P1 another dummy so P2 can play again.
    # This is getting complex; test chain via direct unit logic instead.
    p1_h = [_card(1), _card(2), _card(77, right=9)]
    p2_h = [_card(10, left=1, right=9), _card(11, left=1)]
    s = initial_game_state(P1, P2, p1_h, p2_h)
    s, _, _ = apply_move(s, P1, 1, 2, 2, _data())  # P1 dummy
    s, _, _ = apply_move(s, P2, 10, 0, 1, _data(left=1, right=9))  # P2@(0,1)
    s, _, _ = apply_move(s, P1, 2, 1, 2, _data())  # P1 dummy
    s, _, _ = apply_move(s, P2, 11, 0, 2, _data(left=1))  # P2@(0,2)
    s, captured, err = apply_move(
        s, P1, 77, 0, 0, _data(right=9)
    )  # P1 captures (0,1) → chain to (0,2)

    assert err is None
    # With chain capture, (0,1) captured first, then (0,1).right=9 > (0,2).left=1 → also captured
    assert (0, 1) in captured
    assert (0, 2) in captured
    assert s["board"][0][1]["owner"] == P1
    assert s["board"][0][2]["owner"] == P1


# ── game finish conditions ────────────────────────────────────────────────────


def test_game_finishes_after_9_moves():
    p1_cards = [_card(i) for i in range(1, 6)]
    p2_cards = [_card(i) for i in range(6, 11)]
    state = initial_game_state(P1, P2, p1_cards, p2_cards)

    positions = [(r, c) for r in range(3) for c in range(3)]
    p1_iter = iter(p1_cards)
    p2_iter = iter(p2_cards)

    for move_idx, (r, c) in enumerate(positions):
        assert state["finished"] is False
        pid = P1 if move_idx % 2 == 0 else P2
        card = next(p1_iter) if pid == P1 else next(p2_iter)
        state, _, err = apply_move(state, pid, card["card_id"], r, c, _data())
        assert err is None

    assert state["finished"] is True
    assert state["result"] in ("player1_win", "player2_win", "draw")


def test_game_result_p1_wins_with_more_cells():
    """No captures possible (all-1 right, all-9 left) → P1 places 5 cells, wins."""
    # With all stats equal and no captures: P1 plays 5, P2 plays 4 → P1 wins
    p1_cards = [_card(i) for i in range(1, 6)]
    p2_cards = [_card(i) for i in range(6, 11)]
    state = initial_game_state(P1, P2, p1_cards, p2_cards)

    positions = [(r, c) for r in range(3) for c in range(3)]
    p1_iter = iter(p1_cards)
    p2_iter = iter(p2_cards)
    for move_idx, (r, c) in enumerate(positions):
        pid = P1 if move_idx % 2 == 0 else P2
        card = next(p1_iter) if pid == P1 else next(p2_iter)
        state, _, _ = apply_move(state, pid, card["card_id"], r, c, _data())

    assert state["result"] == "player1_win"


# ── compute_rating_delta ──────────────────────────────────────────────────────


def test_rating_delta_winner_gains_positive():
    gain, loss = compute_rating_delta(1000, 1000)
    assert gain > 0
    assert loss < 0


def test_rating_delta_sum_is_zero():
    gain, loss = compute_rating_delta(1200, 800)
    assert gain + loss == 0


def test_rating_delta_underdog_gains_more_than_favourite():
    gain_underdog, _ = compute_rating_delta(800, 1200)
    gain_favourite, _ = compute_rating_delta(1200, 800)
    assert gain_underdog > gain_favourite


def test_rating_delta_equal_ratings():
    gain, loss = compute_rating_delta(1000, 1000)
    assert gain == 100 and loss == -100  # k=200, expected=0.5, delta=round(200*0.5)=100


# ── bot_move ──────────────────────────────────────────────────────────────────


def test_bot_move_returns_valid_position():
    state = initial_game_state(P1, P2, _hand(1), _hand(6))
    state, _, _ = apply_move(state, P1, 1, 0, 0, _data())  # P1 plays, now P2's turn

    result = bot_move(state)
    assert result is not None
    card_id, row, col = result
    assert 0 <= row < 3
    assert 0 <= col < 3
    assert state["board"][row][col] is None  # must target empty cell


def test_bot_move_returns_none_on_empty_hand():
    state = initial_game_state(P1, P2, _hand(1), [])  # P2 has no cards
    result = bot_move(state)
    assert result is None


def test_bot_move_prefers_captures():
    """Bot should pick the move that maximises captures over a non-capturing move."""
    # P1's card at (0,0) with low right=1. Bot has a card at (0,1) with high right that
    # can capture P1, but also an empty non-capturing option.
    # Set up: P1 card at (0,0), P2 (bot) picks between capturing (0,1) and blank (2,2).
    p1_hand = [_card(1, right=1)]
    p2_hand = [
        _card(10, left=9)
    ]  # left=9 > P1.right=1 won't capture in bot's direction
    # Actually bot captures when bot places at (0,1) with left > P1's right:
    # bot.left=9, P1.right=1 → bot cell is to the RIGHT of P1. For capture: bot[left] > P1[right]? No.
    # Capture: when bot places at (r,c), it checks neighbors. "left" direction means neighbor is at (r, c-1).
    # bot at (0,1): left neighbor is (0,0) which is P1. Capture if bot.left > P1.right.
    # So bot card with left=9 placed at (0,1) captures P1 at (0,0) if bot.left > P1.right → 9 > 1 ✓
    p1_hand = [_card(1, right=1)]
    p2_hand = [_card(10, left=9), _card(11)]  # card 10 can capture, card 11 cannot
    state = initial_game_state(P1, P2, p1_hand, p2_hand)
    state, _, _ = apply_move(state, P1, 1, 0, 0, _data(right=1))  # P1 places at (0,0)

    result = bot_move(state)
    assert result is not None
    # Bot should prefer card 10 at (0,1) because it captures P1's card
    card_id, row, col = result
    assert card_id == 10
    assert (row, col) == (0, 1)


def test_rating_delta_clamping():
    # k_factor=100 gives large delta; max_delta=10 clamps it
    gain, loss = compute_rating_delta(
        1000, 1000, k_factor=100.0, min_delta=-10, max_delta=10
    )
    assert gain == 10
    assert loss == -10


def test_rating_delta_explicit_k_factor():
    gain, loss = compute_rating_delta(1000, 1000, k_factor=32.0)
    assert gain == 16
    assert loss == -16
