"""Unit tests for SocionAI Phase 1-3 modules (Branding, CMS, Service Registry, Telephony)."""

from __future__ import annotations

import pytest

from app.modules.branding.schemas import BrandConfigUpdateDTO, sanitize_custom_css
from app.modules.branding.service_registry import DEFAULT_SERVICE_CATALOG
from app.modules.cms.service import DEFAULT_CMS_SLUGS
from app.modules.telephony.router import mask_phone


def test_brand_css_sanitizer_blocks_unsafe_directives() -> None:
    assert sanitize_custom_css(":root { --socion-primary: #4F46E5; }") is not None
    with pytest.raises(ValueError):
        sanitize_custom_css("body { background: url(javascript:alert(1)); }")
    with pytest.raises(ValueError):
        sanitize_custom_css("@import url('https://evil.example.com/x.css');")


def test_brand_dto_defaults_to_socionai() -> None:
    dto = BrandConfigUpdateDTO()
    assert dto.product_name == "SocionAI"
    assert dto.short_name == "Socion"
    assert "Social Marketing" in dto.tagline


def test_cms_default_slugs_cover_all_required_pages() -> None:
    required = {
        "landing",
        "pricing",
        "features",
        "faq",
        "contact",
        "terms",
        "privacy",
        "cookies",
        "onboarding",
        "maintenance",
        "announcements",
    }
    assert required.issubset(set(DEFAULT_CMS_SLUGS.keys()))


def test_service_registry_has_pluggable_categories() -> None:
    categories = {item["category"] for item in DEFAULT_SERVICE_CATALOG}
    assert {"telephony", "ai", "payment", "messaging"}.issubset(categories)


def test_telephony_phone_masking() -> None:
    assert mask_phone("+919876543210") == "XXXXXXXX3210"
    assert mask_phone("123") == "XXXX"
