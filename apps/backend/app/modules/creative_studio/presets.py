"""
Platform Format Presets, System Design Templates (13 Categories) & Multi-Platform Adaptation Engine.
All dimensions are configurable defaults and preserve brand hierarchy & safe margins.
"""

from __future__ import annotations

import copy
import uuid
from typing import Any

from app.modules.creative_studio.models import DesignTemplateCategory

PLATFORM_FORMAT_CATALOG: tuple[dict[str, Any], ...] = (
    {
        "format_key": "INSTAGRAM_POST_SQUARE",
        "label": "Instagram Post (Square 1:1)",
        "platform": "instagram",
        "width": 1080,
        "height": 1080,
        "aspect_ratio": "1:1",
        "recommended_safe_margin_pct": 8,
    },
    {
        "format_key": "INSTAGRAM_POST_PORTRAIT",
        "label": "Instagram Post (Portrait 4:5)",
        "platform": "instagram",
        "width": 1080,
        "height": 1350,
        "aspect_ratio": "4:5",
        "recommended_safe_margin_pct": 8,
    },
    {
        "format_key": "INSTAGRAM_STORY",
        "label": "Instagram Story / Reel Cover (9:16)",
        "platform": "instagram",
        "width": 1080,
        "height": 1920,
        "aspect_ratio": "9:16",
        "recommended_safe_margin_pct": 14,
    },
    {
        "format_key": "FACEBOOK_POST",
        "label": "Facebook Feed Post (1200x630)",
        "platform": "facebook",
        "width": 1200,
        "height": 630,
        "aspect_ratio": "1.91:1",
        "recommended_safe_margin_pct": 8,
    },
    {
        "format_key": "FACEBOOK_AD_SQUARE",
        "label": "Facebook / Meta Ad (Square 1080x1080)",
        "platform": "facebook",
        "width": 1080,
        "height": 1080,
        "aspect_ratio": "1:1",
        "recommended_safe_margin_pct": 10,
    },
    {
        "format_key": "LINKEDIN_POST",
        "label": "LinkedIn Graphic Post (1200x627)",
        "platform": "linkedin",
        "width": 1200,
        "height": 627,
        "aspect_ratio": "1.91:1",
        "recommended_safe_margin_pct": 8,
    },
    {
        "format_key": "X_POST",
        "label": "X (Twitter) Post Graphic (1600x900)",
        "platform": "x",
        "width": 1600,
        "height": 900,
        "aspect_ratio": "16:9",
        "recommended_safe_margin_pct": 8,
    },
    {
        "format_key": "YOUTUBE_THUMBNAIL",
        "label": "YouTube Thumbnail (1280x720)",
        "platform": "youtube",
        "width": 1280,
        "height": 720,
        "aspect_ratio": "16:9",
        "recommended_safe_margin_pct": 10,
    },
    {
        "format_key": "PINTEREST_PIN",
        "label": "Pinterest Standard Pin (1000x1500)",
        "platform": "pinterest",
        "width": 1000,
        "height": 1500,
        "aspect_ratio": "2:3",
        "recommended_safe_margin_pct": 10,
    },
    {
        "format_key": "WEBSITE_BANNER",
        "label": "Website Hero Banner (1920x600)",
        "platform": "website",
        "width": 1920,
        "height": 600,
        "aspect_ratio": "16:5",
        "recommended_safe_margin_pct": 10,
    },
    {
        "format_key": "EMAIL_BANNER",
        "label": "Email Header Banner (600x240)",
        "platform": "email",
        "width": 600,
        "height": 240,
        "aspect_ratio": "5:2",
        "recommended_safe_margin_pct": 8,
    },
    {
        "format_key": "PROMO_CAMPAIGN_SQUARE",
        "label": "Promotional Campaign Card (1080x1080)",
        "platform": "general",
        "width": 1080,
        "height": 1080,
        "aspect_ratio": "1:1",
        "recommended_safe_margin_pct": 10,
    },
    {
        "format_key": "BUSINESS_ANNOUNCEMENT",
        "label": "Business Announcement (1200x900)",
        "platform": "general",
        "width": 1200,
        "height": 900,
        "aspect_ratio": "4:3",
        "recommended_safe_margin_pct": 8,
    },
)

FORMAT_BY_KEY: dict[str, dict[str, Any]] = {
    item["format_key"]: item for item in PLATFORM_FORMAT_CATALOG
}


def build_default_canvas(
    *,
    width: int = 1080,
    height: int = 1080,
    headline: str = "Headline Copy",
    subheadline: str = "Supporting brand message tailored for your audience.",
    cta_text: str = "Learn More",
    primary_color: str = "#1E293B",
    accent_color: str = "#0F766E",
    surface_color: str = "#F8FAFC",
    text_color: str = "#0F172A",
    font_family: str = "Inter, sans-serif",
    safe_margin_pct: int = 8,
    include_logo_slot: bool = True,
    logo_url: str | None = None,
) -> dict[str, Any]:
    """Builds a structured, editable canvas document using customer-provided palette (never SocionAI defaults)."""
    mx = max(24, int(width * safe_margin_pct / 100))
    my = max(24, int(height * safe_margin_pct / 100))
    inner_w = max(120, width - mx * 2)
    inner_h = max(120, height - my * 2)

    elements: list[dict[str, Any]] = [
        {
            "id": f"el_{uuid.uuid4().hex[:8]}",
            "type": "shape",
            "name": "Accent Header Bar",
            "x": mx,
            "y": my,
            "width": max(80, int(inner_w * 0.18)),
            "height": max(8, int(height * 0.012)),
            "fill_color": accent_color,
            "border_radius": 4,
            "opacity": 1.0,
            "z_index": 1,
            "visible": True,
            "locked": False,
        },
        {
            "id": f"el_{uuid.uuid4().hex[:8]}",
            "type": "headline",
            "name": "Primary Headline",
            "text": headline,
            "x": mx,
            "y": my + max(28, int(inner_h * 0.12)),
            "width": inner_w,
            "height": max(64, int(inner_h * 0.24)),
            "font_family": font_family,
            "font_size": max(24, min(68, int(min(width, height) * 0.055))),
            "font_weight": "700",
            "text_align": "left",
            "color": text_color,
            "opacity": 1.0,
            "z_index": 3,
            "visible": True,
            "locked": False,
        },
        {
            "id": f"el_{uuid.uuid4().hex[:8]}",
            "type": "text",
            "name": "Supporting Body Copy",
            "text": subheadline,
            "x": mx,
            "y": my + max(110, int(inner_h * 0.42)),
            "width": inner_w,
            "height": max(48, int(inner_h * 0.2)),
            "font_family": font_family,
            "font_size": max(16, min(32, int(min(width, height) * 0.028))),
            "font_weight": "400",
            "text_align": "left",
            "color": primary_color,
            "opacity": 0.92,
            "z_index": 4,
            "visible": True,
            "locked": False,
        },
        {
            "id": f"el_{uuid.uuid4().hex[:8]}",
            "type": "shape",
            "name": "CTA Button Pill",
            "x": mx,
            "y": height - my - max(52, int(height * 0.075)),
            "width": max(160, min(340, int(inner_w * 0.34))),
            "height": max(44, int(height * 0.065)),
            "fill_color": accent_color,
            "border_radius": 8,
            "opacity": 1.0,
            "z_index": 5,
            "visible": True,
            "locked": False,
        },
        {
            "id": f"el_{uuid.uuid4().hex[:8]}",
            "type": "cta",
            "name": "CTA Label",
            "text": cta_text,
            "x": mx + 12,
            "y": height - my - max(42, int(height * 0.062)),
            "width": max(136, min(316, int(inner_w * 0.34) - 24)),
            "height": 34,
            "font_family": font_family,
            "font_size": max(14, min(24, int(min(width, height) * 0.022))),
            "font_weight": "700",
            "text_align": "center",
            "color": "#FFFFFF",
            "opacity": 1.0,
            "z_index": 6,
            "visible": True,
            "locked": False,
        },
    ]
    if include_logo_slot:
        logo_w = max(84, min(180, int(width * 0.14)))
        logo_h = max(42, min(90, int(height * 0.07)))
        elements.append(
            {
                "id": f"el_{uuid.uuid4().hex[:8]}",
                "type": "logo",
                "name": "Customer Brand Logo",
                "label": "Brand Logo",
                "asset_url": logo_url,
                "x": width - mx - logo_w,
                "y": my,
                "width": logo_w,
                "height": logo_h,
                "placeholder_color": "#E2E8F0",
                "opacity": 1.0,
                "z_index": 7,
                "visible": True,
                "locked": False,
            }
        )

    return {
        "schema_version": 1,
        "width": width,
        "height": height,
        "background": {"type": "solid", "color": surface_color, "image_url": None},
        "grid": {"enabled": True, "size": 20, "snap": True},
        "safe_margins": {"top": my, "right": mx, "bottom": my, "left": mx},
        "elements": elements,
    }


def _sys_tpl_spec(
    key: str,
    name: str,
    cat: DesignTemplateCategory,
    platform: str,
    fmt: str,
    w: int,
    h: int,
    ratio: str,
    headline: str,
    sub: str,
    cta: str,
    primary: str,
    accent: str,
    surface: str,
) -> dict[str, Any]:
    return {
        "template_key": key,
        "name": name,
        "description": f"Built-in starter layout for {name}. Customize colors, typography, imagery, and logos using your brand profile.",
        "category": cat.value,
        "target_platform": platform,
        "format_preset": fmt,
        "width": w,
        "height": h,
        "aspect_ratio": ratio,
        "tags_json": [cat.value.lower(), platform, ratio],
        "design_json": build_default_canvas(
            width=w,
            height=h,
            headline=headline,
            subheadline=sub,
            cta_text=cta,
            primary_color=primary,
            accent_color=accent,
            surface_color=surface,
        ),
    }


DEFAULT_SYSTEM_TEMPLATES: tuple[dict[str, Any], ...] = (
    _sys_tpl_spec(
        "sys_social_post_modern",
        "Modern Social Spotlight (1:1)",
        DesignTemplateCategory.SOCIAL_POST,
        "instagram",
        "INSTAGRAM_POST_SQUARE",
        1080,
        1080,
        "1:1",
        "Elevate Your Everyday Routine",
        "Clean editorial layout built for high-clarity social storytelling.",
        "Explore Now",
        "#1E293B",
        "#2563EB",
        "#F8FAFC",
    ),
    _sys_tpl_spec(
        "sys_story_vertical",
        "Vertical Story Promo (9:16)",
        DesignTemplateCategory.STORY,
        "instagram",
        "INSTAGRAM_STORY",
        1080,
        1920,
        "9:16",
        "Limited Time Feature Drop",
        "Swipe or tap below to see the full collection.",
        "Shop Collection",
        "#0F172A",
        "#0D9488",
        "#F0FDFA",
    ),
    _sys_tpl_spec(
        "sys_reels_cover",
        "Reels Cover Title Card (9:16)",
        DesignTemplateCategory.REELS_COVER,
        "instagram",
        "INSTAGRAM_STORY",
        1080,
        1920,
        "9:16",
        "3 Steps To Better Results",
        "Centered safe-zone typography optimized for Reels feed grids.",
        "Watch Reel",
        "#1E1B4B",
        "#4F46E5",
        "#EEF2FF",
    ),
    _sys_tpl_spec(
        "sys_youtube_thumb",
        "High-Contrast YouTube Thumbnail",
        DesignTemplateCategory.YOUTUBE_THUMBNAIL,
        "youtube",
        "YOUTUBE_THUMBNAIL",
        1280,
        720,
        "16:9",
        "HOW IT ACTUALLY WORKS",
        "Bold readability with safe margin spacing for video duration badge.",
        "Watch Full Guide",
        "#0F172A",
        "#DC2626",
        "#FFFFFF",
    ),
    _sys_tpl_spec(
        "sys_linkedin_insight",
        "LinkedIn Executive Insight Card",
        DesignTemplateCategory.LINKEDIN_GRAPHIC,
        "linkedin",
        "LINKEDIN_POST",
        1200,
        627,
        "1.91:1",
        "2026 Industry Benchmark Report",
        "Data-driven perspective tailored for B2B decision makers.",
        "Read Summary",
        "#0F172A",
        "#0284C7",
        "#F8FAFC",
    ),
    _sys_tpl_spec(
        "sys_promo_banner",
        "Seasonal Promotional Banner",
        DesignTemplateCategory.PROMOTIONAL_BANNER,
        "facebook",
        "FACEBOOK_POST",
        1200,
        630,
        "1.91:1",
        "Seasonal Launch Event",
        "Discover curated solutions crafted for this season.",
        "Claim Offer",
        "#1E293B",
        "#D97706",
        "#FFFBEB",
    ),
    _sys_tpl_spec(
        "sys_product_ad",
        "Product Showcase Ad (1:1)",
        DesignTemplateCategory.PRODUCT_AD,
        "facebook",
        "FACEBOOK_AD_SQUARE",
        1080,
        1080,
        "1:1",
        "Signature Product Showcase",
        "Highlight core product benefits with crisp contrast and logo lockup.",
        "View Details",
        "#18181B",
        "#059669",
        "#F4F4F5",
    ),
    _sys_tpl_spec(
        "sys_event_announce",
        "Event & Webinar Announcement",
        DesignTemplateCategory.EVENT_ANNOUNCEMENT,
        "linkedin",
        "LINKEDIN_POST",
        1200,
        627,
        "1.91:1",
        "Live Workshop & Q&A Session",
        "Reserve your seat for an interactive session with our specialists.",
        "Register Free",
        "#1E293B",
        "#7C3AED",
        "#F5F3FF",
    ),
    _sys_tpl_spec(
        "sys_festival_creative",
        "Warm Celebration & Festival Card",
        DesignTemplateCategory.FESTIVAL_CREATIVE,
        "instagram",
        "INSTAGRAM_POST_PORTRAIT",
        1080,
        1350,
        "4:5",
        "Warm Wishes From Our Team",
        "Celebrating milestones and community moments together.",
        "Celebrate With Us",
        "#3F2E21",
        "#EA580C",
        "#FFF7ED",
    ),
    _sys_tpl_spec(
        "sys_offer_discount",
        "Clearance & Offer Graphic",
        DesignTemplateCategory.OFFER_DISCOUNT,
        "instagram",
        "INSTAGRAM_POST_SQUARE",
        1080,
        1080,
        "1:1",
        "Exclusive Customer Savings",
        "Verified terms apply. Present offer code during checkout.",
        "Redeem Offer",
        "#111827",
        "#E11D48",
        "#FFF1F2",
    ),
    _sys_tpl_spec(
        "sys_biz_announcement",
        "Official Business Announcement",
        DesignTemplateCategory.BUSINESS_ANNOUNCEMENT,
        "general",
        "BUSINESS_ANNOUNCEMENT",
        1200,
        900,
        "4:3",
        "Important Branch Update",
        "Updated operating schedule and expanded service availability.",
        "Read Notice",
        "#0F172A",
        "#0369A1",
        "#F0F9FF",
    ),
    _sys_tpl_spec(
        "sys_website_banner",
        "Wide Website Hero Banner",
        DesignTemplateCategory.WEBSITE_BANNER,
        "website",
        "WEBSITE_BANNER",
        1920,
        600,
        "16:5",
        "Transform Your Workflow Today",
        "Purpose-built solutions trusted by growing teams.",
        "Get Started",
        "#0F172A",
        "#2563EB",
        "#F8FAFC",
    ),
    _sys_tpl_spec(
        "sys_email_graphic",
        "Email Newsletter Header",
        DesignTemplateCategory.EMAIL_GRAPHIC,
        "email",
        "EMAIL_BANNER",
        600,
        240,
        "5:2",
        "Monthly Customer Digest",
        "Product highlights, tips, and upcoming announcements.",
        "Read More",
        "#1E293B",
        "#0F766E",
        "#F8FAFC",
    ),
)


def adapt_canvas_to_format(
    source_canvas: dict[str, Any],
    *,
    target_width: int,
    target_height: int,
    target_platform: str,
) -> tuple[dict[str, Any], bool, list[str]]:
    """
    Adapts a structured creative canvas into target platform dimensions.
    Preserves logo, headlines, imagery, and safe margins; detects significant aspect-ratio
    shifts and marks `needs_manual_review=True` so users inspect before approval/publishing.
    """
    src_w = max(1, int(source_canvas.get("width") or 1080))
    src_h = max(1, int(source_canvas.get("height") or 1080))
    src_ratio = src_w / src_h
    tgt_ratio = target_width / max(1, target_height)
    ratio_shift = abs(tgt_ratio - src_ratio) / max(0.01, src_ratio)

    adapted = copy.deepcopy(source_canvas)
    adapted["width"] = target_width
    adapted["height"] = target_height
    safe_margin_x = max(20, int(target_width * 0.08))
    safe_margin_y = max(
        20, int(target_height * (0.14 if target_height > target_width * 1.4 else 0.08))
    )
    adapted["safe_margins"] = {
        "top": safe_margin_y,
        "right": safe_margin_x,
        "bottom": safe_margin_y,
        "left": safe_margin_x,
    }

    sx = target_width / src_w
    sy = target_height / src_h
    uniform_scale = min(sx, sy)

    warnings: list[str] = []
    if ratio_shift > 0.25:
        warnings.append(
            f"Aspect ratio changed significantly ({src_w}x{src_h} -> {target_width}x{target_height} for {target_platform}). Manual layout review required."
        )

    new_elements: list[dict[str, Any]] = []
    for raw_el in adapted.get("elements") or []:
        el = copy.deepcopy(raw_el)
        etype = str(el.get("type") or "").lower()
        nx = int(round(float(el.get("x", 0)) * sx))
        ny = int(round(float(el.get("y", 0)) * sy))
        nw = max(24, int(round(float(el.get("width", 100)) * sx)))
        nh = max(20, int(round(float(el.get("height", 40)) * sy)))

        if etype in ("logo", "image"):
            # Preserve aspect ratio of logos/images rather than stretching
            orig_ew = max(1.0, float(raw_el.get("width", 100)))
            orig_eh = max(1.0, float(raw_el.get("height", 100)))
            nw = max(32, int(round(orig_ew * uniform_scale)))
            nh = max(24, int(round(orig_eh * uniform_scale)))
        if etype in ("text", "headline", "cta") and el.get("font_size") is not None:
            el["font_size"] = max(12, int(round(float(el["font_size"]) * uniform_scale)))

        # Clamp inside safe canvas bounds
        if nx + nw > target_width - safe_margin_x:
            nw = max(24, target_width - safe_margin_x - max(safe_margin_x, nx))
        if nx < safe_margin_x and etype != "overlay":
            nx = safe_margin_x
        if ny < safe_margin_y and etype != "overlay":
            ny = safe_margin_y
        if ny + nh > target_height - safe_margin_y and etype != "overlay":
            ny = max(safe_margin_y, target_height - safe_margin_y - nh)

        el["x"] = nx
        el["y"] = ny
        el["width"] = nw
        el["height"] = nh
        new_elements.append(el)

    adapted["elements"] = new_elements
    needs_review = len(warnings) > 0 or len(new_elements) > 0
    if not warnings:
        warnings.append("Auto-adapted layout requires visual inspection before marking approved.")
    return adapted, needs_review, warnings
