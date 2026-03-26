import os

# Must be set before any app imports so pydantic-settings picks them up
os.environ["DATABASE_URL_OVERRIDE"] = "sqlite+aiosqlite:///./test.db"
os.environ["DATABASE_URL_SYNC_OVERRIDE"] = "sqlite:///./test.db"
os.environ["SECRET_KEY"] = "test-secret-key-not-for-production"  # noqa: S105
os.environ["ADMIN_SECRET"] = "test-admin-secret"  # noqa: S105
os.environ["ADMIN_USERNAME"] = "test-admin"
os.environ["ADMIN_PASSWORD"] = "test-password"  # noqa: S105

import asyncio
from unittest.mock import AsyncMock, patch

import fakeredis.aioredis
import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from sqlalchemy import BigInteger
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from sqlalchemy.ext.compiler import compiles
from sqlalchemy.pool import NullPool


# SQLite requires INTEGER (not BIGINT) for primary key autoincrement to work
@compiles(BigInteger, "sqlite")
def _bigint_as_integer(element, compiler, **kw):
    return "INTEGER"


from sqlalchemy import select  # noqa: E402

from app.database import Base, get_db  # noqa: E402
from app.main import app  # noqa: E402
from app.seed import seed_cards  # noqa: E402

_TEST_DB_URL = "sqlite+aiosqlite:///./test.db"
_engine = create_async_engine(_TEST_DB_URL, poolclass=NullPool)
_SessionLocal = async_sessionmaker(_engine, expire_on_commit=False)

# Socket handlers call AsyncSessionLocal() directly, bypassing FastAPI DI.
# Redirect them to the test SQLite session maker so CI has no Postgres dependency.
import app.socket.events as _sock_events  # noqa: E402

_sock_events.AsyncSessionLocal = _SessionLocal


def pytest_configure(config):
    """Create tables and seed cards before the test session."""

    async def _setup():
        async with _engine.begin() as conn:
            await conn.run_sync(Base.metadata.drop_all)
            await conn.run_sync(Base.metadata.create_all)
        async with _SessionLocal() as session:
            await seed_cards(session)

            from app.models.admin import Admin, RatingConfig, ShopConfig
            from app.services.admin_auth import get_password_hash

            if not await session.get(RatingConfig, 1):
                session.add(RatingConfig(id=1))
            if not await session.get(ShopConfig, 1):
                session.add(ShopConfig(id=1))

            existing_admin = await session.execute(
                select(Admin).where(Admin.username == "test-admin")
            )
            if existing_admin.scalar_one_or_none() is None:
                session.add(
                    Admin(
                        username="test-admin",
                        hashed_password=get_password_hash("test-password"),
                    )
                )

            await session.commit()

    asyncio.run(_setup())


def pytest_unconfigure(config):
    """Dispose engine and remove test DB file after tests."""

    async def _teardown():
        await _engine.dispose()

    asyncio.run(_teardown())
    try:
        if os.path.exists("test.db"):
            os.remove("test.db")
    except OSError:
        pass  # Windows may keep the file locked; ignore cleanup errors


@pytest_asyncio.fixture(autouse=True)
async def mock_valkey():
    """Provide a fresh fake Valkey for every test (new instance per event loop)."""
    fake_vk = fakeredis.aioredis.FakeRedis(decode_responses=True)
    mock_fn = AsyncMock(return_value=fake_vk)
    with patch("app.services.session_store.get_valkey", mock_fn):
        yield fake_vk
    await fake_vk.aclose()


@pytest.fixture(autouse=True)
def deterministic_first_turn():
    """Force player 1 to always go first in tests.

    Production code uses random.randint(1, 2) so PvP matches have a fair
    random first mover. Tests assume player 1 always acts first, so we pin
    the value to 1 for the entire test suite.
    """
    with patch("app.services.game.random.randint", return_value=1):
        yield


@pytest_asyncio.fixture
async def db_session():
    async with _SessionLocal() as session:
        yield session


@pytest_asyncio.fixture
async def client(db_session):
    async def _override_get_db():
        yield db_session

    app.dependency_overrides[get_db] = _override_get_db
    try:
        async with AsyncClient(
            transport=ASGITransport(app=app), base_url="http://test"
        ) as ac:
            yield ac
    finally:
        app.dependency_overrides.clear()


@pytest_asyncio.fixture
async def make_auth_headers(client):
    """Factory: call with party_rk to get Bearer auth headers."""

    async def _factory(party_rk: int) -> dict:
        resp = await client.post("/api/v1/auth/login", json={"party_rk": party_rk})
        assert resp.status_code == 200
        token = resp.json()["access_token"]
        return {"Authorization": f"Bearer {token}"}

    return _factory


@pytest_asyncio.fixture
async def admin_headers(client):
    """Admin Bearer token headers for test requests."""
    resp = await client.post(
        "/api/v1/admin/auth/login",
        json={"username": "test-admin", "password": "test-password"},
    )
    assert resp.status_code == 200, resp.text
    token = resp.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}
