"""
AI Creative Studio Validators, Platform Constraints & Creative Image Format Presets.
Enforces strict network character caps, hashtag guidelines, aspect ratios, and credential masking.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from fastapi import status

from app.core.exceptions import BasePlatformException
from app.modules.ai_engine.models import AiImageFormatPreset


@dataclass(frozen=True)
class PlatformCopyConstraint:
    platform_key: str
    max_chars: int
    recommended_min_chars: int
    recommended_max_chars: int
    max_hashtags: int
    allow_hashtags: bool
    hook_fold_chars: int | None
    formatting_guidance: str


PLATFORM_CONTENT_CONSTRAINTS: dict[str, PlatformCopyConstraint] = {
    "facebook": PlatformCopyConstraint(
        platform_key="facebook",
        max_chars=63206,
        recommended_min_chars=80,
        recommended_max_chars=250,
        max_hashtags=3,
        allow_hashtags=True,
        hook_fold_chars=125,
        formatting_guidance="Conversational, community-oriented copy with 1-3 hashtags and question CTA.",
    ),
    "instagram": PlatformCopyConstraint(
        platform_key="instagram",
        max_chars=2200,
        recommended_min_chars=150,
        recommended_max_chars=600,
        max_hashtags=20,
        allow_hashtags=True,
        hook_fold_chars=125,
        formatting_guidance="Place strong visual hook within first 125 characters before fold; pair 5-15 targeted hashtags.",
    ),
    "linkedin": PlatformCopyConstraint(
        platform_key="linkedin",
        max_chars=3000,
        recommended_min_chars=300,
        recommended_max_chars=1500,
        max_hashtags=5,
        allow_hashtags=True,
        hook_fold_chars=210,
        formatting_guidance="Professional thought-leadership tone, crisp line breaks, 3-5 topic hashtags.",
    ),
    "x": PlatformCopyConstraint(
        platform_key="x",
        max_chars=280,
        recommended_min_chars=120,
        recommended_max_chars=260,
        max_hashtags=2,
        allow_hashtags=True,
        hook_fold_chars=None,
        formatting_guidance="Concise single takeaway strictly <= 280 characters including hashtags/links.",
    ),
    "youtube": PlatformCopyConstraint(
        platform_key="youtube",
        max_chars=5000,
        recommended_min_chars=200,
        recommended_max_chars=2000,
        max_hashtags=5,
        allow_hashtags=True,
        hook_fold_chars=150,
        formatting_guidance="SEO-optimized title <= 100 chars, strong first 150-char fold, chapters/CTA links.",
    ),
    "pinterest": PlatformCopyConstraint(
        platform_key="pinterest",
        max_chars=500,
        recommended_min_chars=100,
        recommended_max_chars=450,
        max_hashtags=0,
        allow_hashtags=False,
        hook_fold_chars=None,
        formatting_guidance="Descriptive keyword-rich pin title <= 100 chars and natural copy <= 500 chars.",
    ),
    "google_business_profile": PlatformCopyConstraint(
        platform_key="google_business_profile",
        max_chars=1500,
        recommended_min_chars=150,
        recommended_max_chars=350,
        max_hashtags=0,
        allow_hashtags=False,
        hook_fold_chars=None,
        formatting_guidance="Local update with explicit CTA (Book, Order Online, Learn More, Call); zero hashtags.",
    ),
    "whatsapp": PlatformCopyConstraint(
        platform_key="whatsapp",
        max_chars=1024,
        recommended_min_chars=60,
        recommended_max_chars=450,
        max_hashtags=0,
        allow_hashtags=False,
        hook_fold_chars=None,
        formatting_guidance="Clear conversational draft or Meta-template suggestion; requires template approval outside 24h CSW.",
    ),
    "blog": PlatformCopyConstraint(
        platform_key="blog",
        max_chars=25000,
        recommended_min_chars=600,
        recommended_max_chars=2500,
        max_hashtags=0,
        allow_hashtags=False,
        hook_fold_chars=None,
        formatting_guidance="Structured H1/H2/H3 markdown, FAQ section, SEO meta tags, internal link anchors.",
    ),
    "seo": PlatformCopyConstraint(
        platform_key="seo",
        max_chars=4000,
        recommended_min_chars=100,
        recommended_max_chars=1500,
        max_hashtags=0,
        allow_hashtags=False,
        hook_fold_chars=None,
        formatting_guidance="Meta title <= 60 chars, meta description <= 155 chars, clean semantic ad/landing copy.",
    ),
    "general": PlatformCopyConstraint(
        platform_key="general",
        max_chars=5000,
        recommended_min_chars=100,
        recommended_max_chars=1000,
        max_hashtags=5,
        allow_hashtags=True,
        hook_fold_chars=None,
        formatting_guidance="Clear omnichannel draft requiring human verification before publishing.",
    ),
}


IMAGE_FORMAT_SPECS: dict[str, dict[str, Any]] = {
    AiImageFormatPreset.SQUARE_SOCIAL.value: {
        "aspect_ratio": "1:1",
        "width": 1024,
        "height": 1024,
        "platforms": ["instagram", "facebook", "linkedin"],
        "description": "Square 1:1 Social Post (1024x1024)",
    },
    AiImageFormatPreset.PORTRAIT_SOCIAL.value: {
        "aspect_ratio": "4:5",
        "width": 896,
        "height": 1120,
        "platforms": ["instagram", "pinterest", "facebook"],
        "description": "Portrait 4:5 Social Feed Image (896x1120)",
    },
    AiImageFormatPreset.LANDSCAPE_SOCIAL.value: {
        "aspect_ratio": "16:9",
        "width": 1344,
        "height": 768,
        "platforms": ["linkedin", "x", "facebook"],
        "description": "Landscape 16:9 Social & Link Share (1344x768)",
    },
    AiImageFormatPreset.STORY_REEL_COVER.value: {
        "aspect_ratio": "9:16",
        "width": 768,
        "height": 1344,
        "platforms": ["instagram", "youtube", "pinterest"],
        "description": "Vertical 9:16 Story & Reel Cover (768x1344)",
    },
    AiImageFormatPreset.YOUTUBE_THUMBNAIL.value: {
        "aspect_ratio": "16:9",
        "width": 1280,
        "height": 720,
        "platforms": ["youtube"],
        "description": "YouTube HD Thumbnail 16:9 (1280x720)",
    },
    AiImageFormatPreset.PROMOTIONAL_BANNER.value: {
        "aspect_ratio": "21:9",
        "width": 1536,
        "height": 640,
        "platforms": ["web", "google_business_profile"],
        "description": "Wide Promotional Hero Banner (1536x640)",
    },
}


SUPPORTED_ASPECT_RATIOS: dict[str, tuple[int, int]] = {
    "1:1": (1024, 1024),
    "4:5": (896, 1120),
    "2:3": (896, 1344),
    "9:16": (768, 1344),
    "16:9": (1344, 768),
    "21:9": (1536, 640),
}


def resolve_platform_constraint(platform: str | None) -> PlatformCopyConstraint:
    key = (platform or "general").strip().lower()
    if key in ("fb", "facebook_page"):
        key = "facebook"
    elif key in ("ig", "instagram_business", "instagram_professional"):
        key = "instagram"
    elif key in ("twitter", "x_profile"):
        key = "x"
    elif key in ("gbp", "google_business"):
        key = "google_business_profile"
    elif key == "whatsapp_business":
        key = "whatsapp"
    return PLATFORM_CONTENT_CONSTRAINTS.get(key, PLATFORM_CONTENT_CONSTRAINTS["general"])


def resolve_image_dimensions(
    *, format_preset: str | None, aspect_ratio: str | None
) -> tuple[str, str, int, int]:
    preset_key = (format_preset or AiImageFormatPreset.SQUARE_SOCIAL.value).strip().upper()
    if preset_key not in IMAGE_FORMAT_SPECS:
        raise BasePlatformException(
            message=f"Unsupported creative image format preset '{format_preset}'.",
            code="AI_UNSUPPORTED_IMAGE_FORMAT",
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
        )
    spec = IMAGE_FORMAT_SPECS[preset_key]
    chosen_ratio = (aspect_ratio or spec["aspect_ratio"]).strip()
    if chosen_ratio not in SUPPORTED_ASPECT_RATIOS:
        raise BasePlatformException(
            message=(
                f"Unsupported aspect ratio '{chosen_ratio}'. "
                f"Allowed ratios: {', '.join(sorted(SUPPORTED_ASPECT_RATIOS))}."
            ),
            code="AI_UNSUPPORTED_ASPECT_RATIO",
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
        )
    width, height = (
        (spec["width"], spec["height"])
        if chosen_ratio == spec["aspect_ratio"]
        else SUPPORTED_ASPECT_RATIOS[chosen_ratio]
    )
    return preset_key, chosen_ratio, width, height


def mask_api_key(raw_key: str | None) -> str | None:
    if not raw_key or not raw_key.strip():
        return None
    clean = raw_key.strip()
    if len(clean) <= 8:
        return "****"
    return f"{clean[:4]}...{clean[-4:]}"


def validate_provider_custom_base_url(url: str | None) -> str | None:
    """Rejects non-HTTPS or local/private SSRF targets on custom AI provider endpoints."""
    if not url or not url.strip():
        return None
    from app.core.ssrf import validate_external_url_sync

    clean = url.strip()
    return validate_external_url_sync(clean, require_https=True, resolve_dns=True)
