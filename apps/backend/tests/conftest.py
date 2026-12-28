"""
Pytest Test Suite Configuration & Global Fixtures.
"""

import os

# Hermetic test session. `app.core.config` resolves settings at import time, so the
# environment is pinned before the application is imported: an ambient ENVIRONMENT
# (a production container variable, for example) must never decide whether the suite
# can start, the in-process ASGI client host must pass the host allow-list, and the
# shared Redis must not throttle the run.
os.environ["ENVIRONMENT"] = "testing"
os.environ["DEBUG"] = "true"
os.environ["ALLOWED_HOSTS"] = '["test","testserver","localhost","127.0.0.1"]'
os.environ["RATE_LIMIT_ENABLED"] = "false"

from collections.abc import AsyncGenerator  # noqa: E402

import pytest  # noqa: E402
from httpx import ASGITransport, AsyncClient  # noqa: E402
from starlette.testclient import TestClient  # noqa: E402

from app.core.config import Settings  # noqa: E402
from app.main import app  # noqa: E402


@pytest.fixture(scope="session")
def test_settings() -> Settings:
    """Provides isolated test settings."""
    return Settings(
        ENVIRONMENT="testing",
        DEBUG=True,
        DATABASE_URL="postgresql+asyncpg://postgres:dev_postgres_secret@localhost:5432/marketing_platform_test",
        REDIS_URL="redis://localhost:6379/15",
        CELERY_BROKER_URL="redis://localhost:6379/14",
        CELERY_RESULT_BACKEND="redis://localhost:6379/13",
        JWT_SECRET_KEY="test_jwt_secret_key_minimum_32_bytes_random_hex_string_for_testing",
        AES_SECRET_KEY="ZGV2X2Flc19zZWNyZXRfa2V5XzMyX2J5dGVzX2xvY2FsX29ubHk=",
    )


@pytest.fixture
def client() -> TestClient:
    """Synchronous FastAPI TestClient."""
    return TestClient(app)


@pytest.fixture
async def async_client() -> AsyncGenerator[AsyncClient, None]:
    """Asynchronous HTTPX test client."""
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://testserver") as ac:
        yield ac
