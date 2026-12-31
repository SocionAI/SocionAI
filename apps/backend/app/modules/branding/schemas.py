"""Pydantic v2 schemas & default SocionAI brand tokens."""

from __future__ import annotations

import re
import uuid
from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, Field, field_validator

DEFAULT_PALETTE_TOKENS: dict[str, str] = {
    "primary": "#0F766E",
    "primary_dark": "#0D9488",
    "secondary": "#0F172A",
    "accent": "#2DD4BF",
    "canvas_light": "#F8FAFC",
    "canvas_dark": "#090D16",
    "surface_light": "#FFFFFF",
    "surface_dark": "#111827",
    "success": "#10B981",
    "warning": "#F59E0B",
    "danger": "#EF4444",
}

DEFAULT_TYPOGRAPHY_TOKENS: dict[str, str] = {
    "heading_font": "Plus Jakarta Sans",
    "body_font": "Inter",
    "mono_font": "JetBrains Mono",
    "base_size_px": "16",
}

DEFAULT_COMPONENT_STYLES: dict[str, Any] = {
    "button_radius": "8px",
    "card_radius": "12px",
    "sidebar_style": "slate-navy",
    "default_theme": "system",
    "header_sticky": True,
    "show_footer": True,
}

DEFAULT_THIRD_PARTY_LICENSES: list[dict[str, str]] = [
    {"name": "Next.js", "license": "MIT", "owner": "Vercel, Inc."},
    {"name": "React", "license": "MIT", "owner": "Meta Platforms, Inc."},
    {"name": "lucide-react", "license": "ISC", "owner": "Lucide Contributors"},
    {
        "name": "Plus Jakarta Sans / Inter / JetBrains Mono",
        "license": "SIL OFL 1.1",
        "owner": "Google Fonts",
    },
    {"name": "FastAPI / Pydantic", "license": "MIT", "owner": "Tiangolo / Pydantic"},
    {"name": "SQLAlchemy", "license": "MIT", "owner": "SQLAlchemy Authors"},
]

_UNSAFE_CSS_RE = re.compile(
    r"(javascript:|expression\s*\(|@import\b|behavior\s*:|-moz-binding)",
    re.IGNORECASE,
)


def sanitize_custom_css(css: str | None) -> str | None:
    if css is None:
        return None
    cleaned = css.strip()
    if not cleaned:
        return None
    if _UNSAFE_CSS_RE.search(cleaned):
        raise ValueError(
            "Custom CSS contains disallowed directives (@import, expression, javascript:)."
        )
    return cleaned[:16384]


_SAFE_INTERNAL_RE = re.compile(r"^/(?!/)[^\s]*$")


def _is_safe_footer_href(value: str) -> bool:
    cleaned = value.strip()
    if not cleaned:
        return False
    if _SAFE_INTERNAL_RE.match(cleaned):
        return True
    lower = cleaned.lower()
    if lower.startswith("https://") or lower.startswith("http://"):
        return not any(ch.isspace() for ch in cleaned)
    return False


def validate_navigation_schema(value: dict[str, Any]) -> dict[str, Any]:
    """Validate optional footer configuration embedded in navigation_schema."""
    if not isinstance(value, dict):
        raise ValueError("navigation_schema must be an object.")
    footer = value.get("footer")
    if footer is None:
        return value
    if not isinstance(footer, dict):
        raise ValueError("navigation_schema.footer must be an object.")

    allowed_portals = {"customer", "partner", "admin"}
    for portal_key, portal_cfg in footer.items():
        if portal_key not in allowed_portals:
            raise ValueError(
                f"Unsupported footer portal key '{portal_key}'. Allowed: customer, partner, admin."
            )
        if not isinstance(portal_cfg, dict):
            raise ValueError(f"footer.{portal_key} must be an object.")

        for list_key in ("social_links", "legal_links"):
            raw_list = portal_cfg.get(list_key)
            if raw_list is None:
                continue
            if not isinstance(raw_list, list) or len(raw_list) > 30:
                raise ValueError(f"footer.{portal_key}.{list_key} must be a list of <= 30 items.")
            for idx, item in enumerate(raw_list):
                if not isinstance(item, dict):
                    raise ValueError(f"footer.{portal_key}.{list_key}[{idx}] must be an object.")
                label = item.get("label")
                href = item.get("href")
                if not isinstance(label, str) or not label.strip() or len(label) > 120:
                    raise ValueError(
                        f"footer.{portal_key}.{list_key}[{idx}].label must be 1..120 characters."
                    )
                if not isinstance(href, str) or not _is_safe_footer_href(href):
                    raise ValueError(
                        f"footer.{portal_key}.{list_key}[{idx}].href must be http(s):// or a relative /path."
                    )
                if list_key == "social_links" and href.strip().startswith("/"):
                    raise ValueError(
                        f"footer.{portal_key}.social_links[{idx}].href must use http:// or https://."
                    )

        groups = portal_cfg.get("groups")
        if groups is not None:
            if not isinstance(groups, list) or len(groups) > 12:
                raise ValueError(f"footer.{portal_key}.groups must be a list of <= 12 sections.")
            for g_idx, group in enumerate(groups):
                if not isinstance(group, dict):
                    raise ValueError(f"footer.{portal_key}.groups[{g_idx}] must be an object.")
                title = group.get("title")
                if not isinstance(title, str) or not title.strip() or len(title) > 80:
                    raise ValueError(
                        f"footer.{portal_key}.groups[{g_idx}].title must be 1..80 characters."
                    )
                links = group.get("links", [])
                if not isinstance(links, list) or len(links) > 25:
                    raise ValueError(
                        f"footer.{portal_key}.groups[{g_idx}].links must be a list of <= 25 items."
                    )
                for l_idx, link in enumerate(links):
                    if not isinstance(link, dict):
                        raise ValueError(
                            f"footer.{portal_key}.groups[{g_idx}].links[{l_idx}] must be an object."
                        )
                    lbl = link.get("label")
                    href = link.get("href")
                    if not isinstance(lbl, str) or not lbl.strip() or len(lbl) > 100:
                        raise ValueError(
                            f"footer.{portal_key}.groups[{g_idx}].links[{l_idx}].label is required."
                        )
                    if not isinstance(href, str) or not _is_safe_footer_href(href):
                        raise ValueError(
                            f"footer.{portal_key}.groups[{g_idx}].links[{l_idx}].href must be http(s):// or /path."
                        )

        contact = portal_cfg.get("contact")
        if contact is not None:
            if not isinstance(contact, dict):
                raise ValueError(f"footer.{portal_key}.contact must be an object.")
            email = contact.get("email")
            if email is not None and email != "":
                if not isinstance(email, str) or not re.match(r"^[^\s@]+@[^\s@]+\.[^\s@]+$", email):
                    raise ValueError(f"footer.{portal_key}.contact.email is invalid.")

        newsletter = portal_cfg.get("newsletter")
        if newsletter is not None and not isinstance(newsletter, dict):
            raise ValueError(f"footer.{portal_key}.newsletter must be an object.")

    return value


class BrandConfigUpdateDTO(BaseModel):
    product_name: str = Field(default="SocionAI", min_length=2, max_length=120)
    short_name: str = Field(default="Socion", min_length=2, max_length=60)
    tagline: str = Field(
        default="Enterprise Agentic AI for Social Marketing & Revenue Growth",
        max_length=255,
    )
    description: str = Field(default="", max_length=2000)
    logo_light_url: str | None = Field(default=None, max_length=500)
    logo_dark_url: str | None = Field(default=None, max_length=500)
    favicon_url: str | None = Field(default=None, max_length=500)
    app_icon_url: str | None = Field(default=None, max_length=500)
    login_banner_url: str | None = Field(default=None, max_length=500)
    support_email: str = Field(default="support@socionai.example.com", max_length=180)
    palette_tokens: dict[str, str] = Field(default_factory=lambda: dict(DEFAULT_PALETTE_TOKENS))
    typography_tokens: dict[str, str] = Field(
        default_factory=lambda: dict(DEFAULT_TYPOGRAPHY_TOKENS)
    )
    component_styles: dict[str, Any] = Field(default_factory=lambda: dict(DEFAULT_COMPONENT_STYLES))
    navigation_schema: dict[str, Any] = Field(default_factory=dict)
    third_party_licenses: list[dict[str, str]] = Field(
        default_factory=lambda: list(DEFAULT_THIRD_PARTY_LICENSES)
    )
    custom_css: str | None = None
    change_summary: str | None = Field(default=None, max_length=500)

    @field_validator("custom_css")
    @classmethod
    def _validate_css(cls, v: str | None) -> str | None:
        return sanitize_custom_css(v)

    @field_validator("navigation_schema")
    @classmethod
    def _validate_navigation(cls, v: dict[str, Any]) -> dict[str, Any]:
        return validate_navigation_schema(v)


class PlatformBrandConfigDTO(BaseModel):
    id: uuid.UUID
    version: int
    status: Literal["DRAFT", "PUBLISHED", "ARCHIVED"] | str
    product_name: str
    short_name: str
    tagline: str
    description: str
    logo_light_url: str | None
    logo_dark_url: str | None
    favicon_url: str | None
    app_icon_url: str | None
    login_banner_url: str | None
    support_email: str
    palette_tokens: dict[str, Any]
    typography_tokens: dict[str, Any]
    component_styles: dict[str, Any]
    navigation_schema: dict[str, Any]
    third_party_licenses: list[dict[str, Any]]
    custom_css: str | None
    published_at: datetime | None
    change_summary: str | None
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class TenantBrandOverrideDTO(BaseModel):
    is_enabled: bool = False
    custom_domain: str | None = Field(default=None, max_length=255)
    domain_verified: bool = False
    product_name: str | None = Field(default=None, max_length=120)
    short_name: str | None = Field(default=None, max_length=60)
    tagline: str | None = Field(default=None, max_length=255)
    logo_light_url: str | None = Field(default=None, max_length=500)
    logo_dark_url: str | None = Field(default=None, max_length=500)
    favicon_url: str | None = Field(default=None, max_length=500)
    palette_tokens: dict[str, str] = Field(default_factory=dict)
    typography_tokens: dict[str, str] = Field(default_factory=dict)
    navigation_overrides: dict[str, Any] = Field(default_factory=dict)


class PublicBootstrapDTO(BaseModel):
    product_name: str
    short_name: str
    tagline: str
    description: str
    logo_light_url: str | None
    logo_dark_url: str | None
    favicon_url: str | None
    app_icon_url: str | None
    login_banner_url: str | None
    support_email: str
    palette_tokens: dict[str, Any]
    typography_tokens: dict[str, Any]
    component_styles: dict[str, Any]
    navigation_schema: dict[str, Any]
    custom_css: str | None
    is_white_labeled: bool = False
    resolved_tenant_id: uuid.UUID | None = None
    brand_version: int = 1
