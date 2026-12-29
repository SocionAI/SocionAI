"""
Pre-Flight Content, Media, Permission & Platform Capability Validators for Prompt 28.
Never discards unsupported fields silently; always emits explicit, structured validation errors.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from app.core.exceptions import ValidationException
from app.core.ssrf import validate_external_url_sync

SUPPORTED_PUBLISHING_PROVIDERS: frozenset[str] = frozenset(
    {
        "google_business_profile",
        "facebook",
        "instagram",
        "linkedin",
        "x",
        "youtube",
        "pinterest",
        "tiktok",
        "whatsapp_business",
    }
)

SUPPORTED_CONTENT_TYPES: frozenset[str] = frozenset(
    {
        "SOCIAL_POST",
        "EVENT_POST",
        "OFFER_POST",
        "ARTICLE",
        "VIDEO",
        "SHORT_VIDEO",
        "PIN",
        "THREAD",
        "WHATSAPP_TEMPLATE",
    }
)

ALLOWED_IMAGE_MIMES: frozenset[str] = frozenset(
    {"image/jpeg", "image/jpg", "image/png", "image/webp", "image/gif"}
)
ALLOWED_VIDEO_MIMES: frozenset[str] = frozenset(
    {"video/mp4", "video/quicktime", "video/webm", "video/x-msvideo", "video/x-m4v"}
)
ALLOWED_DOCUMENT_MIMES: frozenset[str] = frozenset(
    {
        "application/pdf",
        "application/vnd.ms-powerpoint",
        "application/vnd.openxmlformats-officedocument.presentationml.presentation",
        "application/msword",
        "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    }
)


@dataclass(slots=True)
class TargetValidationResult:
    """Structured pre-flight validation outcome returned to Composer & Scheduler."""

    provider_key: str
    is_valid: bool
    errors: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    character_count: int = 0
    character_limit: int = 3000
    normalized_variant: dict[str, Any] = field(default_factory=dict)


def validate_safe_link_url(link_url: str | None) -> str | None:
    """Validates URL safety via shared SSRF defense before scheduling/publishing."""
    if not link_url or not link_url.strip():
        return None
    cleaned = link_url.strip()
    try:
        validate_external_url_sync(cleaned, require_https=True, resolve_dns=False)
    except Exception as exc:
        raise ValidationException(
            f"Destination URL rejected by SSRF/HTTPS security policy: {exc}",
            details={"link_url": cleaned},
        ) from exc
    return cleaned


def validate_presign_media_descriptor(
    *,
    media_kind: str,
    mime_type: str,
    byte_length: int,
) -> tuple[str, str]:
    """Validates upload file kind, MIME type, and upper safety caps before issuing S3 PUT URL."""
    kind = (media_kind or "IMAGE").upper().strip()
    mime = (mime_type or "").lower().strip()
    if byte_length <= 0:
        raise ValidationException("Media byte_length must be greater than zero.")

    if kind == "IMAGE":
        if mime not in ALLOWED_IMAGE_MIMES:
            raise ValidationException(
                f"Unsupported image MIME type '{mime_type}'. Allowed: JPEG, PNG, WebP, GIF."
            )
        if byte_length > 20 * 1024 * 1024:
            raise ValidationException("Staged image exceeds 20 MB maximum upload cap.")
    elif kind == "VIDEO":
        if mime not in ALLOWED_VIDEO_MIMES:
            raise ValidationException(
                f"Unsupported video MIME type '{mime_type}'. Allowed: MP4, MOV, WebM, M4V, AVI."
            )
        if byte_length > 2 * 1024 * 1024 * 1024:
            raise ValidationException("Staged video exceeds 2 GB staging cap.")
    elif kind == "DOCUMENT":
        if mime not in ALLOWED_DOCUMENT_MIMES:
            raise ValidationException(
                f"Unsupported document MIME type '{mime_type}'. Allowed: PDF, PPT, PPTX, DOC, DOCX."
            )
        if byte_length > 100 * 1024 * 1024:
            raise ValidationException("Staged document exceeds 100 MB cap.")
    else:
        raise ValidationException(
            f"Unsupported media_kind '{media_kind}'. Allowed: IMAGE, VIDEO, DOCUMENT."
        )
    return kind, mime


def validate_target_content_and_media(
    *,
    provider_key: str,
    base_title: str,
    base_body: str,
    link_url: str | None,
    hashtags: list[str],
    content_type: str,
    variant_payload: dict[str, Any],
    media_assets: list[dict[str, Any]],
    account_metadata: dict[str, Any] | None = None,
) -> TargetValidationResult:
    """Enforces verified official per-platform limits across copy, hashtags, media & account tier."""
    pk = provider_key.lower().strip()
    if pk not in SUPPORTED_PUBLISHING_PROVIDERS:
        return TargetValidationResult(
            provider_key=pk,
            is_valid=False,
            errors=[f"Provider '{pk}' is not a supported publishing destination."],
        )

    errors: list[str] = []
    warnings: list[str] = []
    meta = dict(account_metadata or {})
    variant = dict(variant_payload or {})

    effective_body = str(variant.get("caption") or variant.get("text") or base_body or "").strip()
    effective_title = str(variant.get("title") or base_title or "").strip()
    effective_link = str(variant.get("link_url") or link_url or "").strip() or None
    if effective_link:
        try:
            validate_safe_link_url(effective_link)
        except ValidationException as exc:
            errors.append(exc.message)

    tags_text = (
        (" " + " ".join(f"#{t.lstrip('#')}" for t in hashtags if t.strip())) if hashtags else ""
    )
    combined_body = f"{effective_body}{tags_text}".strip()
    images = [m for m in media_assets if str(m.get("media_kind", "")).upper() == "IMAGE"]
    videos = [m for m in media_assets if str(m.get("media_kind", "")).upper() == "VIDEO"]
    docs = [m for m in media_assets if str(m.get("media_kind", "")).upper() == "DOCUMENT"]

    char_limit = 3000

    if pk == "google_business_profile":
        char_limit = 1500
        topic_type = str(variant.get("topic_type") or "STANDARD").upper().strip()
        if topic_type not in {"STANDARD", "EVENT", "OFFER"}:
            errors.append(
                f"GBP supports only STANDARD, EVENT, and OFFER local posts (rejected '{topic_type}')."
            )
        if not effective_body:
            errors.append("Google Business Profile posts require summary text.")
        elif len(combined_body) > 1500:
            errors.append(f"GBP post exceeds 1,500 characters ({len(combined_body)}/1500).")
        if topic_type == "EVENT" and not variant.get("event_payload"):
            errors.append("GBP EVENT posts require event_payload (title & schedule).")
        if topic_type == "OFFER" and not variant.get("offer_payload"):
            warnings.append(
                "GBP OFFER post has no offer details payload; default structure recommended."
            )
        if videos:
            errors.append(
                "GBP local post scheduling supports photo attachments only via v4 localPosts."
            )

    elif pk == "facebook":
        char_limit = 63206
        if variant.get("personal_profile_requested"):
            errors.append(
                "Personal Facebook profile publishing is unsupported by Meta Graph API (deprecated in 2018)."
            )
        if not effective_body and not media_assets and not effective_link:
            errors.append("Facebook Page posts require caption text, media, or link.")
        if len(combined_body) > 63206:
            errors.append(f"Facebook Page post exceeds 63,206 characters ({len(combined_body)}).")

    elif pk == "instagram":
        char_limit = 2200
        acct_type = str(meta.get("account_type") or "BUSINESS").upper()
        if acct_type not in {"BUSINESS", "MEDIA_CREATOR"}:
            errors.append(
                f"Instagram account type '{acct_type}' is unsupported. Convert to BUSINESS or MEDIA_CREATOR."
            )
        if variant.get("story_link_sticker_requested"):
            errors.append(
                "Instagram Stories interactive link stickers are unsupported via Instagram Graph API."
            )
        if not media_assets:
            errors.append("Instagram Graph API requires at least one image or video asset.")
        if len(combined_body) > 2200:
            errors.append(
                f"Instagram caption exceeds 2,200 characters ({len(combined_body)}/2200)."
            )
        if len(images) > 10:
            errors.append(f"Instagram carousel supports at most 10 items (got {len(images)}).")
        for img in images:
            if int(img.get("byte_length") or 0) > 8 * 1024 * 1024:
                errors.append(f"Instagram image '{img.get('filename')}' exceeds 8 MB limit.")
        if docs:
            errors.append("Instagram does not support document attachments.")

    elif pk == "linkedin":
        char_limit = 3000
        if not effective_body and not media_assets and not effective_link:
            errors.append("LinkedIn posts require commentary text, article link, or media.")
        if len(combined_body) > 3000:
            errors.append(
                f"LinkedIn commentary exceeds 3,000 characters ({len(combined_body)}/3000)."
            )
        if len(images) > 20:
            errors.append(
                f"LinkedIn multi-image posts allow at most 20 images (got {len(images)})."
            )
        for img in images:
            if int(img.get("byte_length") or 0) > 5 * 1024 * 1024:
                errors.append(f"LinkedIn image '{img.get('filename')}' exceeds 5 MB limit.")
        if variant.get("use_native_linkedin_scheduling"):
            errors.append(
                "LinkedIn REST API does not support native scheduled_at; SocionAI worker handles scheduling."
            )

    elif pk == "x":
        is_premium = bool(meta.get("is_premium", False))
        char_limit = 25000 if is_premium else 280
        from app.modules.integrations.x.validators import compute_weighted_x_text_length

        segments = list(variant.get("thread_segments") or [])
        if content_type == "THREAD" or len(segments) > 1:
            if len(segments) < 2 or len(segments) > 25:
                errors.append("X threads require between 2 and 25 segments.")
            for idx, seg in enumerate(segments):
                seg_text = str(seg.get("text") or "").strip()
                wlen = compute_weighted_x_text_length(seg_text)
                if not seg_text or wlen > char_limit:
                    errors.append(
                        f"X thread segment #{idx + 1} invalid or exceeds weighted limit ({wlen}/{char_limit})."
                    )
        else:
            wlen = compute_weighted_x_text_length(combined_body)
            if not combined_body and not media_assets:
                errors.append("X posts require text or media.")
            if wlen > char_limit:
                errors.append(f"X post exceeds weighted character limit ({wlen}/{char_limit}).")
        if len(images) > 4:
            errors.append("X allows at most 4 static images per post.")
        for img in images:
            if img.get("mime_type") == "image/gif" and len(media_assets) > 1:
                errors.append("X allows only 1 GIF and no mixed images/video per post.")
            elif int(img.get("byte_length") or 0) > 5 * 1024 * 1024:
                errors.append(f"X image '{img.get('filename')}' exceeds 5 MB limit.")
        if videos and images:
            errors.append("X does not allow mixing videos and images in the same post.")

    elif pk == "youtube":
        char_limit = 5000
        if not effective_title:
            errors.append("YouTube videos require a title (<= 100 chars).")
        elif len(effective_title) > 100:
            errors.append(f"YouTube title exceeds 100 characters ({len(effective_title)}/100).")
        if len(combined_body) > 5000:
            errors.append(
                f"YouTube description exceeds 5,000 characters ({len(combined_body)}/5000)."
            )
        if not videos:
            errors.append("YouTube publishing requires at least one uploaded VIDEO media asset.")
        priv = str(variant.get("privacy_status") or "private").lower()
        if priv not in {"private", "unlisted", "public"}:
            errors.append(
                f"Invalid YouTube privacy_status '{priv}'. Must be private, unlisted, or public."
            )
        if images and not videos:
            errors.append("YouTube cannot publish standalone images without a video asset.")

    elif pk == "pinterest":
        char_limit = 800
        if not effective_title:
            warnings.append("Pinterest Pin title recommended for search discovery (<= 100 chars).")
        if len(effective_title) > 100:
            errors.append(
                f"Pinterest Pin title exceeds 100 characters ({len(effective_title)}/100)."
            )
        if len(combined_body) > 800:
            errors.append(
                f"Pinterest description exceeds 800 characters ({len(combined_body)}/800)."
            )
        if not variant.get("board_db_id"):
            errors.append(
                "Pinterest Pins require selecting a target Pinterest Board (`board_db_id`)."
            )
        if not images and not videos:
            errors.append("Pinterest Pins require an image or video asset.")
        if docs:
            errors.append("Pinterest does not support document uploads.")

    elif pk == "whatsapp_business":
        char_limit = 1024
        if not variant.get("whatsapp_phone_db_id"):
            errors.append(
                "WhatsApp scheduled messages require a registered WhatsApp Business phone number."
            )
        if not variant.get("whatsapp_contact_db_id"):
            errors.append(
                "WhatsApp scheduled dispatches require a specific opted-in recipient contact (`whatsapp_contact_db_id`)."
            )
        if not variant.get("whatsapp_template_db_id"):
            errors.append(
                "Scheduled WhatsApp outbound messages require a Meta APPROVED WhatsApp Template (`whatsapp_template_db_id`) "
                "to avoid violating 24h Customer Service Window rules; unapproved free-form promos are prohibited."
            )
        warnings.append(
            "WhatsApp uses compliant Cloud API template dispatch (separate from public social feeds)."
        )

    return TargetValidationResult(
        provider_key=pk,
        is_valid=len(errors) == 0,
        errors=errors,
        warnings=warnings,
        character_count=len(combined_body),
        character_limit=char_limit,
        normalized_variant=variant,
    )
