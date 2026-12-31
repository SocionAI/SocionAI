"""Tests for branding public bootstrap headers, audit logging, and portal scope isolation."""

from __future__ import annotations

import uuid
from datetime import datetime, timezone
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest
from fastapi import Response

from app.modules.branding import router as branding_router
from app.modules.branding.schemas import BrandConfigUpdateDTO, PublicBootstrapDTO
from app.modules.cms import newsletter_router
from app.modules.cms.newsletter_schemas import NewsletterAdminSubscriberTarget


@pytest.mark.asyncio
async def test_public_bootstrap_sets_no_cache_and_brand_version_headers(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    dto = PublicBootstrapDTO(
        product_name="SocionAI",
        short_name="Socion",
        tagline="Tagline",
        description="Desc",
        logo_light_url=None,
        logo_dark_url=None,
        favicon_url=None,
        app_icon_url=None,
        login_banner_url=None,
        support_email="support@example.com",
        palette_tokens={},
        typography_tokens={},
        component_styles={},
        navigation_schema={"footer": {"partner": {"newsletter_enabled": False}}},
        custom_css=None,
        is_white_labeled=False,
        brand_version=7,
    )
    monkeypatch.setattr(
        branding_router.service, "get_public_bootstrap", AsyncMock(return_value=dto)
    )
    response = Response()
    envelope = await branding_router.public_bootstrap(response=response, db=SimpleNamespace())

    assert envelope.success is True
    assert envelope.data.brand_version == 7
    assert "no-cache" in response.headers["cache-control"]
    assert response.headers["x-socionai-brand-version"] == "7"


@pytest.mark.asyncio
async def test_branding_publish_and_rollback_emit_audit_events(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    admin_id = uuid.uuid4()
    admin = SimpleNamespace(id=admin_id, is_platform_admin=True)
    record_event = AsyncMock()
    monkeypatch.setattr(branding_router, "record_security_event", record_event)
    monkeypatch.setattr(
        branding_router,
        "get_settings",
        lambda: SimpleNamespace(ENVIRONMENT="dev"),
    )

    fake_brand = SimpleNamespace(
        id=uuid.uuid4(),
        version=3,
        status="PUBLISHED",
        product_name="SocionAI",
        short_name="Socion",
        tagline="Tagline",
        description="Desc",
        logo_light_url=None,
        logo_dark_url=None,
        favicon_url=None,
        app_icon_url=None,
        login_banner_url=None,
        support_email="support@example.com",
        palette_tokens={},
        typography_tokens={},
        component_styles={},
        navigation_schema={"footer": {"customer": {"newsletter_enabled": True}}},
        third_party_licenses=[],
        custom_css=None,
        published_at=None,
        created_at=datetime.now(timezone.utc),
        updated_at=datetime.now(timezone.utc),
        change_summary="Published footer",
    )
    monkeypatch.setattr(
        branding_router.service, "update_draft", AsyncMock(return_value=fake_brand)
    )
    monkeypatch.setattr(
        branding_router.service, "publish_draft", AsyncMock(return_value=fake_brand)
    )
    monkeypatch.setattr(
        branding_router.service,
        "rollback_to_version",
        AsyncMock(return_value=fake_brand),
    )

    await branding_router.update_brand_draft(
        BrandConfigUpdateDTO(
            navigation_schema={"footer": {"customer": {"newsletter_enabled": True}}}
        ),
        admin,
        SimpleNamespace(),
    )
    await branding_router.publish_brand_draft(admin, SimpleNamespace())
    await branding_router.rollback_brand_version(2, admin, SimpleNamespace())

    event_types = [call.kwargs["event_type"] for call in record_event.await_args_list]
    assert event_types == [
        "BRANDING_DRAFT_UPDATED",
        "BRANDING_PUBLISHED",
        "BRANDING_ROLLBACK",
    ]
    assert record_event.await_args_list[0].kwargs["details_json"]["footer_scopes"] == [
        "customer"
    ]


@pytest.mark.asyncio
async def test_newsletter_admin_actions_emit_audit_events(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    admin = SimpleNamespace(id=uuid.uuid4(), is_platform_admin=True)
    record_event = AsyncMock()
    monkeypatch.setattr(newsletter_router, "record_security_event", record_event)
    monkeypatch.setattr(
        newsletter_router,
        "get_settings",
        lambda: SimpleNamespace(ENVIRONMENT="dev"),
    )
    monkeypatch.setattr(
        newsletter_router.newsletter_service,
        "admin_unsubscribe_subscriber",
        AsyncMock(
            return_value=SimpleNamespace(
                portal_scope="partner",
                email="p@example.com",
                affected=True,
                action="unsubscribed",
            )
        ),
    )
    monkeypatch.setattr(
        newsletter_router.newsletter_service,
        "admin_delete_subscriber",
        AsyncMock(
            return_value=SimpleNamespace(
                portal_scope="partner",
                email="p@example.com",
                affected=True,
                action="deleted",
            )
        ),
    )
    monkeypatch.setattr(
        newsletter_router.newsletter_service,
        "export_subscribers_csv",
        AsyncMock(return_value="portal_scope,email\npartner,p@example.com\n"),
    )

    await newsletter_router.admin_unsubscribe_newsletter_subscriber(
        admin,
        NewsletterAdminSubscriberTarget(portal_scope="partner", email="p@example.com"),
        SimpleNamespace(),
    )
    await newsletter_router.admin_delete_newsletter_subscriber(
        admin,
        portal_scope="partner",
        email="p@example.com",
        db=SimpleNamespace(),
    )
    await newsletter_router.export_newsletter_subscribers(
        admin,
        portal_scope="partner",
        db=SimpleNamespace(),
    )

    event_types = [call.kwargs["event_type"] for call in record_event.await_args_list]
    assert event_types == [
        "NEWSLETTER_ADMIN_UNSUBSCRIBE",
        "NEWSLETTER_ADMIN_DELETE",
        "NEWSLETTER_ADMIN_EXPORT",
    ]


def test_branding_footer_portal_scopes_remain_independent() -> None:
    dto = BrandConfigUpdateDTO(
        navigation_schema={
            "footer": {
                "customer": {"newsletter_enabled": False},
                "partner": {"newsletter_enabled": True, "brand_title": "Partner Net"},
                "admin": {"newsletter_enabled": True, "brand_title": "Admin Ops"},
            }
        }
    )
    footer = dto.navigation_schema["footer"]
    assert footer["customer"]["newsletter_enabled"] is False
    assert footer["partner"]["newsletter_enabled"] is True
    assert footer["admin"]["brand_title"] == "Admin Ops"
