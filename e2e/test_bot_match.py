"""Bot match E2E test — one client plays against the server bot."""

import asyncio

import httpx
import pytest

from conftest import connect_socket, create_user, play_match


@pytest.mark.asyncio
async def test_bot_match_flow():
    """Player searches with vs_bot=True, plays moves on their turn, receives match_finished."""
    async with httpx.AsyncClient() as http:
        user = await create_user(http)

    sio = await connect_socket(user["access_token"])

    try:
        loop = asyncio.get_running_loop()
        match_fut: asyncio.Future = loop.create_future()

        @sio.on("match_found")
        async def _on_match_found(data):
            if not match_fut.done():
                match_fut.set_result(data)

        await sio.emit("search_match", {"vs_bot": True})

        match_data = await asyncio.wait_for(match_fut, timeout=15.0)
        assert match_data["match_id"]
        assert match_data["my_hand"], "Player should have cards in hand"

        result = await play_match(sio, user["player"]["id"], match_data, timeout=90.0)

        assert result["result"] in {"player1_win", "player2_win", "draw"}, f"Unexpected result: {result['result']}"

    finally:
        await sio.disconnect()
