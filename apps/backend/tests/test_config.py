"""
Tests for Configuration Management, Environment Parsing & Production Fail-Safe.
"""

import pytest

from app.core.config import Settings


def test_settings_defaults():
    """Verifies default settings and type validation."""
    settings = Settings()
    assert settings.API_PORT == 8000
    assert settings.ENABLE_SANDBOX_MODE is True
    assert "http://localhost:3000" in settings.CORS_ORIGINS
    assert settings.MAX_REQUEST_SIZE_BYTES == 10_485_760


def test_cors_string_parsing():
    """Verifies that CORS_ORIGINS parses comma-separated string."""
    settings = Settings(CORS_ORIGINS="http://example.com, https://test.com")
    assert "http://example.com" in settings.CORS_ORIGINS
    assert "https://test.com" in settings.CORS_ORIGINS


def test_allowed_hosts_parsing():
    """Verifies that ALLOWED_HOSTS parses comma-separated string."""
    settings = Settings(ALLOWED_HOSTS="api.example.com, admin.example.com")
    assert "api.example.com" in settings.ALLOWED_HOSTS
    assert "admin.example.com" in settings.ALLOWED_HOSTS


def test_production_fails_with_dev_secrets():
    """Verifies Settings raises ValueError when production mode is given dev secrets."""
    with pytest.raises(ValueError, match="Production JWT_SECRET_KEY must be a secure random key"):
        Settings(
            ENVIRONMENT="production",
            DEBUG=False,
            ALLOWED_HOSTS=["api.production.com"],
        )


def test_production_fails_with_debug_true():
    """Verifies Settings raises ValueError when production mode has DEBUG=True."""
    with pytest.raises(ValueError, match="DEBUG must be False in production"):
        Settings(
            ENVIRONMENT="production",
            DEBUG=True,
            JWT_SECRET_KEY="a" * 32,
            AES_SECRET_KEY="c2VjdXJlX2Flc19zZWNyZXRfa2V5XzMyX2J5dGVzX3Byb2Q=",
            POSTGRES_PASSWORD="secure_production_password",
            REDIS_PASSWORD="secure_production_redis_password",
            ALLOWED_HOSTS=["api.production.com"],
        )


def test_production_fails_with_wildcard_host():
    """Verifies Settings raises ValueError when production mode has wildcard ALLOWED_HOSTS."""
    with pytest.raises(ValueError, match="ALLOWED_HOSTS must not contain wildcard"):
        Settings(
            ENVIRONMENT="production",
            DEBUG=False,
            JWT_SECRET_KEY="a" * 32,
            AES_SECRET_KEY="c2VjdXJlX2Flc19zZWNyZXRfa2V5XzMyX2J5dGVzX3Byb2Q=",
            POSTGRES_PASSWORD="secure_production_password",
            REDIS_PASSWORD="secure_production_redis_password",
            ALLOWED_HOSTS=["*"],
        )


def test_production_succeeds_with_valid_config():
    """Verifies Settings succeeds in production when all security controls are satisfied."""
    settings = Settings(
        ENVIRONMENT="production",
        DEBUG=False,
        JWT_SECRET_KEY="super_secret_production_jwt_signing_key_12345",
        AES_SECRET_KEY="c2VjdXJlX2Flc19zZWNyZXRfa2V5XzMyX2J5dGVzX3Byb2Q=",
        POSTGRES_PASSWORD="secure_production_password",
        REDIS_PASSWORD="secure_production_redis_password",
        ALLOWED_HOSTS=["api.production.com"],
    )
    assert settings.ENVIRONMENT == "production"
    assert settings.DEBUG is False
    assert settings.ALLOWED_HOSTS == ["api.production.com"]
