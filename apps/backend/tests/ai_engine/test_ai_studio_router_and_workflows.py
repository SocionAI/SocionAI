"""
Comprehensive Tests for AI Creative Studio Routers, RBAC Permission Enforcement,
Custom Endpoint SSRF Validators, Operation Modes & Prompt Rendering Helpers (Prompt 27).
"""

from __future__ import annotations

import uuid
from types import SimpleNamespace
from unittest.mock import AsyncMock

import httpx
import pytest
from httpx import ASGITransport

from app.core.exceptions import BasePlatformException
from app.main import app
from app.modules.ai_engine import router as ai_router
from app.modules.ai_engine import service as ai_service
from app.modules.ai_engine import validators as ai_validators
from app.modules.tenancy.models import MemberRole
from tests.tenancy_helpers import (
    create_mock_db_session,
    create_mock_organization,
    create_mock_user,
    fastapi_dependency_overrides,
)


def test_ai_validators_constraints_dimensions_masking_and_ssrf(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    fb = ai_validators.resolve_platform_constraint("facebook_page")
    ig = ai_validators.resolve_platform_constraint("ig")
    x_cfg = ai_validators.resolve_platform_constraint("twitter")
    unknown = ai_validators.resolve_platform_constraint("custom_channel")
    assert fb.platform_key == "facebook"
    assert ig.platform_key == "instagram"
    assert x_cfg.platform_key == "x"
    assert unknown.platform_key == "general"

    preset, ratio, w, h = ai_validators.resolve_image_dimensions(
        format_preset="SQUARE_SOCIAL", aspect_ratio=None
    )
    assert preset == "SQUARE_SOCIAL"
    assert w > 0 and h > 0 and ":" in ratio

    with pytest.raises(BasePlatformException) as bad_fmt:
        ai_validators.resolve_image_dimensions(format_preset="HOLOGRAM_9D", aspect_ratio=None)
    assert bad_fmt.value.status_code == 422

    with pytest.raises(BasePlatformException) as bad_ratio:
        ai_validators.resolve_image_dimensions(format_preset="SQUARE_SOCIAL", aspect_ratio="99:1")
    assert bad_ratio.value.status_code == 422

    assert ai_validators.mask_api_key(None) is None
    assert ai_validators.mask_api_key("short") == "****"
    assert ai_validators.mask_api_key("sk-test-1234567890") == "sk-t...7890"

    assert ai_validators.validate_provider_custom_base_url("   ") is None
    with pytest.raises(BasePlatformException):
        ai_validators.validate_provider_custom_base_url("http://127.0.0.1:8080/v1")

    monkeypatch.setattr(
        "app.core.ssrf.validate_external_url_sync",
        lambda url, **_kwargs: url,
    )
    assert (
        ai_validators.validate_provider_custom_base_url("https://api.custom-ai.example.com/v1")
        == "https://api.custom-ai.example.com/v1"
    )


def test_ai_service_operation_modes_and_template_helpers() -> None:
    assert ai_service._slugify("Q4 Campaign! Launch 2026") == "q4-campaign-launch-2026"
    rendered = ai_service._render_safe_template(
        "Write about {{topic}} in {{tone}} tone for {{missing_var}}.",
        {"topic": "Zero-Trust Cloud", "tone": "Executive"},
    )
    assert "Zero-Trust Cloud" in rendered
    assert "Executive" in rendered

    mode = ai_service._determine_operation_mode("VIDEO_SCRIPT", "VIDEO")
    assert isinstance(mode, str) and len(mode) > 0
    directives, prompt_txt = ai_service._build_platform_prompt_block(
        brand_ctx=SimpleNamespace(target_audience="SaaS Teams"),  # type: ignore[arg-type]
        platform="linkedin",
        content_type="SOCIAL_POST",
        topic="AI Governance",
        cta="Learn More",
        seo_keywords=["ai"],
        language="en",
        tone="Executive",
        variant_idx=1,
        total_variants=2,
        duration_seconds=None,
        additional_instructions=None,
        user_tpl=None,
        variables={},
    )
    assert "linkedin" in directives.lower()
    assert "AI Governance" in prompt_txt


@pytest.mark.asyncio
async def test_ai_router_auth_rbac_and_admin_overview_endpoints(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    app.dependency_overrides.clear()
    async with httpx.AsyncClient(
        transport=ASGITransport(app=app), base_url="http://testserver"
    ) as anon:
        for path in [
            "/api/v1/ai/providers",
            "/api/v1/ai/admin/overview",
            "/api/v1/ai/usage",
            "/api/v1/ai/audit-logs",
        ]:
            resp = await anon.get(path)
            assert resp.status_code == 401

    viewer = create_mock_user(email="viewer.ai@socionai.com", full_name="Viewer")
    viewer.is_platform_admin = False
    org = create_mock_organization()
    db = create_mock_db_session()

    # Viewer can read providers/audit logs when mocked, but is blocked from copy generation & admin overview
    monkeypatch.setattr(ai_router.service, "list_providers_for_tenant", AsyncMock(return_value=[]))
    monkeypatch.setattr(ai_router.service, "list_audit_logs", AsyncMock(return_value=[]))
    monkeypatch.setattr(ai_router.service, "list_jobs", AsyncMock(return_value=[]))
    monkeypatch.setattr(ai_router.service, "list_contents", AsyncMock(return_value=([], 0)))
    monkeypatch.setattr(ai_router.service, "list_folders", AsyncMock(return_value=[]))
    monkeypatch.setattr(ai_router.service, "list_media_assets", AsyncMock(return_value=[]))
    monkeypatch.setattr(
        ai_router.service,
        "get_admin_ai_overview",
        AsyncMock(return_value={"providers": [], "total_requests": 12}),
    )

    with fastapi_dependency_overrides(
        app, user=viewer, org=org, role=MemberRole.VIEWER.value, mock_db=db
    ):
        async with httpx.AsyncClient(
            transport=ASGITransport(app=app), base_url="http://testserver"
        ) as client:
            for path in [
                "/api/v1/ai/providers",
                "/api/v1/ai/jobs",
                "/api/v1/ai/contents",
                "/api/v1/ai/folders",
                "/api/v1/ai/media",
                "/api/v1/ai/audit-logs",
            ]:
                ok = await client.get(path)
                assert ok.status_code == 200, f"{path}: {ok.text}"

            gen_denied = await client.post(
                "/api/v1/ai/generate/copy",
                json={"business_id": str(uuid.uuid4()), "topic": "Launch event"},
            )
            assert gen_denied.status_code == 403

            admin_denied = await client.get("/api/v1/ai/admin/overview")
            assert admin_denied.status_code == 403

    admin = create_mock_user(email="admin.ai@socionai.com", full_name="Platform Admin")
    admin.is_platform_admin = True
    admin.platform_role = "SUPER_ADMIN"
    with fastapi_dependency_overrides(
        app, user=admin, org=org, role=MemberRole.OWNER.value, mock_db=db
    ):
        async with httpx.AsyncClient(
            transport=ASGITransport(app=app), base_url="http://testserver"
        ) as admin_client:
            ok_admin = await admin_client.get("/api/v1/ai/admin/overview")
            assert ok_admin.status_code == 200
            assert ok_admin.json()["data"]["total_requests"] == 12
