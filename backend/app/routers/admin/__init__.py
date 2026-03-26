from fastapi import APIRouter

from app.routers.admin import (
    auth,
    bot,
    cards,
    matchmaking,
    rating,
    rewards,
    seasons,
    shop,
    storage,
)

router = APIRouter(prefix="/admin")

router.include_router(auth.router)
router.include_router(rating.router)
router.include_router(matchmaking.router)
router.include_router(bot.router)
router.include_router(cards.router)
router.include_router(shop.router)
router.include_router(seasons.router)
router.include_router(rewards.router)
router.include_router(storage.router)
