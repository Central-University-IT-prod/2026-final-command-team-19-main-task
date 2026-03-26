import asyncio
import logging
from contextlib import asynccontextmanager
from datetime import datetime

import socketio
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from prometheus_fastapi_instrumentator import Instrumentator
from sqlalchemy import select

from app.config import settings
from app.database import AsyncSessionLocal, engine
from app.loki_handler import make_loki_handler
from app.models import (  # noqa: F401 — registers with Base.metadata
    Admin,
    BotConfig,
    BotMatchRecord,
    ClusterReward,
    MatchmakingConfig,
    PlayerPathReward,
    PlayerSeasonHistory,
    RatingConfig,
    Season,
    ShopConfig,
)
from app.routers import (
    auth,
    cards,
    ecosystem,
    friends,
    leaderboard,
    match,
    path_of_glory,
    profile,
    seasons,
    shop,
    stats,
)
from app.routers.admin import router as admin_router
from app.seed import seed_cards, seed_path_of_glory_rewards
from app.services.admin_auth import get_password_hash
from app.services.auth import seed_pregen_users
from app.services.ml_client import close_ml_client
from app.services.season import (
    bootstrap_season,
    create_next_season,
    end_season,
    get_active_season,
)
from app.socket.events import init_bot_config, init_matchmaker, sio, stop_matchmaker
from app.valkey import close_valkey, get_valkey

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

if settings.loki_url:
    _loki_handler = make_loki_handler(
        url=settings.loki_url,
        labels={"service": "backend", "env": settings.loki_env},
    )
    logging.getLogger().addHandler(_loki_handler)

_bg_tasks: set[asyncio.Task] = set()


def _on_bg_task_done(task: asyncio.Task) -> None:
    _bg_tasks.discard(task)
    if not task.cancelled() and task.exception():
        logger.error(
            "Background task '%s' failed: %s", task.get_name(), task.exception()
        )


async def _bootstrap_admin(db) -> None:
    """Create the default admin from env vars if it doesn't already exist."""
    if not settings.admin_username or not settings.admin_password:
        return
    result = await db.execute(
        select(Admin).where(Admin.username == settings.admin_username)
    )
    if result.scalar_one_or_none() is None:
        admin = Admin(
            username=settings.admin_username,
            hashed_password=get_password_hash(settings.admin_password),
        )
        db.add(admin)
        await db.commit()
        logger.info("Bootstrap admin '%s' created.", settings.admin_username)


async def _season_watcher() -> None:
    """Background task: auto-rollover seasons when end_date is reached."""
    while True:
        try:
            async with AsyncSessionLocal() as db:
                active = await get_active_season(db)

            if active:
                sleep_secs = (active.end_date - datetime.utcnow()).total_seconds()
                if sleep_secs > 0:
                    await asyncio.sleep(sleep_secs)
                # Re-fetch with fresh session to avoid stale data after sleep
                async with AsyncSessionLocal() as db:
                    active = await get_active_season(db)
                    if active and active.end_date <= datetime.utcnow():
                        logger.info("Auto-ending season %d.", active.number)
                        await end_season(active, db)
                        await create_next_season(active, db)
            else:
                # No active season — retry shortly (shouldn't happen after startup bootstrap)
                await asyncio.sleep(30)

        except Exception:
            logger.exception("Error in season watcher.")
            await asyncio.sleep(5)  # backoff on error


@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info(
        "Starting up — seeding cards, bootstrapping admin, seeding pre-gen users..."
    )
    async with AsyncSessionLocal() as db:
        await seed_cards(db)
        await seed_path_of_glory_rewards(db)
        await _bootstrap_admin(db)
        await seed_pregen_users(db)
        season = await bootstrap_season(db)
        if season:
            logger.info("Bootstrap season #1 created (ends %s).", season.end_date)
    await get_valkey()
    logger.info("Valkey connection pool initialized.")
    task = asyncio.create_task(_season_watcher(), name="season_watcher")
    _bg_tasks.add(task)
    task.add_done_callback(_on_bg_task_done)
    await init_bot_config()
    await init_matchmaker()
    logger.info("Startup complete.")
    yield
    stop_matchmaker()
    await close_ml_client()
    await close_valkey()
    await engine.dispose()
    logger.info("Shutting down.")


# ── FastAPI app ─────────────────────────────────────────────────────────────
app = FastAPI(
    title="BankCard Game API",
    description="Triple Triad-style card game integrated into bank ecosystem",
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ── REST Routers ────────────────────────────────────────────────────────────
app.include_router(auth.router, prefix="/api/v1")
app.include_router(profile.router, prefix="/api/v1")
app.include_router(friends.router, prefix="/api/v1")
app.include_router(cards.router, prefix="/api/v1")
app.include_router(match.router, prefix="/api/v1")
app.include_router(leaderboard.router, prefix="/api/v1")
app.include_router(stats.router, prefix="/api/v1")
app.include_router(shop.router, prefix="/api/v1")
app.include_router(seasons.router, prefix="/api/v1")
app.include_router(path_of_glory.router, prefix="/api/v1")
app.include_router(admin_router, prefix="/api/v1")
app.include_router(ecosystem.router, prefix="/api/v1")

Instrumentator().instrument(app).expose(app)


@app.get("/health")
async def health():
    return {"status": "ok"}


# ── Socket.IO ASGI mount ────────────────────────────────────────────────────
# Mount Socket.IO at /ws so the rest of the API stays clean
socket_app = socketio.ASGIApp(sio, other_asgi_app=app, socketio_path="/ws/socket.io")
