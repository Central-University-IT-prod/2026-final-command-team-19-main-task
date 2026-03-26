"""Tests for /api/v1/match/* endpoints."""

# party_rk range 50001–50099 reserved for this module
BASE_RK = 50000


async def _login(client, rk: int) -> dict:
    resp = await client.post("/api/v1/auth/login", json={"party_rk": rk})
    assert resp.status_code == 200
    return {"Authorization": f"Bearer {resp.json()['access_token']}"}


async def _card_ids(client) -> list[int]:
    resp = await client.get("/api/v1/cards/")
    return [c["id"] for c in resp.json()]


async def _create_deck(client, headers: dict) -> int:
    collection_resp = await client.get("/api/v1/cards/collection", headers=headers)
    assert collection_resp.status_code == 200
    ids = [item["card"]["id"] for item in collection_resp.json()[:5]]
    resp = await client.post(
        "/api/v1/cards/decks",
        json={"name": "Match Deck", "card_ids": ids},
        headers=headers,
    )
    assert resp.status_code == 201
    return resp.json()["id"]


async def _play_bot_match_to_finish(client, headers, match_id, initial_data) -> dict:
    """Keep making P1 moves until the match is finished."""
    data = initial_data
    max_moves = 9
    for _ in range(max_moves):
        if data["status"] != "in_progress":
            break
        gs = data["game_state"]
        hand = gs.get("player1_hand", [])
        if not hand:
            break
        card_id = hand[0]["card_id"]
        board = gs["board"]
        # first empty cell
        pos = next(
            ((r, c) for r in range(3) for c in range(3) if board[r][c] is None),
            None,
        )
        if pos is None:
            break
        resp = await client.post(
            f"/api/v1/match/{match_id}/move",
            json={"card_id": card_id, "row": pos[0], "col": pos[1]},
            headers=headers,
        )
        assert resp.status_code == 200
        data = resp.json()
    return data


# ── POST /api/v1/match/ ───────────────────────────────────────────────────────


async def test_create_bot_match(client):
    headers = await _login(client, BASE_RK + 1)
    deck_id = await _create_deck(client, headers)

    resp = await client.post(
        "/api/v1/match/",
        json={"deck_id": deck_id, "vs_bot": True},
        headers=headers,
    )
    assert resp.status_code == 201
    data = resp.json()
    assert data["is_bot_match"] is True
    assert data["status"] == "in_progress"
    assert data["player1_id"] is not None
    assert data["player2_id"] is not None


async def test_create_pvp_match_starts_in_waiting(client):
    headers = await _login(client, BASE_RK + 2)
    deck_id = await _create_deck(client, headers)

    resp = await client.post(
        "/api/v1/match/",
        json={"deck_id": deck_id, "vs_bot": False},
        headers=headers,
    )
    assert resp.status_code == 201
    data = resp.json()
    assert data["is_bot_match"] is False
    assert data["status"] == "waiting"


async def test_create_match_invalid_deck_returns_400(client):
    headers = await _login(client, BASE_RK + 3)

    resp = await client.post(
        "/api/v1/match/",
        json={"deck_id": 999999, "vs_bot": True},
        headers=headers,
    )
    assert resp.status_code == 400


async def test_create_match_unauthenticated(client):
    resp = await client.post("/api/v1/match/", json={"deck_id": 1, "vs_bot": True})
    assert resp.status_code == 403


async def test_bot_match_game_state_has_both_hands(client):
    headers = await _login(client, BASE_RK + 4)
    deck_id = await _create_deck(client, headers)

    resp = await client.post(
        "/api/v1/match/",
        json={"deck_id": deck_id, "vs_bot": True},
        headers=headers,
    )
    gs = resp.json()["game_state"]
    assert len(gs["player1_hand"]) == 5
    assert len(gs["player2_hand"]) == 5


# ── GET /api/v1/match/{match_id} ─────────────────────────────────────────────


async def test_get_match_by_id(client):
    headers = await _login(client, BASE_RK + 5)
    deck_id = await _create_deck(client, headers)
    create_resp = await client.post(
        "/api/v1/match/",
        json={"deck_id": deck_id, "vs_bot": True},
        headers=headers,
    )
    match_id = create_resp.json()["id"]

    resp = await client.get(f"/api/v1/match/{match_id}")
    assert resp.status_code == 200
    assert resp.json()["id"] == match_id


async def test_get_match_not_found(client):
    resp = await client.get("/api/v1/match/999999")
    assert resp.status_code == 404


async def test_get_match_is_public(client):
    """No auth required to view a match."""
    headers = await _login(client, BASE_RK + 6)
    deck_id = await _create_deck(client, headers)
    create_resp = await client.post(
        "/api/v1/match/",
        json={"deck_id": deck_id, "vs_bot": True},
        headers=headers,
    )
    match_id = create_resp.json()["id"]

    resp = await client.get(f"/api/v1/match/{match_id}")
    assert resp.status_code == 200


# ── POST /api/v1/match/{match_id}/move ───────────────────────────────────────


async def test_make_move_updates_board(client):
    headers = await _login(client, BASE_RK + 7)
    deck_id = await _create_deck(client, headers)
    create_resp = await client.post(
        "/api/v1/match/",
        json={"deck_id": deck_id, "vs_bot": True},
        headers=headers,
    )
    match = create_resp.json()
    match_id = match["id"]
    card_id = match["game_state"]["player1_hand"][0]["card_id"]

    resp = await client.post(
        f"/api/v1/match/{match_id}/move",
        json={"card_id": card_id, "row": 0, "col": 0},
        headers=headers,
    )
    assert resp.status_code == 200
    board = resp.json()["game_state"]["board"]
    filled = sum(1 for r in board for cell in r if cell is not None)
    assert filled >= 1  # P1's card placed; bot may have also responded


async def test_make_move_removes_card_from_hand(client):
    headers = await _login(client, BASE_RK + 8)
    deck_id = await _create_deck(client, headers)
    create_resp = await client.post(
        "/api/v1/match/",
        json={"deck_id": deck_id, "vs_bot": True},
        headers=headers,
    )
    match = create_resp.json()
    match_id = match["id"]
    card_id = match["game_state"]["player1_hand"][0]["card_id"]

    resp = await client.post(
        f"/api/v1/match/{match_id}/move",
        json={"card_id": card_id, "row": 1, "col": 1},
        headers=headers,
    )
    hand_after = resp.json()["game_state"]["player1_hand"]
    remaining_ids = [c["card_id"] for c in hand_after]
    assert card_id not in remaining_ids


async def test_make_move_card_not_in_db_returns_404(client):
    headers = await _login(client, BASE_RK + 9)
    deck_id = await _create_deck(client, headers)
    create_resp = await client.post(
        "/api/v1/match/",
        json={"deck_id": deck_id, "vs_bot": True},
        headers=headers,
    )
    match_id = create_resp.json()["id"]

    resp = await client.post(
        f"/api/v1/match/{match_id}/move",
        json={"card_id": 999999, "row": 0, "col": 0},
        headers=headers,
    )
    assert resp.status_code == 404


async def test_make_move_occupied_cell_returns_400(client):
    headers = await _login(client, BASE_RK + 10)
    deck_id = await _create_deck(client, headers)
    create_resp = await client.post(
        "/api/v1/match/",
        json={"deck_id": deck_id, "vs_bot": True},
        headers=headers,
    )
    match = create_resp.json()
    match_id = match["id"]

    hand = match["game_state"]["player1_hand"]
    card1_id = hand[0]["card_id"]

    # First move at (0, 0)
    resp1 = await client.post(
        f"/api/v1/match/{match_id}/move",
        json={"card_id": card1_id, "row": 0, "col": 0},
        headers=headers,
    )
    assert resp1.status_code == 200

    # Second move — use the next card in hand, target the same cell
    hand_after = resp1.json()["game_state"]["player1_hand"]
    if not hand_after:
        return  # game already finished in 1 move (unlikely but skip)
    card2_id = hand_after[0]["card_id"]

    resp2 = await client.post(
        f"/api/v1/match/{match_id}/move",
        json={"card_id": card2_id, "row": 0, "col": 0},
        headers=headers,
    )
    assert resp2.status_code == 400


async def test_make_move_on_finished_match_returns_400(client):
    headers = await _login(client, BASE_RK + 11)
    deck_id = await _create_deck(client, headers)
    create_resp = await client.post(
        "/api/v1/match/",
        json={"deck_id": deck_id, "vs_bot": True},
        headers=headers,
    )
    match_id = create_resp.json()["id"]
    final = await _play_bot_match_to_finish(
        client, headers, match_id, create_resp.json()
    )

    assert final["status"] == "finished"

    # Try one more move after finish
    resp = await client.post(
        f"/api/v1/match/{match_id}/move",
        json={"card_id": 1, "row": 0, "col": 0},
        headers=headers,
    )
    assert resp.status_code == 400


async def test_finished_bot_match_has_result(client):
    headers = await _login(client, BASE_RK + 12)
    deck_id = await _create_deck(client, headers)
    create_resp = await client.post(
        "/api/v1/match/",
        json={"deck_id": deck_id, "vs_bot": True},
        headers=headers,
    )
    match_id = create_resp.json()["id"]
    final = await _play_bot_match_to_finish(
        client, headers, match_id, create_resp.json()
    )

    assert final["status"] == "finished"
    assert final["result"] in ("player1_win", "player2_win", "draw")
    assert final["finished_at"] is not None


async def test_bot_match_win_awards_currency(client):
    """Winning a bot match should increase player's currency."""
    headers = await _login(client, BASE_RK + 14)
    deck_id = await _create_deck(client, headers)

    # Get initial currency
    profile_resp = await client.get("/api/v1/profile/", headers=headers)
    initial_currency = profile_resp.json()["currency"]

    create_resp = await client.post(
        "/api/v1/match/",
        json={"deck_id": deck_id, "vs_bot": True},
        headers=headers,
    )
    match_id = create_resp.json()["id"]
    final = await _play_bot_match_to_finish(
        client, headers, match_id, create_resp.json()
    )

    assert final["status"] == "finished"

    # Check currency after match
    profile_resp = await client.get("/api/v1/profile/", headers=headers)
    new_currency = profile_resp.json()["currency"]

    if final["result"] == "player1_win":
        assert new_currency > initial_currency, "Currency should increase after bot win"
    else:
        assert new_currency == initial_currency, (
            "Currency should not change on loss/draw"
        )


async def test_make_move_unauthenticated(client):
    headers = await _login(client, BASE_RK + 13)
    deck_id = await _create_deck(client, headers)
    create_resp = await client.post(
        "/api/v1/match/",
        json={"deck_id": deck_id, "vs_bot": True},
        headers=headers,
    )
    match_id = create_resp.json()["id"]

    resp = await client.post(
        f"/api/v1/match/{match_id}/move",
        json={"card_id": 1, "row": 0, "col": 0},
    )
    assert resp.status_code == 403
