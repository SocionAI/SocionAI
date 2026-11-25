"""
Pydantic v2 Request & Response DTOs for Meta (Facebook & Instagram) Business Integration.
Strictly prevents secret/Page-token leakage and validates supported Meta Graph operations.
"""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, field_validator

# ── Status & Capability Schemas ───────────────────────────────────────────────


class MetaStatusResponseDTO(BaseModel):
    connected: bool
    connections_count: int
    facebook_pages_count: int
    instagram_accounts_count: int
    active_mappings_count: int
    posts_count: int
    comments_count: int
    insight_snapshots_count: int
    sandbox_mode: bool
    graph_api_version: str
    app_review_notice: str


# ── OAuth Proxy Requests ──────────────────────────────────────────────────────


class MetaOAuthAuthorizeRequestDTO(BaseModel):
    provider_key: str = Field(
        default="meta_facebook",
        description="'meta_facebook', 'meta_instagram', 'facebook', or 'instagram'",
    )
    redirect_uri: str = Field(..., min_length=1, max_length=1000)
    business_id: uuid.UUID | None = None
    location_id: uuid.UUID | None = None
    auth_flow: str = Field(
        default="FACEBOOK_LOGIN",
        description="FACEBOOK_LOGIN (Pages + linked IG) or INSTAGRAM_LOGIN (IG Professional direct)",
    )
    scopes: list[str] | None = None


class MetaOAuthCallbackRequestDTO(BaseModel):
    provider_key: str = Field(default="meta_facebook")
    state: str = Field(..., min_length=8)
    code: str | None = None
    error: str | None = None
    error_description: str | None = None
    redirect_uri: str | None = None


# ── Discovery & Account Response DTOs (Zero Plaintext Page Tokens) ────────────


class MetaDiscoverRequestDTO(BaseModel):
    connection_id: uuid.UUID | None = None


class MetaFacebookPageResponseDTO(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    organization_id: uuid.UUID
    connection_id: uuid.UUID
    external_account_id: uuid.UUID | None = None
    page_id: str
    page_name: str
    category: str | None = None
    about: str | None = None
    website: str | None = None
    tasks_json: list[str] = Field(default_factory=list)
    has_create_content_task: bool
    has_manage_task: bool
    has_moderate_task: bool
    has_linked_instagram: bool
    linked_ig_user_id: str | None = None
    webhook_subscribed: bool
    webhook_fields_json: list[str] = Field(default_factory=list)
    profile_image_url: str | None = None
    followers_count: int | None = None
    last_synced_at: datetime | None = None
    last_discovered_at: datetime


class MetaInstagramAccountResponseDTO(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    organization_id: uuid.UUID
    connection_id: uuid.UUID
    external_account_id: uuid.UUID | None = None
    linked_facebook_page_db_id: uuid.UUID | None = None
    ig_user_id: str
    username: str
    name: str | None = None
    account_type: str
    auth_flow_type: str
    linked_facebook_page_id: str | None = None
    profile_image_url: str | None = None
    biography: str | None = None
    followers_count: int
    follows_count: int
    media_count: int
    daily_publish_quota_total: int
    daily_publish_quota_used: int
    webhook_subscribed: bool
    last_synced_at: datetime | None = None
    last_discovered_at: datetime


# ── Business & Branch Mappings ────────────────────────────────────────────────


class MetaMappingCreateRequestDTO(BaseModel):
    business_id: uuid.UUID
    location_id: uuid.UUID | None = None
    platform: str = Field(..., pattern="^(FACEBOOK_PAGE|INSTAGRAM)$")
    facebook_page_db_id: uuid.UUID | None = None
    instagram_account_db_id: uuid.UUID | None = None


class MetaMappingResponseDTO(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    organization_id: uuid.UUID
    business_id: uuid.UUID
    location_id: uuid.UUID | None = None
    platform: str
    facebook_page_db_id: uuid.UUID | None = None
    instagram_account_db_id: uuid.UUID | None = None
    external_account_id: uuid.UUID | None = None
    integration_mapping_id: uuid.UUID | None = None
    is_active: bool
    created_at: datetime


# ── Social Publishing DTOs ────────────────────────────────────────────────────


class MetaMediaItemInputDTO(BaseModel):
    url: str = Field(..., min_length=8, max_length=2000)
    media_kind: str = Field(default="IMAGE", pattern="^(IMAGE|VIDEO)$")
    mime_type: str | None = None
    file_size_bytes: int | None = Field(default=None, ge=1)
    aspect_ratio: float | None = Field(default=None, gt=0.0)
    duration_seconds: float | None = Field(default=None, gt=0.0)
    alt_text: str | None = Field(default=None, max_length=500)


class MetaPostDestinationInputDTO(BaseModel):
    platform: str = Field(..., pattern="^(FACEBOOK_PAGE|INSTAGRAM)$")
    facebook_page_db_id: uuid.UUID | None = None
    instagram_account_db_id: uuid.UUID | None = None
    media_type: str = Field(
        ...,
        pattern="^(TEXT|LINK|PHOTO|MULTI_PHOTO|VIDEO|REELS|STORIES|CAROUSEL)$",
    )


class MetaSocialPostCreateRequestDTO(BaseModel):
    business_id: uuid.UUID
    location_id: uuid.UUID | None = None
    campaign_label: str | None = Field(default=None, max_length=120)
    title: str | None = Field(default=None, max_length=255)
    caption: str = Field(default="", max_length=63206)
    link_url: str | None = Field(default=None, max_length=2000)
    media_items: list[MetaMediaItemInputDTO] = Field(default_factory=list, max_length=20)
    destinations: list[MetaPostDestinationInputDTO] = Field(..., min_length=1, max_length=10)
    scheduled_for: datetime | None = None
    submit_for_approval: bool = False
    publish_now: bool = False
    story_link_sticker_requested: bool = False
    personal_profile_requested: bool = False

    @field_validator("caption")
    @classmethod
    def strip_caption(cls, v: str) -> str:
        return v.strip()


class MetaSocialPostUpdateRequestDTO(BaseModel):
    title: str | None = Field(default=None, max_length=255)
    caption: str | None = Field(default=None, max_length=63206)
    link_url: str | None = Field(default=None, max_length=2000)
    media_items: list[MetaMediaItemInputDTO] | None = None
    scheduled_for: datetime | None = None


class MetaSocialPostScheduleRequestDTO(BaseModel):
    scheduled_for: datetime


class MetaSocialPostTargetResponseDTO(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    target_platform: str
    facebook_page_db_id: uuid.UUID | None = None
    instagram_account_db_id: uuid.UUID | None = None
    destination_media_type: str
    workflow_status: str
    ig_container_id: str | None = None
    ig_child_container_ids_json: list[str] = Field(default_factory=list)
    ig_container_status: str
    external_post_id: str | None = None
    permalink: str | None = None
    retry_count: int
    error_code: str | None = None
    sanitized_error: str | None = None
    published_at: datetime | None = None


class MetaSocialPostResponseDTO(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    organization_id: uuid.UUID
    business_id: uuid.UUID
    location_id: uuid.UUID | None = None
    campaign_label: str | None = None
    title: str | None = None
    caption: str
    link_url: str | None = None
    media_items_json: list[dict[str, Any]] = Field(default_factory=list)
    targeting_platforms_json: list[str] = Field(default_factory=list)
    workflow_status: str
    scheduled_for: datetime | None = None
    approved_by_user_id: uuid.UUID | None = None
    approved_at: datetime | None = None
    published_at: datetime | None = None
    sanitized_error: str | None = None
    created_at: datetime
    targets: list[MetaSocialPostTargetResponseDTO] = Field(default_factory=list)


# ── Comments & Manual Moderation DTOs ─────────────────────────────────────────


class MetaCommentsSyncRequestDTO(BaseModel):
    facebook_page_db_id: uuid.UUID | None = None
    instagram_account_db_id: uuid.UUID | None = None
    external_post_id: str | None = None


class MetaCommentReplyRequestDTO(BaseModel):
    message: str = Field(..., min_length=1, max_length=2200)

    @field_validator("message")
    @classmethod
    def check_non_empty(cls, v: str) -> str:
        stripped = v.strip()
        if not stripped:
            raise ValueError("Comment reply cannot be empty.")
        return stripped


class MetaCommentResponseDTO(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    organization_id: uuid.UUID
    platform: str
    facebook_page_db_id: uuid.UUID | None = None
    instagram_account_db_id: uuid.UUID | None = None
    business_id: uuid.UUID | None = None
    location_id: uuid.UUID | None = None
    external_comment_id: str
    external_post_id: str
    parent_comment_id: str | None = None
    author_name: str | None = None
    author_username: str | None = None
    message: str
    is_hidden: bool
    is_deleted_remote: bool
    reply_status: str
    replied_message: str | None = None
    replied_at: datetime | None = None
    moderated_at: datetime | None = None
    commented_at: datetime | None = None


# ── Insights & Sync Logs DTOs ─────────────────────────────────────────────────


class MetaInsightsSyncRequestDTO(BaseModel):
    facebook_page_db_id: uuid.UUID | None = None
    instagram_account_db_id: uuid.UUID | None = None
    period: str = Field(default="day", pattern="^(day|week|days_28|lifetime)$")


class MetaInsightSnapshotResponseDTO(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    organization_id: uuid.UUID
    platform: str
    facebook_page_db_id: uuid.UUID | None = None
    instagram_account_db_id: uuid.UUID | None = None
    business_id: uuid.UUID | None = None
    subject_type: str
    external_subject_id: str
    metric_name: str
    metric_period: str
    snapshot_date_key: str
    metric_value: float
    breakdowns_json: dict[str, Any] = Field(default_factory=dict)
    metric_end_time: datetime | None = None
    captured_at: datetime
    api_availability_note: str | None = None


class MetaSyncLogResponseDTO(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    organization_id: uuid.UUID
    connection_id: uuid.UUID | None = None
    sync_type: str
    status: str
    items_processed: int
    details_json: dict[str, Any] = Field(default_factory=dict)
    sanitized_error: str | None = None
    started_at: datetime
    completed_at: datetime | None = None
