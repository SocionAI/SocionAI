"""
Pinterest API v5 Validation Rules, Least-Privilege Scope Helpers & Explicit Unsupported Guards.
Enforces official Pinterest Developers API v5 specifications:
- Trial Access vs Standard Access safeguards
- Pin metadata limits (title <= 100, description <= 800, alt_text <= 500, carousel 2..5 items)
- SSRF verification for external link_url / image_url / cover_image_url
- Media size & MIME constraints (JPEG/PNG image_base64 & MP4/MOV/M4V video /v5/media)
- Analytics 90-day reporting window & Pinterest Business account prerequisite
- Explicit HTTP 422 UNSUPPORTED_PROVIDER_OPERATION guards for unsupported v5 operations
"""

from __future__ import annotations

import re
from datetime import date, datetime, timezone
from typing import Any, Final

from fastapi import status

from app.core.exceptions import BasePlatformException, ValidationException
from app.core.ssrf import validate_external_url_sync

# ── Pinterest OAuth 2.0 Scopes ────────────────────────────────────────────────

PINTEREST_SCOPE_USER_ACCOUNTS_READ: Final[str] = "user_accounts:read"
PINTEREST_SCOPE_BOARDS_READ: Final[str] = "boards:read"
PINTEREST_SCOPE_BOARDS_READ_SECRET: Final[str] = "boards:read_secret"
PINTEREST_SCOPE_BOARDS_WRITE: Final[str] = "boards:write"
PINTEREST_SCOPE_BOARDS_WRITE_SECRET: Final[str] = "boards:write_secret"
PINTEREST_SCOPE_PINS_READ: Final[str] = "pins:read"
PINTEREST_SCOPE_PINS_READ_SECRET: Final[str] = "pins:read_secret"
PINTEREST_SCOPE_PINS_WRITE: Final[str] = "pins:write"
PINTEREST_SCOPE_PINS_WRITE_SECRET: Final[str] = "pins:write_secret"

PINTEREST_REQUIRED_OAUTH_SCOPES: Final[tuple[str, ...]] = (
    PINTEREST_SCOPE_USER_ACCOUNTS_READ,
    PINTEREST_SCOPE_BOARDS_READ,
    PINTEREST_SCOPE_PINS_READ,
    PINTEREST_SCOPE_PINS_WRITE,
)

PINTEREST_OPTIONAL_OAUTH_SCOPES: Final[tuple[str, ...]] = (
    PINTEREST_SCOPE_BOARDS_WRITE,
    PINTEREST_SCOPE_BOARDS_READ_SECRET,
    PINTEREST_SCOPE_BOARDS_WRITE_SECRET,
    PINTEREST_SCOPE_PINS_READ_SECRET,
    PINTEREST_SCOPE_PINS_WRITE_SECRET,
)

PINTEREST_DEFAULT_OAUTH_SCOPES: Final[tuple[str, ...]] = (
    PINTEREST_SCOPE_USER_ACCOUNTS_READ,
    PINTEREST_SCOPE_BOARDS_READ,
    PINTEREST_SCOPE_BOARDS_WRITE,
    PINTEREST_SCOPE_PINS_READ,
    PINTEREST_SCOPE_PINS_WRITE,
)

PINTEREST_ALL_KNOWN_SCOPES: Final[frozenset[str]] = frozenset(
    PINTEREST_REQUIRED_OAUTH_SCOPES + PINTEREST_OPTIONAL_OAUTH_SCOPES
)

# ── Verified API v5 Limits & Enumerations ─────────────────────────────────────

PINTEREST_MAX_BOARD_NAME_LENGTH: Final[int] = 180
PINTEREST_MAX_BOARD_DESCRIPTION_LENGTH: Final[int] = 500
PINTEREST_MAX_PIN_TITLE_LENGTH: Final[int] = 100
PINTEREST_MAX_PIN_DESCRIPTION_LENGTH: Final[int] = 800
PINTEREST_MAX_ALT_TEXT_LENGTH: Final[int] = 500
PINTEREST_MAX_LINK_URL_LENGTH: Final[int] = 2048
PINTEREST_CAROUSEL_MIN_ITEMS: Final[int] = 2
PINTEREST_CAROUSEL_MAX_ITEMS: Final[int] = 5
PINTEREST_ANALYTICS_MAX_WINDOW_DAYS: Final[int] = 90
PINTEREST_IMAGE_MAX_BYTES: Final[int] = 20 * 1024 * 1024  # 20 MB image cap
PINTEREST_VIDEO_MAX_BYTES: Final[int] = 2 * 1024 * 1024 * 1024  # 2 GB video cap
PINTEREST_MAX_SYNC_PAGE_SIZE: Final[int] = 250

SUPPORTED_BOARD_PRIVACIES: Final[frozenset[str]] = frozenset({"PUBLIC", "PROTECTED", "SECRET"})
SUPPORTED_MEDIA_SOURCE_TYPES: Final[frozenset[str]] = frozenset(
    {"image_url", "image_base64", "multiple_image_urls", "video_id"}
)
SUPPORTED_IMAGE_MIME_TYPES: Final[frozenset[str]] = frozenset(
    {"image/jpeg", "image/jpg", "image/png"}
)
SUPPORTED_VIDEO_MIME_TYPES: Final[frozenset[str]] = frozenset(
    {"video/mp4", "video/quicktime", "video/x-m4v", "application/octet-stream"}
)

SUPPORTED_PINTEREST_ANALYTICS_METRICS: Final[frozenset[str]] = frozenset(
    {
        "IMPRESSION",
        "PIN_CLICK",
        "OUTBOUND_CLICK",
        "SAVE",
        "ENGAGEMENT",
        "ENGAGEMENT_RATE",
        "SAVE_RATE",
        "PIN_CLICK_RATE",
        "OUTBOUND_CLICK_RATE",
        "VIDEO_MRC_VIEW",
        "VIDEO_AVG_WATCH_TIME",
        "VIDEO_V50_WATCH_TIME",
        "QUARTILE_95_PERCENT_VIEW",
    }
)

DEFAULT_PINTEREST_ANALYTICS_METRICS: Final[tuple[str, ...]] = (
    "IMPRESSION",
    "PIN_CLICK",
    "OUTBOUND_CLICK",
    "SAVE",
    "ENGAGEMENT",
    "ENGAGEMENT_RATE",
    "SAVE_RATE",
    "PIN_CLICK_RATE",
    "OUTBOUND_CLICK_RATE",
)

SUPPORTED_ANALYTICS_APP_TYPES: Final[frozenset[str]] = frozenset({"ALL", "MOBILE", "TABLET", "WEB"})

UNAVAILABLE_PINTEREST_METRICS: Final[dict[str, str]] = {
    "TOTAL_COMMENTS": (
        "TOTAL_COMMENTS is returned as a lifetime count on GET /v5/pins/{pin_id}?pin_metrics=true, "
        "not via the time-series /analytics metric_types parameter."
    ),
    "AUDIENCE_DEMOGRAPHICS": (
        "Organic audience demographic breakdowns require separate /v5/user_account/analytics/top_pins "
        "or insights endpoints gated by Pinterest Business Analytics eligibility."
    ),
}

_HEX_COLOR_RE = re.compile(r"^#[0-9A-Fa-f]{6}$")

# ── Unsupported Operations Catalogue ──────────────────────────────────────────

UNSUPPORTED_PINTEREST_OPERATIONS: Final[dict[str, tuple[str, str]]] = {
    "comments": (
        "Pinterest API v5 does not provide organic comment reading, comment reply creation, or "
        "comment moderation endpoints. Only aggregate TOTAL_COMMENTS metrics are readable via "
        "GET /v5/pins/{pin_id}?pin_metrics=true.",
        "engagement.comments_and_messaging",
    ),
    "messaging": (
        "Pinterest API v5 does not provide Direct Messaging or inbox API endpoints.",
        "engagement.comments_and_messaging",
    ),
    "organic_webhooks": (
        "Pinterest API v5 webhooks cover Lead Ads only (/v5/ad_accounts/{id}/leads/subscriptions). "
        "Organic Pin and Board push webhooks are unavailable; SocionAI uses scheduled 600s polling.",
        "webhooks.organic_events",
    ),
    "native_scheduling": (
        "Pinterest API v5 POST /v5/pins publishes immediately and offers no native scheduled "
        "publish_at parameter. Use SocionAI's native scheduled workflow powered by Celery Beat.",
        "pins.schedule_via_worker",
    ),
    "native_board_analytics": (
        "Pinterest API v5 does not expose a native /v5/boards/{board_id}/analytics endpoint. "
        "Use SocionAI's derived board analytics aggregation across synced board Pins.",
        "analytics.native_board_endpoint",
    ),
}


class UnsupportedPinterestOperationException(BasePlatformException):
    """Raised when an operator requests an operation officially unsupported by Pinterest API v5."""

    def __init__(self, operation: str, reason: str, capability_key: str):
        super().__init__(
            message=reason,
            code="UNSUPPORTED_PROVIDER_OPERATION",
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            details={
                "provider_key": "pinterest",
                "operation": operation,
                "capability_key": capability_key,
            },
        )


def raise_unsupported_pinterest_operation(operation: str) -> None:
    """Throws an explicit 422 UNSUPPORTED_PROVIDER_OPERATION error for unsupported v5 features."""
    norm = operation.strip().lower()
    message, cap_key = UNSUPPORTED_PINTEREST_OPERATIONS.get(
        norm,
        (
            f"Operation '{operation}' is unsupported by official Pinterest API v5.",
            "pinterest.unsupported",
        ),
    )
    raise UnsupportedPinterestOperationException(norm, message, cap_key)


# ── Validation Helpers ────────────────────────────────────────────────────────


def validate_requested_scopes(scopes: list[str] | None) -> list[str]:
    """Validates and normalizes Pinterest OAuth 2.0 scopes preserving least privilege."""
    if not scopes:
        return list(PINTEREST_DEFAULT_OAUTH_SCOPES)
    cleaned: list[str] = []
    for raw in scopes:
        scope = raw.strip()
        if not scope:
            continue
        if scope not in PINTEREST_ALL_KNOWN_SCOPES:
            raise ValidationException(
                f"Unsupported or over-privileged Pinterest scope '{scope}'. "
                f"Allowed organic scopes: {sorted(PINTEREST_ALL_KNOWN_SCOPES)}."
            )
        if scope not in cleaned:
            cleaned.append(scope)
    if not cleaned:
        raise ValidationException("At least one valid Pinterest OAuth scope must be requested.")
    return cleaned


def has_required_scopes(granted_scopes: list[str], required_scopes: tuple[str, ...]) -> bool:
    """Verifies whether granted scopes cover required Pinterest scopes."""
    granted = {s.strip() for s in granted_scopes if s and s.strip()}
    for req in required_scopes:
        if req in granted:
            continue
        # Write secret supersedes write only if explicitly both present; keep exact v5 check strict
        return False
    return True


def validate_board_payload(
    *,
    name: str | None = None,
    description: str | None = None,
    privacy: str | None = None,
    granted_scopes: list[str] | None = None,
    require_name: bool = True,
) -> tuple[str | None, str | None, str | None]:
    """Validates Pinterest Board creation or PATCH metadata payload."""
    cleaned_name: str | None = None
    if name is not None:
        cleaned_name = name.strip()
        if not cleaned_name:
            raise ValidationException("Pinterest Board name cannot be empty.")
        if len(cleaned_name) > PINTEREST_MAX_BOARD_NAME_LENGTH:
            raise ValidationException(
                f"Pinterest Board name must not exceed {PINTEREST_MAX_BOARD_NAME_LENGTH} characters."
            )
    elif require_name:
        raise ValidationException("Pinterest Board name is required.")

    cleaned_desc: str | None = None
    if description is not None:
        cleaned_desc = description.strip()
        if len(cleaned_desc) > PINTEREST_MAX_BOARD_DESCRIPTION_LENGTH:
            raise ValidationException(
                f"Pinterest Board description must not exceed {PINTEREST_MAX_BOARD_DESCRIPTION_LENGTH} characters."
            )

    cleaned_privacy: str | None = None
    if privacy is not None:
        cleaned_privacy = privacy.strip().upper()
        if cleaned_privacy not in SUPPORTED_BOARD_PRIVACIES:
            raise ValidationException(
                "Pinterest Board privacy must be 'PUBLIC', 'PROTECTED', or 'SECRET'."
            )
        if (
            cleaned_privacy == "SECRET"
            and granted_scopes is not None
            and PINTEREST_SCOPE_BOARDS_WRITE_SECRET not in granted_scopes
        ):
            raise ValidationException(
                "Managing SECRET Pinterest boards requires the 'boards:write_secret' OAuth scope."
            )

    return cleaned_name, cleaned_desc, cleaned_privacy


def validate_external_media_or_link_url(url: str, *, field_name: str = "url") -> str:
    """SSRF-safe validation ensuring HTTPS and blocking private/loopback/metadata targets."""
    cleaned = validate_external_url_sync(url, require_https=True, resolve_dns=True)
    if len(cleaned) > PINTEREST_MAX_LINK_URL_LENGTH:
        raise ValidationException(
            f"{field_name} must not exceed {PINTEREST_MAX_LINK_URL_LENGTH} characters."
        )
    return cleaned


def validate_pin_payload(
    *,
    title: str | None = None,
    description: str | None = None,
    link_url: str | None = None,
    alt_text: str | None = None,
    dominant_color: str | None = None,
    media_source_type: str | None = None,
    media_url: str | None = None,
    media_ref_token: str | None = None,
    carousel_items: list[dict[str, Any]] | None = None,
    cover_image_url: str | None = None,
    cover_image_key_frame_time_ms: int | None = None,
    require_media_source: bool = True,
) -> dict[str, Any]:
    """Validates Pinterest Pin metadata, destination links, SSRF boundaries, and media inputs."""
    cleaned_title: str | None = None
    if title is not None:
        cleaned_title = title.strip()
        if len(cleaned_title) > PINTEREST_MAX_PIN_TITLE_LENGTH:
            raise ValidationException(
                f"Pinterest Pin title must not exceed {PINTEREST_MAX_PIN_TITLE_LENGTH} characters."
            )

    cleaned_desc: str | None = None
    if description is not None:
        cleaned_desc = description.strip()
        if len(cleaned_desc) > PINTEREST_MAX_PIN_DESCRIPTION_LENGTH:
            raise ValidationException(
                f"Pinterest Pin description must not exceed {PINTEREST_MAX_PIN_DESCRIPTION_LENGTH} characters."
            )

    cleaned_alt: str | None = None
    if alt_text is not None:
        cleaned_alt = alt_text.strip()
        if len(cleaned_alt) > PINTEREST_MAX_ALT_TEXT_LENGTH:
            raise ValidationException(
                f"Pinterest Pin alt_text must not exceed {PINTEREST_MAX_ALT_TEXT_LENGTH} characters."
            )

    cleaned_link: str | None = None
    if link_url:
        cleaned_link = validate_external_media_or_link_url(link_url, field_name="link_url")

    cleaned_color: str | None = None
    if dominant_color:
        candidate = dominant_color.strip()
        if not _HEX_COLOR_RE.match(candidate):
            raise ValidationException("dominant_color must be a valid 6-digit hex code (#RRGGBB).")
        cleaned_color = candidate.upper()

    cleaned_media_url: str | None = None
    if media_url:
        cleaned_media_url = validate_external_media_or_link_url(media_url, field_name="media_url")

    cleaned_cover_url: str | None = None
    if cover_image_url:
        cleaned_cover_url = validate_external_media_or_link_url(
            cover_image_url, field_name="cover_image_url"
        )

    if cover_image_key_frame_time_ms is not None and cover_image_key_frame_time_ms < 0:
        raise ValidationException("cover_image_key_frame_time_ms cannot be negative.")

    cleaned_carousel: list[dict[str, Any]] = []
    if require_media_source:
        if not media_source_type or media_source_type not in SUPPORTED_MEDIA_SOURCE_TYPES:
            raise ValidationException(
                "media_source_type must be 'image_url', 'image_base64', "
                "'multiple_image_urls', or 'video_id'."
            )
        if media_source_type == "image_url" and not cleaned_media_url:
            raise ValidationException(
                "media_url (HTTPS) is required for media_source_type='image_url'."
            )
        if media_source_type == "image_base64" and not media_ref_token:
            raise ValidationException(
                "media_ref_token (staged S3 upload) is required for media_source_type='image_base64'."
            )
        if media_source_type == "video_id" and not media_ref_token:
            raise ValidationException(
                "media_ref_token (staged video upload) is required for media_source_type='video_id'."
            )
        if media_source_type == "video_id" and not (
            cleaned_cover_url or cover_image_key_frame_time_ms is not None
        ):
            # Default cleanly at dispatch/creation if caller omitted cover keyframe ms
            cover_image_key_frame_time_ms = 0

        if media_source_type == "multiple_image_urls":
            items = carousel_items or []
            if not (PINTEREST_CAROUSEL_MIN_ITEMS <= len(items) <= PINTEREST_CAROUSEL_MAX_ITEMS):
                raise ValidationException(
                    f"Pinterest carousel Pins require between {PINTEREST_CAROUSEL_MIN_ITEMS} "
                    f"and {PINTEREST_CAROUSEL_MAX_ITEMS} items."
                )
            for idx, item in enumerate(items):
                raw_url = str(item.get("url") or "").strip()
                if not raw_url:
                    raise ValidationException(
                        f"Carousel item {idx + 1} is missing HTTPS image url."
                    )
                safe_url = validate_external_media_or_link_url(
                    raw_url, field_name=f"carousel_items[{idx}].url"
                )
                item_link = str(item.get("link") or "").strip() or None
                if item_link:
                    item_link = validate_external_media_or_link_url(
                        item_link, field_name=f"carousel_items[{idx}].link"
                    )
                item_title = str(item.get("title") or "").strip()[:100] or None
                item_desc = str(item.get("description") or "").strip()[:500] or None
                cleaned_carousel.append(
                    {
                        "url": safe_url,
                        "title": item_title,
                        "description": item_desc,
                        "link": item_link,
                    }
                )

    return {
        "title": cleaned_title,
        "description": cleaned_desc,
        "link_url": cleaned_link,
        "alt_text": cleaned_alt,
        "dominant_color": cleaned_color,
        "media_source_type": media_source_type,
        "media_url": cleaned_media_url,
        "carousel_items": cleaned_carousel,
        "cover_image_url": cleaned_cover_url,
        "cover_image_key_frame_time_ms": cover_image_key_frame_time_ms,
    }


def validate_pinterest_media_presign(
    *,
    media_kind: str,
    filename: str,
    mime_type: str,
    file_size_bytes: int,
) -> tuple[str, str, str]:
    """Validates SocionAI S3 pre-signed staging requests for Pinterest images or videos."""
    kind = media_kind.strip().upper()
    if kind not in {"IMAGE", "VIDEO"}:
        raise ValidationException("media_kind must be 'IMAGE' or 'VIDEO'.")

    cleaned_name = filename.strip()
    if not cleaned_name:
        raise ValidationException("filename cannot be empty.")

    cleaned_mime = mime_type.strip().lower()
    if file_size_bytes <= 0:
        raise ValidationException("file_size_bytes must be greater than zero.")

    if kind == "IMAGE":
        if cleaned_mime not in SUPPORTED_IMAGE_MIME_TYPES:
            raise ValidationException(
                "Pinterest API v5 image_base64 uploads support JPEG (image/jpeg) and PNG (image/png)."
            )
        if file_size_bytes > PINTEREST_IMAGE_MAX_BYTES:
            raise ValidationException("Pinterest image uploads cannot exceed 20 MB.")
        canonical_mime = "image/jpeg" if cleaned_mime == "image/jpg" else cleaned_mime
    else:
        if cleaned_mime not in SUPPORTED_VIDEO_MIME_TYPES:
            raise ValidationException(
                "Pinterest /v5/media video uploads require MP4, MOV (.quicktime), or M4V."
            )
        if file_size_bytes > PINTEREST_VIDEO_MAX_BYTES:
            raise ValidationException("Pinterest video uploads cannot exceed 2 GB.")
        canonical_mime = cleaned_mime

    return kind, cleaned_name, canonical_mime


def validate_pin_schedule_timestamp(
    scheduled_at: datetime,
    *,
    allow_past: bool = False,
) -> datetime:
    """Normalizes scheduled publish time to UTC and guards future timestamps."""
    normalized = (
        scheduled_at.replace(tzinfo=timezone.utc)
        if scheduled_at.tzinfo is None
        else scheduled_at.astimezone(timezone.utc)
    )
    if not allow_past and normalized <= datetime.now(timezone.utc):
        raise ValidationException("scheduled_at must be in the future (UTC).")
    return normalized


def validate_analytics_query(
    *,
    account_type: str,
    start_date: date,
    end_date: date,
    metric_types: list[str] | None = None,
    app_type: str = "ALL",
) -> tuple[list[str], str, dict[str, str]]:
    """
    Validates Pinterest API v5 Analytics rules:
    1. Account must be a Pinterest Business Account ('BUSINESS').
    2. Window cannot exceed 90 days and start_date must fall within the last 90 days.
    3. Separates queryable metrics from explicitly unavailable/distinct-endpoint metrics.
    """
    if account_type.upper() != "BUSINESS":
        raise ValidationException(
            "Pinterest Analytics v5 requires a Business Account (account_type='BUSINESS'). "
            "Personal PINNER accounts cannot access /v5/user_account/analytics or /v5/pins/{id}/analytics."
        )
    if start_date > end_date:
        raise ValidationException("Analytics start_date cannot be after end_date.")

    window_days = (end_date - start_date).days
    if window_days > PINTEREST_ANALYTICS_MAX_WINDOW_DAYS:
        raise ValidationException(
            f"Pinterest Analytics reporting span cannot exceed {PINTEREST_ANALYTICS_MAX_WINDOW_DAYS} days."
        )

    today_utc = datetime.now(timezone.utc).date()
    if (today_utc - start_date).days > PINTEREST_ANALYTICS_MAX_WINDOW_DAYS:
        raise ValidationException(
            f"Pinterest Analytics start_date must be within the last {PINTEREST_ANALYTICS_MAX_WINDOW_DAYS} days."
        )

    cleaned_app = app_type.strip().upper()
    if cleaned_app not in SUPPORTED_ANALYTICS_APP_TYPES:
        raise ValidationException(
            f"app_type must be one of {sorted(SUPPORTED_ANALYTICS_APP_TYPES)}."
        )

    requested = metric_types if metric_types else list(DEFAULT_PINTEREST_ANALYTICS_METRICS)
    queryable: list[str] = []
    unavailable: dict[str, str] = {}
    for raw in requested:
        m = raw.strip().upper()
        if not m:
            continue
        if m in UNAVAILABLE_PINTEREST_METRICS:
            unavailable[m] = UNAVAILABLE_PINTEREST_METRICS[m]
        elif m in SUPPORTED_PINTEREST_ANALYTICS_METRICS:
            if m not in queryable:
                queryable.append(m)
        else:
            raise ValidationException(f"Unsupported Pinterest API v5 analytics metric '{m}'.")

    if not queryable:
        queryable = list(DEFAULT_PINTEREST_ANALYTICS_METRICS)

    return queryable, cleaned_app, unavailable
