"""
Test Suite: GBP Cross-Tenant Isolation, Agency Delegation Bounds,
Role Permissions (RBAC) & Alembic Migration RLS Enforcement.
"""

from __future__ import annotations

import uuid
from datetime import datetime, timezone
from pathlib import Path
from unittest.mock import patch

import pytest

from app.core.authorization import Permission, PermissionDeniedException
from app.core.entitlements import EntitlementDecision, QuotaExhaustedException
from app.core.exceptions import ResourceNotFoundException
from app.main import app
from app.modules.integrations.gbp import service as gbp_service
from app.modules.integrations.gbp.schemas import (
    GBPPostCreateRequestDTO,
    GBPReviewReplyRequestDTO,
)
from tests.business_helpers import create_mock_business
from tests.integration_helpers import create_mock_connection, create_mock_provider
from tests.tenancy_helpers import (
    create_mock_db_session,
    create_mock_organization,
    create_mock_result,
    create_mock_user,
    fastapi_dependency_overrides,
)
from tests.test_gbp_sync_reviews_posts import _create_mock_gbp_entities


@pytest.mark.asyncio
async def test_gbp_rbac_cross_tenant_and_agency_delegation_isolation() -> None:
    org_a = create_mock_organization(name="Tenant A")
    org_b = create_mock_organization(name="Tenant B")
    user_b = create_mock_user(email="b@tenantb.example.com")
    viewer_a = create_mock_user(email="viewer@tenanta.example.com")

    provider = create_mock_provider("google_business_profile")
    conn_a = create_mock_connection(organization_id=org_a.id, provider=provider)
    _, loc_a = _create_mock_gbp_entities(org_id=org_a.id, conn_id=conn_a.id, is_verified=True)

    # 1. Cross-tenant query: Tenant B cannot access Tenant A's GBP location diff (RLS / org_id guard)
    db_b = create_mock_db_session()
    db_b.execute.return_value = create_mock_result(scalar=None)
    with fastapi_dependency_overrides(app, user=user_b, org=org_b, role="OWNER", mock_db=db_b) as (
        _,
        tenant_ctx_b,
    ):
        with pytest.raises(ResourceNotFoundException):
            await gbp_service.get_location_diff(
                db_b, gbp_location_id=loc_a.id, tenant_context=tenant_ctx_b
            )

    # 2. RBAC: VIEWER lacks posts:publish -> denied cleanly
    db_viewer = create_mock_db_session()
    db_viewer.execute.side_effect = [
        create_mock_result(scalar=loc_a),
        create_mock_result(scalar=conn_a),
    ]
    with fastapi_dependency_overrides(
        app, user=viewer_a, org=org_a, role="VIEWER", mock_db=db_viewer
    ) as (_, tenant_ctx_viewer):
        with pytest.raises(PermissionDeniedException) as perm_exc:
            await gbp_service.create_post(
                db_viewer,
                dto=GBPPostCreateRequestDTO(
                    gbp_location_id=loc_a.id, topic_type="STANDARD", summary="Blocked post"
                ),
                tenant_context=tenant_ctx_viewer,
            )
        assert Permission.POSTS_PUBLISH.value in str(perm_exc.value)

    # 3. Agency delegation with restricted_business_ids only exposes allowed mapped businesses
    biz_allowed = create_mock_business(org_a.id, name="Allowed Brand")
    biz_blocked = create_mock_business(org_a.id, name="Blocked Brand")
    loc_allowed = loc_a
    _, loc_blocked = _create_mock_gbp_entities(org_id=org_a.id, conn_id=conn_a.id, is_verified=True)

    from app.modules.integrations.gbp.models import GoogleBusinessLocationMapping

    now = datetime.now(timezone.utc)
    map_allowed = GoogleBusinessLocationMapping(
        id=uuid.uuid4(),
        organization_id=org_a.id,
        gbp_location_id=loc_allowed.id,
        business_id=biz_allowed.id,
        sync_direction="BIDIRECTIONAL",
        conflict_policy="MANUAL_REVIEW",
        auto_sync_enabled=True,
        is_active=True,
        created_at=now,
    )
    map_blocked = GoogleBusinessLocationMapping(
        id=uuid.uuid4(),
        organization_id=org_a.id,
        gbp_location_id=loc_blocked.id,
        business_id=biz_blocked.id,
        sync_direction="BIDIRECTIONAL",
        conflict_policy="MANUAL_REVIEW",
        auto_sync_enabled=True,
        is_active=True,
        created_at=now,
    )

    agency_user = create_mock_user(email="delegate@agency.example.com")
    db_agency = create_mock_db_session()
    db_agency.execute.side_effect = [
        create_mock_result(scalars=[loc_allowed, loc_blocked]),
        create_mock_result(scalars=[map_allowed, map_blocked]),
    ]
    with fastapi_dependency_overrides(
        app,
        user=agency_user,
        org=org_a,
        role="MEMBER",
        delegated_permissions=[Permission.INTEGRATIONS_VIEW.value],
        is_agency_delegate=True,
        restricted_business_ids=[str(biz_allowed.id)],
        mock_db=db_agency,
    ) as (_, tenant_ctx_agency):
        listed = await gbp_service.list_gbp_locations(db_agency, tenant_ctx_agency)
        assert len(listed) == 1
        assert listed[0].id == loc_allowed.id


@pytest.mark.asyncio
async def test_gbp_subscription_quota_enforcement() -> None:
    user = create_mock_user()
    org = create_mock_organization()
    provider = create_mock_provider("google_business_profile")
    conn = create_mock_connection(organization_id=org.id, provider=provider)
    _, loc = _create_mock_gbp_entities(org_id=org.id, conn_id=conn.id, is_verified=True)

    from app.modules.integrations.gbp.models import GoogleBusinessReview

    rev = GoogleBusinessReview(
        id=uuid.uuid4(),
        organization_id=org.id,
        gbp_location_id=loc.id,
        google_review_name=f"{loc.google_v4_location_path}/reviews/r_quota",
        review_id="r_quota",
        star_rating="FOUR",
        numeric_rating=4,
        has_reply=False,
        reply_status="UNREPLIED",
        raw_payload={},
    )
    mock_db = create_mock_db_session()
    mock_db.execute.side_effect = [
        create_mock_result(scalar=rev),
        create_mock_result(scalar=loc),
        create_mock_result(scalar=conn),
        create_mock_result(scalar=None),
    ]
    with (
        fastapi_dependency_overrides(app, user=user, org=org, role="OWNER", mock_db=mock_db) as (
            _,
            tenant_ctx,
        ),
        patch(
            "app.modules.integrations.gbp.service.check_entitlement",
            return_value=EntitlementDecision(
                is_allowed=False,
                code="QUOTA_EXHAUSTED",
                message="Monthly review reply quota reached.",
                feature_key="gbp.reviews.reply",
                allowance=250,
                consumed=250,
                remaining=0,
            ),
        ),
    ):
        with pytest.raises(QuotaExhaustedException):
            await gbp_service.reply_to_review(
                mock_db,
                review_id=rev.id,
                dto=GBPReviewReplyRequestDTO(comment="Thank you!"),
                tenant_context=tenant_ctx,
            )


def test_alembic_migration_0008_enforces_rls_on_all_gbp_tables() -> None:
    migration_path = (
        Path(__file__).resolve().parents[1]
        / "alembic"
        / "versions"
        / "20261125_0008_google_business_profile_schema.py"
    )
    content = migration_path.read_text(encoding="utf-8")
    expected_tables = [
        "google_business_accounts",
        "google_business_locations",
        "google_business_location_mappings",
        "google_business_reviews",
        "google_business_posts",
        "google_business_media",
        "google_business_sync_logs",
    ]
    for tbl in expected_tables:
        assert tbl in content
    assert "ENABLE ROW LEVEL SECURITY" in content
    assert "FORCE ROW LEVEL SECURITY" in content
    assert "app.current_organization_id" in content
