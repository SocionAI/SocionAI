"""
Test Suite: External Account Discovery, Business/Branch Mapping, Duplicate Prevention,
Cross-Tenant Isolation, Agency Restrictions, Branch Scoping & Prompt 15 Entitlements.
"""

from __future__ import annotations

import asyncio
import uuid
from unittest.mock import AsyncMock, patch

import pytest
from fastapi.testclient import TestClient

from app.core.authorization import Permission
from app.core.entitlements import EntitlementDecision
from app.main import app
from app.modules.business.models import BusinessRole
from app.modules.integrations import services
from app.modules.integrations.schemas import OAuthAuthorizeRequestDTO
from tests.business_helpers import (
    create_mock_business,
    create_mock_location,
    create_mock_member_assignment,
)
from tests.integration_helpers import (
    build_mapping,
    create_mock_connection,
    create_mock_credential,
    create_mock_external_account,
    create_mock_oauth_config,
    create_mock_provider,
)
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


def test_discover_map_prevent_duplicate_and_unmap_account(client: TestClient) -> None:
    """Tests account discovery, business/branch mapping, 409 duplicate guard, and unmapping."""
    user = create_mock_user()
    org = create_mock_organization()
    biz = create_mock_business(org.id)
    loc = create_mock_location(org.id, biz.id, is_primary=True)
    provider = create_mock_provider("google_business_profile")
    conn = create_mock_connection(organization_id=org.id, provider=provider, business_id=biz.id)
    cred = create_mock_credential(organization_id=org.id, connection_id=conn.id)
    acct = create_mock_external_account(
        organization_id=org.id, connection_id=conn.id, provider_id=provider.id
    )
    active_mapping = build_mapping(
        organization_id=org.id,
        connection_id=conn.id,
        external_account_id=acct.id,
        business_id=biz.id,
        location_id=loc.id,
    )

    mock_db = create_mock_db_session()
    mock_db.execute.side_effect = [
        # 1. Discover accounts
        create_mock_result(scalar=conn),  # get_connection
        create_mock_result(scalar=provider),  # resolve_provider
        create_mock_result(scalar=cred),  # retrieve_credentials
        create_mock_result(scalars=[]),  # existing external accounts
        create_mock_result(scalar=None),  # routing index #1
        create_mock_result(scalar=None),  # routing index #2
        # 2. Map account -> success
        create_mock_result(scalar=conn),  # get_connection
        create_mock_result(scalar=acct),  # ExternalAccount lookup
        create_mock_result(scalar=biz),  # validate Business
        create_mock_result(scalar=loc),  # validate BusinessLocation
        create_mock_result(scalar=provider),  # resolve_provider
        create_mock_result(scalar=org),  # Organization FOR UPDATE
        create_mock_result(scalar=0),  # mapped_cat_count
        create_mock_result(scalar=None),  # duplicate mapping check
        # 3. Duplicate map attempt -> 409 Conflict
        create_mock_result(scalar=conn),
        create_mock_result(scalar=acct),
        create_mock_result(scalar=biz),
        create_mock_result(scalar=loc),
        create_mock_result(scalar=provider),
        create_mock_result(scalar=org),
        create_mock_result(scalar=1),
        create_mock_result(scalar=active_mapping),  # duplicate found
        # 4. Unmap account -> success
        create_mock_result(scalar=conn),
        create_mock_result(scalars=[active_mapping]),
        create_mock_result(scalar=biz),
        create_mock_result(scalar=loc),
    ]

    cat_ok = EntitlementDecision(
        is_allowed=True,
        code="ALLOWED_WITHIN_QUOTA",
        message="Allowed",
        feature_key="integration.business_profiles.max",
        allowance=5,
        consumed=0,
        remaining=4,
    )

    with (
        patch(
            "app.modules.integrations.services.check_entitlement",
            new=AsyncMock(return_value=cat_ok),
        ),
        fastapi_dependency_overrides(
            app,
            user=user,
            org=org,
            role="OWNER",
            delegated_permissions=[
                Permission.INTEGRATIONS_CONNECT.value,
                Permission.INTEGRATIONS_MANAGE.value,
            ],
            mock_db=mock_db,
        ),
    ):
        disc_resp = client.post(f"/api/v1/integrations/connections/{conn.id}/accounts/discover")
        assert disc_resp.status_code == 200
        assert disc_resp.json()["meta"]["total"] == 2

        map_resp = client.post(
            f"/api/v1/integrations/connections/{conn.id}/accounts/{acct.id}/map",
            json={"business_id": str(biz.id), "location_id": str(loc.id)},
        )
        assert map_resp.status_code == 201
        assert map_resp.json()["data"]["is_active"] is True

        dup_resp = client.post(
            f"/api/v1/integrations/connections/{conn.id}/accounts/{acct.id}/map",
            json={"business_id": str(biz.id), "location_id": str(loc.id)},
        )
        assert dup_resp.status_code == 409

        unmap_resp = client.delete(
            f"/api/v1/integrations/connections/{conn.id}/accounts/{acct.id}/map",
            params={"business_id": str(biz.id), "location_id": str(loc.id)},
        )
        assert unmap_resp.status_code == 200
        assert unmap_resp.json()["data"]["unmapped_count"] == 1
        assert active_mapping.is_active is False


def test_cross_tenant_and_agency_and_branch_isolation(client: TestClient) -> None:
    """
    Verifies Tenant 2 cannot read/modify Tenant 1 connections, restricted agencies cannot access
    unapproved client businesses, and branch managers cannot access unrelated branches.
    """
    org_a = create_mock_organization(name="Org Alpha")
    org_b = create_mock_organization(name="Org Beta")
    user_b = create_mock_user(email="user.b@beta.com")

    provider = create_mock_provider("facebook")
    conn_a = create_mock_connection(organization_id=org_a.id, provider=provider)
    acct_a = create_mock_external_account(
        organization_id=org_a.id, connection_id=conn_a.id, provider_id=provider.id
    )

    # 1. Cross-tenant access denial (Org Beta calls Org Alpha's connection)
    mock_db_cross = create_mock_db_session()
    mock_db_cross.execute.side_effect = [
        create_mock_result(scalar=None),  # get_connection filters organization_id == org_b.id
        create_mock_result(scalar=None),  # map_external_account get_connection -> None
    ]
    with fastapi_dependency_overrides(
        app,
        user=user_b,
        org=org_b,
        role="OWNER",
        delegated_permissions=[
            Permission.INTEGRATIONS_VIEW.value,
            Permission.INTEGRATIONS_MANAGE.value,
        ],
        mock_db=mock_db_cross,
    ):
        r_get = client.get(f"/api/v1/integrations/connections/{conn_a.id}")
        assert r_get.status_code == 404

        r_map = client.post(
            f"/api/v1/integrations/connections/{conn_a.id}/accounts/{acct_a.id}/map",
            json={"business_id": str(uuid.uuid4())},
        )
        assert r_map.status_code == 404

    # 2. Agency delegation restriction: agency restricted to allowed_biz cannot authorize restricted_biz
    allowed_biz = create_mock_business(org_a.id, name="Allowed Brand")
    restricted_biz = create_mock_business(org_a.id, name="Restricted Brand")
    agency_user = create_mock_user(email="agency@partner.com")
    mock_db_agency = create_mock_db_session()
    mock_db_agency.execute.side_effect = [
        create_mock_result(scalar=restricted_biz),  # Business exists in org_a
    ]
    with fastapi_dependency_overrides(
        app,
        user=agency_user,
        org=org_a,
        role="COLLABORATOR",
        is_agency_delegate=True,
        delegated_permissions=[Permission.INTEGRATIONS_CONNECT.value],
        restricted_business_ids=[str(allowed_biz.id)],
        mock_db=mock_db_agency,
    ):
        r_agency = client.post(
            "/api/v1/integrations/providers/facebook/authorize",
            json={
                "redirect_uri": "http://localhost:3001/integrations/callback",
                "business_id": str(restricted_biz.id),
            },
        )
        assert r_agency.status_code == 403

    # 3. Branch-level isolation: Branch Manager of loc_1 denied access to loc_2 connection
    loc_1 = create_mock_location(org_a.id, allowed_biz.id, name="Branch 1")
    loc_2 = create_mock_location(org_a.id, allowed_biz.id, name="Branch 2")
    branch_mgr = create_mock_user(email="branch1.mgr@alpha.com")
    assignment_loc_1 = create_mock_member_assignment(
        allowed_biz.id, branch_mgr.id, location_id=loc_1.id, role=BusinessRole.BRANCH_MANAGER
    )
    conn_loc_2 = create_mock_connection(
        organization_id=org_a.id,
        provider=provider,
        business_id=allowed_biz.id,
        location_id=loc_2.id,
    )
    mock_db_branch = create_mock_db_session()
    mock_db_branch.execute.side_effect = [
        create_mock_result(scalar=conn_loc_2),  # get_connection
        create_mock_result(scalars=[assignment_loc_1]),  # authorize_business_access assignment
    ]
    with fastapi_dependency_overrides(
        app,
        user=branch_mgr,
        org=org_a,
        role="MEMBER",
        delegated_permissions=[Permission.INTEGRATIONS_VIEW.value],
        mock_db=mock_db_branch,
    ):
        r_branch = client.get(f"/api/v1/integrations/connections/{conn_loc_2.id}")
        assert r_branch.status_code == 403


def test_entitlement_quota_and_concurrency_guard(client: TestClient) -> None:
    """Verifies Prompt 15 entitlement checks and concurrency-safe connection quota cap."""
    user = create_mock_user()
    org = create_mock_organization()
    provider = create_mock_provider("facebook")
    oauth_cfg = create_mock_oauth_config(provider.id, "facebook")

    # 1. Quota exhausted -> HTTP 429
    exhausted = EntitlementDecision(
        is_allowed=False,
        code="QUOTA_EXHAUSTED",
        message="Usage quota for 'integration.connections.max' exceeded. Allowance: 2, Consumed: 2.",
        feature_key="integration.connections.max",
        allowance=2,
        consumed=2,
    )
    mock_db = create_mock_db_session()
    mock_db.execute.side_effect = [
        create_mock_result(scalar=provider),
        create_mock_result(scalars=[oauth_cfg]),
        create_mock_result(scalar=org),
        create_mock_result(scalar=2),
    ]
    with (
        patch(
            "app.modules.integrations.services.check_entitlement",
            new=AsyncMock(return_value=exhausted),
        ),
        fastapi_dependency_overrides(
            app,
            user=user,
            org=org,
            role="OWNER",
            delegated_permissions=[Permission.INTEGRATIONS_CONNECT.value],
            mock_db=mock_db,
        ),
    ):
        resp = client.post(
            "/api/v1/integrations/providers/facebook/authorize",
            json={"redirect_uri": "http://localhost:3001/integrations/callback"},
        )
        assert resp.status_code == 429
        assert resp.json()["error"]["code"] == "QUOTA_EXHAUSTED"

    # 2. Concurrent initiation against allowance=1: first passes, second denied cleanly
    active_counter = {"count": 0}

    async def _attempt_init() -> int:
        from app.core.tenancy import TenantContext

        local_db = create_mock_db_session()
        curr = active_counter["count"]
        local_db.execute.side_effect = [
            create_mock_result(scalar=provider),
            create_mock_result(scalars=[oauth_cfg]),
            create_mock_result(scalar=org),
            create_mock_result(scalar=curr),
            create_mock_result(scalar=curr),
        ]
        if curr == 0:
            active_counter["count"] += 1
        ctx = TenantContext(user=user, organization=org, role="OWNER")
        dto = OAuthAuthorizeRequestDTO(redirect_uri="http://localhost:3001/integrations/callback")
        try:
            await services.initiate_oauth_authorization(
                local_db,
                provider_id_or_key="facebook",
                dto=dto,
                tenant_context=ctx,
            )
            return 201
        except Exception as exc:
            return getattr(exc, "status_code", 500)

    within_quota = EntitlementDecision(
        is_allowed=True,
        code="ALLOWED_WITHIN_QUOTA",
        message="Allowed",
        feature_key="integration.connections.max",
        allowance=1,
        consumed=0,
        remaining=1,
    )

    async def _run_concurrent():
        with patch(
            "app.modules.integrations.services.check_entitlement",
            new=AsyncMock(return_value=within_quota),
        ):
            return await asyncio.gather(_attempt_init(), _attempt_init())

    statuses = asyncio.run(_run_concurrent())
    assert sorted(statuses) == [201, 429]
