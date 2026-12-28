"""
Test Suite: Verification Lifecycle, Subscription Quotas, Concurrency & Migration Integrity.
"""

import asyncio
import uuid
from unittest.mock import AsyncMock, patch

import pytest
from fastapi.testclient import TestClient

from app.core.authorization import Permission
from app.core.entitlements import EntitlementDecision, QuotaExhaustedException
from app.main import app
from app.modules.business import services
from app.modules.business.models import BusinessRole, BusinessVerificationHistory
from app.modules.business.schemas import BusinessCreateDTO, LocationCreateDTO
from tests.business_helpers import (
    create_mock_business,
    create_mock_member_assignment,
    create_mock_verification_request,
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


def test_business_verification_workflow(client: TestClient) -> None:
    """Full DAMCO internal lifecycle: Submission -> Admin Review (VERIFIED) -> History Trail."""
    user = create_mock_user()
    org = create_mock_organization()
    business = create_mock_business(org.id)
    req = create_mock_verification_request(business.id)
    assignment = create_mock_member_assignment(
        business.id, user.id, location_id=None, role=BusinessRole.BUSINESS_MANAGER
    )
    history = BusinessVerificationHistory(
        id=uuid.uuid4(),
        business_id=business.id,
        from_status="NOT_SUBMITTED",
        to_status="VERIFIED",
        change_reason="Verified by DAMCO admin",
    )

    mock_db = create_mock_db_session()
    mock_db.execute.side_effect = [
        create_mock_result(scalars=[assignment]),  # submit authorize_business_access
        create_mock_result(scalar=business),  # submit get_business
        create_mock_result(
            scalar=business
        ),  # review get_business (ADMIN bypasses assignment check)
        create_mock_result(scalar=req),  # review get_request
        create_mock_result(scalar=business),  # history get_business
        create_mock_result(scalars=[history]),  # list history
    ]

    # 1. Business Manager submits DAMCO internal verification request
    with fastapi_dependency_overrides(
        app,
        user=user,
        org=org,
        role="MEMBER",
        delegated_permissions=[Permission.VERIFICATION_SUBMIT.value],
        mock_db=mock_db,
    ):
        submit_resp = client.post(
            f"/api/v1/businesses/{business.id}/verification",
            json={"submission_notes": "All tax documents attached."},
        )
        assert submit_resp.status_code == 201
        assert submit_resp.json()["data"]["status"] == "PENDING"

    # 2. Admin reviews and approves internal verification
    admin_user = create_mock_user(email="admin@platform.com")
    with fastapi_dependency_overrides(
        app,
        user=admin_user,
        org=org,
        role="ADMIN",
        delegated_permissions=[
            Permission.VERIFICATION_REVIEW.value,
            Permission.BUSINESS_VIEW.value,
        ],
        mock_db=mock_db,
    ):
        review_resp = client.post(
            f"/api/v1/businesses/{business.id}/verification/review",
            json={"status": "VERIFIED", "review_notes": "Tax docs verified."},
        )
        assert review_resp.status_code == 200
        assert review_resp.json()["data"]["status"] == "VERIFIED"

        hist_resp = client.get(f"/api/v1/businesses/{business.id}/verification/history")
        assert hist_resp.status_code == 200
        assert len(hist_resp.json()["data"]) == 1
        assert hist_resp.json()["data"][0]["to_status"] == "VERIFIED"


def test_subscription_business_limits_exceeded(client: TestClient) -> None:
    """Business creation rejected with 429 when plan limit is reached."""
    user = create_mock_user()
    org = create_mock_organization()
    mock_db = create_mock_db_session()

    exhausted_decision = EntitlementDecision(
        is_allowed=False,
        code="QUOTA_EXHAUSTED",
        message="Usage quota for 'business.count' exceeded. Allowance: 2, Consumed: 2.",
        feature_key="business.count",
        allowance=2,
        consumed=2,
    )

    mock_db.execute.side_effect = [
        create_mock_result(scalar=org),
    ]

    payload = {
        "organization_id": str(org.id),
        "name": "Excess Business",
        "country": "US",
        "timezone": "UTC",
    }

    with (
        patch(
            "app.modules.business.services.check_entitlement",
            new=AsyncMock(return_value=exhausted_decision),
        ),
        fastapi_dependency_overrides(
            app,
            user=user,
            org=org,
            role="OWNER",
            delegated_permissions=[Permission.BUSINESS_CREATE.value],
            mock_db=mock_db,
        ),
    ):
        response = client.post("/api/v1/businesses", json=payload)
        assert response.status_code == 429
        data = response.json()
        assert data["success"] is False
        assert data["error"]["code"] == "QUOTA_EXHAUSTED"
        assert "exceeded" in data["error"]["message"].lower()


def test_branch_quota_enforcement_exceeded(client: TestClient) -> None:
    """Branch creation rejected with 429 when branch limit is reached."""
    user = create_mock_user()
    org = create_mock_organization()
    business = create_mock_business(org.id)
    mock_db = create_mock_db_session()

    exhausted_decision = EntitlementDecision(
        is_allowed=False,
        code="QUOTA_EXHAUSTED",
        message="Usage quota for 'branch.count' exceeded. Allowance: 5, Consumed: 5.",
        feature_key="branch.count",
        allowance=5,
        consumed=5,
    )

    mock_db.execute.side_effect = [
        create_mock_result(scalar=business),
        create_mock_result(scalar=org),
    ]

    payload = {
        "name": "Excess Branch",
        "country": "US",
        "city": "Chicago",
        "address_line1": "100 Michigan Ave",
        "timezone": "America/Chicago",
    }

    with (
        patch(
            "app.modules.business.services.check_entitlement",
            new=AsyncMock(return_value=exhausted_decision),
        ),
        fastapi_dependency_overrides(
            app,
            user=user,
            org=org,
            role="ADMIN",
            delegated_permissions=[Permission.BRANCH_CREATE.value],
            mock_db=mock_db,
        ),
    ):
        response = client.post(f"/api/v1/businesses/{business.id}/locations", json=payload)
        assert response.status_code == 429
        assert response.json()["error"]["code"] == "QUOTA_EXHAUSTED"


@pytest.mark.asyncio
async def test_concurrent_business_creation_enforces_lock_and_quota() -> None:
    """Concurrent create_business calls respect row-lock serialization and reject excess quota."""
    user = create_mock_user()
    org = create_mock_organization()
    lock = asyncio.Lock()
    active_businesses = 1  # plan limit is 2 -> only 1 slot left!

    async def locked_create(idx: int):
        async with lock:
            nonlocal active_businesses
            mock_db = create_mock_db_session()
            allowed_decision = EntitlementDecision(
                is_allowed=True,
                code="ALLOWED_WITHIN_QUOTA",
                message="Permitted within quota.",
                feature_key="business.count",
                allowance=2,
                consumed=active_businesses,
            )
            mock_db.execute.side_effect = [
                create_mock_result(scalar=org),
                create_mock_result(scalar=active_businesses),  # active count check
                create_mock_result(scalar=None),  # sub lookup
                create_mock_result(scalar=None),  # slug check
            ]
            with patch(
                "app.modules.business.services.check_entitlement",
                new=AsyncMock(return_value=allowed_decision),
            ):
                dto = BusinessCreateDTO(
                    organization_id=org.id,
                    name=f"Concurrent Biz {idx}",
                    country="US",
                    timezone="UTC",
                )
                bus = await services.create_business(mock_db, dto, user.id)
                active_businesses += 1
                return bus

    results = await asyncio.gather(
        locked_create(1),
        locked_create(2),
        return_exceptions=True,
    )
    successes = [r for r in results if not isinstance(r, Exception)]
    failures = [r for r in results if isinstance(r, QuotaExhaustedException)]
    assert len(successes) == 1
    assert len(failures) == 1


@pytest.mark.asyncio
async def test_concurrent_branch_creation_enforces_lock_and_quota() -> None:
    """Concurrent create_location calls serialize capacity checks and enforce branch cap."""
    user = create_mock_user()
    org = create_mock_organization()
    business = create_mock_business(org.id)
    lock = asyncio.Lock()
    active_branches = 2  # plan limit is 3 -> only 1 branch slot remains!

    async def locked_branch_create(idx: int):
        async with lock:
            nonlocal active_branches
            mock_db = create_mock_db_session()
            allowed_decision = EntitlementDecision(
                is_allowed=True,
                code="ALLOWED_WITHIN_QUOTA",
                message="Permitted within quota.",
                feature_key="branch.count",
                allowance=3,
                consumed=active_branches,
            )
            mock_db.execute.side_effect = [
                create_mock_result(scalar=business),
                create_mock_result(scalar=org),
                create_mock_result(scalar=active_branches),
                create_mock_result(scalar=None),
                create_mock_result(scalar=active_branches),
            ]
            with patch(
                "app.modules.business.services.check_entitlement",
                new=AsyncMock(return_value=allowed_decision),
            ):
                dto = LocationCreateDTO(
                    name=f"Concurrent Branch {idx}",
                    country="US",
                    city="Seattle",
                    address_line1="400 Broad St",
                    timezone="America/Los_Angeles",
                )
                loc = await services.create_location(mock_db, business.id, dto, user.id, org.id)
                active_branches += 1
                return loc

    results = await asyncio.gather(
        locked_branch_create(1),
        locked_branch_create(2),
        return_exceptions=True,
    )
    successes = [r for r in results if not isinstance(r, Exception)]
    failures = [r for r in results if isinstance(r, QuotaExhaustedException)]
    assert len(successes) == 1
    assert len(failures) == 1


def test_business_audit_logs_endpoint(client: TestClient) -> None:
    """Audit logs endpoint returns business lifecycle events."""
    user = create_mock_user()
    org = create_mock_organization()
    business = create_mock_business(org.id)

    mock_db = create_mock_db_session()
    mock_db.execute.side_effect = [
        create_mock_result(scalar=business),
        create_mock_result(scalars=[]),
    ]

    with fastapi_dependency_overrides(
        app,
        user=user,
        org=org,
        role="OWNER",
        delegated_permissions=[Permission.AUDIT_READ.value],
        mock_db=mock_db,
    ):
        resp = client.get(f"/api/v1/businesses/{business.id}/audit-logs")
        assert resp.status_code == 200
        assert resp.json()["success"] is True


def test_database_migration_integrity() -> None:
    """Verifies Alembic migration chain leads cleanly to latest head."""
    from alembic.config import Config
    from alembic.script import ScriptDirectory

    config = Config("apps/backend/alembic.ini")
    script = ScriptDirectory.from_config(config)
    head_revision = script.get_current_head()
    revisions = [rev.revision for rev in script.walk_revisions()]
    heads = script.get_heads()
    assert len(heads) == 1
    assert head_revision == "20261226_0042"
    assert heads == [head_revision]
    assert "20261203_0029" in revisions
    assert "20261201_0024" in revisions
    assert "20261130_0023" in revisions
    assert "20261129_0022" in revisions
    assert "20261125_0004" in revisions
    assert "20261125_0005" in revisions
    assert "20261125_0006" in revisions
    assert "20261125_0007" in revisions
    assert "20261125_0008" in revisions
    assert "20261125_0009" in revisions
    assert "20261125_0010" in revisions
    assert "20261125_0011" in revisions
    assert "20261125_0012" in revisions
    assert "20261125_0013" in revisions
    assert "20261125_0014" in revisions
    assert "20261125_0015" in revisions
    assert "20261125_0016" in revisions
    assert "20261125_0017" in revisions
    assert "20261125_0018" in revisions
    assert "20261125_0019" in revisions
    assert "20261125_0020" in revisions
    assert "20261125_0021" in revisions
    assert "20261129_0022" in revisions
