"""
Centralized Application Configuration & Environment Settings via Pydantic v2.
"""

import json
from functools import lru_cache
from typing import Literal

from pydantic import Field, field_validator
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

    # AES-256-GCM token encryption key (32 bytes base64 encoded)
    AES_SECRET_KEY: str = "ZGV2X2Flc19zZWNyZXRfa2V5XzMyX2J5dGVzX2xvY2FsX29ubHk="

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
