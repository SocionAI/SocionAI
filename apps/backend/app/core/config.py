"""
Centralized Application Configuration & Environment Settings via Pydantic v2.
"""

import json
from functools import lru_cache
from typing import Literal

from pydantic import Field, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Production-grade validated application settings."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=True,
        extra="ignore",
    )

    # ── Platform Operating Mode ───────────────────────────────────────────────
    ENVIRONMENT: Literal["development", "testing", "staging", "production", "sandbox"] = (
        "development"
    )
    LOG_LEVEL: Literal["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"] = "INFO"
    DEBUG: bool = True
    ENABLE_SANDBOX_MODE: bool = True
    APP_NAME: str = "Enterprise AI Business Growth Platform"
    API_V1_PREFIX: str = "/api/v1"

    # ── Server Ports & Bindings ───────────────────────────────────────────────
    API_HOST: str = "0.0.0.0"
    API_PORT: int = 8000
    ALLOWED_HOSTS: list[str] = Field(default=["*"])
    MAX_REQUEST_SIZE_BYTES: int = 10_485_760  # 10 MB payload limit

    # ── Database (PostgreSQL 16) ──────────────────────────────────────────────
    POSTGRES_USER: str = "postgres"
    POSTGRES_PASSWORD: str = "dev_postgres_secret"
    POSTGRES_DB: str = "marketing_platform"
    POSTGRES_HOST: str = "localhost"
    POSTGRES_PORT: int = 5432
    DATABASE_URL: str = (
        "postgresql+asyncpg://postgres:dev_postgres_secret@localhost:5432/marketing_platform"
    )
    DATABASE_URL_SYNC: str = (
        "postgresql://postgres:dev_postgres_secret@localhost:5432/marketing_platform"
    )
    DB_POOL_SIZE: int = 20
    DB_MAX_OVERFLOW: int = 10
    DB_POOL_TIMEOUT: int = 30

    # ── Redis 7.2 (Cache & Celery Broker) ─────────────────────────────────────
    REDIS_HOST: str = "localhost"
    REDIS_PORT: int = 6379
    REDIS_PASSWORD: str = "dev_redis_secret"
    REDIS_URL: str = "redis://:dev_redis_secret@localhost:6379/0"
    CELERY_BROKER_URL: str = "redis://:dev_redis_secret@localhost:6379/1"
    CELERY_RESULT_BACKEND: str = "redis://:dev_redis_secret@localhost:6379/2"

    # ── Cryptography & Security ───────────────────────────────────────────────
    JWT_SECRET_KEY: str = "dev_jwt_secret_key_minimum_32_bytes_random_hex_string_for_local_only"
    JWT_ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60
    REFRESH_TOKEN_EXPIRE_DAYS: int = 30

    # AES-256-GCM token encryption key (32 bytes base64 encoded) and KMS/Rotation settings
    AES_SECRET_KEY: str = "ZGV2X2Flc19zZWNyZXRfa2V5XzMyX2J5dGVzX2xvY2FsX29ubHk="
    AES_KEY_VERSION: str = "v1"
    AES_ROTATION_KEYS: dict[str, str] = Field(default_factory=dict)
    INTEGRATION_KMS_PROVIDER: Literal["local_env", "aws_kms", "gcp_kms"] = "local_env"

    # ── Integration & OAuth Security Settings ─────────────────────────────────
    OAUTH_STATE_TTL_SECONDS: int = 600
    WEBHOOK_REPLAY_WINDOW_SECONDS: int = 300
    DEFAULT_INTEGRATION_SYNC_INTERVAL_SECONDS: int = 300
    OAUTH_ALLOWED_REDIRECT_URIS: list[str] = Field(
        default=[
            "http://localhost:3000/integrations/callback",
            "http://localhost:3001/integrations/callback",
            "http://localhost:8000/api/v1/integrations/oauth/callback",
        ]
    )

    # Non-secret OAuth Client/App Public Identifiers (secrets remain in env/KMS only)
    GOOGLE_CLIENT_ID: str = ""
    META_APP_ID: str = ""
    LINKEDIN_CLIENT_ID: str = ""
    X_CLIENT_ID: str = ""
    YOUTUBE_CLIENT_ID: str = ""
    PINTEREST_APP_ID: str = ""
    WHATSAPP_APP_ID: str = ""

    # Google Business Profile (GBP) Integration Settings
    GOOGLE_GBP_PUBSUB_AUDIENCE: str = (
        "https://localhost:8000/api/v1/integrations/webhooks/google_business_profile"
    )
    GOOGLE_GBP_API_QPM: int = 300
    GOOGLE_GBP_SANDBOX_SCENARIO: str = "healthy"

    # Meta (Facebook & Instagram) Business Integration Settings
    META_GRAPH_API_VERSION: str = "v27.0"
    META_SANDBOX_SCENARIO: str = "healthy"
    META_API_RPH: int = 200

    # LinkedIn Professional & Organization Integration Settings
    LINKEDIN_API_VERSION: str = "202611"
    LINKEDIN_SANDBOX_SCENARIO: str = "healthy"
    LINKEDIN_API_RPD: int = 1000

    # X (Twitter) API v2 Integration Settings
    X_API_BASE_URL: str = "https://api.x.com/2"
    X_OAUTH_AUTHORIZE_URL: str = "https://x.com/i/oauth2/authorize"
    X_WEBHOOKS_ENABLED: bool = False
    X_WEBHOOK_ENV: str = "prod"
    X_SANDBOX_SCENARIO: str = "healthy"
    X_DEFAULT_SYNC_INTERVAL_SECONDS: int = 1800
    X_ENTERPRISE_MIN_SYNC_INTERVAL_SECONDS: int = 300
    X_DAILY_READ_QUOTA_DEFAULT: int = 5000

    # CORS Allow-list
    CORS_ORIGINS: list[str] = Field(
        default=["http://localhost:3000", "http://localhost:3001", "http://localhost:8081"]
    )

    @field_validator("CORS_ORIGINS", mode="before")
    @classmethod
    def assemble_cors_origins(cls, v: str | list[str]) -> list[str]:
        if isinstance(v, str) and not v.startswith("["):
            return [i.strip() for i in v.split(",")]
        elif isinstance(v, str) and v.startswith("["):
            return json.loads(v)
        return v

    @field_validator("ALLOWED_HOSTS", mode="before")
    @classmethod
    def assemble_allowed_hosts(cls, v: str | list[str]) -> list[str]:
        if isinstance(v, str) and not v.startswith("["):
            return [i.strip() for i in v.split(",") if i.strip()]
        elif isinstance(v, str) and v.startswith("["):
            return json.loads(v)
        return v

    @field_validator("OAUTH_ALLOWED_REDIRECT_URIS", mode="before")
    @classmethod
    def assemble_oauth_redirect_uris(cls, v: str | list[str]) -> list[str]:
        if isinstance(v, str) and not v.startswith("["):
            return [i.strip() for i in v.split(",") if i.strip()]
        elif isinstance(v, str) and v.startswith("["):
            return json.loads(v)
        return v

    @field_validator("AES_ROTATION_KEYS", mode="before")
    @classmethod
    def assemble_rotation_keys(cls, v: str | dict[str, str]) -> dict[str, str]:
        if isinstance(v, str):
            raw = v.strip()
            return json.loads(raw) if raw else {}
        return v

    @model_validator(mode="after")
    def validate_production_configuration(self) -> "Settings":
        """Fails fast when mandatory production settings are missing or insecure."""
        if self.ENVIRONMENT == "production":
            if self.DEBUG:
                raise ValueError("DEBUG must be False in production environment")
            if self.JWT_SECRET_KEY.startswith("dev_") or len(self.JWT_SECRET_KEY) < 32:
                raise ValueError(
                    "Production JWT_SECRET_KEY must be a secure random key with at least 32 characters"
                )
            if self.AES_SECRET_KEY == "ZGV2X2Flc19zZWNyZXRfa2V5XzMyX2J5dGVzX2xvY2FsX29ubHk=":
                raise ValueError(
                    "Production AES_SECRET_KEY must not use the default development key"
                )
            if any("*" in uri for uri in self.OAUTH_ALLOWED_REDIRECT_URIS):
                raise ValueError(
                    "Production OAUTH_ALLOWED_REDIRECT_URIS must not contain wildcards"
                )
            if self.POSTGRES_PASSWORD == "dev_postgres_secret":
                raise ValueError(
                    "Production POSTGRES_PASSWORD must not use the default development secret"
                )
            if self.REDIS_PASSWORD == "dev_redis_secret":
                raise ValueError(
                    "Production REDIS_PASSWORD must not use the default development secret"
                )
            if "*" in self.ALLOWED_HOSTS:
                raise ValueError("Production ALLOWED_HOSTS must not contain wildcard ('*')")
        return self

    # ── S3 / MinIO Storage ────────────────────────────────────────────────────
    S3_ENDPOINT_URL: str = "http://localhost:9000"
    S3_ACCESS_KEY: str = "minioadmin"
    S3_SECRET_KEY: str = "minioadmin"
    S3_BUCKET_NAME: str = "marketing-platform-media"
    S3_REGION: str = "us-east-1"


@lru_cache
def get_settings() -> Settings:
    """Provides cached singleton application configuration."""
    return Settings()


settings: Settings = get_settings()
