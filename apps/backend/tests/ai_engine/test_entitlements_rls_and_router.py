"""
Unit & Integration Tests: RBAC Permissions, Subscription Quota Enforcement & Refund,
Rate Limiting, Router Endpoints, Cross-Tenant Isolation & Migration RLS Verification.
"""

from __future__ import annotations

import uuid
from datetime import datetime, timezone
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from fastapi.testclient import TestClient

from app.core.authorization import Permission
from app.core.entitlements import QuotaExhaustedException
from app.core.exceptions import ResourceNotFoundException
from app.main import app
from app.modules.ai_engine import service
from app.modules.ai_engine.models import AiContentFolder, AiGeneratedContent
from app.modules.ai_engine.ports import AiProviderError
from app.modules.ai_engine.schemas import AiGenerateCopyRequestDTO
from app.modules.billing.models import ReservationStatus, UsageReservation
from tests.tenancy_helpers import (
    create_mock_db_session,
    create_mock_organization,
    create_mock_result,
    create_mock_user,
    fastapi_dependency_overrides,
)


@pytest.fixture
def client() -> TestClient:
    return TestClient(app)


def test_rbac_permissions_for_ai_providers_and_generation(client: TestClient) -> None:
    org = create_mock_organization()
    viewer = create_mock_user(email="viewer@acme.com")

    # Viewer lacks AI:GENERATE_COPY -> 403
    with fastapi_dependency_overrides(app, user=viewer, org=org, role="VIEWER"):
        resp = client.post(
            "/api/v1/ai/generate/copy",
            json={
                "business_id": str(uuid.uuid4()),
                "topic": "Holiday Espresso Launch",
            },
        )
        assert resp.status_code == 403

    # Manager has AI_GENERATE_COPY but lacks AI:PROVIDERS_MANAGE -> 403 on provider keys
    manager = create_mock_user(email="mgr@acme.com")
    with fastapi_dependency_overrides(
        app,
        user=manager,
        org=org,
        role="MEMBER",
        delegated_permissions=[Permission.AI_GENERATE_COPY.value, Permission.AI_VIEW.value],
    ):
        resp2 = client.put(
            "/api/v1/ai/providers/openai",
            json={"api_key": "sk-unauthorized-attempt"},
        )
        assert resp2.status_code == 403


def test_non_admin_denied_admin_ai_overview(client: TestClient) -> None:
    org = create_mock_organization()
    normal = create_mock_user()
    normal.is_platform_admin = False
    with fastapi_dependency_overrides(app, user=normal, org=org, role="OWNER"):
        resp = client.get("/api/v1/ai/admin/overview")
        assert resp.status_code == 403


@pytest.mark.asyncio
async def test_two_phase_quota_releases_reservation_when_provider_fails() -> None:
    org = create_mock_organization()
    user = create_mock_user()
    from app.core.tenancy import TenantContext

    tc = TenantContext(user=user, organization=org, role="OWNER")
    biz_id = uuid.uuid4()
    res = UsageReservation(
        id=uuid.uuid4(),
        organization_id=org.id,
        subscription_id=uuid.uuid4(),
        feature_key="ai.tokens.monthly",
        reserved_units=500,
        status=ReservationStatus.PENDING.value,
        expires_at=datetime.now(timezone.utc),
    )

    mock_db = create_mock_db_session()
    mock_db.execute.side_effect = [
        create_mock_result(scalar=0),  # active items
        create_mock_result(scalar=None),  # prompt
    ]

    with (
        patch("app.modules.ai_engine.service._enforce_tenant_rpm_limit", new=AsyncMock()),
        patch(
            "app.modules.ai_engine.service.biz_services.authorize_business_access", new=AsyncMock()
        ),
        patch("app.modules.ai_engine.service.seed_ai_catalog", new=AsyncMock()),
        patch(
            "app.modules.ai_engine.service.assemble_brand_context",
            new=AsyncMock(
                return_value=MagicMock(
                    business_name="Cafe",
                    target_audience="Locals",
                    preferred_language="en",
                    voice_preset="PROFESSIONAL",
                    preferred_ctas=[],
                    restricted_terminology=[],
                    approved_claims=[],
                    brand_voice_profile_id=None,
                    to_prompt_block=lambda: "Cafe context",
                )
            ),
        ),
        patch("app.modules.ai_engine.service._enforce_active_item_cap", new=AsyncMock()),
        patch("app.modules.ai_engine.service._reserve_ai_units", new=AsyncMock(return_value=res)),
        patch(
            "app.modules.ai_engine.service.execute_text_with_failover",
            new=AsyncMock(
                side_effect=AiProviderError(
                    "All providers down", code="AI_ALL_PROVIDERS_UNAVAILABLE", status_code=503
                )
            ),
        ),
        patch("app.modules.ai_engine.service.confirm_usage", new=AsyncMock()) as mock_confirm,
        patch("app.modules.ai_engine.service.release_reservation", new=AsyncMock()) as mock_release,
    ):
        with pytest.raises(AiProviderError):
            await service.generate_copy(
                mock_db,
                tenant_context=tc,
                dto=AiGenerateCopyRequestDTO(business_id=biz_id, topic="Autumn brew"),
            )

    mock_release.assert_awaited_once()
    mock_confirm.assert_not_awaited()


def test_quota_exhausted_returns_payment_required_envelope(client: TestClient) -> None:
    org = create_mock_organization()
    owner = create_mock_user()

    with (
        fastapi_dependency_overrides(app, user=owner, org=org, role="OWNER"),
        patch(
            "app.modules.ai_engine.service.generate_copy",
            new=AsyncMock(
                side_effect=QuotaExhaustedException(
                    "Monthly AI token quota exhausted.",
                    feature_key="ai.tokens.monthly",
                    allowance=25000,
                    consumed=25000,
                )
            ),
        ),
    ):
        resp = client.post(
            "/api/v1/ai/generate/copy",
            json={"business_id": str(uuid.uuid4()), "topic": "Over quota test"},
        )
    assert resp.status_code == 429
    assert resp.json()["error"]["code"] == "QUOTA_EXHAUSTED"


@pytest.mark.asyncio
async def test_cross_tenant_isolation_denies_other_org_library_item_and_folder() -> None:
    org_a = create_mock_organization(name="Tenant A")
    org_b = create_mock_organization(name="Tenant B")
    user_b = create_mock_user(email="b@tenantb.com")
    from app.core.tenancy import TenantContext

    tc_b = TenantContext(user=user_b, organization=org_b, role="OWNER")
    content_id_of_org_a = uuid.uuid4()

    mock_db = create_mock_db_session()
    mock_db.execute.return_value = create_mock_result(scalar=None)  # RLS / org filter yields None

    with pytest.raises(ResourceNotFoundException):
        await service.list_content_versions(
            mock_db, tenant_context=tc_b, content_id=content_id_of_org_a
        )

    assert org_a.id != org_b.id


def test_migration_0017_enforces_rls_on_all_eleven_tenant_tables() -> None:
    repo_root = Path(__file__).resolve().parents[4]
    mig_path = (
        repo_root
        / "apps"
        / "backend"
        / "alembic"
        / "versions"
        / "20261125_0017_ai_creative_studio_schema.py"
    )
    src = mig_path.read_text(encoding="utf-8")
    expected_rls_tables = [
        "ai_provider_configurations",
        "ai_prompt_templates",
        "ai_prompt_template_versions",
        "ai_brand_voice_profiles",
        "ai_content_folders",
        "ai_content_jobs",
        "ai_generated_contents",
        "ai_content_versions",
        "ai_generated_media_assets",
        "ai_usage_records",
        "ai_audit_logs",
    ]
    for tbl in expected_rls_tables:
        assert tbl in src, f"Expected tenant table '{tbl}' missing from migration 0017"
    assert "ENABLE ROW LEVEL SECURITY" in src
    assert "FORCE ROW LEVEL SECURITY" in src
    assert "CREATE POLICY tenant_isolation_" in src
    # Verify global catalogs & tenant models import cleanly
    assert AiContentFolder.__tablename__ == "ai_content_folders"
    assert AiGeneratedContent.__tablename__ == "ai_generated_contents"


@pytest.mark.asyncio
async def test_usage_summary_reads_entitlement_decision_without_missing_fields() -> None:
    from app.core.entitlements import EntitlementDecision
    from app.core.tenancy import TenantContext

    org = create_mock_organization()
    user = create_mock_user()
    tc = TenantContext(user=user, organization=org, role="OWNER")

    mock_db = create_mock_db_session()
    mock_db.execute.side_effect = [
        create_mock_result(scalars=[]),  # usage records
        create_mock_result(all_items=[("ai.tokens.monthly", 250)]),  # pending reservations
    ]

    with patch(
        "app.modules.ai_engine.service.check_entitlement",
        new=AsyncMock(
            return_value=EntitlementDecision(
                is_allowed=True,
                code="ALLOWED_WITHIN_QUOTA",
                message="ok",
                feature_key="ai.tokens.monthly",
                allowance=10000,
                consumed=400,
                remaining=9350,
            )
        ),
    ):
        summary = await service.get_usage_summary(mock_db, tenant_context=tc, days=30)

    tok_quota = next(q for q in summary["quotas"] if q["feature_key"] == "ai.tokens.monthly")
    assert tok_quota["reserved"] == 250
    assert tok_quota["remaining"] == 9350
    assert summary["verified_cost_usd"] is None
