"""
Pydantic v2 Request & Response DTOs for X (Twitter) API v2 Integration.
Enforces strict typing, prevents plaintext client_secret leakage, and surfaces tier/quota rules.
"""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, field_validator

# ── Status & Capability Summary ───────────────────────────────────────────────


class XStatusResponseDTO(BaseModel):
    connected: bool
    connections_count: int
    accounts_count: int
    byok_connections_count: int
    active_mappings_count: int
    posts_count: int
    mentions_count: int
    search_monitors_count: int
    analytics_snapshots_count: int
    sandbox_mode: bool
    api_base_url: str
    default_sync_interval_seconds: int
    webhooks_enabled: bool
    tier_policy_notice: str


# ── OAuth Proxy & Tenant BYOK Credentials ─────────────────────────────────────


class XOAuthAuthorizeRequestDTO(BaseModel):
    model_config = ConfigDict(extra="forbid")

    redirect_uri: str = Field(..., min_length=8, max_length=1000)
    business_id: uuid.UUID | None = None
    location_id: uuid.UUID | None = None
    scopes: list[str] | None = None
    display_label: str | None = Field(default=None, max_length=200)
    byok_client_id: str | None = Field(default=None, max_length=255)
    byok_client_secret: str | None = Field(default=None, max_length=512)


class XOAuthCallbackRequestDTO(BaseModel):
    model_config = ConfigDict(extra="forbid")

    state: str = Field(..., min_length=8)
    code: str | None = None
    error: str | None = None
    error_description: str | None = None
    redirect_uri: str | None = None


class XByokConfigRequestDTO(BaseModel):
    model_config = ConfigDict(extra="forbid")

    use_byok: bool = True
    byok_client_id: str | None = Field(default=None, max_length=255)
    byok_client_secret: str | None = Field(default=None, max_length=512)
    api_tier: str | None = Field(default=None, max_length=40)


class XByokConfigResponseDTO(BaseModel):
    connection_id: uuid.UUID
    credential_source: str
    uses_byok: bool
    byok_client_id: str | None = None
    has_byok_client_secret: bool
    api_tier: str


# ── Discovered X Accounts & Business Mappings ─────────────────────────────────


class XDiscoverRequestDTO(BaseModel):
    model_config = ConfigDict(extra="forbid")

    connection_id: uuid.UUID | None = None


class XAccountSyncPolicyRequestDTO(BaseModel):
    model_config = ConfigDict(extra="forbid")

    sync_interval_seconds: int = Field(..., ge=300, le=86400)
    api_tier: str | None = Field(default=None, max_length=40)
    webhooks_enabled: bool | None = None


class XAccountResponseDTO(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    organization_id: uuid.UUID
    connection_id: uuid.UUID
    external_account_id: uuid.UUID | None = None
    x_user_id: str
    username: str
    name: str
    description: str | None = None
    profile_image_url: str | None = None
    verified: bool
    verified_type: str
    is_premium: bool
    api_tier: str
    uses_byok: bool
    sync_interval_seconds: int
    webhooks_enabled: bool
    followers_count: int
    following_count: int
    tweet_count: int
    listed_count: int
    granted_scopes_json: list[str] = Field(default_factory=list)
    last_synced_at: datetime | None = None
    next_sync_at: datetime | None = None
    last_discovered_at: datetime

    @field_validator("granted_scopes_json", mode="before")
    @classmethod
    def coerce_null_scopes(cls, v: Any) -> list[str]:
        return [] if v is None else list(v)


class XMappingCreateRequestDTO(BaseModel):
    model_config = ConfigDict(extra="forbid")

    business_id: uuid.UUID
    location_id: uuid.UUID | None = None
    x_account_db_id: uuid.UUID
    is_default_for_publishing: bool = False


class XMappingResponseDTO(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    organization_id: uuid.UUID
    business_id: uuid.UUID
    location_id: uuid.UUID | None = None
    x_account_db_id: uuid.UUID
    integration_mapping_id: uuid.UUID | None = None
    is_active: bool
    is_default_for_publishing: bool
    created_at: datetime


# ── Media Presign & v2 Upload Lifecycle ───────────────────────────────────────


class XMediaPresignRequestDTO(BaseModel):
    model_config = ConfigDict(extra="forbid")

    x_account_db_id: uuid.UUID
    filename: str = Field(..., min_length=1, max_length=255)
    mime_type: str = Field(..., min_length=3, max_length=120)
    media_category: str = Field(default="tweet_image", max_length=32)
    size_bytes: int = Field(..., gt=0)
    alt_text: str | None = Field(default=None, max_length=1000)


class XMediaPresignResponseDTO(BaseModel):
    media_asset_id: uuid.UUID
    upload_url: str
    upload_method: str
    s3_key: str
    headers: dict[str, str]
    expires_in_seconds: int
    media_category: str
    v2_upload_flow: str


class XMediaRegisterRequestDTO(BaseModel):
    model_config = ConfigDict(extra="forbid")

    x_account_db_id: uuid.UUID
    media_category: str = Field(default="tweet_image", max_length=32)
    mime_type: str = Field(..., min_length=3, max_length=120)
    size_bytes: int = Field(..., gt=0)
    s3_key: str | None = Field(default=None, max_length=500)
    source_url: str | None = Field(default=None, max_length=1500)
    alt_text: str | None = Field(default=None, max_length=1000)
    upload_immediately: bool = True


class XMediaAssetResponseDTO(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    organization_id: uuid.UUID
    x_account_db_id: uuid.UUID
    x_post_db_id: uuid.UUID | None = None
    media_category: str
    mime_type: str
    size_bytes: int
    s3_key: str | None = None
    source_url: str | None = None
    alt_text: str | None = None
    external_media_id: str | None = None
    media_key: str | None = None
    processing_state: str
    check_after_secs: int | None = None
    chunk_count: int
    sanitized_error: str | None = None
    created_at: datetime


# ── Posts & Sequential Threads ────────────────────────────────────────────────


class XThreadSegmentInputDTO(BaseModel):
    model_config = ConfigDict(extra="forbid")

    text: str | None = Field(default=None, max_length=25000)
    media_asset_ids: list[uuid.UUID] = Field(default_factory=list)


class XThreadSegmentResponseDTO(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    segment_index: int
    text: str
    char_count: int
    media_ids_json: list[str] = Field(default_factory=list)
    in_reply_to_tweet_id: str | None = None
    external_tweet_id: str | None = None
    status: str
    published_at: datetime | None = None
    sanitized_error: str | None = None

    @field_validator("media_ids_json", mode="before")
    @classmethod
    def coerce_media_list(cls, v: Any) -> list[str]:
        return [] if v is None else list(v)


class XPostCreateRequestDTO(BaseModel):
    model_config = ConfigDict(extra="forbid")

    business_id: uuid.UUID
    location_id: uuid.UUID | None = None
    x_account_db_id: uuid.UUID
    post_type: str = Field(default="SINGLE", max_length=30)
    text: str | None = Field(default=None, max_length=25000)
    media_asset_ids: list[uuid.UUID] = Field(default_factory=list)
    thread_segments: list[XThreadSegmentInputDTO] | None = None
    in_reply_to_tweet_id: str | None = Field(default=None, max_length=64)
    quote_tweet_id: str | None = Field(default=None, max_length=64)
    reply_settings: str | None = Field(default=None, max_length=32)
    scheduled_at: datetime | None = None
    publish_now: bool = False
    require_approval: bool = False


class XPostUpdateRequestDTO(BaseModel):
    model_config = ConfigDict(extra="forbid")

    text: str | None = Field(default=None, max_length=25000)
    reply_settings: str | None = Field(default=None, max_length=32)
    media_asset_ids: list[uuid.UUID] | None = None
    scheduled_at: datetime | None = None


class XPostScheduleRequestDTO(BaseModel):
    model_config = ConfigDict(extra="forbid")

    scheduled_at: datetime


class XPostResponseDTO(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    organization_id: uuid.UUID
    business_id: uuid.UUID
    location_id: uuid.UUID | None = None
    x_account_db_id: uuid.UUID
    post_type: str
    text: str | None = None
    char_count: int
    reply_settings: str | None = None
    in_reply_to_tweet_id: str | None = None
    quote_tweet_id: str | None = None
    media_ids_json: list[str] = Field(default_factory=list)
    status: str
    scheduled_at: datetime | None = None
    published_at: datetime | None = None
    deleted_upstream_at: datetime | None = None
    external_tweet_id: str | None = None
    conversation_id: str | None = None
    attempt_count: int
    sanitized_error: str | None = None
    thread_segments: list[XThreadSegmentResponseDTO] = Field(default_factory=list)
    created_at: datetime
    updated_at: datetime

    @field_validator("media_ids_json", mode="before")
    @classmethod
    def coerce_null_media(cls, v: Any) -> list[str]:
        return [] if v is None else list(v)


# ── Mentions, Replies & Manual Engagement ─────────────────────────────────────


class XSyncRequestDTO(BaseModel):
    model_config = ConfigDict(extra="forbid")

    x_account_db_id: uuid.UUID | None = None
    max_results: int = Field(default=20, ge=5, le=100)


class XMentionReplyRequestDTO(BaseModel):
    model_config = ConfigDict(extra="forbid")

    reply_text: str = Field(..., min_length=1, max_length=25000)


class XManualEngagementRequestDTO(BaseModel):
    model_config = ConfigDict(extra="forbid")

    x_account_db_id: uuid.UUID


class XMentionResponseDTO(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    organization_id: uuid.UUID
    x_account_db_id: uuid.UUID
    external_tweet_id: str
    conversation_id: str | None = None
    in_reply_to_tweet_id: str | None = None
    item_type: str
    author_x_user_id: str
    author_username: str
    author_name: str | None = None
    text: str
    tweet_created_at: datetime | None = None
    moderation_status: str
    reply_external_tweet_id: str | None = None
    reply_text: str | None = None
    replied_at: datetime | None = None
    liked_by_account: bool
    reposted_by_account: bool
    public_metrics_json: dict[str, Any] = Field(default_factory=dict)
    created_at: datetime


# ── Scoped 7-Day Search & Monitors ────────────────────────────────────────────


class XRecentSearchRequestDTO(BaseModel):
    model_config = ConfigDict(extra="forbid")

    x_account_db_id: uuid.UUID
    query_string: str = Field(..., min_length=1, max_length=512)
    start_time: datetime | None = None
    max_results: int = Field(default=20, ge=10, le=100)


class XSearchMonitorCreateRequestDTO(BaseModel):
    model_config = ConfigDict(extra="forbid")

    x_account_db_id: uuid.UUID
    business_id: uuid.UUID | None = None
    label: str = Field(..., min_length=2, max_length=160)
    query_string: str = Field(..., min_length=1, max_length=512)
    max_results_per_run: int = Field(default=20, ge=10, le=100)
    daily_read_budget: int = Field(default=100, ge=10, le=10000)


class XSearchMonitorResponseDTO(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    organization_id: uuid.UUID
    x_account_db_id: uuid.UUID
    business_id: uuid.UUID | None = None
    label: str
    query_string: str
    is_active: bool
    since_id: str | None = None
    max_results_per_run: int
    daily_read_budget: int
    reads_consumed_today: int
    last_executed_at: datetime | None = None
    last_results_count: int
    recent_results_json: list[dict[str, Any]] = Field(default_factory=list)
    created_at: datetime


# ── Analytics & Sync Logs ─────────────────────────────────────────────────────


class XAnalyticsSnapshotResponseDTO(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    organization_id: uuid.UUID
    x_account_db_id: uuid.UUID
    x_post_db_id: uuid.UUID | None = None
    snapshot_scope: str
    external_tweet_id: str | None = None
    period_start: datetime
    period_end: datetime
    followers_count: int
    following_count: int
    tweet_count: int
    listed_count: int
    impressions: int
    likes: int
    replies: int
    reposts: int
    quotes: int
    bookmarks: int
    url_link_clicks: int
    user_profile_clicks: int
    includes_non_public_metrics: bool
    non_public_window_expired: bool
    metrics_json: dict[str, Any] = Field(default_factory=dict)
    created_at: datetime


class XSyncLogResponseDTO(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    organization_id: uuid.UUID
    x_account_db_id: uuid.UUID | None = None
    sync_type: str
    status: str
    items_processed: int
    api_calls_made: int
    estimated_read_units: int
    cursor_value: str | None = None
    started_at: datetime
    completed_at: datetime | None = None
    sanitized_error: str | None = None
    details_json: dict[str, Any] = Field(default_factory=dict)


class XWebhookChallengeResponseDTO(BaseModel):
    response_token: str
