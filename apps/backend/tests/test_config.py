"""
Tests for Configuration Management & Environment Parsing.
"""

from app.core.config import Settings


def test_settings_defaults():
    """Verifies default settings and type validation."""
    settings = Settings()
    assert settings.API_PORT == 8000
    assert settings.ENABLE_SANDBOX_MODE is True
    assert "http://localhost:3000" in settings.CORS_ORIGINS


def test_cors_string_parsing():
    """Verifies that CORS_ORIGINS parses comma-separated string."""
    settings = Settings(CORS_ORIGINS="http://example.com, https://test.com")
    assert "http://example.com" in settings.CORS_ORIGINS
    assert "https://test.com" in settings.CORS_ORIGINS
