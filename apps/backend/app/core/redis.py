"""
Redis 7.2 Asynchronous Client Pool & Health Check.
"""

import redis.asyncio as aioredis

from app.core.config import get_settings
from app.core.logging import get_logger

logger = get_logger("redis")
settings = get_settings()

# Singleton Redis connection pool
redis_pool = aioredis.ConnectionPool.from_url(
    settings.REDIS_URL,
    max_connections=50,
    decode_responses=True,
)


def get_redis_client() -> aioredis.Redis:
    """Retrieves async Redis client bound to connection pool."""
    return aioredis.Redis(connection_pool=redis_pool)


async def check_redis_health() -> tuple[bool, str]:
    """Verifies Redis responsiveness via PING."""
    try:
        client = get_redis_client()
        pong = await client.ping()
        if pong:
            return True, "Redis 7.2 responsive (PONG received)"
        return False, "Redis did not return PONG"
    except Exception as e:
        logger.error(f"Redis health probe failed: {e}")
        error_msg = str(e) if settings.DEBUG else "Redis connection unavailable"
        return False, error_msg


async def close_redis_pool() -> None:
    """Closes Redis connection pool cleanly during shutdown."""
    await redis_pool.disconnect()
