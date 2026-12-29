"""
YouTube Data API v3 & YouTube Analytics API v2 Validation Rules.
Enforces official Google/YouTube API limits, Shorts classification, publishAt constraints,
resumable chunk alignment, analytics metric availability, SSRF URL checks, and explicit
rejection of unsupported operations (live streaming, Brand Account manager discovery, dedicated Shorts API).
"""

from __future__ import annotations

import re
from datetime import date, datetime, timezone
from typing import Final

from fastapi import status

from app.core.exceptions import BasePlatformException, ValidationException
from app.core.ssrf import validate_external_url_sync

# ── OAuth Scopes (Least-Privilege & Separation of Concerns) ───────────────────

YOUTUBE_SCOPE_READONLY: Final[str] = "https://www.googleapis.com/auth/youtube.readonly"
YOUTUBE_SCOPE_UPLOAD: Final[str] = "https://www.googleapis.com/auth/youtube.upload"
YOUTUBE_SCOPE_FORCE_SSL: Final[str] = "https://www.googleapis.com/auth/youtube.force-ssl"
YOUTUBE_SCOPE_ANALYTICS_READONLY: Final[str] = (
    "https://www.googleapis.com/auth/yt-analytics.readonly"
)
OIDC_SCOPE_OPENID: Final[str] = "openid"
OIDC_SCOPE_EMAIL: Final[str] = "https://www.googleapis.com/auth/userinfo.email"
OIDC_SCOPE_PROFILE: Final[str] = "https://www.googleapis.com/auth/userinfo.profile"

YOUTUBE_DEFAULT_OAUTH_SCOPES: Final[tuple[str, ...]] = (
    OIDC_SCOPE_OPENID,
    OIDC_SCOPE_EMAIL,
    OIDC_SCOPE_PROFILE,
    YOUTUBE_SCOPE_READONLY,
    YOUTUBE_SCOPE_UPLOAD,
    YOUTUBE_SCOPE_FORCE_SSL,
    YOUTUBE_SCOPE_ANALYTICS_READONLY,
)

# ── Upload, Media & Metadata Limits ───────────────────────────────────────────

YOUTUBE_RESUMABLE_CHUNK_MULTIPLE_BYTES: Final[int] = 256 * 1024  # 256 KB minimum API requirement
YOUTUBE_DEFAULT_CHUNK_SIZE_BYTES: Final[int] = 1024 * 1024  # 1 MiB (4 * 256 KB)
YOUTUBE_MAX_VIDEO_SIZE_BYTES: Final[int] = 256 * 1024 * 1024 * 1024  # 256 GiB official limit
YOUTUBE_THUMBNAIL_API_MAX_BYTES: Final[int] = 50 * 1024 * 1024  # 50 MB API cap
YOUTUBE_THUMBNAIL_RECOMMENDED_BYTES: Final[int] = 2 * 1024 * 1024  # 2 MB recommended threshold
YOUTUBE_CAPTION_MAX_BYTES: Final[int] = 10 * 1024 * 1024  # 10 MB safe caption file cap
YOUTUBE_MAX_TITLE_LENGTH: Final[int] = 100
YOUTUBE_MAX_DESCRIPTION_LENGTH: Final[int] = 5000
YOUTUBE_MAX_TAGS_TOTAL_LENGTH: Final[int] = 500
YOUTUBE_MAX_PLAYLIST_TITLE_LENGTH: Final[int] = 150
YOUTUBE_MAX_COMMENT_LENGTH: Final[int] = 10000
YOUTUBE_SHORTS_MAX_DURATION_SECONDS: Final[int] = 180

SUPPORTED_VIDEO_MIME_TYPES: Final[frozenset[str]] = frozenset(
    {
        "video/mp4",
        "video/quicktime",
        "video/x-msvideo",
        "video/x-ms-wmv",
        "video/webm",
        "video/mpeg",
        "video/3gpp",
        "video/x-flv",
        "video/x-matroska",
        "video/mp2t",
        "application/octet-stream",
    }
)

SUPPORTED_THUMBNAIL_MIME_TYPES: Final[frozenset[str]] = frozenset(
    {"image/jpeg", "image/jpg", "image/png"}
)

SUPPORTED_CAPTION_MIME_TYPES: Final[frozenset[str]] = frozenset(
    {
        "text/plain",
        "text/vtt",
        "application/x-subrip",
        "application/ttml+xml",
        "application/xml",
        "text/xml",
        "application/octet-stream",
    }
)

SUPPORTED_PRIVACY_STATUSES: Final[frozenset[str]] = frozenset({"private", "unlisted", "public"})
SUPPORTED_COMMENT_MODERATION_STATUSES: Final[frozenset[str]] = frozenset(
    {"published", "heldForReview", "rejected"}
)

# ── YouTube Analytics API v2 Supported Metrics & Dimensions ───────────────────

SUPPORTED_ANALYTICS_METRICS: Final[frozenset[str]] = frozenset(
    {
        "views",
        "estimatedMinutesWatched",
        "averageViewDuration",
        "averageViewPercentage",
        "subscribersGained",
        "subscribersLost",
        "likes",
        "dislikes",
        "comments",
        "shares",
        "videosAddedToPlaylists",
        "videosRemovedFromPlaylists",
    }
)

UNAVAILABLE_TARGETED_ANALYTICS_METRICS: Final[dict[str, str]] = {
    "videoThumbnailImpressions": (
        "Unavailable via YouTube Analytics API v2 targeted reports; only available via "
        "YouTube Reporting API bulk CSV job 'channel_reach_basic_a1'."
    ),
    "videoThumbnailImpressionsClickRate": (
        "Unavailable via YouTube Analytics API v2 targeted reports; only available via "
        "YouTube Reporting API bulk CSV job 'channel_reach_basic_a1'."
    ),
    "impressions": (
        "Unavailable via YouTube Analytics API v2 targeted reports; requires Reporting API bulk job."
    ),
    "impressionsClickThroughRate": (
        "Unavailable via YouTube Analytics API v2 targeted reports; requires Reporting API bulk job."
    ),
}

SUPPORTED_ANALYTICS_DIMENSIONS: Final[frozenset[str]] = frozenset(
    {
        "day",
        "month",
        "video",
        "channel",
        "country",
        "ageGroup",
        "gender",
        "sharingService",
    }
)

UNSUPPORTED_YOUTUBE_OPERATIONS: Final[dict[str, str]] = {
    "live_streaming": (
        "YouTube Live Streaming (liveBroadcasts / liveStreams) is explicitly out of scope "
        "and is not supported in this integration."
    ),
    "brand_account_manager_discovery": (
        "YouTube Data API v3 does not expose Brand Account owners or channel manager rosters. "
        "Use Google OAuth account selection (select_account) during connection setup."
    ),
    "dedicated_shorts_endpoint": (
        "YouTube does not offer a separate Shorts publishing endpoint. Upload vertical (9:16) "
        "or square (1:1) videos <= 180s via standard videos.insert."
    ),
    "external_link_or_comment_impressions_target": (
        "Thumbnail impressions and CTR are unavailable in YouTube Analytics API v2 targeted queries."
    ),
}

_BCP47_RE = re.compile(r"^[a-zA-Z]{2,3}(-[a-zA-Z0-9]{2,8})*$")
_DEFAULT_ALLOWED_METRICS_TUPLE: Final[tuple[str, ...]] = (
    "views",
    "estimatedMinutesWatched",
    "averageViewDuration",
    "averageViewPercentage",
    "subscribersGained",
    "subscribersLost",
    "likes",
    "comments",
    "shares",
)


def raise_unsupported_youtube_operation(operation: str) -> None:
    """Raises structured 422 error for explicitly unsupported or out-of-scope YouTube operations."""
    reason = UNSUPPORTED_YOUTUBE_OPERATIONS.get(
        operation,
        f"Operation '{operation}' is unsupported by official YouTube APIs or out of scope.",
    )
    raise BasePlatformException(
        message=reason,
        code="UNSUPPORTED_PROVIDER_OPERATION",
        status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
        details={"provider": "youtube", "operation": operation, "supported": False},
    )


def validate_video_media_spec(
    *,
    mime_type: str,
    file_size_bytes: int,
    chunk_size_bytes: int = YOUTUBE_DEFAULT_CHUNK_SIZE_BYTES,
) -> tuple[str, int, int]:
    """Validates MIME type, file size, and 256 KB-aligned resumable upload chunk size."""
    normalized_mime = mime_type.strip().lower().split(";")[0]
    if not (normalized_mime in SUPPORTED_VIDEO_MIME_TYPES or normalized_mime.startswith("video/")):
        raise ValidationException(
            f"Unsupported video MIME type '{mime_type}'. Allowed: video/* or application/octet-stream.",
            details={"mime_type": mime_type},
        )
    if file_size_bytes <= 0:
        raise ValidationException("Video file size must be greater than 0 bytes.")
    if file_size_bytes > YOUTUBE_MAX_VIDEO_SIZE_BYTES:
        raise ValidationException(
            f"Video size exceeds YouTube maximum of 256 GiB ({YOUTUBE_MAX_VIDEO_SIZE_BYTES} bytes)."
        )
    if chunk_size_bytes <= 0 or chunk_size_bytes % YOUTUBE_RESUMABLE_CHUNK_MULTIPLE_BYTES != 0:
        raise ValidationException(
            f"Resumable upload chunk_size_bytes must be a positive multiple of {YOUTUBE_RESUMABLE_CHUNK_MULTIPLE_BYTES} bytes (256 KB)."
        )
    return normalized_mime, file_size_bytes, chunk_size_bytes


def validate_video_metadata(
    *,
    title: str,
    description: str = "",
    tags: list[str] | None = None,
    category_id: str = "22",
    default_language: str | None = None,
    privacy_status: str = "private",
) -> dict[str, object]:
    """Validates YouTube Data API v3 video snippet & status metadata fields."""
    cleaned_title = title.strip()
    if not cleaned_title:
        raise ValidationException("Video title is required.")
    if len(cleaned_title) > YOUTUBE_MAX_TITLE_LENGTH:
        raise ValidationException(
            f"Video title must not exceed {YOUTUBE_MAX_TITLE_LENGTH} characters."
        )
    if "<" in cleaned_title or ">" in cleaned_title:
        raise ValidationException(
            "Video title cannot contain '<' or '>' characters per YouTube Data API rules."
        )

    cleaned_description = (description or "").strip()
    if len(cleaned_description) > YOUTUBE_MAX_DESCRIPTION_LENGTH:
        raise ValidationException(
            f"Video description must not exceed {YOUTUBE_MAX_DESCRIPTION_LENGTH} characters."
        )

    cleaned_tags: list[str] = []
    if tags:
        for raw_tag in tags:
            tag = str(raw_tag).strip()
            if not tag:
                continue
            if "<" in tag or ">" in tag:
                raise ValidationException("Video tags cannot contain '<' or '>' characters.")
            cleaned_tags.append(tag)
        total_tags_chars = sum(len(t) for t in cleaned_tags) + max(0, len(cleaned_tags) - 1)
        if total_tags_chars > YOUTUBE_MAX_TAGS_TOTAL_LENGTH:
            raise ValidationException(
                f"Combined video tags length ({total_tags_chars}) exceeds {YOUTUBE_MAX_TAGS_TOTAL_LENGTH} character limit."
            )

    cleaned_category = category_id.strip() or "22"
    if not cleaned_category.isdigit():
        raise ValidationException("YouTube category_id must be a numeric category identifier.")

    cleaned_lang: str | None = None
    if default_language and default_language.strip():
        cleaned_lang = default_language.strip()
        if not _BCP47_RE.match(cleaned_lang):
            raise ValidationException(f"Invalid BCP-47 language code '{cleaned_lang}'.")

    normalized_privacy = privacy_status.strip().lower()
    if normalized_privacy not in SUPPORTED_PRIVACY_STATUSES:
        raise ValidationException(
            f"Unsupported privacy_status '{privacy_status}'. Allowed: private, unlisted, public."
        )

    return {
        "title": cleaned_title,
        "description": cleaned_description,
        "tags": cleaned_tags,
        "category_id": cleaned_category,
        "default_language": cleaned_lang,
        "privacy_status": normalized_privacy,
    }


def validate_publish_schedule(
    *,
    scheduled_at: datetime | None,
    requested_privacy_status: str,
    use_native_publish_at: bool,
) -> tuple[datetime | None, bool]:
    """
    Validates scheduling parameters against YouTube status.publishAt requirements:
    Native publishAt is only valid when upload initial privacy is 'private' and time is future UTC.
    When final requested privacy is 'unlisted', SocionAI Celery Beat handles scheduled release.
    """
    if scheduled_at is None:
        return None, False

    aware_dt = (
        scheduled_at.replace(tzinfo=timezone.utc)
        if scheduled_at.tzinfo is None
        else scheduled_at.astimezone(timezone.utc)
    )
    now = datetime.now(timezone.utc)
    if aware_dt <= now:
        raise ValidationException("scheduled_at must be a future UTC timestamp.")

    normalized_privacy = requested_privacy_status.strip().lower()
    if use_native_publish_at and normalized_privacy not in {"public", "private"}:
        raise ValidationException(
            "YouTube native status.publishAt can only transition a 'private' video to 'public'. "
            "Set use_native_publish_at=False for SocionAI worker-managed 'unlisted' release."
        )

    return aware_dt, use_native_publish_at


def classify_short_candidate(*, aspect_ratio: str | None, duration_seconds: int | None) -> bool:
    """
    Determines whether uploaded media qualifies as a YouTube Short candidate
    (vertical 9:16 or square 1:1 and duration <= 180 seconds). Shorts use standard videos.insert.
    """
    if (
        duration_seconds is None
        or duration_seconds <= 0
        or duration_seconds > YOUTUBE_SHORTS_MAX_DURATION_SECONDS
    ):
        return False
    if not aspect_ratio:
        return False
    cleaned = aspect_ratio.strip().lower()
    if cleaned in {"9:16", "1:1", "vertical", "square"}:
        return True
    if ":" in cleaned:
        parts = cleaned.split(":", 1)
        try:
            w = float(parts[0])
            h = float(parts[1])
            return w > 0 and h > 0 and h >= w
        except ValueError:
            return False
    return False


def validate_thumbnail_spec(*, mime_type: str, file_size_bytes: int) -> tuple[str, str | None]:
    """Validates thumbnail MIME/size and returns optional Studio 2 MB advisory warning."""
    normalized = mime_type.strip().lower().split(";")[0]
    if normalized not in SUPPORTED_THUMBNAIL_MIME_TYPES:
        raise ValidationException(
            f"Unsupported thumbnail MIME type '{mime_type}'. Allowed: image/jpeg, image/png."
        )
    if file_size_bytes <= 0:
        raise ValidationException("Thumbnail file size must be greater than 0 bytes.")
    if file_size_bytes > YOUTUBE_THUMBNAIL_API_MAX_BYTES:
        raise ValidationException("Thumbnail exceeds YouTube Data API 50 MB hard cap.")
    warning: str | None = None
    if file_size_bytes > YOUTUBE_THUMBNAIL_RECOMMENDED_BYTES:
        warning = (
            "Thumbnail exceeds YouTube Studio's 2 MB recommended guideline and may be rejected."
        )
    return ("image/jpeg" if normalized == "image/jpg" else normalized), warning


def validate_caption_spec(
    *, language: str, name: str, mime_type: str, file_size_bytes: int
) -> tuple[str, str, str]:
    """Validates caption track metadata and file constraints."""
    cleaned_lang = language.strip()
    if not _BCP47_RE.match(cleaned_lang):
        raise ValidationException(f"Invalid BCP-47 caption language '{language}'.")
    cleaned_name = name.strip()
    if len(cleaned_name) > 150:
        raise ValidationException("Caption track name must not exceed 150 characters.")
    normalized_mime = mime_type.strip().lower().split(";")[0]
    if normalized_mime not in SUPPORTED_CAPTION_MIME_TYPES:
        raise ValidationException(f"Unsupported caption MIME type '{mime_type}'.")
    if file_size_bytes <= 0 or file_size_bytes > YOUTUBE_CAPTION_MAX_BYTES:
        raise ValidationException(
            f"Caption file size must be between 1 and {YOUTUBE_CAPTION_MAX_BYTES} bytes."
        )
    return cleaned_lang, cleaned_name, normalized_mime


def validate_playlist_payload(
    *, title: str, description: str | None = None, privacy_status: str = "public"
) -> tuple[str, str | None, str]:
    """Validates YouTube playlist create/update metadata."""
    cleaned_title = title.strip()
    if not cleaned_title or len(cleaned_title) > YOUTUBE_MAX_PLAYLIST_TITLE_LENGTH:
        raise ValidationException(
            f"Playlist title must be between 1 and {YOUTUBE_MAX_PLAYLIST_TITLE_LENGTH} characters."
        )
    cleaned_desc = description.strip() if description else None
    if cleaned_desc and len(cleaned_desc) > YOUTUBE_MAX_DESCRIPTION_LENGTH:
        raise ValidationException(
            f"Playlist description must not exceed {YOUTUBE_MAX_DESCRIPTION_LENGTH} characters."
        )
    normalized_privacy = privacy_status.strip().lower()
    if normalized_privacy not in SUPPORTED_PRIVACY_STATUSES:
        raise ValidationException("Playlist privacy_status must be private, unlisted, or public.")
    return cleaned_title, cleaned_desc, normalized_privacy


def validate_comment_reply(*, text: str) -> str:
    """Validates manual operator comment reply text (max 10,000 chars)."""
    cleaned = text.strip()
    if not cleaned:
        raise ValidationException("Comment reply text cannot be empty.")
    if len(cleaned) > YOUTUBE_MAX_COMMENT_LENGTH:
        raise ValidationException(
            f"Comment reply must not exceed {YOUTUBE_MAX_COMMENT_LENGTH} characters."
        )
    return cleaned


def validate_comment_moderation(*, moderation_status: str, ban_author: bool) -> tuple[str, bool]:
    """Validates comments.setModerationStatus payload; ban_author applies only when rejecting."""
    cleaned = moderation_status.strip()
    if cleaned not in SUPPORTED_COMMENT_MODERATION_STATUSES:
        raise ValidationException(
            "moderation_status must be 'published', 'heldForReview', or 'rejected'."
        )
    if ban_author and cleaned != "rejected":
        raise ValidationException(
            "ban_author=True is only permitted when moderation_status='rejected'."
        )
    return cleaned, ban_author


def validate_analytics_query(
    *,
    start_date: date,
    end_date: date,
    metrics: list[str] | None = None,
    dimensions: list[str] | None = None,
) -> tuple[list[str], list[str], dict[str, str]]:
    """
    Validates YouTube Analytics API v2 query arguments and separates requested metrics into
    queryable metrics vs explicitly unavailable targeted metrics (e.g., impressions/CTR).
    """
    if start_date > end_date:
        raise ValidationException("Analytics start_date cannot be after end_date.")
    if (end_date - start_date).days > 730:
        raise ValidationException("Analytics query window cannot exceed 730 days per request.")

    requested_metrics = metrics if metrics else list(_DEFAULT_ALLOWED_METRICS_TUPLE)
    queryable: list[str] = []
    unavailable: dict[str, str] = {}
    for metric in requested_metrics:
        m = metric.strip()
        if not m:
            continue
        if m in UNAVAILABLE_TARGETED_ANALYTICS_METRICS:
            unavailable[m] = UNAVAILABLE_TARGETED_ANALYTICS_METRICS[m]
        elif m in SUPPORTED_ANALYTICS_METRICS:
            if m not in queryable:
                queryable.append(m)
        else:
            raise ValidationException(f"Unsupported YouTube Analytics metric '{m}'.")

    if not queryable:
        queryable = list(_DEFAULT_ALLOWED_METRICS_TUPLE)

    cleaned_dims = [d.strip() for d in (dimensions or ["day"]) if d.strip()]
    for dim in cleaned_dims:
        if dim not in SUPPORTED_ANALYTICS_DIMENSIONS:
            raise ValidationException(f"Unsupported YouTube Analytics dimension '{dim}'.")

    return queryable, cleaned_dims, unavailable


def validate_external_media_url(url: str) -> str:
    """SSRF-safe validation for remote media URL ingestion."""
    return validate_external_url_sync(url, require_https=True, resolve_dns=True)


def has_required_scopes(granted_scopes: list[str], required_scopes: tuple[str, ...]) -> bool:
    """
    Verifies granted Google OAuth scopes against required scopes while respecting
    Google's documented scope supersets (without mixing Data API and Analytics API scopes).
    """
    granted = set(granted_scopes)
    youtube_full = "https://www.googleapis.com/auth/youtube"
    for req in required_scopes:
        if req in granted:
            continue
        if req == YOUTUBE_SCOPE_READONLY and (
            youtube_full in granted or YOUTUBE_SCOPE_FORCE_SSL in granted
        ):
            continue
        if req == YOUTUBE_SCOPE_UPLOAD and (
            youtube_full in granted or YOUTUBE_SCOPE_FORCE_SSL in granted
        ):
            continue
        if req == YOUTUBE_SCOPE_FORCE_SSL and youtube_full in granted:
            continue
        return False
    return True
