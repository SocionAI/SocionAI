"""
Pydantic v2 Request & Response Schemas for YouTube Data API v3 & Analytics API v2 Integration.
Strictly omits sensitive fields (OAuth access/refresh tokens, S3 keys, encrypted upload URIs).
"""

from __future__ import annotations

import uuid
from datetime import date, datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field


class YouTubeStatusResponseDTO(BaseModel):
    connected: bool
    connections_count: int
    channels_count: int
    active_mappings_count: int
    videos_count: int
    published_videos_count: int
    scheduled_videos_count: int
    comments_count: int
    playlists_count: int
    analytics_records_count: int
    quota_units_used_today: int
    quota_daily_limit: int
    upload_calls_used_today: int
    upload_daily_limit: int
    app_verified: bool
    sandbox_mode: bool


class YouTubeOAuthAuthorizeRequestDTO(BaseModel):
    redirect_uri: str = Field(..., min_length=8, max_length=1000)
    business_id: uuid.UUID | None = None
    location_id: uuid.UUID | None = None
    include_analytics: bool = True
    scopes: list[str] | None = None


class YouTubeOAuthCallbackRequestDTO(BaseModel):
    state: str = Field(..., min_length=8, max_length=512)
    code: str | None = None
    error: str | None = None
    error_description: str | None = None
    redirect_uri: str | None = None


class YouTubeDiscoverRequestDTO(BaseModel):
    connection_id: uuid.UUID | None = None
    include_health_check: bool = True


class YouTubeChannelResponseDTO(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    organization_id: uuid.UUID
    connection_id: uuid.UUID
    external_account_id: uuid.UUID | None
    google_account_sub: str | None
    google_email: str | None
    google_name: str | None
    channel_id: str
    title: str
    description: str | None
    custom_url: str | None
    thumbnails_json: dict[str, Any]
    country: str | None
    default_language: str | None
    published_at: datetime | None
    uploads_playlist_id: str | None
    privacy_status: str | None
    is_linked_brand_account: bool
    is_verified_for_custom_thumbnails: bool
    subscriber_count: int
    video_count: int
    view_count: int
    hidden_subscriber_count: bool
    granted_scopes_json: list[str]
    sync_interval_seconds: int
    websub_subscribed: bool
    websub_lease_seconds: int | None
    websub_expires_at: datetime | None
    last_synced_at: datetime | None
    created_at: datetime


class YouTubeMappingCreateRequestDTO(BaseModel):
    channel_db_id: uuid.UUID
    business_id: uuid.UUID
    location_id: uuid.UUID | None = None
    is_default_for_publishing: bool = False


class YouTubeMappingResponseDTO(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    organization_id: uuid.UUID
    business_id: uuid.UUID
    location_id: uuid.UUID | None
    channel_db_id: uuid.UUID
    integration_mapping_id: uuid.UUID | None
    is_active: bool
    is_default_for_publishing: bool
    created_at: datetime
    channel: YouTubeChannelResponseDTO | None = None


class YouTubeMediaPresignRequestDTO(BaseModel):
    channel_db_id: uuid.UUID
    original_filename: str = Field(..., min_length=1, max_length=255)
    mime_type: str = Field(default="video/mp4", min_length=3, max_length=120)
    file_size_bytes: int = Field(..., gt=0)
    chunk_size_bytes: int = Field(default=1048576, gt=0)


class YouTubeMediaPresignResponseDTO(BaseModel):
    upload_session_id: uuid.UUID
    media_ref_token: str
    presigned_upload_url: str
    upload_state: str
    chunk_size_bytes: int
    expires_in_seconds: int


class YouTubeUploadSessionResponseDTO(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    organization_id: uuid.UUID
    channel_db_id: uuid.UUID
    media_ref_token: str
    original_filename: str
    mime_type: str
    file_size_bytes: int
    bytes_uploaded: int
    total_bytes: int
    chunk_size_bytes: int
    upload_state: str
    attempt_count: int
    max_attempts: int
    last_error: str | None
    expires_at: datetime | None
    completed_at: datetime | None
    created_at: datetime


class YouTubeVideoCreateRequestDTO(BaseModel):
    channel_db_id: uuid.UUID
    business_id: uuid.UUID
    location_id: uuid.UUID | None = None
    upload_session_id: uuid.UUID | None = None
    media_ref_token: str | None = None
    title: str = Field(..., min_length=1, max_length=100)
    description: str = Field(default="", max_length=5000)
    tags: list[str] = Field(default_factory=list)
    category_id: str = Field(default="22", max_length=32)
    default_language: str | None = Field(default=None, max_length=32)
    made_for_kids: bool = False
    privacy_status: str = Field(default="private", max_length=32)
    aspect_ratio: str | None = Field(default=None, max_length=16)
    duration_seconds: int | None = Field(default=None, ge=1)
    scheduled_at: datetime | None = None
    use_native_publish_at: bool = True
    submit_for_approval: bool = False
    publish_immediately: bool = False
    auto_upload: bool = True


class YouTubeVideoUpdateRequestDTO(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=100)
    description: str | None = Field(default=None, max_length=5000)
    tags: list[str] | None = None
    category_id: str | None = Field(default=None, max_length=32)
    default_language: str | None = Field(default=None, max_length=32)
    privacy_status: str | None = Field(default=None, max_length=32)
    made_for_kids: bool | None = None
    scheduled_at: datetime | None = None
    use_native_publish_at: bool | None = None


class YouTubeVideoScheduleRequestDTO(BaseModel):
    scheduled_at: datetime
    requested_privacy_status: str = Field(default="public", max_length=32)
    use_native_publish_at: bool = True


class YouTubeThumbnailUploadRequestDTO(BaseModel):
    mime_type: str = Field(default="image/jpeg", max_length=64)
    file_size_bytes: int = Field(..., gt=0)
    image_base64: str | None = None


class YouTubeCaptionUploadRequestDTO(BaseModel):
    language: str = Field(..., min_length=2, max_length=32)
    name: str = Field(default="", max_length=150)
    is_draft: bool = False
    mime_type: str = Field(default="text/plain", max_length=120)
    content_text: str = Field(..., min_length=1)


class YouTubeVideoResponseDTO(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    organization_id: uuid.UUID
    channel_db_id: uuid.UUID
    business_id: uuid.UUID
    location_id: uuid.UUID | None
    upload_session_id: uuid.UUID | None
    youtube_video_id: str | None
    watch_url: str | None
    title: str
    description: str
    tags_json: list[str]
    category_id: str
    default_language: str | None
    made_for_kids: bool
    requested_privacy_status: str
    privacy_status: str
    lifecycle_status: str
    scheduled_at: datetime | None
    use_native_publish_at: bool
    published_at: datetime | None
    upload_progress_pct: int
    processing_status: str
    processing_progress_json: dict[str, Any]
    is_short_candidate: bool
    aspect_ratio: str | None
    duration_seconds: int | None
    thumbnail_uploaded: bool
    thumbnail_url: str | None
    caption_tracks_json: list[dict[str, Any]]
    statistics_json: dict[str, Any]
    retry_count: int
    last_synced_at: datetime | None
    sanitized_error: str | None
    created_at: datetime
    updated_at: datetime


class YouTubeCommentSyncRequestDTO(BaseModel):
    channel_db_id: uuid.UUID
    video_db_id: uuid.UUID | None = None


class YouTubeCommentReplyRequestDTO(BaseModel):
    reply_text: str = Field(..., min_length=1, max_length=10000)
    manual_confirm: bool = Field(
        default=True,
        description="Explicit human confirmation; automated AI auto-publishing is prohibited.",
    )


class YouTubeCommentModerationRequestDTO(BaseModel):
    moderation_status: str = Field(..., max_length=32)
    ban_author: bool = False


class YouTubeCommentAISuggestionRequestDTO(BaseModel):
    tone: str = Field(default="professional", max_length=32)
    context_note: str | None = Field(default=None, max_length=500)


class YouTubeCommentResponseDTO(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    organization_id: uuid.UUID
    channel_db_id: uuid.UUID
    video_db_id: uuid.UUID | None
    business_id: uuid.UUID | None
    youtube_video_id: str
    youtube_comment_id: str
    youtube_thread_id: str | None
    parent_comment_id: str | None
    is_top_level: bool
    author_display_name: str
    author_channel_id: str | None
    author_profile_image_url: str | None
    text_display: str
    text_original: str
    like_count: int
    reply_count: int
    moderation_status: str
    can_reply: bool
    published_at_remote: datetime | None
    updated_at_remote: datetime | None
    last_replied_at: datetime | None
    ai_suggested_reply: str | None
    created_at: datetime


class YouTubePlaylistCreateRequestDTO(BaseModel):
    channel_db_id: uuid.UUID
    title: str = Field(..., min_length=1, max_length=150)
    description: str | None = Field(default=None, max_length=5000)
    privacy_status: str = Field(default="public", max_length=32)


class YouTubePlaylistUpdateRequestDTO(BaseModel):
    title: str = Field(..., min_length=1, max_length=150)
    description: str | None = Field(default=None, max_length=5000)
    privacy_status: str = Field(default="public", max_length=32)


class YouTubePlaylistItemAddRequestDTO(BaseModel):
    youtube_video_id: str = Field(..., min_length=3, max_length=64)
    position: int | None = Field(default=None, ge=0)


class YouTubePlaylistResponseDTO(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    organization_id: uuid.UUID
    channel_db_id: uuid.UUID
    youtube_playlist_id: str
    title: str
    description: str | None
    privacy_status: str
    item_count: int
    thumbnail_url: str | None
    default_language: str | None
    published_at: datetime | None
    last_synced_at: datetime | None
    created_at: datetime


class YouTubePlaylistItemResponseDTO(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    organization_id: uuid.UUID
    playlist_db_id: uuid.UUID
    video_db_id: uuid.UUID | None
    youtube_playlist_item_id: str
    youtube_video_id: str
    position: int
    title: str | None
    added_at: datetime | None
    created_at: datetime


class YouTubeAnalyticsQueryRequestDTO(BaseModel):
    channel_db_id: uuid.UUID
    video_db_id: uuid.UUID | None = None
    start_date: date
    end_date: date
    metrics: list[str] | None = None
    dimensions: list[str] | None = None
    persist_snapshot: bool = True


class YouTubeAnalyticsCompareRequestDTO(BaseModel):
    channel_db_id: uuid.UUID
    video_db_ids: list[uuid.UUID] = Field(..., min_length=1, max_length=25)
    start_date: date
    end_date: date


class YouTubeAnalyticsRecordResponseDTO(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    organization_id: uuid.UUID
    channel_db_id: uuid.UUID
    video_db_id: uuid.UUID | None
    youtube_video_id: str | None
    report_scope: str
    dimension_type: str
    dimension_value: str
    period_start: datetime
    period_end: datetime
    views: int
    estimated_minutes_watched: float
    average_view_duration: float
    average_view_percentage: float | None
    subscribers_gained: int
    subscribers_lost: int
    likes: int
    dislikes: int
    comments: int
    shares: int
    videos_added_to_playlists: int
    videos_removed_from_playlists: int
    unavailable_metrics_json: dict[str, str]
    metrics_json: dict[str, Any]
    data_latency_hours: int
    created_at: datetime


class YouTubeSyncRequestDTO(BaseModel):
    channel_db_id: uuid.UUID | None = None
    sync_comments: bool = True
    sync_playlists: bool = True
    subscribe_websub: bool = True


class YouTubeSyncLogResponseDTO(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    organization_id: uuid.UUID
    channel_db_id: uuid.UUID | None
    sync_type: str
    status: str
    items_processed: int
    quota_units_consumed: int
    upload_calls_consumed: int
    api_calls_made: int
    cursor_value: str | None
    started_at: datetime
    completed_at: datetime | None
    sanitized_error: str | None
    details_json: dict[str, Any]
