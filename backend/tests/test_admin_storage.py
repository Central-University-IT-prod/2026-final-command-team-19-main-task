"""Tests for POST /api/v1/admin/images/upload"""

import io
from unittest.mock import AsyncMock, patch

MOCK_URL = "https://s3.example.com/test.png"


async def test_upload_png_success(client, admin_headers):
    with patch(
        "app.routers.admin.storage.upload_image", new=AsyncMock(return_value=MOCK_URL)
    ):
        resp = await client.post(
            "/api/v1/admin/images/upload",
            files={"file": ("test.png", io.BytesIO(b"png"), "image/png")},
            headers=admin_headers,
        )
    assert resp.status_code == 201
    assert resp.json()["url"] == MOCK_URL


async def test_upload_jpeg_success(client, admin_headers):
    with patch(
        "app.routers.admin.storage.upload_image", new=AsyncMock(return_value=MOCK_URL)
    ):
        resp = await client.post(
            "/api/v1/admin/images/upload",
            files={"file": ("photo.jpg", io.BytesIO(b"jpg"), "image/jpeg")},
            headers=admin_headers,
        )
    assert resp.status_code == 201


async def test_upload_unsupported_type_returns_415(client, admin_headers):
    resp = await client.post(
        "/api/v1/admin/images/upload",
        files={"file": ("doc.txt", io.BytesIO(b"text"), "text/plain")},
        headers=admin_headers,
    )
    assert resp.status_code == 415


async def test_upload_too_large_returns_413(client, admin_headers):
    big = b"x" * (10 * 1024 * 1024 + 1)  # 10MB + 1 byte
    with patch(
        "app.routers.admin.storage.upload_image", new=AsyncMock(return_value=MOCK_URL)
    ):
        resp = await client.post(
            "/api/v1/admin/images/upload",
            files={"file": ("big.png", io.BytesIO(big), "image/png")},
            headers=admin_headers,
        )
    assert resp.status_code == 413


async def test_upload_requires_admin_auth(client):
    resp = await client.post(
        "/api/v1/admin/images/upload",
        files={"file": ("a.png", io.BytesIO(b"x"), "image/png")},
    )
    assert resp.status_code in (401, 403)


async def test_upload_webp_success(client, admin_headers):
    with patch(
        "app.routers.admin.storage.upload_image", new=AsyncMock(return_value=MOCK_URL)
    ):
        resp = await client.post(
            "/api/v1/admin/images/upload",
            files={"file": ("img.webp", io.BytesIO(b"webp"), "image/webp")},
            headers=admin_headers,
        )
    assert resp.status_code == 201
