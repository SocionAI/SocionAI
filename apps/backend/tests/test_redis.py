"""
Tests for Redis 7.2 Client Pool Lifecycle & Health Check Probes.
"""

from unittest.mock import AsyncMock, patch

import pytest
import redis.asyncio as aioredis

from app.core.redis import check_redis_health, close_redis_pool, get_redis_client


def test_redis_client_initialization():
    """Verifies that get_redis_client returns a valid Redis client instance."""
    client = get_redis_client()
    assert isinstance(client, aioredis.Redis)


@pytest.mark.asyncio
async def test_check_redis_health_success():
    """Verifies check_redis_health reports healthy when PING returns PONG."""
    with patch("app.core.redis.get_redis_client") as mock_get_client:
        mock_client = AsyncMock()
        mock_client.ping.return_value = True
        mock_get_client.return_value = mock_client

        healthy, message = await check_redis_health()
        assert healthy is True
        assert "responsive" in message


@pytest.mark.asyncio
async def test_check_redis_health_unresponsive():
    """Verifies check_redis_health reports unhealthy when PING returns False."""
    with patch("app.core.redis.get_redis_client") as mock_get_client:
        mock_client = AsyncMock()
        mock_client.ping.return_value = False
        mock_get_client.return_value = mock_client

        healthy, message = await check_redis_health()
        assert healthy is False
        assert "did not return PONG" in message


@pytest.mark.asyncio
async def test_check_redis_health_failure_debug_mode():
    """Verifies raw error message is reported in DEBUG mode."""
    with patch("app.core.redis.get_redis_client") as mock_get_client:
        mock_client = AsyncMock()
        mock_client.ping.side_effect = ConnectionError("Connection refused by host")
        mock_get_client.return_value = mock_client

        with patch("app.core.redis.settings.DEBUG", True):
            healthy, message = await check_redis_health()
            assert healthy is False
            assert "Connection refused" in message


@pytest.mark.asyncio
async def test_check_redis_health_failure_production_sanitized():
    """Verifies error message is sanitized in non-DEBUG production mode."""
    with patch("app.core.redis.get_redis_client") as mock_get_client:
        mock_client = AsyncMock()
        mock_client.ping.side_effect = ConnectionError("redis://:secret@10.0.0.1:6379 failed")
        mock_get_client.return_value = mock_client

        with patch("app.core.redis.settings.DEBUG", False):
            healthy, message = await check_redis_health()
            assert healthy is False
            assert message == "Redis connection unavailable"
            assert "secret" not in message
            assert "10.0.0.1" not in message


@pytest.mark.asyncio
async def test_close_redis_pool():
    """Verifies close_redis_pool invokes disconnect on the connection pool."""
    with patch("app.core.redis.redis_pool.disconnect", new_callable=AsyncMock) as mock_disconnect:
        await close_redis_pool()
        mock_disconnect.assert_awaited_once()
