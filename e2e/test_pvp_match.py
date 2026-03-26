"""PvP match E2E test — two real clients go through the full game loop."""

import asyncio

import httpx
import pytest

from conftest import connect_socket, create_user, play_match


@pytest.mark.asyncio
async def test_full_pvp_match():
    """Two players search for a match, play all 9 moves, receive match_finished."""
    async with httpx.AsyncClient() as http:
        user1 = await create_user(http)
        user2 = await create_user(http)

    s1 = await connect_socket(user1["access_token"])
    s2 = await connect_socket(user2["access_token"])

    try:
        loop = asyncio.get_running_loop()
        fut1: asyncio.Future = loop.create_future()
        fut2: asyncio.Future = loop.create_future()

        @s1.on("match_found")
        async def _mf1(data):
            if not fut1.done():
                fut1.set_result(data)

        @s2.on("match_found")
        async def _mf2(data):
            if not fut2.done():
                fut2.set_result(data)

        await s1.emit("search_match", {})
        await s2.emit("search_match", {})

        match1 = await asyncio.wait_for(fut1, timeout=30.0)
        match2 = await asyncio.wait_for(fut2, timeout=30.0)

        assert match1["match_id"] == match2["match_id"], "Both players should be in the same match"
        assert match1["my_hand"], "Player 1 should have cards in hand"
        assert match2["my_hand"], "Player 2 should have cards in hand"

        result1, result2 = await asyncio.gather(
            play_match(s1, user1["player"]["id"], match1),
            play_match(s2, user2["player"]["id"], match2),
        )

        assert result1["result"] in {"player1_win", "player2_win", "draw"}, f"Unexpected result: {result1['result']}"
        assert result2["result"] in {"player1_win", "player2_win", "draw"}, f"Unexpected result: {result2['result']}"
        assert result1["result"] == result2["result"]

    finally:
        await s1.disconnect()
        await s2.disconnect()
