"""Pydantic v2 Schemas for TikTok Open API v2 Integration."""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

TikTokPrivacyLevel = Literal[
    "PUBLIC_TO_EVERYONE",
    "MUTUAL_FOLLOW_FRIENDS",
    "FOLLOWER_OF_CREATOR",
    "SELF_ONLY",
]


class TikTokAccountResponseDTO(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    organization_id: uuid.UUID
    connection_id: uuid.UUID
    open_id: str
    username: str | None = None
    display_name: str
    avatar_url: str | None = None
    profile_deep_link: str | None = None
    follower_count: int = 0
    following_count: int = 0
    likes_count: int = 0
    video_count: int = 0
    is_verified: bool = False
    granted_scopes_json: list[str] = Field(default_factory=list)
    last_synced_at: datetime | None = None


class TikTokMappingRequestDTO(BaseModel):
    tiktok_account_db_id: uuid.UUID
    business_id: uuid.UUID
    location_id: uuid.UUID | None = None
    is_default: bool = True


class TikTokMappingResponseDTO(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    organization_id: uuid.UUID
    tiktok_account_db_id: uuid.UUID
    business_id: uuid.UUID
    location_id: uuid.UUID | None = None
    is_default: bool


class TikTokVideoCreateRequestDTO(BaseModel):
    tiktok_account_db_id: uuid.UUID
    business_id: uuid.UUID | None = None
    location_id: uuid.UUID | None = None
    title: str = Field(min_length=1, max_length=2200)
    caption: str = Field(default="", max_length=2200)
    privacy_level: TikTokPrivacyLevel = "PUBLIC_TO_EVERYONE"
    disable_duet: bool = False
    disable_comment: bool = False
    disable_stitch: bool = False
    source_s3_key: str | None = None
    source_video_url: str | None = None
    duration_seconds: int | None = Field(default=None, ge=1, le=600)


class TikTokVideoResponseDTO(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    organization_id: uuid.UUID
    tiktok_account_db_id: uuid.UUID
    business_id: uuid.UUID | None = None
    location_id: uuid.UUID | None = None
    publish_id: str | None = None
    tiktok_video_id: str | None = None
    share_url: str | None = None
    title: str
    caption: str
    privacy_level: str
    lifecycle_status: str
    last_error: str | None = None
    published_at: datetime | None = None
    created_at: datetime
    metadata_json: dict[str, Any] = Field(default_factory=dict)
