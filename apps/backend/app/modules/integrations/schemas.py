"""
Pydantic v2 DTOs for External Platform Integration Catalogue, OAuth Flows,
Connections, Account Discovery, Mappings, Webhooks, Sync & Vault Rotation.
Strictly forbids secret exposure in response contracts.
"""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, field_validator


class ProviderCapabilityDTO(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    provider_id: uuid.UUID
    capability_key: str
    display_name: str
    access_type: str
    required_scopes: list[str]
    api_availability: str
    is_supported: bool
    access_restrictions: str | None = None
    app_review_required: bool
    app_review_notes: str | None = None
    limitations: str | None = None
    supported_account_types: list[str]
    implementation_status: str


class ProviderSummaryDTO(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    provider_key: str
    name: str
    category: str
    logo_icon_ref: str
    description: str
    auth_mechanism: str
    oauth_version: str
    api_version: str
    webhook_supported: bool
    webhook_mode: str
    supports_pkce: bool
    supports_refresh_token: bool
    uses_nonce: bool
    default_sync_interval_seconds: int | None = None
    is_active: bool


class ProviderDetailDTO(ProviderSummaryDTO):
    required_scopes: list[str]
    optional_scopes: list[str]
    supported_capabilities_summary: list[str]
    rate_limit_config: dict[str, Any]
    sync_policy_notes: str | None = None
    documentation_ref: str
    env_config_metadata: dict[str, Any]
    capabilities: list[ProviderCapabilityDTO] = Field(default_factory=list)


class OAuthAuthorizeRequestDTO(BaseModel):
    model_config = ConfigDict(extra="forbid")

    redirect_uri: str = Field(min_length=8, max_length=500)
    business_id: uuid.UUID | None = None
    location_id: uuid.UUID | None = None
    scopes: list[str] | None = None
    display_label: str | None = Field(default=None, max_length=200)
    byok_client_id: str | None = Field(default=None, max_length=255)
    byok_client_secret: str | None = Field(default=None, max_length=512)


class OAuthCallbackRequestDTO(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)

    state: str = Field(min_length=10, max_length=2048)
    code: str | None = Field(default=None, max_length=8192)
    error: str | None = Field(default=None, max_length=256)
    error_description: str | None = Field(default=None, max_length=1024)
    redirect_uri: str | None = Field(default=None, min_length=8, max_length=500)


class OAuthAuthorizeResponseDTO(BaseModel):
    provider_key: str
    authorization_url: str
    state: str
    flow_type: str
    pkce_enabled: bool
    expires_at: datetime
    redirect_uri: str
    requested_scopes: list[str]


class GrantedScopeDTO(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    scope_name: str
    granted_at: datetime


class IntegrationConnectionResponseDTO(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    organization_id: uuid.UUID
    business_id: uuid.UUID | None = None
    location_id: uuid.UUID | None = None
    provider_id: uuid.UUID
    connected_by_user_id: uuid.UUID | None = None
    display_label: str | None = None
    status: str
    health_status: str
    token_expires_at: datetime | None = None
    last_health_check_at: datetime | None = None
    last_health_check_details: dict[str, Any] = Field(default_factory=dict)
    last_sync_attempt_at: datetime | None = None
    last_sync_success_at: datetime | None = None
    next_sync_at: datetime | None = None
    sync_interval_seconds: int | None = None
    sanitized_last_error: str | None = None
    disconnected_at: datetime | None = None
    reauthorization_required_at: datetime | None = None
    credential_source: str = "PLATFORM"
    byok_client_id: str | None = None
    metadata_json: dict[str, Any] = Field(default_factory=dict)
    granted_scopes: list[GrantedScopeDTO] = Field(default_factory=list)
    created_at: datetime | None = None
    updated_at: datetime | None = None

    @field_validator("last_health_check_details", "metadata_json", mode="before")
    @classmethod
    def coerce_null_dict(cls, v: Any) -> dict[str, Any]:
        return {} if v is None else v

    @field_validator("credential_source", mode="before")
    @classmethod
    def coerce_credential_source(cls, v: Any) -> str:
        return "PLATFORM" if not v else str(v)


class OAuthCallbackResultDTO(BaseModel):
    status: str
    connection: IntegrationConnectionResponseDTO | None = None
    provider_key: str
    granted_scopes: list[str] = Field(default_factory=list)
    missing_recommended_scopes: list[str] = Field(default_factory=list)
    discovered_accounts_count: int = 0
    message: str


class ReconnectRequestDTO(BaseModel):
    model_config = ConfigDict(extra="forbid")

    redirect_uri: str | None = Field(default=None, max_length=500)
    force_oauth_reconsent: bool = False
    scopes: list[str] | None = None


class DisconnectRequestDTO(BaseModel):
    model_config = ConfigDict(extra="forbid")

    revoke_upstream_token: bool = True
    reason: str | None = Field(default=None, max_length=255)


class ConnectionStatusResponseDTO(BaseModel):
    connection_id: uuid.UUID
    provider_key: str
    status: str
    health_status: str
    token_valid: bool
    has_refresh_token: bool
    token_expires_at: datetime | None = None
    reauthorization_required: bool
    last_health_check_at: datetime | None = None
    last_sync_attempt_at: datetime | None = None
    last_sync_success_at: datetime | None = None
    next_sync_at: datetime | None = None
    sanitized_last_error: str | None = None


class HealthCheckResponseDTO(BaseModel):
    connection_id: uuid.UUID
    healthy: bool
    status: str
    token_valid: bool
    auto_refreshed: bool = False
    sanitized_message: str
    checked_at: datetime
    details: dict[str, Any] = Field(default_factory=dict)


class ExternalAccountResponseDTO(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    organization_id: uuid.UUID
    connection_id: uuid.UUID
    provider_id: uuid.UUID
    provider_account_id: str
    provider_user_id: str | None = None
    account_name: str
    display_name: str
    account_type: str
    profile_image_url: str | None = None
    granted_scopes: list[str]
    available_capabilities: list[str]
    provider_metadata: dict[str, Any]
    connection_status: str
    last_discovered_at: datetime


class AccountMapRequestDTO(BaseModel):
    model_config = ConfigDict(extra="forbid")

    business_id: uuid.UUID
    location_id: uuid.UUID | None = None


class BusinessIntegrationMappingResponseDTO(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    organization_id: uuid.UUID
    connection_id: uuid.UUID
    external_account_id: uuid.UUID
    business_id: uuid.UUID
    location_id: uuid.UUID | None = None
    mapped_by_user_id: uuid.UUID | None = None
    is_active: bool
    unmapped_at: datetime | None = None
    created_at: datetime | None = None


class SyncTriggerRequestDTO(BaseModel):
    model_config = ConfigDict(extra="forbid")

    sync_mode: str = Field(default="MANUAL", max_length=30)
    resource_type: str = Field(default="default", max_length=100)
    execute_inline: bool = Field(
        default=False,
        description="Execute inline inside request transaction only when requested in synchronous test/admin contexts; defaults to async Celery dispatch.",
    )

    @field_validator("sync_mode")
    @classmethod
    def validate_sync_mode(cls, v: str) -> str:
        allowed = {"INITIAL", "INCREMENTAL", "MANUAL", "SCHEDULED", "WEBHOOK"}
        upper = v.upper().strip()
        if upper not in allowed:
            raise ValueError(f"Unsupported sync_mode '{v}'. Allowed: {sorted(allowed)}")
        return upper


class SyncJobResponseDTO(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    organization_id: uuid.UUID
    connection_id: uuid.UUID
    provider_id: uuid.UUID
    sync_mode: str
    status: str
    celery_task_id: str | None = None
    attempt_count: int
    max_attempts: int
    next_retry_at: datetime | None = None
    started_at: datetime | None = None
    completed_at: datetime | None = None
    items_processed: int
    sanitized_error: str | None = None
    metadata_json: dict[str, Any]
    created_at: datetime | None = None


class WebhookSubscriptionCreateDTO(BaseModel):
    model_config = ConfigDict(extra="forbid")

    connection_id: uuid.UUID
    webhook_url: str = Field(min_length=10, max_length=500)
    signing_secret: str = Field(min_length=8, max_length=255)
    subscribed_events: list[str] = Field(min_length=1)
    external_subscription_id: str | None = Field(default=None, max_length=255)


class WebhookSubscriptionResponseDTO(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    organization_id: uuid.UUID
    provider_id: uuid.UUID
    connection_id: uuid.UUID
    external_subscription_id: str | None = None
    webhook_url: str
    subscribed_events: list[str]
    status: str
    last_received_at: datetime | None = None
    created_at: datetime | None = None


class WebhookEventResponseDTO(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    organization_id: uuid.UUID
    provider_id: uuid.UUID
    connection_id: uuid.UUID | None = None
    external_event_id: str
    event_type: str
    signature_valid: bool
    received_at: datetime
    event_timestamp: datetime | None = None
    processing_status: str
    retry_count: int
    processed_at: datetime | None = None
    sanitized_error: str | None = None


class WebhookIngestResponseDTO(BaseModel):
    status: str
    provider_key: str
    event_id: str
    processing_status: str
    webhook_event_record_id: uuid.UUID | None = None


class KeyRotationRequestDTO(BaseModel):
    model_config = ConfigDict(extra="forbid")

    force: bool = False


class KeyRotationResponseDTO(BaseModel):
    organization_id: uuid.UUID
    active_key_version: str
    rotated_credentials_count: int


class IntegrationAuditLogResponseDTO(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    organization_id: uuid.UUID
    connection_id: uuid.UUID | None = None
    business_id: uuid.UUID | None = None
    actor_user_id: uuid.UUID | None = None
    action: str
    resource_type: str
    resource_id: str | None = None
    payload: dict[str, Any]
    created_at: datetime


class UnifiedCalendarItemDTO(BaseModel):
    """Cross-platform content calendar entry uniting GBP, Meta, LinkedIn, X, and YouTube."""

    id: uuid.UUID
    platform: str
    provider_key: str
    business_id: uuid.UUID | None = None
    location_id: uuid.UUID | None = None
    target_label: str | None = None
    title: str
    summary: str | None = None
    post_type: str
    status: str
    scheduled_at: datetime | None = None
    published_at: datetime | None = None
    created_at: datetime | None = None
    external_id: str | None = None
    permalink: str | None = None
    privacy_status: str | None = None
