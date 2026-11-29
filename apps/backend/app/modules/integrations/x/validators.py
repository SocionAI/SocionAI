"""
X (Twitter) API v2 Validators, Policy Guards, SSRF Defense & Media Constraints.
Enforces official X API v2 specifications, 280 vs 25,000 char rules (t.co 23-char URL weight),
v2 media upload limits (<=4 images 5MB, 1 GIF 15MB, MP4/MOV <=5MB chunks),
7-day recent search window, adaptive 30-min (1800s) vs Enterprise 5-min (300s) sync floor,
and explicit rejections for unsupported operations (v1.1 uploads, profile edits, bots, post edit).
"""

from __future__ import annotations

import re
from datetime import datetime, timedelta, timezone
from typing import Any

from fastapi import status

from app.core.exceptions import BasePlatformException, ValidationException
from app.core.ssrf import validate_external_url_sync
from app.modules.integrations.x.models import XApiTier, XMediaCategory, XPostType

X_STANDARD_CHAR_LIMIT = 280
X_PREMIUM_CHAR_LIMIT = 25000
X_URL_WEIGHTED_LENGTH = 23

X_IMAGE_MAX_BYTES = 5 * 1024 * 1024  # 5 MB per X API v2 media spec
X_GIF_MAX_BYTES = 15 * 1024 * 1024  # 15 MB per X API v2 media spec
X_VIDEO_CHUNK_MAX_BYTES = 5 * 1024 * 1024  # <= 5 MB chunk per /2/media/upload/{id}/append
X_VIDEO_MAX_STANDARD_BYTES = 512 * 1024 * 1024
X_VIDEO_MAX_PREMIUM_BYTES = 8 * 1024 * 1024 * 1024  # 8 GB
X_MAX_IMAGES_PER_POST = 4
X_MAX_THREAD_SEGMENTS = 25

X_SEARCH_RECENT_WINDOW_DAYS = 7
X_NON_PUBLIC_METRICS_WINDOW_DAYS = 30
X_DEFAULT_SYNC_INTERVAL_SECONDS = 1800
X_ENTERPRISE_MIN_SYNC_INTERVAL_SECONDS = 300

ALLOWED_IMAGE_MIMES = frozenset({"image/jpeg", "image/jpg", "image/png", "image/webp", "image/gif"})
ALLOWED_GIF_MIMES = frozenset({"image/gif"})
ALLOWED_VIDEO_MIMES = frozenset({"video/mp4", "video/quicktime"})

ALLOWED_REPLY_SETTINGS = frozenset(
    {"everyone", "following", "mentionedUsers", "subscribers", "verified"}
)

_URL_REGEX = re.compile(r"https?://[^\s]+", re.IGNORECASE)


def compute_weighted_x_text_length(text: str) -> int:
    """Computes approximate X post weighted length counting http(s) URLs as 23 chars."""
    if not text:
        return 0
    total = len(text)
    for match in _URL_REGEX.finditer(text):
        raw_len = len(match.group(0))
        total += X_URL_WEIGHTED_LENGTH - raw_len
    return max(0, total)


def validate_safe_external_url(url: str, *, field_name: str = "url") -> str:
    """Rejects private, loopback, link-local SSRF URLs and enforces HTTPS."""
    try:
        validate_external_url_sync(url, require_https=True, resolve_dns=False)
    except Exception as exc:
        raise ValidationException(
            f"X {field_name} rejected by SSRF/HTTPS policy: {exc}",
            details={"field": field_name, "url": url},
        ) from exc
    return url


def reject_unsupported_x_operation(operation: str, reason: str) -> None:
    """Explicitly refuses unsupported X API operations with a deterministic 422 code."""
    raise BasePlatformException(
        message=reason,
        code="UNSUPPORTED_PROVIDER_OPERATION",
        status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
        details={"provider_key": "x", "operation": operation},
    )


def validate_x_post_text(text: str | None, *, is_premium: bool = False) -> int:
    """Validates X post text length against 280-char standard or 25,000-char Premium limits."""
    clean = (text or "").strip()
    weighted_len = compute_weighted_x_text_length(clean)
    max_len = X_PREMIUM_CHAR_LIMIT if is_premium else X_STANDARD_CHAR_LIMIT
    if weighted_len > max_len:
        tier_label = "X Premium" if is_premium else "standard X"
        raise ValidationException(
            f"X post text exceeds {tier_label} limit ({weighted_len}/{max_len} weighted chars).",
            details={
                "weighted_length": weighted_len,
                "max_length": max_len,
                "is_premium": is_premium,
            },
        )
    return weighted_len


def validate_reply_settings(reply_settings: str | None) -> str | None:
    if reply_settings is None or reply_settings == "" or reply_settings == "everyone":
        return None
    if reply_settings not in ALLOWED_REPLY_SETTINGS:
        raise ValidationException(
            f"Invalid reply_settings '{reply_settings}'. Allowed: {sorted(ALLOWED_REPLY_SETTINGS)}"
        )
    return reply_settings


def validate_x_media_descriptor(
    *,
    media_category: str,
    mime_type: str,
    size_bytes: int,
    is_premium: bool = False,
) -> None:
    """Validates media MIME and byte limits strictly per X API v2 media specifications."""
    mime = mime_type.lower().strip()
    if media_category == XMediaCategory.TWEET_IMAGE.value:
        if mime not in ALLOWED_IMAGE_MIMES:
            raise ValidationException(f"Unsupported image MIME type '{mime_type}' for X.")
        if size_bytes <= 0 or size_bytes > X_IMAGE_MAX_BYTES:
            raise ValidationException(
                f"X tweet_image size must be between 1B and {X_IMAGE_MAX_BYTES} bytes (5 MB)."
            )
    elif media_category == XMediaCategory.TWEET_GIF.value:
        if mime not in ALLOWED_GIF_MIMES:
            raise ValidationException("X tweet_gif requires MIME type 'image/gif'.")
        if size_bytes <= 0 or size_bytes > X_GIF_MAX_BYTES:
            raise ValidationException(
                f"X tweet_gif size must be between 1B and {X_GIF_MAX_BYTES} bytes (15 MB)."
            )
    elif media_category == XMediaCategory.TWEET_VIDEO.value:
        if mime not in ALLOWED_VIDEO_MIMES:
            raise ValidationException(
                "X tweet_video requires MIME type 'video/mp4' or 'video/quicktime'."
            )
        max_video = X_VIDEO_MAX_PREMIUM_BYTES if is_premium else X_VIDEO_MAX_STANDARD_BYTES
        if size_bytes <= 0 or size_bytes > max_video:
            raise ValidationException(
                f"X tweet_video size must be between 1B and {max_video} bytes for this account tier."
            )
    else:
        raise ValidationException(
            f"Unsupported X media_category '{media_category}'. Allowed: tweet_image, tweet_gif, tweet_video."
        )


def validate_post_media_combination(categories: list[str]) -> None:
    """
    X API v2 prohibits mixing GIFs/videos with images or posting >1 GIF/video or >4 images.
    """
    if not categories:
        return
    if len(categories) > X_MAX_IMAGES_PER_POST:
        raise ValidationException(
            f"At most {X_MAX_IMAGES_PER_POST} media items allowed per X post."
        )
    has_video = XMediaCategory.TWEET_VIDEO.value in categories
    has_gif = XMediaCategory.TWEET_GIF.value in categories
    has_image = XMediaCategory.TWEET_IMAGE.value in categories
    if (has_video or has_gif) and len(categories) > 1:
        raise ValidationException(
            "X allows at most 1 video or 1 animated GIF per post and prohibits mixing them with images."
        )
    if (has_video or has_gif) and has_image:
        raise ValidationException("X does not allow mixing images with video or GIF in one post.")


def validate_x_post_payload(
    *,
    post_type: str,
    text: str | None,
    media_categories: list[str],
    in_reply_to_tweet_id: str | None,
    quote_tweet_id: str | None,
    thread_segments: list[dict[str, Any]] | None,
    reply_settings: str | None,
    is_premium: bool = False,
) -> None:
    """Validates complete X post / reply / quote / media / thread payload prior to persistence."""
    validate_reply_settings(reply_settings)
    valid_types = {e.value for e in XPostType}
    if post_type not in valid_types:
        raise ValidationException(f"Unsupported X post_type '{post_type}'.")

    if post_type == XPostType.REPLY.value and not (in_reply_to_tweet_id or "").strip():
        raise ValidationException("REPLY post_type requires 'in_reply_to_tweet_id'.")

    if post_type == XPostType.QUOTE.value and not (quote_tweet_id or "").strip():
        raise ValidationException("QUOTE post_type requires 'quote_tweet_id'.")

    if post_type == XPostType.THREAD.value:
        if not thread_segments or len(thread_segments) < 2:
            raise ValidationException("THREAD post_type requires at least 2 ordered segments.")
        if len(thread_segments) > X_MAX_THREAD_SEGMENTS:
            raise ValidationException(
                f"X thread cannot exceed {X_MAX_THREAD_SEGMENTS} segments in one batch."
            )
        for idx, seg in enumerate(thread_segments):
            seg_text = str(seg.get("text") or "").strip()
            seg_media_cats = list(seg.get("media_categories") or [])
            if not seg_text and not seg_media_cats:
                raise ValidationException(f"Thread segment {idx + 1} requires text or media.")
            validate_x_post_text(seg_text, is_premium=is_premium)
            validate_post_media_combination(seg_media_cats)
        return

    clean_text = (text or "").strip()
    if not clean_text and not media_categories:
        raise ValidationException("X post must include non-empty text or at least one media item.")
    validate_x_post_text(clean_text, is_premium=is_premium)
    validate_post_media_combination(media_categories)


def validate_sync_interval_policy(
    *,
    requested_seconds: int,
    api_tier: str,
    uses_byok: bool,
) -> int:
    """
    Protects expensive X Pay-Per-Use / Starter quotas:
    - Default & standard minimum is 1800s (30 minutes), NOT 5 minutes.
    - Enterprise / Pro + active BYOK may lower down to 300s (5 minutes).
    """
    min_allowed = (
        X_ENTERPRISE_MIN_SYNC_INTERVAL_SECONDS
        if (api_tier in (XApiTier.PRO.value, XApiTier.ENTERPRISE.value) or uses_byok)
        else X_DEFAULT_SYNC_INTERVAL_SECONDS
    )
    if requested_seconds < min_allowed:
        raise ValidationException(
            f"Sync interval {requested_seconds}s violates X quota protection policy "
            f"(minimum {min_allowed}s for tier={api_tier}, uses_byok={uses_byok}).",
            details={"minimum_seconds": min_allowed, "requested_seconds": requested_seconds},
        )
    return requested_seconds


def validate_recent_search_window(
    *,
    query_string: str,
    start_time: datetime | None,
    api_tier: str,
) -> None:
    """Enforces 7-day rolling window on /2/tweets/search/recent and non-empty query syntax."""
    clean_q = (query_string or "").strip()
    if not clean_q:
        raise ValidationException("X search query_string cannot be empty.")
    if len(clean_q) > 512:
        raise ValidationException("X search query_string exceeds 512 character limit.")
    if start_time is not None:
        now = datetime.now(timezone.utc)
        st = start_time if start_time.tzinfo else start_time.replace(tzinfo=timezone.utc)
        if st < now - timedelta(days=X_SEARCH_RECENT_WINDOW_DAYS) and api_tier not in (
            XApiTier.PRO.value,
            XApiTier.ENTERPRISE.value,
        ):
            reject_unsupported_x_operation(
                "search.historical_unrestricted",
                "Full-archive historical search (>7 days) is restricted to Pro ($5,000/mo) or "
                "Enterprise tiers. Standard/Pay-Per-Use plans support at most the last 7 days via /2/tweets/search/recent.",
            )
