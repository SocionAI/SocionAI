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
