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
    assert "http://127.0.0.1:3000" in settings.CORS_ORIGINS
    assert "http://127.0.0.1:3001" in settings.CORS_ORIGINS
    assert "http://127.0.0.1:3002" in settings.CORS_ORIGINS
    assert "http://127.0.0.1:3000/integrations/callback" in settings.OAUTH_ALLOWED_REDIRECT_URIS
    assert "http://127.0.0.1:3001/integrations/callback" in settings.OAUTH_ALLOWED_REDIRECT_URIS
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
            _env_file=None,
            ENVIRONMENT="production",
            DEBUG=False,
            ENABLE_SANDBOX_MODE=False,
            ALLOWED_HOSTS=["api.production.com"],
        )


def test_production_fails_with_debug_true():
    """Verifies Settings raises ValueError when production mode has DEBUG=True."""
    with pytest.raises(ValueError, match="DEBUG must be False in production"):
        Settings(
            _env_file=None,
            ENVIRONMENT="production",
            DEBUG=True,
            ENABLE_SANDBOX_MODE=False,
            JWT_SECRET_KEY="a" * 32,
            AES_SECRET_KEY="c2VjdXJlX2Flc19zZWNyZXRfa2V5XzMyX2J5dGVzX3Byb2Q=",
            POSTGRES_PASSWORD="secure_production_password",
            REDIS_PASSWORD="secure_production_redis_password",
            S3_ACCESS_KEY="prod_s3_key",
            S3_SECRET_KEY="prod_s3_secret",
            ALLOWED_HOSTS=["api.production.com"],
        )


def test_production_fails_with_sandbox_mode_true():
    """Verifies Settings raises ValueError when production enables sandbox mode."""
    with pytest.raises(ValueError, match="ENABLE_SANDBOX_MODE must be False"):
        Settings(
            _env_file=None,
            ENVIRONMENT="production",
            DEBUG=False,
            ENABLE_SANDBOX_MODE=True,
            JWT_SECRET_KEY="a" * 32,
            AES_SECRET_KEY="c2VjdXJlX2Flc19zZWNyZXRfa2V5XzMyX2J5dGVzX3Byb2Q=",
            POSTGRES_PASSWORD="secure_production_password",
            REDIS_PASSWORD="secure_production_redis_password",
            S3_ACCESS_KEY="prod_s3_key",
            S3_SECRET_KEY="prod_s3_secret",
            ALLOWED_HOSTS=["api.production.com"],
        )


def test_production_fails_with_wildcard_host():
    """Verifies Settings raises ValueError when production mode has wildcard ALLOWED_HOSTS."""
    with pytest.raises(ValueError, match="ALLOWED_HOSTS must not contain wildcard"):
        Settings(
            _env_file=None,
            ENVIRONMENT="production",
            DEBUG=False,
            ENABLE_SANDBOX_MODE=False,
            JWT_SECRET_KEY="a" * 32,
            AES_SECRET_KEY="c2VjdXJlX2Flc19zZWNyZXRfa2V5XzMyX2J5dGVzX3Byb2Q=",
            POSTGRES_PASSWORD="secure_production_password",
            REDIS_PASSWORD="secure_production_redis_password",
            S3_ACCESS_KEY="prod_s3_key",
            S3_SECRET_KEY="prod_s3_secret",
            ALLOWED_HOSTS=["*"],
        )


def test_production_fails_with_default_s3_creds():
    """Verifies Settings rejects default minioadmin credentials in production."""
    with pytest.raises(ValueError, match="default minioadmin credentials"):
        Settings(
            _env_file=None,
            ENVIRONMENT="production",
            DEBUG=False,
            ENABLE_SANDBOX_MODE=False,
            JWT_SECRET_KEY="a" * 32,
            AES_SECRET_KEY="c2VjdXJlX2Flc19zZWNyZXRfa2V5XzMyX2J5dGVzX3Byb2Q=",
            POSTGRES_PASSWORD="secure_production_password",
            REDIS_PASSWORD="secure_production_redis_password",
            S3_ACCESS_KEY="minioadmin",
            S3_SECRET_KEY="minioadmin",
            ALLOWED_HOSTS=["api.production.com"],
        )


def test_production_succeeds_with_valid_config():
    """Verifies Settings succeeds in production when all security controls are satisfied."""
    settings = Settings(
        _env_file=None,
        DEFAULT_PAYMENT_PROVIDER="mock",
        STRIPE_SECRET_KEY="",
        STRIPE_WEBHOOK_SECRET="",
        STRIPE_PUBLISHABLE_KEY="",
        RAZORPAY_KEY_ID="",
        RAZORPAY_KEY_SECRET="",
        RAZORPAY_WEBHOOK_SECRET="",
        ENVIRONMENT="production",
        DEBUG=False,
        ENABLE_SANDBOX_MODE=False,
        JWT_SECRET_KEY="super_secret_production_jwt_signing_key_12345",
        AES_SECRET_KEY="c2VjdXJlX2Flc19zZWNyZXRfa2V5XzMyX2J5dGVzX3Byb2Q=",
        POSTGRES_PASSWORD="secure_production_password",
        REDIS_PASSWORD="secure_production_redis_password",
        S3_ACCESS_KEY="prod_s3_access_key",
        S3_SECRET_KEY="prod_s3_secret_key",
        ALLOWED_HOSTS=["api.production.com"],
        EMAIL_PROVIDER="smtp",
        SMTP_HOST="email-smtp.us-east-1.amazonaws.com",
    )
    assert settings.ENVIRONMENT == "production"
    assert settings.normalized_env_tier == "PROD"
    assert settings.DEBUG is False
    assert settings.ALLOWED_HOSTS == ["api.production.com"]


def test_production_rejects_local_email_capture():
    """Verifies PROD refuses to boot if email uses local_capture or localhost SMTP."""
    with pytest.raises(ValueError, match="Production email configuration"):
        Settings(
            _env_file=None,
            ENVIRONMENT="production",
            DEBUG=False,
            ENABLE_SANDBOX_MODE=False,
            JWT_SECRET_KEY="super_secret_production_jwt_signing_key_12345",
            AES_SECRET_KEY="c2VjdXJlX2Flc19zZWNyZXRfa2V5XzMyX2J5dGVzX3Byb2Q=",
            POSTGRES_PASSWORD="secure_production_password",
            REDIS_PASSWORD="secure_production_redis_password",
            S3_ACCESS_KEY="prod_s3_access_key",
            S3_SECRET_KEY="prod_s3_secret_key",
            ALLOWED_HOSTS=["api.production.com"],
            EMAIL_PROVIDER="local_capture",
            SMTP_HOST="localhost",
        )


def test_qa_environment_rejects_dev_secrets_and_prod_targets():
    """Verifies QA fail-safe rejects dev secrets and any cross-environment PROD DB/S3 usage."""
    with pytest.raises(ValueError, match="QA JWT_SECRET_KEY"):
        Settings(_env_file=None, ENVIRONMENT="qa", DEBUG=False, ALLOWED_HOSTS=["qa.example.com"])

    with pytest.raises(ValueError, match="PROD resources"):
        Settings(
            _env_file=None,
            ENVIRONMENT="qa",
            DEBUG=False,
            JWT_SECRET_KEY="qa_isolated_secure_jwt_key_minimum_32_characters",
            AES_SECRET_KEY="c2VjdXJlX2Flc19zZWNyZXRfa2V5XzMyX2J5dGVzX3FhX29ubHk=",
            POSTGRES_PASSWORD="qa_strong_password_123",
            REDIS_PASSWORD="qa_redis_password_123",
            S3_ACCESS_KEY="qa_s3_access_key",
            S3_SECRET_KEY="qa_s3_secret_key",
            ALLOWED_HOSTS=["qa.example.com"],
            POSTGRES_DB="marketing_platform_prod",
        )


def test_production_rejects_dev_or_qa_db_and_bucket_contamination():
    """Verifies PROD refuses to boot if DB or S3 bucket points to DEV or QA resources."""
    with pytest.raises(ValueError, match="DEV, QA, or TEST databases"):
        Settings(
            _env_file=None,
            ENVIRONMENT="production",
            DEBUG=False,
            ENABLE_SANDBOX_MODE=False,
            JWT_SECRET_KEY="super_secret_production_jwt_signing_key_12345",
            AES_SECRET_KEY="c2VjdXJlX2Flc19zZWNyZXRfa2V5XzMyX2J5dGVzX3Byb2Q=",
            POSTGRES_PASSWORD="secure_production_password",
            REDIS_PASSWORD="secure_production_redis_password",
            S3_ACCESS_KEY="prod_s3_access_key",
            S3_SECRET_KEY="prod_s3_secret_key",
            ALLOWED_HOSTS=["api.production.com"],
            EMAIL_PROVIDER="smtp",
            SMTP_HOST="email-smtp.us-east-1.amazonaws.com",
            POSTGRES_DB="marketing_platform_qa",
        )

    with pytest.raises(ValueError, match="DEV or QA storage buckets"):
        Settings(
            _env_file=None,
            ENVIRONMENT="production",
            DEBUG=False,
            ENABLE_SANDBOX_MODE=False,
            JWT_SECRET_KEY="super_secret_production_jwt_signing_key_12345",
            AES_SECRET_KEY="c2VjdXJlX2Flc19zZWNyZXRfa2V5XzMyX2J5dGVzX3Byb2Q=",
            POSTGRES_PASSWORD="secure_production_password",
            REDIS_PASSWORD="secure_production_redis_password",
            S3_ACCESS_KEY="prod_s3_access_key",
            S3_SECRET_KEY="prod_s3_secret_key",
            ALLOWED_HOSTS=["api.production.com"],
            EMAIL_PROVIDER="smtp",
            SMTP_HOST="email-smtp.us-east-1.amazonaws.com",
            S3_BUCKET_NAME="marketing-platform-media-dev",
        )


def test_normalized_env_tiers():
    assert Settings(ENVIRONMENT="development").normalized_env_tier == "DEV"
    assert (
        Settings(
            _env_file=None,
            ENVIRONMENT="qa",
            DEBUG=False,
            JWT_SECRET_KEY="qa_isolated_secure_jwt_key_minimum_32_characters",
            AES_SECRET_KEY="c2VjdXJlX2Flc19zZWNyZXRfa2V5XzMyX2J5dGVzX3FhX29ubHk=",
            POSTGRES_PASSWORD="qa_strong_password_123",
            REDIS_PASSWORD="qa_redis_password_123",
            S3_ACCESS_KEY="qa_s3_access_key",
            S3_SECRET_KEY="qa_s3_secret_key",
            ALLOWED_HOSTS=["qa.example.com"],
        ).normalized_env_tier
        == "QA"
    )
    assert Settings(ENVIRONMENT="sandbox").normalized_env_tier == "SANDBOX"
