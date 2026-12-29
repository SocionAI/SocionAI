"""
LinkedIn Publishing, Eligibility, Media Specification & Policy Validators.
Enforces official LinkedIn API constraints, SSRF URL validation, ACL role checks,
and explicit rejections for unsupported operations (native scheduled_at, private InMail,
member analytics without r_member_postAnalytics, non-admin org publishing).
"""

from __future__ import annotations

from typing import Any

from app.core.exceptions import ValidationException
from app.core.ssrf import validate_external_url_sync
from app.modules.integrations.linkedin.models import (
    LinkedInContentFormat,
    LinkedInPostVisibility,
    LinkedInTargetType,
)

LINKEDIN_MAX_COMMENTARY_LENGTH = 3000
LINKEDIN_IMAGE_MAX_BYTES = 5 * 1024 * 1024
LINKEDIN_MULTI_IMAGE_MIN_ITEMS = 2
LINKEDIN_MULTI_IMAGE_MAX_ITEMS = 20
LINKEDIN_VIDEO_MIN_BYTES = 75 * 1024
LINKEDIN_VIDEO_MAX_BYTES = 500 * 1024 * 1024
LINKEDIN_VIDEO_MIN_DURATION_SEC = 2.0
LINKEDIN_VIDEO_MAX_DURATION_SEC = 1800.0
LINKEDIN_DOCUMENT_MAX_BYTES = 100 * 1024 * 1024
LINKEDIN_DOCUMENT_MAX_PAGES = 300
LINKEDIN_POLL_MIN_OPTIONS = 2
LINKEDIN_POLL_MAX_OPTIONS = 4

ALLOWED_IMAGE_MIMES = frozenset({"image/jpeg", "image/jpg", "image/png", "image/gif"})
ALLOWED_VIDEO_MIMES = frozenset({"video/mp4"})
ALLOWED_DOCUMENT_MIMES = frozenset(
    {
        "application/pdf",
        "application/vnd.ms-powerpoint",
        "application/vnd.openxmlformats-officedocument.presentationml.presentation",
        "application/msword",
        "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    }
)
ELIGIBLE_ORG_PUBLISH_ROLES = frozenset(
    {
        "ADMINISTRATOR",
        "CONTENT_ADMIN",
        "DIRECT_SPONSORED_CONTENT_POSTER",
        "ORGANIC_SHARE_POSTER",
    }
)


def validate_safe_external_url(url: str, *, field_name: str = "url") -> str:
    """Rejects private/loopback/link-local SSRF URLs and enforces HTTPS."""
    try:
        validate_external_url_sync(url, require_https=True, resolve_dns=False)
    except Exception as exc:
        raise ValidationException(
            f"LinkedIn {field_name} rejected by SSRF/HTTPS policy: {exc}",
            details={"field": field_name, "url": url},
        ) from exc
    return url


def validate_organization_publish_eligibility(
    *, acl_roles: list[str], acl_state: str, can_publish_flag: bool
) -> None:
    """Blocks organization publishing or moderation unless verified admin/content ACL exists."""
    roles = {str(r).upper().strip() for r in (acl_roles or [])}
    if acl_state.upper() != "APPROVED" or (
        not can_publish_flag and not roles.intersection(ELIGIBLE_ORG_PUBLISH_ROLES)
    ):
        raise ValidationException(
            "LinkedIn Organization action denied: authenticated user lacks an APPROVED "
            "ADMINISTRATOR or CONTENT_ADMIN role on the target LinkedIn Company Page.",
            details={"acl_state": acl_state, "acl_roles": sorted(roles)},
        )


def validate_member_analytics_eligibility(granted_scopes: list[str]) -> None:
    """Explicitly rejects member analytics requests without restricted r_member_postAnalytics."""
    if "r_member_postAnalytics" not in set(granted_scopes or []):
        raise ValidationException(
            "LinkedIn Member Post Analytics requires the restricted 'r_member_postAnalytics' "
            "Community Management scope and is unavailable under self-serve 'Share on LinkedIn'.",
            details={"required_scope": "r_member_postAnalytics"},
        )


def validate_media_item_specs(item: dict[str, Any], *, expected_kind: str) -> None:
    """Validates image, video, or document upload constraints before LinkedIn upload init."""
    url = str(item.get("url") or "").strip()
    if url:
        validate_safe_external_url(url, field_name="media_url")

    mime = str(item.get("mime_type") or "").lower().strip()
    size_bytes = item.get("file_size_bytes")

    if expected_kind == "IMAGE":
        if mime and mime not in ALLOWED_IMAGE_MIMES:
            raise ValidationException(
                f"Unsupported LinkedIn image format '{mime}'. Allowed: JPEG, PNG, GIF.",
                details={"mime_type": mime},
            )
        if size_bytes is not None and int(size_bytes) > LINKEDIN_IMAGE_MAX_BYTES:
            raise ValidationException(
                "LinkedIn image size exceeds the 5 MB API limit.",
                details={"max_bytes": LINKEDIN_IMAGE_MAX_BYTES, "actual_bytes": size_bytes},
            )
    elif expected_kind == "VIDEO":
        if mime and mime not in ALLOWED_VIDEO_MIMES:
            raise ValidationException(
                f"Unsupported LinkedIn video container '{mime}'. Allowed: MP4 (video/mp4).",
                details={"mime_type": mime},
            )
        if size_bytes is not None:
            size_i = int(size_bytes)
            if size_i < LINKEDIN_VIDEO_MIN_BYTES or size_i > LINKEDIN_VIDEO_MAX_BYTES:
                raise ValidationException(
                    "LinkedIn video file size must be between 75 KB and 500 MB.",
                    details={
                        "min_bytes": LINKEDIN_VIDEO_MIN_BYTES,
                        "max_bytes": LINKEDIN_VIDEO_MAX_BYTES,
                        "actual_bytes": size_i,
                    },
                )
        duration = item.get("duration_seconds")
        if duration is not None:
            dur_f = float(duration)
            if dur_f < LINKEDIN_VIDEO_MIN_DURATION_SEC or dur_f > LINKEDIN_VIDEO_MAX_DURATION_SEC:
                raise ValidationException(
                    "LinkedIn video duration must be between 2 seconds and 30 minutes (1800s).",
                    details={"duration_seconds": dur_f},
                )
    elif expected_kind == "DOCUMENT":
        if mime and mime not in ALLOWED_DOCUMENT_MIMES:
            raise ValidationException(
                f"Unsupported LinkedIn document MIME '{mime}'. Allowed: PDF, PPT, PPTX, DOC, DOCX.",
                details={"mime_type": mime},
            )
        if size_bytes is not None and int(size_bytes) > LINKEDIN_DOCUMENT_MAX_BYTES:
            raise ValidationException(
                "LinkedIn document exceeds the 100 MB API limit.",
                details={"max_bytes": LINKEDIN_DOCUMENT_MAX_BYTES, "actual_bytes": size_bytes},
            )
        page_count = item.get("page_count")
        if page_count is not None and int(page_count) > LINKEDIN_DOCUMENT_MAX_PAGES:
            raise ValidationException(
                "LinkedIn document exceeds the 300-page maximum limit.",
                details={"max_pages": LINKEDIN_DOCUMENT_MAX_PAGES, "actual_pages": page_count},
            )


def validate_linkedin_post_payload(
    *,
    target_type: str,
    content_format: str,
    commentary: str,
    visibility: str,
    article_url: str | None,
    media_items: list[dict[str, Any]],
    poll_options: dict[str, Any],
    use_native_scheduling: bool = False,
) -> None:
    """Validates LinkedIn /rest/posts payload rules prior to persistence or dispatch."""
    if use_native_scheduling:
        raise ValidationException(
            "LinkedIn REST API (/rest/posts) does not support native scheduled_at parameters. "
            "Use SocionAI Celery scheduling via scheduled_for instead.",
            details={"unsupported_capability": "posts.schedule_native"},
        )

    fmt = content_format.upper().strip()
    if fmt not in {f.value for f in LinkedInContentFormat}:
        raise ValidationException(
            f"Unsupported LinkedIn content format '{content_format}'.",
            details={"content_format": content_format},
        )

    vis = visibility.upper().strip()
    if vis not in {v.value for v in LinkedInPostVisibility}:
        raise ValidationException(
            f"Unsupported LinkedIn post visibility '{visibility}'.",
            details={"visibility": visibility},
        )
    if target_type == LinkedInTargetType.ORGANIZATION.value and vis != "PUBLIC":
        raise ValidationException(
            "LinkedIn Organization posts only support visibility='PUBLIC'.",
            details={"target_type": target_type, "visibility": vis},
        )

    if len(commentary or "") > LINKEDIN_MAX_COMMENTARY_LENGTH:
        raise ValidationException(
            f"LinkedIn commentary exceeds maximum length of {LINKEDIN_MAX_COMMENTARY_LENGTH} characters.",
            details={
                "max_length": LINKEDIN_MAX_COMMENTARY_LENGTH,
                "actual_length": len(commentary),
            },
        )

    if fmt == LinkedInContentFormat.TEXT.value and not commentary.strip():
        raise ValidationException("Text posts require non-empty commentary.")

    if fmt == LinkedInContentFormat.ARTICLE.value:
        if not article_url or not article_url.strip():
            raise ValidationException("Article/Link preview posts require a valid article_url.")
        validate_safe_external_url(article_url.strip(), field_name="article_url")
        if media_items:
            validate_media_item_specs(media_items[0], expected_kind="IMAGE")

    elif fmt == LinkedInContentFormat.IMAGE.value:
        if len(media_items) != 1:
            raise ValidationException("Single IMAGE post format requires exactly 1 image item.")
        validate_media_item_specs(media_items[0], expected_kind="IMAGE")

    elif fmt == LinkedInContentFormat.MULTI_IMAGE.value:
        if (
            len(media_items) < LINKEDIN_MULTI_IMAGE_MIN_ITEMS
            or len(media_items) > LINKEDIN_MULTI_IMAGE_MAX_ITEMS
        ):
            raise ValidationException(
                f"LinkedIn MULTI_IMAGE carousel requires between {LINKEDIN_MULTI_IMAGE_MIN_ITEMS} "
                f"and {LINKEDIN_MULTI_IMAGE_MAX_ITEMS} images.",
                details={"count": len(media_items)},
            )
        for item in media_items:
            validate_media_item_specs(item, expected_kind="IMAGE")

    elif fmt == LinkedInContentFormat.VIDEO.value:
        if len(media_items) != 1:
            raise ValidationException(
                "LinkedIn VIDEO post format requires exactly 1 MP4 video item."
            )
        validate_media_item_specs(media_items[0], expected_kind="VIDEO")

    elif fmt == LinkedInContentFormat.DOCUMENT.value:
        if len(media_items) != 1:
            raise ValidationException(
                "LinkedIn DOCUMENT post format requires exactly 1 document item (PDF/PPT/DOC)."
            )
        validate_media_item_specs(media_items[0], expected_kind="DOCUMENT")

    elif fmt == LinkedInContentFormat.POLL.value:
        options = poll_options.get("options") if isinstance(poll_options, dict) else None
        if not isinstance(options, list) or not (
            LINKEDIN_POLL_MIN_OPTIONS <= len(options) <= LINKEDIN_POLL_MAX_OPTIONS
        ):
            raise ValidationException(
                f"LinkedIn polls require between {LINKEDIN_POLL_MIN_OPTIONS} and "
                f"{LINKEDIN_POLL_MAX_OPTIONS} options.",
                details={"options_count": len(options) if isinstance(options, list) else 0},
            )
        question = str(poll_options.get("question") or commentary or "").strip()
        if not question:
            raise ValidationException("LinkedIn polls require a poll question or commentary.")


def build_rest_posts_payload(
    *,
    author_urn: str,
    commentary: str,
    visibility: str,
    content_format: str,
    article_url: str | None = None,
    article_title: str | None = None,
    article_description: str | None = None,
    uploaded_asset_urns: list[str] | None = None,
    poll_options: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Builds a compliant modern /rest/posts payload (never deprecated v2/shares or ugcPosts)."""
    payload: dict[str, Any] = {
        "author": author_urn,
        "commentary": commentary,
        "visibility": visibility,
        "distribution": {
            "feedDistribution": "MAIN_FEED",
            "targetEntities": [],
            "thirdPartyDistributionChannels": [],
        },
        "lifecycleState": "PUBLISHED",
        "isReshareDisabledByAuthor": False,
    }
    urns = list(uploaded_asset_urns or [])
    fmt = content_format.upper().strip()

    if fmt == LinkedInContentFormat.ARTICLE.value and article_url:
        article_obj: dict[str, Any] = {"source": article_url}
        if article_title:
            article_obj["title"] = article_title
        if article_description:
            article_obj["description"] = article_description
        if urns:
            article_obj["thumbnail"] = urns[0]
        payload["content"] = {"article": article_obj}
    elif (
        fmt
        in (
            LinkedInContentFormat.IMAGE.value,
            LinkedInContentFormat.VIDEO.value,
            LinkedInContentFormat.DOCUMENT.value,
        )
        and urns
    ):
        payload["content"] = {"media": {"id": urns[0]}}
    elif fmt == LinkedInContentFormat.MULTI_IMAGE.value and len(urns) >= 2:
        payload["content"] = {"multiImage": {"images": [{"id": u} for u in urns]}}
    elif fmt == LinkedInContentFormat.POLL.value and poll_options:
        opts = [
            {"text": str(o)[:30]} for o in (poll_options.get("options") or []) if str(o).strip()
        ]
        payload["content"] = {
            "poll": {
                "question": str(poll_options.get("question") or commentary)[:140],
                "options": opts,
                "settings": {"duration": str(poll_options.get("duration") or "ONE_WEEK")},
            }
        }
    return payload
