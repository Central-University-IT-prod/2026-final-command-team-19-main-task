import asyncio
import os
import random

import httpx
import pytest_asyncio
import socketio

BASE_URL = os.getenv("BASE_URL", "http://localhost:8000")
SOCKET_PATH = "/ws/socket.io"


async def wait_for_backend(url: str = BASE_URL, timeout: int = 60) -> None:
    """Poll /health until the backend is up."""
    deadline = asyncio.get_running_loop().time() + timeout
    async with httpx.AsyncClient() as client:
        while asyncio.get_running_loop().time() < deadline:
            try:
                r = await client.get(f"{url}/health", timeout=5)
                if r.status_code == 200:
                    return
            except Exception:
                pass
            await asyncio.sleep(2)
    raise RuntimeError(f"Backend at {url} did not become ready within {timeout}s")


async def create_user(http: httpx.AsyncClient) -> dict:
    """Register a fresh player with a random party_rk.

    Returns the full TokenResponse dict: {access_token, token_type, player}.
    """
    party_rk = random.randint(10_000_000, 99_999_999)
    r = await http.post(f"{BASE_URL}/api/v1/auth/login", json={"party_rk": party_rk})
    assert r.status_code == 200, f"Login failed: {r.text}"
    return r.json()


async def connect_socket(token: str) -> socketio.AsyncClient:
    """Create and connect an async Socket.IO client authenticated with token."""
    sio = socketio.AsyncClient(logger=False, engineio_logger=False)
    await sio.connect(
        BASE_URL,
        socketio_path=SOCKET_PATH,
        auth={"token": token},
        transports=["websocket"],
    )
    return sio


async def wait_for_event(
    sio: socketio.AsyncClient, event: str, timeout: float = 20.0
) -> dict:
    """Register a one-shot handler and wait for the named event."""
    loop = asyncio.get_running_loop()
    fut = loop.create_future()

    @sio.on(event)
    async def _handler(data):
        if not fut.done():
            fut.set_result(data)

    return await asyncio.wait_for(fut, timeout=timeout)


async def play_match(
    sio: socketio.AsyncClient,
    my_player_id: int,
    match_data: dict,
    timeout: float = 60.0,
) -> dict:
    """Drive one side of a Triple Triad match to completion.

    Registers move_result / match_finished handlers and makes moves whenever
    it is this player's turn.  Returns the match_finished payload.
    """
    loop = asyncio.get_running_loop()
    finish_fut = loop.create_future()

    match_id = match_data["match_id"]
    hand: list[dict] = list(match_data["my_hand"])
    board: list[list] = match_data["board"]
    my_turn: bool = match_data["my_turn"]
    my_num: int | None = None  # 1 or 2, determined from first move_result

    async def _do_move() -> None:
        if not hand:
            return
        card = hand[0]
        for r in range(3):
            for c in range(3):
                if board[r][c] is None:
                    await sio.emit(
                        "make_move",
                        {"match_id": match_id, "card_id": card["card_id"], "row": r, "col": c},
                    )
                    return

    @sio.on("move_result")
    async def _on_move_result(data: dict) -> None:
        nonlocal my_turn, hand, board, my_num
        state = data["new_state"]
        if my_num is None:
            my_num = 1 if state["player1_id"] == my_player_id else 2
        board = state["board"]
        hand = list(state[f"player{my_num}_hand"])
        my_turn = state["current_turn"] == my_num

        if not data["is_finished"] and my_turn:
            await _do_move()

    @sio.on("match_finished")
    async def _on_match_finished(data: dict) -> None:
        if not finish_fut.done():
            finish_fut.set_result(data)

    # Make the first move if we go first
    if my_turn:
        await _do_move()

    return await asyncio.wait_for(finish_fut, timeout=timeout)


@pytest_asyncio.fixture(scope="session", autouse=True)
async def backend_ready():
    """Session-scoped readiness probe — waits for the backend before any test runs."""
    await wait_for_backend()
