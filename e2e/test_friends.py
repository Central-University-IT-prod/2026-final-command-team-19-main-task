"""Friends E2E tests — HTTP friend requests and socket friend challenges."""

import asyncio

import httpx
import pytest

from conftest import BASE_URL, connect_socket, create_user


async def _make_friends(
    http: httpx.AsyncClient, user1: dict, user2: dict
) -> None:
    """Send and accept a friend request so user1 and user2 are friends."""
    r = await http.post(
        f"{BASE_URL}/api/v1/friends/requests",
        json={"username": user2["player"]["username"]},
        headers={"Authorization": f"Bearer {user1['access_token']}"},
    )
    assert r.status_code == 201, f"Friend request failed: {r.text}"
    request_id = r.json()["id"]

    r2 = await http.post(
        f"{BASE_URL}/api/v1/friends/requests/{request_id}/accept",
        headers={"Authorization": f"Bearer {user2['access_token']}"},
    )
    assert r2.status_code == 200, f"Accept failed: {r2.text}"


@pytest.mark.asyncio
async def test_friend_request_flow():
    """Send a friend request via HTTP, accept it, verify friend list."""
    async with httpx.AsyncClient() as http:
        user1 = await create_user(http)
        user2 = await create_user(http)

        await _make_friends(http, user1, user2)

        r = await http.get(
            f"{BASE_URL}/api/v1/friends/",
            headers={"Authorization": f"Bearer {user1['access_token']}"},
        )
        assert r.status_code == 200
        friends = r.json()
        friend_ids = [f["id"] for f in friends]
        assert user2["player"]["id"] in friend_ids, "user2 should be in user1's friend list"


@pytest.mark.asyncio
async def test_friend_challenge_flow():
    """Friends challenge each other via socket, both receive friend_match_found."""
    async with httpx.AsyncClient() as http:
        user1 = await create_user(http)
        user2 = await create_user(http)
        await _make_friends(http, user1, user2)

    s1 = await connect_socket(user1["access_token"])
    s2 = await connect_socket(user2["access_token"])

    try:
        loop = asyncio.get_running_loop()
        challenge_fut: asyncio.Future = loop.create_future()

        @s2.on("friend_challenge_received")
        async def _on_challenge(data):
            if not challenge_fut.done():
                challenge_fut.set_result(data)

        # user1 challenges user2
        await s1.emit(
            "send_friend_challenge",
            {"friend_party_rk": user2["player"]["party_rk"]},
        )

        challenge = await asyncio.wait_for(challenge_fut, timeout=15.0)
        challenge_id = challenge["id"]
        assert challenge_id

        # Register match handlers before accepting
        match_fut1: asyncio.Future = loop.create_future()
        match_fut2: asyncio.Future = loop.create_future()

        @s1.on("friend_match_found")
        async def _mf1(data):
            if not match_fut1.done():
                match_fut1.set_result(data)

        @s2.on("friend_match_found")
        async def _mf2(data):
            if not match_fut2.done():
                match_fut2.set_result(data)

        # user2 accepts the challenge
        await s2.emit("accept_friend_challenge", {"challenge_id": challenge_id})

        match1, match2 = await asyncio.gather(
            asyncio.wait_for(match_fut1, timeout=15.0),
            asyncio.wait_for(match_fut2, timeout=15.0),
        )

        assert match1["match_id"], "match_id should be present for challenger"
        assert match2["match_id"], "match_id should be present for challenged"
        assert match1["match_id"] == match2["match_id"], "Both players should be in the same match"

    finally:
        await s1.disconnect()
        await s2.disconnect()
