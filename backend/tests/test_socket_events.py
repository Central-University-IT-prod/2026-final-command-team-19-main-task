"""
Level-2 socket tests: call event handlers directly, mock sio.emit / sio.enter_room.

No live server needed — all I/O goes through:
  • the SQLite test DB  (same file as REST tests)
  • AsyncMock patches on the socketio.AsyncServer instance
  • fakeredis for Valkey session/state store

State is flushed before every test via the autouse `mock_valkey` fixture in conftest.
"""

from unittest.mock import AsyncMock, patch

import pytest

from app.services import session_store as ss
from app.services.auth import create_access_token
from app.socket.events import (
    _disconnect_timers,
    accept_friend_challenge,
    cancel_friend_challenge,
    cancel_search,
    connect,
    decline_friend_challenge,
    disconnect,
    list_friend_challenges,
    make_move,
    request_state,
    search_match,
    send_friend_challenge,
    surrender,
)

BASE_RK = 60000


# ── Shared fixtures ───────────────────────────────────────────────────────────


@pytest.fixture(autouse=True)
def clean_timers():
    """Clear process-local timer dicts before and after every test."""

    def _clear():
        for t in list(_disconnect_timers.values()):
            t.cancel()
        _disconnect_timers.clear()

    _clear()
    yield
    _clear()


async def _login(client, rk: int):
    """Login via REST → player committed to test DB. Returns (player_id, token)."""
    resp = await client.post("/api/v1/auth/login", json={"party_rk": rk})
    assert resp.status_code == 200
    data = resp.json()
    return data["player"]["id"], data["access_token"]


def _auth_environ(token: str) -> dict:
    return {"QUERY_STRING": f"token={token}"}


# ── connect ───────────────────────────────────────────────────────────────────


async def test_connect_rejects_missing_token():
    result = await connect("sid_no_auth", {}, auth=None)
    assert result is False


async def test_connect_rejects_invalid_token():
    result = await connect("sid_bad", {}, auth={"token": "not.a.jwt"})
    assert result is False


async def test_connect_rejects_unknown_party_rk():
    """Valid JWT but party_rk doesn't exist in DB."""
    token = create_access_token(999999999)
    result = await connect("sid_ghost", {}, auth={"token": token})
    assert result is False


async def test_connect_accepts_valid_token_via_auth(client):
    player_id, token = await _login(client, BASE_RK + 1)
    result = await connect("sid_a", {}, auth={"token": token})
    assert result is None  # None = accepted by socket.io
    assert await ss.get_player_id("sid_a") == player_id


async def test_connect_accepts_token_via_query_string(client):
    player_id, token = await _login(client, BASE_RK + 2)
    result = await connect("sid_b", _auth_environ(token), auth=None)
    assert result is None
    assert await ss.get_player_id("sid_b") == player_id


async def test_connect_multiple_sids_same_player(client):
    """Same player can connect from two tabs."""
    player_id, token = await _login(client, BASE_RK + 3)
    await connect("sid_tab1", {}, auth={"token": token})
    await connect("sid_tab2", {}, auth={"token": token})
    assert await ss.get_player_id("sid_tab1") == player_id
    assert await ss.get_player_id("sid_tab2") == player_id


# ── disconnect ────────────────────────────────────────────────────────────────


async def test_disconnect_removes_sid_from_map(client):
    player_id, token = await _login(client, BASE_RK + 10)
    await connect("sid_dc", {}, auth={"token": token})
    assert await ss.get_player_id("sid_dc") is not None

    with patch("app.socket.events.sio.emit", new_callable=AsyncMock):
        await disconnect("sid_dc")

    assert await ss.get_player_id("sid_dc") is None


async def test_disconnect_removes_from_matchmaking_queue(client):
    player_id, _ = await _login(client, BASE_RK + 11)
    await ss.register_sid("sid_q", player_id)
    await ss.mm_enqueue({"sid": "sid_q", "player_id": player_id, "rating": 1000})

    with patch("app.socket.events.sio.emit", new_callable=AsyncMock):
        await disconnect("sid_q")

    assert not await ss.mm_is_queued(player_id)


async def test_disconnect_dequeues_from_matchmaking(client):
    """disconnect() removes the player from the matchmaking sorted-set queue."""
    player_id, _ = await _login(client, BASE_RK + 12)
    await ss.register_sid("sid_timer", player_id)
    await ss.mm_enqueue({"sid": "sid_timer", "player_id": player_id, "rating": 1000})

    assert await ss.mm_is_queued(player_id)

    with patch("app.socket.events.sio.emit", new_callable=AsyncMock):
        await disconnect("sid_timer")

    assert not await ss.mm_is_queued(player_id)


async def test_disconnect_marks_match_abandoned(client):
    player_id, token = await _login(client, BASE_RK + 13)

    headers = {"Authorization": f"Bearer {token}"}
    decks = (await client.get("/api/v1/cards/decks/my", headers=headers)).json()
    deck_id = decks[0]["id"]
    match_resp = await client.post(
        "/api/v1/match/", json={"deck_id": deck_id, "vs_bot": True}, headers=headers
    )
    match_id = match_resp.json()["id"]

    await ss.register_sid("sid_aban", player_id)
    await ss.set_sid_match("sid_aban", match_id)
    await ss.add_to_match_room(match_id, "sid_aban")
    await ss.set_player_match(player_id, match_id)

    with (
        patch("app.socket.events.sio.emit", new_callable=AsyncMock),
        patch("app.socket.events.asyncio.sleep", new_callable=AsyncMock),
    ):
        await disconnect("sid_aban")
        # Await the grace-period task directly so it completes before assertion
        timer_task = _disconnect_timers.get(player_id)
        if timer_task:
            await timer_task

    match_check = await client.get(f"/api/v1/match/{match_id}")
    assert match_check.json()["status"] == "abandoned"


# ── search_match ──────────────────────────────────────────────────────────────


async def test_search_match_unauthenticated_emits_error():
    with patch("app.socket.events.sio.emit", new_callable=AsyncMock) as mock_emit:
        await search_match("sid_unauth", {})
    assert mock_emit.call_args[0][0] == "error"


async def test_search_match_unknown_player_emits_error():
    """sid is in session store but points to a nonexistent player_id."""
    await ss.register_sid("sid_ghost", 999999999)
    with patch("app.socket.events.sio.emit", new_callable=AsyncMock) as mock_emit:
        await search_match("sid_ghost", {})
    assert mock_emit.call_args[0][0] == "error"


async def test_search_match_queues_when_no_opponent(client):
    """First player in empty queue → receives 'searching' and is added to queue."""
    player_id, _ = await _login(client, BASE_RK + 21)
    await ss.register_sid("sid_q1", player_id)

    emitted_events: list[str] = []

    async def capture(event, data=None, to=None, room=None, **kw):
        emitted_events.append(event)

    with patch("app.socket.events.sio.emit", side_effect=capture):
        await search_match("sid_q1", {})

    assert await ss.mm_is_queued(player_id)
    assert "searching" in emitted_events


async def test_search_match_pairs_two_players(client, mock_valkey):
    """Second player triggers immediate pairing — both receive match_found."""
    p1_id, _ = await _login(client, BASE_RK + 22)
    p2_id, _ = await _login(client, BASE_RK + 23)

    await ss.register_sid("sid_p1", p1_id)
    await ss.register_sid("sid_p2", p2_id)

    emitted: list[tuple] = []

    async def capture(event, data=None, to=None, room=None, **kw):
        emitted.append((event, to or room))

    with (
        patch("app.socket.events.sio.emit", side_effect=capture),
        patch("app.socket.events.sio.enter_room", new_callable=AsyncMock),
    ):
        await search_match("sid_p1", {})  # queues P1
        await search_match("sid_p2", {})  # pairs immediately (instant match)

    match_found_targets = {
        target for event, target in emitted if event == "match_found"
    }
    assert "sid_p1" in match_found_targets
    assert "sid_p2" in match_found_targets
    # Both players should be removed from queue after pairing
    assert not await ss.mm_is_queued(p1_id)
    assert not await ss.mm_is_queued(p2_id)


# ── cancel_search ─────────────────────────────────────────────────────────────


async def test_cancel_search_removes_from_queue(client):
    player_id, _ = await _login(client, BASE_RK + 30)
    await ss.register_sid("sid_cs", player_id)
    await ss.mm_enqueue({"sid": "sid_cs", "player_id": player_id, "rating": 1000})

    await cancel_search("sid_cs", {})

    assert not await ss.mm_is_queued(player_id)


async def test_cancel_search_dequeues_player(client):
    """cancel_search removes the player from the sorted-set matchmaking queue."""
    player_id, _ = await _login(client, BASE_RK + 31)
    await ss.register_sid("sid_ct", player_id)
    await ss.mm_enqueue({"sid": "sid_ct", "player_id": player_id, "rating": 1200})

    assert await ss.mm_is_queued(player_id)
    await cancel_search("sid_ct", {})
    assert not await ss.mm_is_queued(player_id)


# ── make_move ─────────────────────────────────────────────────────────────────


async def _setup_bot_match(client, rk: int) -> tuple[int, str, int, dict]:
    """Create player + bot match. Returns (player_id, token, match_id, game_state)."""
    player_id, token = await _login(client, rk)
    headers = {"Authorization": f"Bearer {token}"}
    decks = (await client.get("/api/v1/cards/decks/my", headers=headers)).json()
    deck_id = decks[0]["id"]
    match_resp = await client.post(
        "/api/v1/match/", json={"deck_id": deck_id, "vs_bot": True}, headers=headers
    )
    assert match_resp.status_code == 201
    data = match_resp.json()
    return player_id, token, data["id"], data["game_state"]


async def _make_friends(client, rk1: int, rk2: int):
    sender = await client.post("/api/v1/auth/login", json={"party_rk": rk1})
    receiver = await client.post("/api/v1/auth/login", json={"party_rk": rk2})
    sender_headers = {"Authorization": f"Bearer {sender.json()['access_token']}"}
    receiver_headers = {"Authorization": f"Bearer {receiver.json()['access_token']}"}
    request_resp = await client.post(
        "/api/v1/friends/requests",
        json={"username": f"Player_{rk2}"},
        headers=sender_headers,
    )
    request_id = request_resp.json()["id"]
    await client.post(
        f"/api/v1/friends/requests/{request_id}/accept",
        headers=receiver_headers,
    )
    return sender.json()["player"]["id"], receiver.json()["player"]["id"]


async def test_make_move_unauthorized_emits_error():
    with patch("app.socket.events.sio.emit", new_callable=AsyncMock) as mock_emit:
        await make_move(
            "sid_unauth_mv", {"match_id": 1, "card_id": 1, "row": 0, "col": 0}
        )
    assert mock_emit.call_args[0][0] == "error"


async def test_make_move_missing_fields_emits_error(client):
    player_id, _ = await _login(client, BASE_RK + 40)
    await ss.register_sid("sid_nofields", player_id)

    with patch("app.socket.events.sio.emit", new_callable=AsyncMock) as mock_emit:
        await make_move("sid_nofields", {"match_id": 1})  # missing card_id, row, col
    assert mock_emit.call_args[0][0] == "error"


async def test_make_move_match_not_found_emits_error(client):
    player_id, _ = await _login(client, BASE_RK + 41)
    await ss.register_sid("sid_nomatch", player_id)

    with patch("app.socket.events.sio.emit", new_callable=AsyncMock) as mock_emit:
        await make_move(
            "sid_nomatch", {"match_id": 999999, "card_id": 1, "row": 0, "col": 0}
        )
    assert mock_emit.call_args[0][0] == "error"


async def test_make_move_broadcasts_move_result(client):
    player_id, _, match_id, gs = await _setup_bot_match(client, BASE_RK + 42)
    sid = "sid_mv_ok"
    await ss.register_sid(sid, player_id)
    await ss.add_to_match_room(match_id, sid)
    await ss.set_sid_match(sid, match_id)

    card_id = gs["player1_hand"][0]["card_id"]
    emitted_events: list[str] = []

    async def capture(event, data=None, to=None, room=None, **kw):
        emitted_events.append(event)

    with patch("app.socket.events.sio.emit", side_effect=capture):
        await make_move(
            sid, {"match_id": match_id, "card_id": card_id, "row": 0, "col": 0}
        )

    assert "move_result" in emitted_events


async def test_make_move_removes_card_from_state(client):
    """After a valid move the emitted new_state has one fewer card in p1 hand."""
    player_id, _, match_id, gs = await _setup_bot_match(client, BASE_RK + 43)
    sid = "sid_hand"
    await ss.register_sid(sid, player_id)
    await ss.add_to_match_room(match_id, sid)

    card_id = gs["player1_hand"][0]["card_id"]
    initial_hand_size = len(gs["player1_hand"])
    captured_states: list[dict] = []

    async def capture(event, data=None, to=None, room=None, **kw):
        if event == "move_result":
            captured_states.append(data["new_state"])

    with patch("app.socket.events.sio.emit", side_effect=capture):
        await make_move(
            sid, {"match_id": match_id, "card_id": card_id, "row": 0, "col": 0}
        )

    assert len(captured_states) == 2  # player move + bot move (two separate events)
    assert len(captured_states[0]["player1_hand"]) == initial_hand_size - 1


async def test_make_move_finished_game_emits_match_finished(client):
    """Play all P1 moves via socket handler — match_finished must be emitted."""
    player_id, _, match_id, initial_gs = await _setup_bot_match(client, BASE_RK + 44)
    sid = "sid_finish"
    await ss.register_sid(sid, player_id)
    await ss.add_to_match_room(match_id, sid)
    await ss.set_sid_match(sid, match_id)

    all_emitted: list[str] = []
    # Track latest game state from emitted move_result (avoids db_session cache)
    current_gs = initial_gs

    async def capture(event, data=None, to=None, room=None, **kw):
        all_emitted.append(event)
        if event == "move_result":
            nonlocal current_gs
            current_gs = data["new_state"]

    with patch("app.socket.events.sio.emit", side_effect=capture):
        for _ in range(9):
            if current_gs.get("finished"):
                break
            hand = current_gs["player1_hand"]
            if not hand:
                break
            card_id = hand[0]["card_id"]
            board = current_gs["board"]
            pos = next(
                (r, c) for r in range(3) for c in range(3) if board[r][c] is None
            )
            await make_move(
                sid,
                {
                    "match_id": match_id,
                    "card_id": card_id,
                    "row": pos[0],
                    "col": pos[1],
                },
            )

    assert "match_finished" in all_emitted


async def test_bot_match_finish_awards_currency(client):
    """Finishing a bot match via socket should award currency to the winner."""
    player_id, token, match_id, initial_gs = await _setup_bot_match(
        client, BASE_RK + 46
    )
    sid = "sid_bot_currency"
    await ss.register_sid(sid, player_id)
    await ss.add_to_match_room(match_id, sid)
    await ss.set_sid_match(sid, match_id)

    # Get initial currency
    headers = {"Authorization": f"Bearer {token}"}
    profile_resp = await client.get("/api/v1/profile/", headers=headers)
    initial_currency = profile_resp.json()["currency"]

    current_gs = initial_gs
    finished_payloads: list[dict] = []

    async def capture(event, data=None, to=None, room=None, **kw):
        nonlocal current_gs
        if event == "move_result":
            current_gs = data["new_state"]
        if event == "match_finished":
            finished_payloads.append(data)

    with patch("app.socket.events.sio.emit", side_effect=capture):
        for _ in range(9):
            if current_gs.get("finished"):
                break
            hand = current_gs["player1_hand"]
            if not hand:
                break
            card_id = hand[0]["card_id"]
            board = current_gs["board"]
            pos = next(
                (r, c) for r in range(3) for c in range(3) if board[r][c] is None
            )
            await make_move(
                sid,
                {
                    "match_id": match_id,
                    "card_id": card_id,
                    "row": pos[0],
                    "col": pos[1],
                },
            )

    assert len(finished_payloads) == 1
    result = finished_payloads[0]["result"]

    profile_resp = await client.get("/api/v1/profile/", headers=headers)
    new_currency = profile_resp.json()["currency"]

    if result == "player1_win":
        assert new_currency > initial_currency, "Currency should increase after bot win"
    else:
        assert new_currency == initial_currency, (
            "Currency should not change on loss/draw"
        )


async def test_make_move_wrong_turn_emits_error(client):
    """A sid registered as a player who isn't the current-turn player gets an error."""
    player_id, _, match_id, gs = await _setup_bot_match(client, BASE_RK + 45)
    wrong_sid = "sid_wrong_turn"
    # Register a different (nonexistent) player — apply_move will say "Not your turn"
    await ss.register_sid(wrong_sid, player_id + 99999)

    card_id = gs["player1_hand"][0]["card_id"]

    with patch("app.socket.events.sio.emit", new_callable=AsyncMock) as mock_emit:
        await make_move(
            wrong_sid, {"match_id": match_id, "card_id": card_id, "row": 0, "col": 0}
        )

    assert mock_emit.called
    # Either the match returns "not found" for this player, or wrong turn error
    emitted_event = mock_emit.call_args[0][0]
    assert emitted_event == "error"


async def test_send_friend_challenge_requires_friendship(client):
    player_id, _ = await _login(client, BASE_RK + 146)
    await _login(client, BASE_RK + 147)
    await ss.register_sid("sid_friend_req", player_id)

    with patch("app.socket.events.sio.emit", new_callable=AsyncMock) as mock_emit:
        await send_friend_challenge(
            "sid_friend_req", {"friend_party_rk": BASE_RK + 147}
        )

    assert mock_emit.call_args[0][0] == "error"


async def test_friend_challenge_accept_creates_friendly_match(client):
    challenger_id, challenged_id = await _make_friends(
        client, BASE_RK + 148, BASE_RK + 149
    )
    await ss.register_sid("sid_challenger", challenger_id)
    await ss.register_sid("sid_challenged", challenged_id)

    emitted: list[tuple[str, str | None]] = []
    captured_payloads: list[dict] = []

    async def capture(event, data=None, to=None, room=None, **kw):
        emitted.append((event, to or room))
        if event == "friend_challenge_received":
            captured_payloads.append(data)

    with (
        patch("app.socket.events.sio.emit", side_effect=capture),
        patch("app.socket.events.sio.enter_room", new_callable=AsyncMock),
    ):
        await send_friend_challenge(
            "sid_challenger", {"friend_party_rk": BASE_RK + 149}
        )
        challenge_id = captured_payloads[0]["id"]
        await accept_friend_challenge("sid_challenged", {"challenge_id": challenge_id})

    assert any(event == "friend_match_found" for event, _ in emitted)
    assert any(event == "friend_challenge_updated" for event, _ in emitted)


async def test_list_and_cancel_friend_challenges(client):
    challenger_id, challenged_id = await _make_friends(
        client, BASE_RK + 150, BASE_RK + 151
    )
    await ss.register_sid("sid_list_a", challenger_id)
    await ss.register_sid("sid_list_b", challenged_id)

    captured_payloads: list[dict] = []

    async def capture(event, data=None, to=None, room=None, **kw):
        if event in {
            "friend_challenge_received",
            "friend_challenges",
            "friend_challenge_updated",
        }:
            captured_payloads.append({"event": event, "data": data})

    with patch("app.socket.events.sio.emit", side_effect=capture):
        await send_friend_challenge("sid_list_a", {"friend_party_rk": BASE_RK + 151})
        challenge_id = next(
            payload["data"]["id"]
            for payload in captured_payloads
            if payload["event"] == "friend_challenge_received"
        )
        await list_friend_challenges("sid_list_b", {})
        await cancel_friend_challenge("sid_list_a", {"challenge_id": challenge_id})

    assert any(item["event"] == "friend_challenges" for item in captured_payloads)
    assert any(
        item["event"] == "friend_challenge_updated"
        and item["data"]["status"] == "canceled"
        for item in captured_payloads
    )


async def test_decline_friend_challenge_updates_status(client):
    challenger_id, challenged_id = await _make_friends(
        client, BASE_RK + 152, BASE_RK + 153
    )
    await ss.register_sid("sid_decline_a", challenger_id)
    await ss.register_sid("sid_decline_b", challenged_id)

    captured_payloads: list[dict] = []

    async def capture(event, data=None, to=None, room=None, **kw):
        if event in {"friend_challenge_received", "friend_challenge_updated"}:
            captured_payloads.append({"event": event, "data": data})

    with patch("app.socket.events.sio.emit", side_effect=capture):
        await send_friend_challenge("sid_decline_a", {"friend_party_rk": BASE_RK + 153})
        challenge_id = next(
            payload["data"]["id"]
            for payload in captured_payloads
            if payload["event"] == "friend_challenge_received"
        )
        await decline_friend_challenge("sid_decline_b", {"challenge_id": challenge_id})

    assert any(
        item["event"] == "friend_challenge_updated"
        and item["data"]["status"] == "declined"
        for item in captured_payloads
    )


# ── request_state ─────────────────────────────────────────────────────────────


async def test_request_state_emits_match_state(client):
    player_id, _, match_id, _ = await _setup_bot_match(client, BASE_RK + 50)

    with patch("app.socket.events.sio.emit", new_callable=AsyncMock) as mock_emit:
        await request_state("sid_rs", {"match_id": match_id})

    emitted_events = [call[0][0] for call in mock_emit.call_args_list]
    assert "match_state" in emitted_events


async def test_request_state_silently_ignores_missing_match_id():
    with patch("app.socket.events.sio.emit", new_callable=AsyncMock) as mock_emit:
        await request_state("sid_rs_empty", {})
    mock_emit.assert_not_called()


async def test_request_state_silently_ignores_nonexistent_match():
    with patch("app.socket.events.sio.emit", new_callable=AsyncMock) as mock_emit:
        await request_state("sid_rs_ghost", {"match_id": 999999})
    mock_emit.assert_called_once_with("rejoin_failed", {}, to="sid_rs_ghost")


# ── surrender ──────────────────────────────────────────────────────────────────


async def test_surrender_player1_loses(client):
    """Player 1 surrenders → result is player2_win, surrendered_by is player1's id."""
    player_id, _, match_id, _ = await _setup_bot_match(client, BASE_RK + 60)
    sid = "sid_surr_p1"
    await ss.register_sid(sid, player_id)
    await ss.add_to_match_room(match_id, sid)

    emitted: list[tuple[str, dict]] = []

    async def capture(event, data=None, to=None, room=None, **kw):
        emitted.append((event, data or {}))

    with patch("app.socket.events.sio.emit", side_effect=capture):
        await surrender(sid, {"match_id": match_id})

    events = [e for e, _ in emitted]
    assert "match_finished" in events
    payload = next(d for e, d in emitted if e == "match_finished")
    assert payload["result"] == "player2_win"
    assert payload["surrendered_by"] == player_id


async def test_surrender_unauthorized_emits_error():
    """No entry in session store → error."""
    with patch("app.socket.events.sio.emit", new_callable=AsyncMock) as mock_emit:
        await surrender("sid_surr_noauth", {"match_id": 1})
    assert mock_emit.call_args[0][0] == "error"


async def test_surrender_missing_match_id_emits_error():
    """No match_id in payload → error."""
    await ss.register_sid("sid_surr_noid", 9999)
    with patch("app.socket.events.sio.emit", new_callable=AsyncMock) as mock_emit:
        await surrender("sid_surr_noid", {})
    assert mock_emit.call_args[0][0] == "error"


async def test_surrender_nonexistent_match_emits_error(client):
    """match_id that doesn't exist → error."""
    player_id, _, _, _ = await _setup_bot_match(client, BASE_RK + 61)
    sid = "sid_surr_ghost"
    await ss.register_sid(sid, player_id)

    with patch("app.socket.events.sio.emit", new_callable=AsyncMock) as mock_emit:
        await surrender(sid, {"match_id": 999999})
    assert mock_emit.call_args[0][0] == "error"
