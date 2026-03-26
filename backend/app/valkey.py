"""
Valkey (Redis-compatible) async cluster connection.

Usage:
    from app.valkey import get_valkey, close_valkey

    vk = await get_valkey()
    await vk.set("key", "value")
"""

from redis.asyncio.cluster import RedisCluster

from app.config import settings

_pool: RedisCluster | None = None


async def get_valkey() -> RedisCluster:
    global _pool
    if _pool is None:
        _pool = RedisCluster.from_url(
            settings.valkey_url,
            decode_responses=True,
        )
    return _pool


async def close_valkey() -> None:
    global _pool
    if _pool is not None:
        await _pool.aclose()
        _pool = None
