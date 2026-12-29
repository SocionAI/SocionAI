"""
Integration Domain Models: Provider Catalogue, Capabilities, OAuth Sessions,
Connections, Encrypted Credentials, Discovered Accounts, Mappings, Webhooks,
Synchronization State, Rate Limits & Audit Trails.
"""

from __future__ import annotations

import enum
import uuid
from datetime import datetime, timezone
from typing import Any

from sqlalchemy import (
    JSON,
    Boolean,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
    Uuid,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.common.models import Base, SoftDeleteMixin, TimestampMixin, UUIDPrimaryKeyMixin

# ── Enumerations ──────────────────────────────────────────────────────────────


class ProviderKey(str, enum.Enum):
    GOOGLE_BUSINESS_PROFILE = "google_business_profile"
    FACEBOOK = "facebook"
    INSTAGRAM = "instagram"
    META_FACEBOOK = "meta_facebook"
    META_INSTAGRAM = "meta_instagram"
    LINKEDIN = "linkedin"
    X = "x"
    YOUTUBE = "youtube"
    YOUTUBE_ANALYTICS = "youtube_analytics"
    PINTEREST = "pinterest"
    TIKTOK = "tiktok"
    WHATSAPP_BUSINESS = "whatsapp_business"
    GOOGLE_ADS = "google_ads"
    GOOGLE_ANALYTICS = "google_analytics"
    GOOGLE_SEARCH_CONSOLE = "google_search_console"


class ProviderCategory(str, enum.Enum):
    BUSINESS_LISTING = "BUSINESS_LISTING"
    SOCIAL_MEDIA = "SOCIAL_MEDIA"
    VIDEO_AND_SOCIAL = "VIDEO_AND_SOCIAL"
    BUSINESS_MESSAGING = "BUSINESS_MESSAGING"
    ADVERTISING = "ADVERTISING"
    ANALYTICS = "ANALYTICS"
    SEARCH_ENGINE = "SEARCH_ENGINE"


class AuthMechanism(str, enum.Enum):
    OAUTH2_PKCE = "OAUTH2_PKCE"
    OAUTH2_CONFIDENTIAL = "OAUTH2_CONFIDENTIAL"
    OAUTH2_BYOK_OPTIONAL = "OAUTH2_BYOK_OPTIONAL"
    EMBEDDED_SIGNUP_OR_SYSTEM_USER = "EMBEDDED_SIGNUP_OR_SYSTEM_USER"


class CapabilityAccessType(str, enum.Enum):
    READ = "READ"
    WRITE = "WRITE"
    READ_WRITE = "READ_WRITE"


class CapabilityAvailability(str, enum.Enum):
    AVAILABLE = "AVAILABLE"
    UNSUPPORTED = "UNSUPPORTED"
    REQUIRES_APP_REVIEW = "REQUIRES_APP_REVIEW"
    REQUIRES_ENTERPRISE_TIER = "REQUIRES_ENTERPRISE_TIER"
    RESTRICTED = "RESTRICTED"


class CapabilityImplementationStatus(str, enum.Enum):
    FRAMEWORK_READY = "FRAMEWORK_READY"
    MOCK_SUPPORTED = "MOCK_SUPPORTED"
    LIVE_PENDING_CREDENTIALS = "LIVE_PENDING_CREDENTIALS"
    UNSUPPORTED = "UNSUPPORTED"


class OAuthSessionStatus(str, enum.Enum):
    PENDING = "PENDING"
    CONSUMED = "CONSUMED"
    EXPIRED = "EXPIRED"
    CANCELLED = "CANCELLED"
    FAILED = "FAILED"


class ConnectionLifecycleStatus(str, enum.Enum):
    PENDING = "PENDING"
    CONNECTED = "CONNECTED"
    EXPIRED = "EXPIRED"
    REAUTHORIZATION_REQUIRED = "REAUTHORIZATION_REQUIRED"
    DISCONNECTED = "DISCONNECTED"
    ERROR = "ERROR"
    SUSPENDED = "SUSPENDED"


class HealthCheckStatus(str, enum.Enum):
    HEALTHY = "HEALTHY"
    DEGRADED = "DEGRADED"
    UNHEALTHY = "UNHEALTHY"
    UNKNOWN = "UNKNOWN"


class WebhookDeliveryMode(str, enum.Enum):
    HTTP_HMAC = "HTTP_HMAC"
    GOOGLE_PUBSUB_OIDC = "GOOGLE_PUBSUB_OIDC"
    WEBSUB_ATOM = "WEBSUB_ATOM"
    POLLING_ONLY = "POLLING_ONLY"


class WebhookEventStatus(str, enum.Enum):
    RECEIVED = "RECEIVED"
    QUEUED = "QUEUED"
    PROCESSING = "PROCESSING"
    PROCESSED = "PROCESSED"
    FAILED = "FAILED"
    DEAD_LETTER = "DEAD_LETTER"
    DUPLICATE = "DUPLICATE"


class SyncMode(str, enum.Enum):
    INITIAL = "INITIAL"
    INCREMENTAL = "INCREMENTAL"
    MANUAL = "MANUAL"
    SCHEDULED = "SCHEDULED"
    WEBHOOK = "WEBHOOK"


class SyncJobStatus(str, enum.Enum):
    PENDING = "PENDING"
    RUNNING = "RUNNING"
    SUCCEEDED = "SUCCEEDED"
    RETRY_SCHEDULED = "RETRY_SCHEDULED"
    FAILED = "FAILED"
    CANCELLED = "CANCELLED"


class CircuitState(str, enum.Enum):
    CLOSED = "CLOSED"
    OPEN = "OPEN"
    HALF_OPEN = "HALF_OPEN"


# ── Global Provider Catalogue & Capability Matrix ─────────────────────────────


class IntegrationProvider(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """Global registry of supported external integration platforms (zero secrets stored)."""

    __tablename__ = "integration_providers"

    provider_key: Mapped[str] = mapped_column(String(64), unique=True, index=True, nullable=False)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    category: Mapped[str] = mapped_column(String(50), index=True, nullable=False)
    logo_icon_ref: Mapped[str] = mapped_column(String(255), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    auth_mechanism: Mapped[str] = mapped_column(String(50), nullable=False)
    oauth_version: Mapped[str] = mapped_column(String(30), default="OAuth 2.0", nullable=False)
    required_scopes: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    optional_scopes: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    supported_capabilities_summary: Mapped[list[str]] = mapped_column(
        JSON, default=list, nullable=False
    )
    api_version: Mapped[str] = mapped_column(String(50), nullable=False)
    rate_limit_config: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    webhook_supported: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    webhook_mode: Mapped[str] = mapped_column(
        String(50), default=WebhookDeliveryMode.POLLING_ONLY.value, nullable=False
    )
    supports_pkce: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    supports_refresh_token: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    uses_nonce: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    default_sync_interval_seconds: Mapped[int | None] = mapped_column(Integer, nullable=True)
    sync_policy_notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    documentation_ref: Mapped[str] = mapped_column(String(500), nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    env_config_metadata: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)

    capabilities: Mapped[list[ProviderCapability]] = relationship(
        "ProviderCapability",
        back_populates="provider",
        cascade="all, delete-orphan",
    )
    oauth_configs: Mapped[list[ProviderOAuthConfig]] = relationship(
        "ProviderOAuthConfig",
        back_populates="provider",
        cascade="all, delete-orphan",
    )


class ProviderCapability(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """Per-provider verified API capability contract (distinguishes supported vs unsupported)."""

    __tablename__ = "provider_capabilities"
    __table_args__ = (
        UniqueConstraint("provider_id", "capability_key", name="uq_provider_capability_key"),
    )

    provider_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("integration_providers.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    capability_key: Mapped[str] = mapped_column(String(100), nullable=False)
    display_name: Mapped[str] = mapped_column(String(150), nullable=False)
    access_type: Mapped[str] = mapped_column(String(20), nullable=False)
    required_scopes: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    api_availability: Mapped[str] = mapped_column(String(40), nullable=False)
    is_supported: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    access_restrictions: Mapped[str | None] = mapped_column(Text, nullable=True)
    app_review_required: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    app_review_notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    limitations: Mapped[str | None] = mapped_column(Text, nullable=True)
    supported_account_types: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    implementation_status: Mapped[str] = mapped_column(
        String(40),
        default=CapabilityImplementationStatus.MOCK_SUPPORTED.value,
        nullable=False,
    )

    provider: Mapped[IntegrationProvider] = relationship(
        "IntegrationProvider", back_populates="capabilities"
    )


class ProviderOAuthConfig(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """Environment-specific OAuth endpoint configuration referencing secret env var names only."""

    __tablename__ = "provider_oauth_configs"
    __table_args__ = (UniqueConstraint("provider_id", "environment", name="uq_provider_oauth_env"),)

    provider_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("integration_providers.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    environment: Mapped[str] = mapped_column(String(30), default="sandbox", nullable=False)
    authorize_url: Mapped[str] = mapped_column(String(500), nullable=False)
    token_url: Mapped[str] = mapped_column(String(500), nullable=False)
    revoke_url: Mapped[str | None] = mapped_column(String(500), nullable=True)
    discovery_endpoint: Mapped[str | None] = mapped_column(String(500), nullable=True)
    default_scopes: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    optional_scopes: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    supports_pkce: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    supports_refresh_token: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    uses_nonce: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    client_id_env_var: Mapped[str] = mapped_column(String(100), nullable=False)
    client_secret_env_var: Mapped[str] = mapped_column(String(100), nullable=False)
    extra_authorize_params: Mapped[dict[str, Any]] = mapped_column(
        JSON, default=dict, nullable=False
    )
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    provider: Mapped[IntegrationProvider] = relationship(
        "IntegrationProvider", back_populates="oauth_configs"
    )


class WebhookRoutingIndex(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """
    Minimal non-secret webhook lookup mapping external subscription/account route keys
    to owning organization_id so unauthenticated signed webhooks can establish tenant RLS context.
    """

    __tablename__ = "webhook_routing_index"
    __table_args__ = (
        UniqueConstraint("provider_key", "route_key", name="uq_webhook_provider_route_key"),
    )

    provider_key: Mapped[str] = mapped_column(String(64), index=True, nullable=False)
    route_key: Mapped[str] = mapped_column(String(255), index=True, nullable=False)
    organization_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("organizations.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    connection_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("integration_connections.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )


# ── Tenant-Scoped OAuth, Connections, Credentials & Mapping ───────────────────


class OAuthAuthorizationSession(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """Single-use time-limited OAuth 2.0 + PKCE state store preventing CSRF and replay."""

    __tablename__ = "oauth_authorization_sessions"

    organization_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("organizations.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    business_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("businesses.id", ondelete="CASCADE"),
        index=True,
        nullable=True,
    )
    location_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("business_locations.id", ondelete="SET NULL"),
        nullable=True,
    )
    provider_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("integration_providers.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    connection_id: Mapped[uuid.UUID | None] = mapped_column(Uuid(as_uuid=True), nullable=True)
    user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    state_hash: Mapped[str] = mapped_column(String(64), unique=True, index=True, nullable=False)
    nonce_hash: Mapped[str | None] = mapped_column(String(64), nullable=True)
    code_verifier_encrypted: Mapped[str | None] = mapped_column(Text, nullable=True)
    redirect_uri: Mapped[str] = mapped_column(String(500), nullable=False)
    requested_scopes: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    flow_type: Mapped[str] = mapped_column(String(30), default="CONNECT", nullable=False)
    status: Mapped[str] = mapped_column(
        String(30), default=OAuthSessionStatus.PENDING.value, index=True, nullable=False
    )
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    consumed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    byok_client_id: Mapped[str | None] = mapped_column(String(255), nullable=True)
    byok_client_secret_encrypted: Mapped[str | None] = mapped_column(Text, nullable=True)
    sanitized_error: Mapped[str | None] = mapped_column(String(500), nullable=True)


class IntegrationConnection(Base, UUIDPrimaryKeyMixin, TimestampMixin, SoftDeleteMixin):
    """Tenant-owned external platform connection record with lifecycle and sync state."""

    __tablename__ = "integration_connections"
    __table_args__ = (Index("ix_integration_conn_org_created", "organization_id", "created_at"),)

    organization_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("organizations.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    business_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("businesses.id", ondelete="CASCADE"),
        index=True,
        nullable=True,
    )
    location_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("business_locations.id", ondelete="SET NULL"),
        index=True,
        nullable=True,
    )
    provider_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("integration_providers.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    connected_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    display_label: Mapped[str | None] = mapped_column(String(200), nullable=True)
    status: Mapped[str] = mapped_column(
        String(40), default=ConnectionLifecycleStatus.PENDING.value, index=True, nullable=False
    )
    health_status: Mapped[str] = mapped_column(
        String(30), default=HealthCheckStatus.UNKNOWN.value, nullable=False
    )
    token_expires_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    last_health_check_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    last_health_check_details: Mapped[dict[str, Any]] = mapped_column(
        JSON, default=dict, nullable=False
    )
    last_sync_attempt_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    last_sync_success_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    next_sync_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    sync_interval_seconds: Mapped[int | None] = mapped_column(Integer, nullable=True)
    sanitized_last_error: Mapped[str | None] = mapped_column(String(500), nullable=True)
    disconnected_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    reauthorization_required_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    credential_source: Mapped[str] = mapped_column(String(30), default="PLATFORM", nullable=False)
    byok_client_id: Mapped[str | None] = mapped_column(String(255), nullable=True)
    byok_client_secret_encrypted: Mapped[str | None] = mapped_column(Text, nullable=True)
    metadata_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)

    provider: Mapped[IntegrationProvider] = relationship("IntegrationProvider", lazy="selectin")
    credential: Mapped[IntegrationCredential | None] = relationship(
        "IntegrationCredential",
        back_populates="connection",
        uselist=False,
        cascade="all, delete-orphan",
    )
    granted_scopes: Mapped[list[GrantedScope]] = relationship(
        "GrantedScope",
        back_populates="connection",
        cascade="all, delete-orphan",
        lazy="selectin",
    )
    external_accounts: Mapped[list[ExternalAccount]] = relationship(
        "ExternalAccount",
        back_populates="connection",
        cascade="all, delete-orphan",
    )


class IntegrationCredential(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """
    AES-256-GCM encrypted OAuth credential storage (never stores plaintext secrets).
    Envelope stores '<key_version>:<base64url(iv_12B + ciphertext + gcm_tag_16B)>'.
    """

    __tablename__ = "integration_credentials"

    organization_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("organizations.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    connection_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("integration_connections.id", ondelete="CASCADE"),
        unique=True,
        index=True,
        nullable=False,
    )
    key_version: Mapped[str] = mapped_column(String(32), default="v1", nullable=False)
    kms_key_ref: Mapped[str] = mapped_column(
        String(255), default="local_env:AES_SECRET_KEY", nullable=False
    )
    encrypted_access_token: Mapped[str | None] = mapped_column(Text, nullable=True)
    encrypted_refresh_token: Mapped[str | None] = mapped_column(Text, nullable=True)
    encrypted_id_token: Mapped[str | None] = mapped_column(Text, nullable=True)
    token_type: Mapped[str] = mapped_column(String(50), default="Bearer", nullable=False)
    token_expires_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    refresh_expires_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    last_rotated_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    connection: Mapped[IntegrationConnection] = relationship(
        "IntegrationConnection", back_populates="credential"
    )


class GrantedScope(Base, UUIDPrimaryKeyMixin):
    """Explicit OAuth scopes authorized for a connection."""

    __tablename__ = "granted_scopes"
    __table_args__ = (UniqueConstraint("connection_id", "scope_name", name="uq_connection_scope"),)

    organization_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("organizations.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    connection_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("integration_connections.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    scope_name: Mapped[str] = mapped_column(String(255), nullable=False)
    granted_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
    )

    connection: Mapped[IntegrationConnection] = relationship(
        "IntegrationConnection", back_populates="granted_scopes"
    )


class ExternalAccount(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """Discovered remote external account (Page, Location, Channel, Ad Account, GA4 Property)."""

    __tablename__ = "external_accounts"
    __table_args__ = (
        UniqueConstraint("connection_id", "provider_account_id", name="uq_conn_external_account"),
    )

    organization_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("organizations.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    connection_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("integration_connections.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    provider_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("integration_providers.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    provider_account_id: Mapped[str] = mapped_column(String(255), index=True, nullable=False)
    provider_user_id: Mapped[str | None] = mapped_column(String(255), nullable=True)
    account_name: Mapped[str] = mapped_column(String(255), nullable=False)
    display_name: Mapped[str] = mapped_column(String(255), nullable=False)
    account_type: Mapped[str] = mapped_column(String(100), nullable=False)
    profile_image_url: Mapped[str | None] = mapped_column(String(1000), nullable=True)
    granted_scopes: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    available_capabilities: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    provider_metadata: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    connection_status: Mapped[str] = mapped_column(String(40), default="ACTIVE", nullable=False)
    last_discovered_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
    )

    connection: Mapped[IntegrationConnection] = relationship(
        "IntegrationConnection", back_populates="external_accounts"
    )


class BusinessIntegrationMapping(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """Maps a discovered external account to a SocionAI Business and optional Branch."""

    __tablename__ = "business_integration_mappings"
    __table_args__ = (
        Index("ix_biz_int_map_org_biz", "organization_id", "business_id"),
        Index(
            "uq_active_external_account_biz_branch",
            "external_account_id",
            "business_id",
            text("COALESCE(location_id, '00000000-0000-0000-0000-000000000000'::uuid)"),
            unique=True,
            postgresql_where=text("is_active IS TRUE"),
        ),
    )

    organization_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("organizations.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    connection_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("integration_connections.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    external_account_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("external_accounts.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    business_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("businesses.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    location_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("business_locations.id", ondelete="CASCADE"),
        index=True,
        nullable=True,
    )
    mapped_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, index=True, nullable=False)
    unmapped_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


# ── Webhooks, Sync & Rate-Limit Resilience ────────────────────────────────────


class WebhookSubscription(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """Tracks registered inbound webhook endpoints/subscriptions per connection."""

    __tablename__ = "webhook_subscriptions"

    organization_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("organizations.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    provider_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("integration_providers.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    connection_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("integration_connections.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    external_subscription_id: Mapped[str | None] = mapped_column(
        String(255), index=True, nullable=True
    )
    webhook_url: Mapped[str] = mapped_column(String(500), nullable=False)
    signing_secret_encrypted: Mapped[str | None] = mapped_column(Text, nullable=True)
    subscribed_events: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    status: Mapped[str] = mapped_column(String(30), default="ACTIVE", nullable=False)
    last_received_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )


class WebhookEvent(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """Idempotent inbound webhook event store with deduplication, retry, and dead-letter status."""

    __tablename__ = "webhook_events"
    __table_args__ = (
        UniqueConstraint("provider_id", "external_event_id", name="uq_webhook_provider_event_id"),
    )

    organization_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("organizations.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    provider_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("integration_providers.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    connection_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("integration_connections.id", ondelete="SET NULL"),
        index=True,
        nullable=True,
    )
    external_event_id: Mapped[str] = mapped_column(String(255), nullable=False)
    event_type: Mapped[str] = mapped_column(String(120), index=True, nullable=False)
    signature_valid: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    received_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
    )
    event_timestamp: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    processing_status: Mapped[str] = mapped_column(
        String(30), default=WebhookEventStatus.RECEIVED.value, index=True, nullable=False
    )
    retry_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    processed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    sanitized_error: Mapped[str | None] = mapped_column(String(500), nullable=True)
    payload_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)


class SyncJob(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """Tracks asynchronous background synchronization executions per connection."""

    __tablename__ = "sync_jobs"

    organization_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("organizations.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    connection_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("integration_connections.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    provider_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("integration_providers.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    sync_mode: Mapped[str] = mapped_column(
        String(30), default=SyncMode.MANUAL.value, nullable=False
    )
    status: Mapped[str] = mapped_column(
        String(30), default=SyncJobStatus.PENDING.value, index=True, nullable=False
    )
    triggered_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    celery_task_id: Mapped[str | None] = mapped_column(String(100), nullable=True)
    attempt_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    max_attempts: Mapped[int] = mapped_column(Integer, default=5, nullable=False)
    next_retry_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    items_processed: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    sanitized_error: Mapped[str | None] = mapped_column(String(500), nullable=True)
    metadata_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)


class SyncCheckpoint(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """Stores incremental cursor checkpoints per connection and synchronized resource type."""

    __tablename__ = "sync_checkpoints"
    __table_args__ = (
        UniqueConstraint("connection_id", "resource_type", name="uq_sync_checkpoint"),
    )

    organization_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("organizations.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    connection_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("integration_connections.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    resource_type: Mapped[str] = mapped_column(String(100), nullable=False)
    cursor_token: Mapped[str | None] = mapped_column(String(500), nullable=True)
    last_synced_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    metadata_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)


class ProviderRateLimitState(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """Per-tenant / per-connection provider rate limit bucket and circuit breaker state."""

    __tablename__ = "provider_rate_limit_states"
    __table_args__ = (
        UniqueConstraint(
            "organization_id",
            "provider_id",
            "bucket_key",
            name="uq_rate_limit_org_provider_bucket",
        ),
    )

    organization_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("organizations.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    provider_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("integration_providers.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    connection_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("integration_connections.id", ondelete="CASCADE"),
        index=True,
        nullable=True,
    )
    bucket_key: Mapped[str] = mapped_column(String(255), nullable=False)
    remaining_requests: Mapped[int | None] = mapped_column(Integer, nullable=True)
    limit_requests: Mapped[int | None] = mapped_column(Integer, nullable=True)
    reset_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    retry_after_until: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    circuit_state: Mapped[str] = mapped_column(
        String(20), default=CircuitState.CLOSED.value, nullable=False
    )
    failure_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    circuit_opened_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )


class IntegrationAuditLog(Base, UUIDPrimaryKeyMixin):
    """Immutable audit log recording integration lifecycle, mapping, vault, webhook, and sync actions."""

    __tablename__ = "integration_audit_logs"

    organization_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("organizations.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    connection_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("integration_connections.id", ondelete="SET NULL"),
        index=True,
        nullable=True,
    )
    business_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("businesses.id", ondelete="SET NULL"),
        index=True,
        nullable=True,
    )
    actor_user_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        index=True,
        nullable=True,
    )
    action: Mapped[str] = mapped_column(String(100), index=True, nullable=False)
    resource_type: Mapped[str] = mapped_column(String(100), nullable=False)
    resource_id: Mapped[str | None] = mapped_column(String(100), nullable=True)
    payload: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
    )


class PlatformServiceConnectionConfig(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """
    Platform-wide External Service & OAuth App Configuration Vault.
    Non-tenant table storing public identifiers (client IDs, hosts, tier flags) alongside
    AES-256-GCM encrypted secrets via TokenVaultService (never exposed in plaintext).
    """

    __tablename__ = "platform_service_configs"

    service_key: Mapped[str] = mapped_column(String(64), unique=True, index=True, nullable=False)
    display_name: Mapped[str] = mapped_column(String(160), nullable=False)
    category: Mapped[str] = mapped_column(String(32), index=True, nullable=False)
    mode: Mapped[str] = mapped_column(String(24), default="SANDBOX", nullable=False)
    is_enabled: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    config_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    primary_secret_encrypted: Mapped[str | None] = mapped_column(Text, nullable=True)
    primary_secret_hint: Mapped[str | None] = mapped_column(String(32), nullable=True)
    secondary_secret_encrypted: Mapped[str | None] = mapped_column(Text, nullable=True)
    secondary_secret_hint: Mapped[str | None] = mapped_column(String(32), nullable=True)
    last_tested_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    last_test_status: Mapped[str | None] = mapped_column(String(32), nullable=True)
    last_test_message: Mapped[str | None] = mapped_column(String(400), nullable=True)
    updated_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
