"""
Destination-Aware Meta Publishing & Eligibility Validators.
Enforces Meta Graph API limits, SSRF protections, unsupported operation rejections
(personal FB profiles, personal IG accounts, Story interactive link stickers,
post-publish IG caption edits), and carousel/video specifications.
"""

from __future__ import annotations

from typing import Any

from app.core.exceptions import ValidationException
from app.core.ssrf import validate_external_url_sync
from app.modules.integrations.meta.models import (
    MetaContainerStatus,
    MetaInstagramAccountType,
    MetaMediaType,
    MetaTargetPlatform,
)
from app.modules.integrations.meta.schemas import (
    MetaMediaItemInputDTO,
    MetaPostDestinationInputDTO,
    MetaSocialPostCreateRequestDTO,
)

FB_MAX_CAPTION_LENGTH = 63206
IG_MAX_CAPTION_LENGTH = 2200
IG_CAROUSEL_MIN_ITEMS = 2
IG_CAROUSEL_MAX_ITEMS = 10
IG_IMAGE_MAX_BYTES = 8 * 1024 * 1024
IG_REEL_MAX_DURATION_SECONDS = 900.0
IG_STORY_MAX_DURATION_SECONDS = 60.0
ALLOWED_IMAGE_MIMES = frozenset({"image/jpeg", "image/jpg", "image/png", "image/webp"})
ALLOWED_VIDEO_MIMES = frozenset({"video/mp4", "video/quicktime"})


def validate_instagram_account_eligibility(account_type: str) -> None:
    """Explicitly rejects personal Instagram accounts unsupported by Instagram Graph API."""
    normalized = (account_type or "").upper().strip()
    if normalized not in (
        MetaInstagramAccountType.BUSINESS.value,
        MetaInstagramAccountType.MEDIA_CREATOR.value,
    ):
        raise ValidationException(
            "Personal Instagram accounts are unsupported by the Meta Instagram Graph API. "
            "Convert the account to an Instagram Professional (Business or Creator) account.",
            details={"account_type": account_type or "PERSONAL"},
        )


def validate_media_item_security_and_specs(
    item: MetaMediaItemInputDTO,
    *,
    platform: str,
    media_type: str,
) -> None:
    """Validates SSRF URL safety and Meta format/size/aspect/duration constraints."""
    try:
        validate_external_url_sync(item.url, resolve_dns=False)
    except Exception as exc:
        raise ValidationException(
            f"Media URL rejected by security policy: {exc}",
            details={"media_url": item.url},
        ) from exc

    kind = item.media_kind.upper()
    mime = (item.mime_type or "").lower().strip()
    if kind == "IMAGE" and mime and mime not in ALLOWED_IMAGE_MIMES:
        raise ValidationException(
            f"Unsupported image MIME type '{mime}'. Supported formats: JPEG, PNG, WebP.",
            details={"mime_type": mime},
        )
    if kind == "VIDEO" and mime and mime not in ALLOWED_VIDEO_MIMES:
        raise ValidationException(
            f"Unsupported video MIME type '{mime}'. Supported containers: MP4, MOV.",
            details={"mime_type": mime},
        )

    if platform == MetaTargetPlatform.INSTAGRAM.value:
        if (
            kind == "IMAGE"
            and item.file_size_bytes is not None
            and item.file_size_bytes > IG_IMAGE_MAX_BYTES
        ):
            raise ValidationException(
                "Instagram Graph API image limit is 8 MB maximum per image.",
                details={
                    "max_bytes": IG_IMAGE_MAX_BYTES,
                    "actual_bytes": item.file_size_bytes,
                },
            )
        if kind == "IMAGE" and media_type in (
            MetaMediaType.PHOTO.value,
            MetaMediaType.CAROUSEL.value,
        ):
            if item.aspect_ratio is not None and not (0.79 <= item.aspect_ratio <= 1.92):
                raise ValidationException(
                    "Instagram feed/carousel image aspect ratio must be between 4:5 (0.8) and 1.91:1.",
                    details={"aspect_ratio": item.aspect_ratio},
                )
        if media_type == MetaMediaType.REELS.value:
            if item.aspect_ratio is not None and not (0.45 <= item.aspect_ratio <= 0.65):
                raise ValidationException(
                    "Instagram Reels require vertical 9:16 (approx 0.5625) aspect ratio.",
                    details={"aspect_ratio": item.aspect_ratio},
                )
            if item.duration_seconds is not None and not (
                3.0 <= item.duration_seconds <= IG_REEL_MAX_DURATION_SECONDS
            ):
                raise ValidationException(
                    "Instagram Reels duration must be between 3 seconds and 15 minutes (5-90s recommended).",
                    details={"duration_seconds": item.duration_seconds},
                )
        if media_type == MetaMediaType.STORIES.value and kind == "VIDEO":
            if (
                item.duration_seconds is not None
                and item.duration_seconds > IG_STORY_MAX_DURATION_SECONDS
            ):
                raise ValidationException(
                    "Instagram Story video duration cannot exceed 60 seconds.",
                    details={"duration_seconds": item.duration_seconds},
                )


def validate_destination_constraints(
    *,
    dto: MetaSocialPostCreateRequestDTO,
    destination: MetaPostDestinationInputDTO,
) -> None:
    """Enforces per-platform and per-media-type Meta API rules prior to persistence."""
    platform = destination.platform
    media_type = destination.media_type
    items = dto.media_items

    if dto.personal_profile_requested:
        raise ValidationException(
            "Publishing to personal Facebook profiles is unsupported by Meta Graph API (deprecated in 2018).",
            details={"unsupported_operation": "posts.create_personal_profile"},
        )
    if dto.story_link_sticker_requested:
        raise ValidationException(
            "Instagram Stories interactive link stickers are unsupported via the Instagram Graph API.",
            details={"unsupported_operation": "stories.link_stickers"},
        )

    if dto.link_url:
        try:
            validate_external_url_sync(dto.link_url, resolve_dns=False)
        except Exception as exc:
            raise ValidationException(f"Post link_url rejected by SSRF defense: {exc}") from exc

    if platform == MetaTargetPlatform.FACEBOOK_PAGE.value:
        if destination.facebook_page_db_id is None:
            raise ValidationException("FACEBOOK_PAGE destination requires facebook_page_db_id.")
        if len(dto.caption) > FB_MAX_CAPTION_LENGTH:
            raise ValidationException("Facebook Page caption exceeds 63,206 characters.")
        if media_type == MetaMediaType.CAROUSEL.value:
            raise ValidationException(
                "Use MULTI_PHOTO for multi-image Facebook Page posts (CAROUSEL container is Instagram-specific)."
            )
        if media_type == MetaMediaType.TEXT.value and not dto.caption:
            raise ValidationException("Facebook TEXT post requires non-empty caption text.")
        if media_type == MetaMediaType.LINK.value and not dto.link_url:
            raise ValidationException("Facebook LINK post requires a valid HTTPS link_url.")
        if media_type == MetaMediaType.PHOTO.value:
            if len(items) != 1 or items[0].media_kind != "IMAGE":
                raise ValidationException("Facebook PHOTO post requires exactly 1 IMAGE item.")
        elif media_type == MetaMediaType.MULTI_PHOTO.value:
            if not (2 <= len(items) <= 10) or any(i.media_kind != "IMAGE" for i in items):
                raise ValidationException("Facebook MULTI_PHOTO post requires 2 to 10 IMAGE items.")
        elif media_type in (MetaMediaType.VIDEO.value, MetaMediaType.REELS.value):
            if len(items) != 1 or items[0].media_kind != "VIDEO":
                raise ValidationException(f"Facebook {media_type} requires exactly 1 VIDEO item.")
        elif media_type == MetaMediaType.STORIES.value and len(items) != 1:
            raise ValidationException("Facebook STORIES requires exactly 1 IMAGE or VIDEO item.")

    elif platform == MetaTargetPlatform.INSTAGRAM.value:
        if destination.instagram_account_db_id is None:
            raise ValidationException("INSTAGRAM destination requires instagram_account_db_id.")
        if len(dto.caption) > IG_MAX_CAPTION_LENGTH:
            raise ValidationException("Instagram caption exceeds 2,200 characters.")
        if media_type in (
            MetaMediaType.TEXT.value,
            MetaMediaType.LINK.value,
            MetaMediaType.MULTI_PHOTO.value,
        ):
            raise ValidationException(
                f"Instagram does not support '{media_type}' posts directly; use PHOTO, CAROUSEL, REELS, VIDEO, or STORIES."
            )
        if media_type == MetaMediaType.PHOTO.value:
            if len(items) != 1 or items[0].media_kind != "IMAGE":
                raise ValidationException("Instagram PHOTO post requires exactly 1 IMAGE item.")
        elif media_type == MetaMediaType.CAROUSEL.value:
            if not (IG_CAROUSEL_MIN_ITEMS <= len(items) <= IG_CAROUSEL_MAX_ITEMS):
                raise ValidationException(
                    "Instagram Graph API CAROUSEL supports 2 to 10 items maximum (despite 20 in mobile app)."
                )
        elif media_type in (MetaMediaType.VIDEO.value, MetaMediaType.REELS.value):
            if len(items) != 1 or items[0].media_kind != "VIDEO":
                raise ValidationException(f"Instagram {media_type} requires exactly 1 VIDEO item.")
        elif media_type == MetaMediaType.STORIES.value:
            if len(items) != 1:
                raise ValidationException(
                    "Instagram STORIES requires exactly 1 IMAGE or VIDEO item."
                )

    for item in items:
        validate_media_item_security_and_specs(item, platform=platform, media_type=media_type)


def map_ig_container_status(raw_status_code: str | None) -> str:
    """Normalizes Meta Instagram container status_code into SocionAI MetaContainerStatus."""
    val = (raw_status_code or "IN_PROGRESS").upper().strip()
    if val in (
        MetaContainerStatus.IN_PROGRESS.value,
        MetaContainerStatus.FINISHED.value,
        MetaContainerStatus.PUBLISHED.value,
        MetaContainerStatus.ERROR.value,
        MetaContainerStatus.EXPIRED.value,
    ):
        return val
    return MetaContainerStatus.IN_PROGRESS.value


def ensure_ig_caption_edit_allowed(targets: list[Any], caption: str | None) -> None:
    """Blocks caption edits when an Instagram target has already been published."""
    if caption is None:
        return
    for tgt in targets:
        if (
            getattr(tgt, "target_platform", None) == MetaTargetPlatform.INSTAGRAM.value
            and getattr(tgt, "workflow_status", None) == "PUBLISHED"
        ):
            raise ValidationException(
                "Instagram Graph API does not allow editing captions on already-published Instagram posts.",
                details={"unsupported_operation": "posts.edit_caption"},
            )


def validate_meta_messaging_preconditions(
    *,
    platform: str,
    granted_scopes: set[str],
    window_expires_at: Any,
    attachment_url: str | None = None,
) -> None:
    """Enforces Meta App Review scopes, 24h standard messaging window, and SSRF attachment policy."""
    from datetime import datetime, timezone

    from app.core.authorization import PermissionDeniedException

    if platform == MetaTargetPlatform.FACEBOOK_PAGE.value:
        if "pages_messaging" not in granted_scopes:
            raise PermissionDeniedException(
                "pages_messaging",
                details={
                    "provider_key": "facebook",
                    "required_scope": "pages_messaging",
                    "app_review_required": True,
                },
            )
    elif platform == MetaTargetPlatform.INSTAGRAM.value:
        if not (
            "instagram_manage_messages" in granted_scopes
            or "instagram_business_manage_messages" in granted_scopes
        ):
            raise PermissionDeniedException(
                "instagram_manage_messages",
                details={
                    "provider_key": "instagram",
                    "required_scope": "instagram_manage_messages",
                    "app_review_required": True,
                },
            )

    if window_expires_at is not None:
        exp = window_expires_at
        if exp.tzinfo is None:
            exp = exp.replace(tzinfo=timezone.utc)
        if exp <= datetime.now(timezone.utc):
            raise ValidationException(
                "Meta 24-hour standard customer messaging window has expired for this conversation. "
                "Wait for a new inbound customer message before sending a standard reply.",
                details={"window_expires_at": exp.isoformat(), "provider_platform": platform},
            )

    if attachment_url:
        try:
            validate_external_url_sync(attachment_url, resolve_dns=False)
        except Exception as exc:
            raise ValidationException(
                f"Message attachment URL rejected by SSRF policy: {exc}",
                details={"attachment_url": attachment_url},
            ) from exc
