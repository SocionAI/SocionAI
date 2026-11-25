"""
Pydantic v2 Request & Response DTOs for LinkedIn Professional & Organization Integration.
Enforces strict typing, prevents credential/secret leakage, and surfaces verified API limits.
"""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, field_validator

# ── Status & Capability Schemas ───────────────────────────────────────────────


class LinkedInStatusResponseDTO(BaseModel):
    connected: bool
    connections_count: int
    member_profiles_count: int
    organizations_count: int
    active_mappings_count: int
    posts_count: int
    comments_count: int
    analytics_snapshots_count: int
    sandbox_mode: bool
    api_version: str
    default_sync_interval_seconds: int
    app_review_notice: str


# ── OAuth Proxy Requests ──────────────────────────────────────────────────────


class LinkedInOAuthAuthorizeRequestDTO(BaseModel):
    redirect_uri: str = Field(..., min_length=1, max_length=1000)
    business_id: uuid.UUID | None = None
    location_id: uuid.UUID | None = None
    auth_profile: str = Field(
        default="COMMUNITY_MANAGEMENT",
        pattern="^(COMMUNITY_MANAGEMENT|MEMBER_SHARE_OIDC)$",
        description="COMMUNITY_MANAGEMENT (Organization Pages) or MEMBER_SHARE_OIDC (Sign In + Share on LinkedIn)",
    )
    scopes: list[str] | None = None


class LinkedInOAuthCallbackRequestDTO(BaseModel):
    state: str = Field(..., min_length=8)
    code: str | None = None
    error: str | None = None
    error_description: str | None = None
    redirect_uri: str | None = None


# ── Discovery & Account Response DTOs ─────────────────────────────────────────


class LinkedInDiscoverRequestDTO(BaseModel):
    connection_id: uuid.UUID | None = None


class LinkedInMemberProfileResponseDTO(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    organization_id: uuid.UUID
    connection_id: uuid.UUID
    external_account_id: uuid.UUID | None = None
    person_urn: str
    member_sub: str
    full_name: str
    headline: str | None = None
    vanity_name: str | None = None
    email: str | None = None
    profile_image_url: str | None = None
    granted_scopes_json: list[str] = Field(default_factory=list)
    can_publish_member_posts: bool
    can_read_member_analytics: bool
    last_synced_at: datetime | None = None
    last_discovered_at: datetime


class LinkedInOrganizationResponseDTO(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    organization_id: uuid.UUID
    connection_id: uuid.UUID
    external_account_id: uuid.UUID | None = None
    organization_urn: str
    linkedin_org_id: str
    localized_name: str
    vanity_name: str | None = None
    website_url: str | None = None
    logo_url: str | None = None
    acl_roles_json: list[str] = Field(default_factory=list)
    acl_state: str
    can_publish_org_posts: bool
    can_moderate_org_comments: bool
    can_read_org_analytics: bool
    followers_count: int | None = None
    sync_interval_seconds: int
    webhook_subscribed: bool
    api_tier: str
    last_synced_at: datetime | None = None
    last_discovered_at: datetime


# ── Business & Branch Mappings ────────────────────────────────────────────────


class LinkedInMappingCreateRequestDTO(BaseModel):
    business_id: uuid.UUID
    location_id: uuid.UUID | None = None
    target_type: str = Field(..., pattern="^(ORGANIZATION|MEMBER)$")
    linkedin_organization_db_id: uuid.UUID | None = None
    linkedin_member_profile_db_id: uuid.UUID | None = None
    is_default_for_publishing: bool = False


class LinkedInMappingResponseDTO(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    organization_id: uuid.UUID
    business_id: uuid.UUID
    location_id: uuid.UUID | None = None
    target_type: str
    linkedin_organization_db_id: uuid.UUID | None = None
    linkedin_member_profile_db_id: uuid.UUID | None = None
    integration_mapping_id: uuid.UUID | None = None
    is_active: bool
    is_default_for_publishing: bool
    created_at: datetime


# ── Presigned S3 Upload & Multi-Format Post Composer DTOs ─────────────────────


class LinkedInMediaPresignRequestDTO(BaseModel):
    filename: str = Field(..., min_length=1, max_length=255)
    mime_type: str = Field(..., min_length=3, max_length=120)
    media_kind: str = Field(..., pattern="^(IMAGE|VIDEO|DOCUMENT)$")
    file_size_bytes: int = Field(..., ge=1)


class LinkedInMediaPresignResponseDTO(BaseModel):
    object_key: str
    upload_url: str
    public_url: str
    expires_in_seconds: int


class LinkedInMediaItemInputDTO(BaseModel):
    url: str = Field(..., min_length=8, max_length=2000)
    media_kind: str = Field(..., pattern="^(IMAGE|VIDEO|DOCUMENT)$")
    mime_type: str | None = None
    file_size_bytes: int | None = Field(default=None, ge=1)
    duration_seconds: float | None = Field(default=None, gt=0.0)
    page_count: int | None = Field(default=None, ge=1)
    title: str | None = Field(default=None, max_length=255)
    alt_text: str | None = Field(default=None, max_length=500)


class LinkedInPollOptionsInputDTO(BaseModel):
    question: str | None = Field(default=None, max_length=140)
    options: list[str] = Field(..., min_length=2, max_length=4)
    duration: str = Field(
        default="ONE_WEEK",
        pattern="^(ONE_DAY|THREE_DAYS|ONE_WEEK|TWO_WEEKS)$",
    )


class LinkedInPostCreateRequestDTO(BaseModel):
    business_id: uuid.UUID
    location_id: uuid.UUID | None = None
    target_type: str = Field(default="ORGANIZATION", pattern="^(ORGANIZATION|MEMBER)$")
    linkedin_organization_db_id: uuid.UUID | None = None
    linkedin_member_profile_db_id: uuid.UUID | None = None
    content_format: str = Field(
        default="TEXT",
        pattern="^(TEXT|ARTICLE|IMAGE|MULTI_IMAGE|VIDEO|DOCUMENT|POLL)$",
    )
    commentary: str = Field(default="", max_length=3000)
    visibility: str = Field(default="PUBLIC", pattern="^(PUBLIC|CONNECTIONS|LOGGED_IN)$")
    article_url: str | None = Field(default=None, max_length=2000)
    article_title: str | None = Field(default=None, max_length=500)
    article_description: str | None = Field(default=None, max_length=2000)
    media_items: list[LinkedInMediaItemInputDTO] = Field(default_factory=list, max_length=20)
    poll_options: LinkedInPollOptionsInputDTO | None = None
    scheduled_for: datetime | None = None
    use_native_linkedin_scheduling: bool = False
    submit_for_approval: bool = False
    publish_now: bool = False

    @field_validator("commentary")
    @classmethod
    def strip_commentary(cls, v: str) -> str:
        return v.strip()


class LinkedInPostUpdateRequestDTO(BaseModel):
    commentary: str | None = Field(default=None, max_length=3000)
    article_url: str | None = Field(default=None, max_length=2000)
    article_title: str | None = Field(default=None, max_length=500)
    article_description: str | None = Field(default=None, max_length=2000)
    media_items: list[LinkedInMediaItemInputDTO] | None = None
    poll_options: LinkedInPollOptionsInputDTO | None = None
    scheduled_for: datetime | None = None


class LinkedInPostScheduleRequestDTO(BaseModel):
    scheduled_for: datetime


class LinkedInPostResponseDTO(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    organization_id: uuid.UUID
    business_id: uuid.UUID
    location_id: uuid.UUID | None = None
    target_type: str
    author_urn: str
    linkedin_organization_db_id: uuid.UUID | None = None
    linkedin_member_profile_db_id: uuid.UUID | None = None
    content_format: str
    commentary: str
    visibility: str
    article_url: str | None = None
    article_title: str | None = None
    article_description: str | None = None
    media_items_json: list[dict[str, Any]] = Field(default_factory=list)
    poll_options_json: dict[str, Any] = Field(default_factory=dict)
    uploaded_asset_urns_json: list[str] = Field(default_factory=list)
    workflow_status: str
    scheduled_for: datetime | None = None
    external_post_urn: str | None = None
    permalink: str | None = None
    retry_count: int
    error_code: str | None = None
    sanitized_error: str | None = None
    approved_by_user_id: uuid.UUID | None = None
    approved_at: datetime | None = None
    published_at: datetime | None = None
    created_at: datetime


# ── Comments & Manual Moderation DTOs ─────────────────────────────────────────


class LinkedInCommentsSyncRequestDTO(BaseModel):
    linkedin_organization_db_id: uuid.UUID | None = None
    target_post_urn: str | None = None


class LinkedInCommentReplyRequestDTO(BaseModel):
    text: str = Field(..., min_length=1, max_length=1250)

    @field_validator("text")
    @classmethod
    def strip_text(cls, v: str) -> str:
        cleaned = v.strip()
        if not cleaned:
            raise ValueError("Comment reply text cannot be blank.")
        return cleaned


class LinkedInCommentResponseDTO(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    organization_id: uuid.UUID
    linkedin_organization_db_id: uuid.UUID | None = None
    linkedin_post_db_id: uuid.UUID | None = None
    target_post_urn: str
    external_comment_urn: str
    parent_comment_urn: str | None = None
    actor_urn: str | None = None
    author_name: str
    message_text: str
    likes_count: int
    reactions_summary_json: dict[str, Any] = Field(default_factory=dict)
    moderation_status: str
    replied_text: str | None = None
    replied_at: datetime | None = None
    replied_by_user_id: uuid.UUID | None = None
    comment_created_at: datetime


# ── Analytics & Sync Telemetry DTOs ───────────────────────────────────────────


class LinkedInAnalyticsSyncRequestDTO(BaseModel):
    linkedin_organization_db_id: uuid.UUID | None = None
    linkedin_member_profile_db_id: uuid.UUID | None = None
    include_member_post_analytics: bool = False


class LinkedInAnalyticsSnapshotResponseDTO(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    organization_id: uuid.UUID
    target_type: str
    linkedin_organization_db_id: uuid.UUID | None = None
    linkedin_member_profile_db_id: uuid.UUID | None = None
    target_urn: str
    post_urn: str | None = None
    metric_scope: str
    period_type: str
    period_start: datetime
    period_end: datetime
    impressions: int
    unique_impressions: int
    clicks: int
    likes: int
    comments_count: int
    shares: int
    engagement_rate: float
    followers_total: int
    followers_gained: int
    page_views: int
    unique_visitors: int
    demographics_json: dict[str, Any] = Field(default_factory=dict)
    captured_at: datetime


class LinkedInSyncRequestDTO(BaseModel):
    connection_id: uuid.UUID | None = None
    include_comments: bool = True
    include_analytics: bool = True


class LinkedInSyncLogResponseDTO(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    organization_id: uuid.UUID
    connection_id: uuid.UUID
    sync_type: str
    status: str
    items_processed: int
    rate_limit_remaining: int | None = None
    details_json: dict[str, Any] = Field(default_factory=dict)
    sanitized_error: str | None = None
    started_at: datetime
    completed_at: datetime | None = None


class LinkedInWebhookChallengeResponseDTO(BaseModel):
    challengeCode: str
    challengeResponse: str
