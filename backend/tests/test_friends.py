"""Tests for /api/v1/friends/* endpoints."""

BASE_RK = 70000


async def _login(client, rk: int) -> dict:
    resp = await client.post("/api/v1/auth/login", json={"party_rk": rk})
    assert resp.status_code == 200
    return {"Authorization": f"Bearer {resp.json()['access_token']}"}


async def test_send_friend_request_by_username(client):
    headers = await _login(client, BASE_RK + 1)
    await client.post("/api/v1/auth/login", json={"party_rk": BASE_RK + 2})

    resp = await client.post(
        "/api/v1/friends/requests",
        json={"username": f"Player_{BASE_RK + 2}"},
        headers=headers,
    )

    assert resp.status_code == 201
    data = resp.json()
    assert data["sender"]["party_rk"] == BASE_RK + 1
    assert data["receiver"]["party_rk"] == BASE_RK + 2
    assert data["status"] == "pending"


async def test_accept_friend_request_creates_friendship(client):
    sender_headers = await _login(client, BASE_RK + 3)
    receiver_headers = await _login(client, BASE_RK + 4)
    create_resp = await client.post(
        "/api/v1/friends/requests",
        json={"username": f"Player_{BASE_RK + 4}"},
        headers=sender_headers,
    )
    request_id = create_resp.json()["id"]

    accept_resp = await client.post(
        f"/api/v1/friends/requests/{request_id}/accept",
        headers=receiver_headers,
    )

    assert accept_resp.status_code == 200
    assert accept_resp.json()["party_rk"] == BASE_RK + 3

    friends_resp = await client.get("/api/v1/friends/", headers=receiver_headers)
    assert friends_resp.status_code == 200
    assert [friend["party_rk"] for friend in friends_resp.json()] == [BASE_RK + 3]


async def test_decline_friend_request_changes_status(client):
    sender_headers = await _login(client, BASE_RK + 5)
    receiver_headers = await _login(client, BASE_RK + 6)
    create_resp = await client.post(
        "/api/v1/friends/requests",
        json={"username": f"Player_{BASE_RK + 6}"},
        headers=sender_headers,
    )
    request_id = create_resp.json()["id"]

    decline_resp = await client.post(
        f"/api/v1/friends/requests/{request_id}/decline",
        headers=receiver_headers,
    )

    assert decline_resp.status_code == 200
    assert decline_resp.json()["status"] == "declined"


async def test_remove_friend_deletes_friendship(client):
    sender_headers = await _login(client, BASE_RK + 7)
    receiver_headers = await _login(client, BASE_RK + 8)
    create_resp = await client.post(
        "/api/v1/friends/requests",
        json={"username": f"Player_{BASE_RK + 8}"},
        headers=sender_headers,
    )
    request_id = create_resp.json()["id"]
    await client.post(
        f"/api/v1/friends/requests/{request_id}/accept",
        headers=receiver_headers,
    )

    delete_resp = await client.delete(
        f"/api/v1/friends/Player_{BASE_RK + 8}",
        headers=sender_headers,
    )

    assert delete_resp.status_code == 204
    friends_resp = await client.get("/api/v1/friends/", headers=sender_headers)
    assert friends_resp.json() == []


async def test_cannot_send_friend_request_to_self(client):
    headers = await _login(client, BASE_RK + 9)

    resp = await client.post(
        "/api/v1/friends/requests",
        json={"username": f"Player_{BASE_RK + 9}"},
        headers=headers,
    )

    assert resp.status_code == 400


async def test_list_incoming_requests_empty(client):
    headers = await _login(client, BASE_RK + 10)
    resp = await client.get("/api/v1/friends/requests/incoming", headers=headers)
    assert resp.status_code == 200
    assert resp.json() == []


async def test_list_incoming_requests_shows_pending(client):
    sender_headers = await _login(client, BASE_RK + 11)
    receiver_headers = await _login(client, BASE_RK + 12)
    await client.post(
        "/api/v1/friends/requests",
        json={"username": f"Player_{BASE_RK + 12}"},
        headers=sender_headers,
    )

    resp = await client.get(
        "/api/v1/friends/requests/incoming", headers=receiver_headers
    )
    assert resp.status_code == 200
    data = resp.json()
    assert len(data) == 1
    assert data[0]["status"] == "pending"
    assert data[0]["sender"]["party_rk"] == BASE_RK + 11


async def test_list_outgoing_requests_empty(client):
    headers = await _login(client, BASE_RK + 13)
    resp = await client.get("/api/v1/friends/requests/outgoing", headers=headers)
    assert resp.status_code == 200
    assert resp.json() == []


async def test_list_outgoing_requests_shows_pending(client):
    sender_headers = await _login(client, BASE_RK + 14)
    await _login(client, BASE_RK + 15)
    await client.post(
        "/api/v1/friends/requests",
        json={"username": f"Player_{BASE_RK + 15}"},
        headers=sender_headers,
    )

    resp = await client.get("/api/v1/friends/requests/outgoing", headers=sender_headers)
    assert resp.status_code == 200
    data = resp.json()
    assert len(data) == 1
    assert data[0]["status"] == "pending"
    assert data[0]["receiver"]["party_rk"] == BASE_RK + 15


async def test_cancel_friend_request_by_sender(client):
    sender_headers = await _login(client, BASE_RK + 16)
    await _login(client, BASE_RK + 17)
    create_resp = await client.post(
        "/api/v1/friends/requests",
        json={"username": f"Player_{BASE_RK + 17}"},
        headers=sender_headers,
    )
    request_id = create_resp.json()["id"]

    cancel_resp = await client.delete(
        f"/api/v1/friends/requests/{request_id}",
        headers=sender_headers,
    )
    assert cancel_resp.status_code == 200
    assert cancel_resp.json()["status"] == "canceled"


async def test_cancel_request_by_receiver_forbidden(client):
    sender_headers = await _login(client, BASE_RK + 18)
    receiver_headers = await _login(client, BASE_RK + 19)
    create_resp = await client.post(
        "/api/v1/friends/requests",
        json={"username": f"Player_{BASE_RK + 19}"},
        headers=sender_headers,
    )
    request_id = create_resp.json()["id"]

    cancel_resp = await client.delete(
        f"/api/v1/friends/requests/{request_id}",
        headers=receiver_headers,
    )
    assert cancel_resp.status_code == 403


async def test_send_request_to_nonexistent_user_returns_404(client):
    headers = await _login(client, BASE_RK + 20)
    resp = await client.post(
        "/api/v1/friends/requests",
        json={"username": "no_such_user_xyz_99999"},
        headers=headers,
    )
    assert resp.status_code == 404
