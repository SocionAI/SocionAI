"""
Centralized Application Configuration & Environment Settings via Pydantic v2.
"""

import json
import os
from functools import lru_cache
from pathlib import Path
from typing import Annotated, Literal

from pydantic import Field, SecretStr, field_validator, model_validator
from pydantic_settings import BaseSettings, NoDecode, SettingsConfigDict


class Settings(BaseSettings):
    """Production-grade validated application settings."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=True,
        extra="ignore",
        hide_input_in_errors=True,
    )

    # ── Platform Operating Mode ───────────────────────────────────────────────
    ENVIRONMENT: Literal["development", "testing", "qa", "staging", "production", "sandbox"] = (
        "development"
    )
    CAPTCHA_ENFORCED: bool | None = None
    LOG_LEVEL: Literal["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"] = "INFO"
    LOG_FORMAT: Literal["text", "json"] = "text"
    METRICS_ENABLED: bool = True
    METRICS_TOKEN: str | None = Field(default=None, repr=False, exclude=True)
    OTEL_EXPORTER_OTLP_ENDPOINT: str | None = None
    SENTRY_DSN: str | None = Field(default=None, repr=False, exclude=True)
    DEBUG: bool = True
    ENABLE_SANDBOX_MODE: bool = True
    APP_NAME: str = "SocionAI"
    APP_VERSION: str = "1.31.0"
    APP_COMMIT_SHA: str = "local-dev"
    APP_RELEASE_ID: str | None = None
    RELEASE_CHANNEL: Literal["dev", "qa", "prod", "sandbox"] = "dev"
    NEXT_PUBLIC_ADMIN_URL: str = "http://localhost:3002"
    NEXT_PUBLIC_CUSTOMER_URL: str = "http://localhost:3000"
    NEXT_PUBLIC_PARTNER_URL: str = "http://localhost:3001"
    GITHUB_DISPATCH_REPO: str | None = None
    GITHUB_WORKFLOW_DISPATCH_TOKEN: str | None = None
    API_V1_PREFIX: str = "/api/v1"

    # ── Server Ports & Bindings ───────────────────────────────────────────────
    API_HOST: str = "0.0.0.0"
    API_PORT: int = 8000
    ALLOWED_HOSTS: Annotated[list[str], NoDecode] = Field(default=["*"])
    MAX_REQUEST_SIZE_BYTES: int = 10_485_760  # 10 MB payload limit
    # Redis-backed request throttling; disabled only by hermetic test runs.
    RATE_LIMIT_ENABLED: bool = True
    BOOTSTRAP_ADMIN_TOKEN: SecretStr = Field(default=SecretStr(""), repr=False, exclude=True)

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
    MIGRATION_DATABASE_URL: str | None = Field(default=None, repr=False, exclude=True)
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

    # ── Email Transport & OTP Security (DEV Local Capture / QA / PROD SMTP) ───
    EMAIL_PROVIDER: Literal["local_capture", "smtp", "sandbox_noop"] = "local_capture"
    SMTP_HOST: str = "localhost"
    SMTP_PORT: int = 1025
    SMTP_USERNAME: str = ""
    SMTP_PASSWORD: str = ""
    SMTP_FROM_EMAIL: str = "no-reply@socionai.example.com"
    SMTP_FROM_NAME: str = "SocionAI"
    EMAIL_USE_TLS: bool = False
    MAILPIT_WEB_URL: str = "http://localhost:8025"
    OTP_EXPIRY_MINUTES: int = 10
    OTP_RESEND_COOLDOWN_SECONDS: int = 60
    OTP_MAX_ATTEMPTS: int = 5

    # ── SMS Transport & Mobile OTP Verification ───────────────────────────────
    SMS_PROVIDER: Literal["sandbox_capture", "twilio", "msg91"] = "sandbox_capture"
    TWILIO_ACCOUNT_SID: str = ""
    TWILIO_AUTH_TOKEN: SecretStr = Field(default=SecretStr(""), repr=False, exclude=True)
    TWILIO_FROM_NUMBER: str = ""
    MSG91_AUTH_KEY: SecretStr = Field(default=SecretStr(""), repr=False, exclude=True)
    MSG91_SENDER_ID: str = ""
    MSG91_OTP_TEMPLATE_ID: str = ""

    # ── Identity Fingerprinting, Trial & Introductory Promo Defaults ──────────
    IDENTITY_FINGERPRINT_SECRET: SecretStr = Field(
        default=SecretStr("dev_identity_fingerprint_secret_change_in_prod_32bytes"),
        repr=False,
        exclude=True,
    )
    DEFAULT_TRIAL_DAYS: int = 15
    DEFAULT_INTRO_DISCOUNT_PERCENT: int = 80
    DEFAULT_INTRO_PROMO_CODE: str = "FIRST_MONTH_80"

    # Payment configuration alone does not enable unfinished live adapters.
    DEFAULT_PAYMENT_PROVIDER: Literal["mock", "stripe", "razorpay"] = "mock"
    STRIPE_SECRET_KEY: SecretStr = Field(default=SecretStr(""), repr=False, exclude=True)
    STRIPE_WEBHOOK_SECRET: SecretStr = Field(default=SecretStr(""), repr=False, exclude=True)
    STRIPE_PUBLISHABLE_KEY: str = ""
    RAZORPAY_KEY_ID: str = ""
    RAZORPAY_KEY_SECRET: SecretStr = Field(default=SecretStr(""), repr=False, exclude=True)
    RAZORPAY_WEBHOOK_SECRET: SecretStr = Field(default=SecretStr(""), repr=False, exclude=True)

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

    # ── SOC URL Phishing & Threat Analysis (NixGuard AI / Hybrid SOAR) ────────
    NIXGUARD_API_URL: str = ""
    NIXGUARD_API_KEY: SecretStr = Field(default=SecretStr(""), repr=False, exclude=True)
    URL_THREAT_WEBHOOK_SECRET: SecretStr = Field(default=SecretStr(""), repr=False, exclude=True)
    SOC_SLACK_WEBHOOK_URL: SecretStr = Field(default=SecretStr(""), repr=False, exclude=True)
    SOC_ALERT_EMAILS: str = ""
    URL_THREAT_AUTO_ESCALATE_MIN_SCORE: int = 75
    URL_THREAT_MAX_REDIRECT_HOPS: int = 8
    DEFAULT_INTEGRATION_SYNC_INTERVAL_SECONDS: int = 300
    OAUTH_ALLOWED_REDIRECT_URIS: Annotated[list[str], NoDecode] = Field(
        default=[
            "http://localhost:3000/integrations/callback",
            "http://localhost:3001/integrations/callback",
            "http://localhost:8000/api/v1/integrations/oauth/callback",
            "http://127.0.0.1:3000/integrations/callback",
            "http://127.0.0.1:3001/integrations/callback",
            "http://127.0.0.1:8000/api/v1/integrations/oauth/callback",
        ]
    )

    # Non-secret OAuth Client/App Public Identifiers (secrets remain in env/KMS only)
    GOOGLE_CLIENT_ID: str = ""
    META_APP_ID: str = ""
    LINKEDIN_CLIENT_ID: str = ""
    X_CLIENT_ID: str = ""
    YOUTUBE_CLIENT_ID: str = ""
    PINTEREST_APP_ID: str = ""
    TIKTOK_CLIENT_KEY: str = ""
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

    # YouTube Data API v3 & YouTube Analytics API v2 Integration Settings
    YOUTUBE_API_BASE_URL: str = "https://www.googleapis.com/youtube/v3"
    YOUTUBE_UPLOAD_BASE_URL: str = "https://www.googleapis.com/upload/youtube/v3"
    YOUTUBE_ANALYTICS_BASE_URL: str = "https://youtubeanalytics.googleapis.com/v2"
    YOUTUBE_WEBSUB_HUB_URL: str = "https://pubsubhubbub.appspot.com/subscribe"
    YOUTUBE_WEBSUB_CALLBACK_URL: str = (
        "http://localhost:8000/api/v1/integrations/youtube/webhooks/pubsub"
    )
    YOUTUBE_SANDBOX_SCENARIO: str = "healthy"
    YOUTUBE_DEFAULT_SYNC_INTERVAL_SECONDS: int = 900
    YOUTUBE_DAILY_QUOTA_UNITS: int = 10000
    YOUTUBE_DAILY_UPLOAD_CALLS: int = 100
    YOUTUBE_APP_VERIFIED: bool = False

    # Pinterest API v5 Integration Settings
    PINTEREST_API_BASE_URL: str = "https://api.pinterest.com/v5"
    PINTEREST_SANDBOX_API_BASE_URL: str = "https://api-sandbox.pinterest.com/v5"
    PINTEREST_OAUTH_AUTHORIZE_URL: str = "https://www.pinterest.com/oauth/"
    PINTEREST_ACCESS_TIER: str = "TRIAL"
    PINTEREST_CONTINUOUS_REFRESH: bool = True
    PINTEREST_SANDBOX_SCENARIO: str = "healthy"
    PINTEREST_DEFAULT_SYNC_INTERVAL_SECONDS: int = 600

    # Meta WhatsApp Business Platform (Cloud API) Integration Settings
    WHATSAPP_GRAPH_API_VERSION: str = "v25.0"
    WHATSAPP_EMBEDDED_SIGNUP_CONFIG_ID: str = ""
    WHATSAPP_SANDBOX_SCENARIO: str = "healthy"
    WHATSAPP_DEFAULT_SYNC_INTERVAL_SECONDS: int = 300
    WHATSAPP_ENABLE_PREPAID_WALLET: bool = True
    WHATSAPP_DEFAULT_DAILY_TIER_LIMIT: int = 250
    WHATSAPP_OFFICIAL_GROUPS_API_ENABLED: bool = False

    # Google Ads API Integration Settings
    GOOGLE_ADS_API_VERSION: str = "v26"
    GOOGLE_ADS_API_BASE_URL: str = "https://googleads.googleapis.com"
    GOOGLE_ADS_PROJECT_ACCESS_LEVEL: str = "TEST"
    GOOGLE_ADS_SANDBOX_SCENARIO: str = "healthy"
    GOOGLE_ADS_DEFAULT_SYNC_INTERVAL_SECONDS: int = 3600
    GOOGLE_ADS_DAILY_OP_LIMIT: int = 15000
    GOOGLE_ADS_MAX_DAILY_BUDGET_MICROS: int = 500_000_000  # $500.00 safety ceiling by default

    # Google Analytics 4 (GA4) Data & Admin API Integration Settings
    GOOGLE_ANALYTICS_DATA_API_VERSION: str = "v1beta"
    GOOGLE_ANALYTICS_ADMIN_API_VERSION: str = "v1beta"
    GOOGLE_ANALYTICS_DATA_BASE_URL: str = "https://analyticsdata.googleapis.com"
    GOOGLE_ANALYTICS_ADMIN_BASE_URL: str = "https://analyticsadmin.googleapis.com"
    GOOGLE_ANALYTICS_SANDBOX_SCENARIO: str = "healthy"
    GOOGLE_ANALYTICS_DEFAULT_SYNC_INTERVAL_SECONDS: int = 3600
    GOOGLE_ANALYTICS_DAILY_CORE_TOKENS: int = 200000
    GOOGLE_ANALYTICS_HOURLY_CORE_TOKENS: int = 40000
    GOOGLE_ANALYTICS_MAX_REPORT_ROWS: int = 10000

    # AI Content Generation Engine & Provider Gateway Settings (Prompt 27)
    GEMINI_API_KEY: str = ""
    OPENAI_API_KEY: str = ""
    ANTHROPIC_API_KEY: str = ""
    STABILITY_API_KEY: str = ""
    REPLICATE_API_TOKEN: str = ""
    FAL_API_KEY: str = ""
    FAL_API_BASE_URL: str = "https://queue.fal.run"
    TIKTOK_SANDBOX_SCENARIO: str = "healthy"
    AI_PRIMARY_TEXT_PROVIDER: str = "gemini"
    AI_FALLBACK_TEXT_PROVIDERS: Annotated[list[str], NoDecode] = Field(
        default=["openai", "anthropic"]
    )
    AI_PRIMARY_IMAGE_PROVIDER: str = "stability"
    AI_PRIMARY_VIDEO_PROVIDER: str = "none"
    AI_DEFAULT_TIMEOUT_SECONDS: float = 20.0
    AI_MAX_RETRIES: int = 2
    AI_SANDBOX_SCENARIO: str = "healthy"
    AI_RATE_LIMIT_RPM: int = 60
    AI_DEFAULT_IMAGE_STORAGE_PREFIX: str = "ai-studio/generated"

    @field_validator("AI_FALLBACK_TEXT_PROVIDERS", mode="before")
    @classmethod
    def assemble_ai_fallback_providers(cls, v: str | list[str]) -> list[str]:
        if isinstance(v, str) and not v.startswith("["):
            return [i.strip() for i in v.split(",") if i.strip()]
        if isinstance(v, str) and v.startswith("["):
            return json.loads(v)
        return v

    # CORS Allow-list
    CORS_ORIGINS: Annotated[list[str], NoDecode] = Field(
        default=[
            "http://localhost:3000",
            "http://localhost:3001",
            "http://localhost:3002",
            "http://localhost:8081",
            "http://127.0.0.1:3000",
            "http://127.0.0.1:3001",
            "http://127.0.0.1:3002",
            "http://127.0.0.1:8081",
        ]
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

    @property
    def alembic_database_url(self) -> str:
        """Select a migration-only connection, requiring explicit isolation outside DEV."""
        if self.MIGRATION_DATABASE_URL and self.MIGRATION_DATABASE_URL.strip():
            return self.MIGRATION_DATABASE_URL.strip()
        if self.ENVIRONMENT in {"development", "testing", "sandbox"}:
            return self.DATABASE_URL
        raise ValueError(
            "MIGRATION_DATABASE_URL must be configured explicitly for QA and PROD migrations."
        )

    @property
    def captcha_enforced(self) -> bool:
        """Enforces server-side CAPTCHA verification in QA/staging/PROD by default."""
        if self.CAPTCHA_ENFORCED is not None:
            return self.CAPTCHA_ENFORCED
        return self.ENVIRONMENT in {"production", "qa", "staging"}

    @property
    def normalized_env_tier(self) -> str:
        """Returns normalized platform environment badge tier (DEV | QA | PROD | SANDBOX | TEST)."""
        if self.ENVIRONMENT == "production":
            return "PROD"
        if self.ENVIRONMENT in ("qa", "staging"):
            return "QA"
        if self.ENVIRONMENT == "testing":
            return "TEST"
        if self.ENVIRONMENT == "sandbox" or self.ENABLE_SANDBOX_MODE:
            return "DEV" if self.ENVIRONMENT == "development" else "SANDBOX"
        return "DEV"

    @model_validator(mode="after")
    def validate_production_configuration(self) -> "Settings":
        """Fails fast on insecure secrets or cross-environment resource contamination."""
        db_lower = (
            f"{self.POSTGRES_DB} {self.DATABASE_URL} {self.MIGRATION_DATABASE_URL or ''}".lower()
        )
        bucket_lower = self.S3_BUCKET_NAME.lower()

        if self.ENVIRONMENT == "production":
            if self.DEBUG:
                raise ValueError("DEBUG must be False in production environment")
            if self.ENABLE_SANDBOX_MODE:
                raise ValueError("ENABLE_SANDBOX_MODE must be False in production environment")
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
            if self.S3_ACCESS_KEY == "minioadmin" or self.S3_SECRET_KEY == "minioadmin":
                raise ValueError(
                    "Production S3 credentials must not use default minioadmin credentials"
                )
            if "*" in self.ALLOWED_HOSTS:
                raise ValueError("Production ALLOWED_HOSTS must not contain wildcard ('*')")
            if any(marker in db_lower for marker in ("_dev", "-dev", "_qa", "-qa", "_test")):
                raise ValueError(
                    "Production database configuration must not reference DEV, QA, or TEST databases"
                )
            if any(marker in bucket_lower for marker in ("-dev", "_dev", "-qa", "_qa")):
                raise ValueError(
                    "Production S3 bucket must not reference DEV or QA storage buckets"
                )
            if self.EMAIL_PROVIDER == "local_capture" or self.SMTP_HOST.lower() in (
                "localhost",
                "127.0.0.1",
                "mailpit",
            ):
                raise ValueError(
                    "Production email configuration must not use local capture or localhost SMTP"
                )
            if self.SMS_PROVIDER == "sandbox_capture":
                raise ValueError(
                    "Production SMS configuration must not use sandbox_capture adapter"
                )
            if self.DEFAULT_PAYMENT_PROVIDER == "mock":
                raise ValueError(
                    "Production payment configuration must not use mock payment provider"
                )
        elif self.ENVIRONMENT in ("qa", "staging"):
            if self.DEBUG:
                raise ValueError("DEBUG must be False in QA/staging environment")
            if "*" in self.ALLOWED_HOSTS:
                raise ValueError("QA/staging ALLOWED_HOSTS must not contain wildcard ('*')")
            if self.JWT_SECRET_KEY.startswith("dev_") or len(self.JWT_SECRET_KEY) < 32:
                raise ValueError(
                    "QA JWT_SECRET_KEY must be an environment-isolated random key (>= 32 chars)"
                )
            if self.AES_SECRET_KEY == "ZGV2X2Flc19zZWNyZXRfa2V5XzMyX2J5dGVzX2xvY2FsX29ubHk=":
                raise ValueError("QA AES_SECRET_KEY must not reuse the local development key")
            if self.POSTGRES_PASSWORD == "dev_postgres_secret":
                raise ValueError("QA POSTGRES_PASSWORD must not use the local development secret")
            if self.REDIS_PASSWORD == "dev_redis_secret":
                raise ValueError("QA REDIS_PASSWORD must not use the local development secret")
            if self.S3_ACCESS_KEY == "minioadmin" or self.S3_SECRET_KEY == "minioadmin":
                raise ValueError("QA S3 credentials must not reuse default minioadmin credentials")
            if any(marker in db_lower for marker in ("_prod", "-prod")):
                raise ValueError("QA database configuration must not target PROD resources")
            if any(marker in bucket_lower for marker in ("-prod", "_prod")):
                raise ValueError("QA S3 bucket must not target PROD storage buckets")
        elif self.ENVIRONMENT in ("development", "testing", "sandbox"):
            if any(marker in db_lower for marker in ("_prod", "-prod", "_qa", "-qa")):
                raise ValueError(
                    "DEV/TEST/SANDBOX database configuration must not target QA or PROD resources"
                )
            if any(marker in bucket_lower for marker in ("-prod", "_prod")):
                raise ValueError("DEV/TEST S3 bucket must not target PROD storage buckets")
        return self

    # ── S3 / MinIO Storage ────────────────────────────────────────────────────
    S3_ENDPOINT_URL: str = "http://localhost:9000"
    S3_PUBLIC_ENDPOINT_URL: str | None = None
    S3_ACCESS_KEY: str = "minioadmin"
    S3_SECRET_KEY: str = "minioadmin"
    S3_BUCKET_NAME: str = "marketing-platform-media"
    S3_REGION: str = "us-east-1"

    @model_validator(mode="after")
    def validate_payment_configuration(self) -> "Settings":
        """Reject supplied cross-environment keys without validating provider access."""
        mode = "live" if self.ENVIRONMENT == "production" else "test"
        prefixes = {
            "STRIPE_SECRET_KEY": (f"sk_{mode}_", f"rk_{mode}_"),
            "STRIPE_PUBLISHABLE_KEY": (f"pk_{mode}_",),
            "RAZORPAY_KEY_ID": (f"rzp_{mode}_",),
        }
        for name, allowed in prefixes.items():
            configured = getattr(self, name)
            value = (
                configured.get_secret_value() if isinstance(configured, SecretStr) else configured
            )
            if value and not any(
                value.startswith(prefix) and len(value) > len(prefix) for prefix in allowed
            ):
                raise ValueError(f"{name} must use an environment-appropriate {mode} key prefix.")
        webhook = self.STRIPE_WEBHOOK_SECRET.get_secret_value()
        if webhook and (not webhook.startswith("whsec_") or len(webhook) <= len("whsec_")):
            raise ValueError("STRIPE_WEBHOOK_SECRET must be a separate whsec_ signing secret.")
        if self.RAZORPAY_KEY_SECRET.get_secret_value() and not self.RAZORPAY_KEY_ID:
            raise ValueError(
                "RAZORPAY_KEY_SECRET requires RAZORPAY_KEY_ID to identify its environment."
            )
        return self


@lru_cache
def get_settings() -> Settings:
    """Provides cached singleton application configuration."""
    selected_file = os.environ.get("SOCIONAI_ENV_FILE")
    if selected_file is not None:
        if not selected_file.strip() or not Path(selected_file).is_file():
            raise ValueError("The explicitly selected application environment file is unavailable.")
        return Settings(_env_file=Path(selected_file))
    return Settings()


settings: Settings = get_settings()
