"""
Test Suite: Usage Metering, Two-Phase Quota Reservations & Summary Aggregates.
"""

import uuid
from datetime import datetime, timezone

import pytest
from fastapi.testclient import TestClient

from app.core.authorization import Permission
from app.main import app
from app.modules.billing.models import (
    ReservationStatus,
    SubscriptionStatus,
    UsageAggregate,
    UsageRecord,
    UsageReservation,
)
from tests.billing_helpers import (
    create_mock_plan,
    create_mock_subscription,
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


def test_atomic_usage_record_creation(client: TestClient) -> None:
    """Recording a usage event creates a UsageRecord and increments the UsageAggregate."""
    user = create_mock_user()
    org = create_mock_organization()
    plan = create_mock_plan(code="PRO_TIER")
    sub = create_mock_subscription(org.id, plan, status=SubscriptionStatus.ACTIVE.value)

    mock_db = create_mock_db_session()
    # 1. Idempotency check (None)
    # 2. get_tenant_subscription
    # 3. UsageAggregate lookup (None -> new aggregate created)
    mock_db.execute.side_effect = [
        create_mock_result(scalar=None),
        create_mock_result(scalar=sub),
        create_mock_result(scalar=None),
    ]

    payload = {
        "feature_key": "ai.copywriter.runs",
        "units_consumed": 2,
        "idempotency_key": "req_unique_abc123",
        "metadata": {"model": "gemini-1.5-pro"},
    }

    with fastapi_dependency_overrides(
        app,
        user=user,
        org=org,
        role="OWNER",
        delegated_permissions=[Permission.BILLING_MANAGE.value],
        mock_db=mock_db,
    ):
        res = client.post("/api/v1/usage/record", json=payload)

    assert res.status_code == 201
    body = res.json()
    assert body["success"] is True
    assert body["data"]["feature_key"] == "ai.copywriter.runs"
    assert body["data"]["units_consumed"] == 2
    assert mock_db.commit.called


def test_idempotent_usage_recording_skips_duplicates(client: TestClient) -> None:
    """Submitting the same idempotency key returns the existing record without double-counting."""
    user = create_mock_user()
    org = create_mock_organization()
    existing_record = UsageRecord(
        id=uuid.uuid4(),
        organization_id=org.id,
        subscription_id=uuid.uuid4(),
        feature_key="social.post.publish",
        units_consumed=1,
        idempotency_key="msg_idem_999",
    )

    mock_db = create_mock_db_session()
    mock_db.execute.return_value = create_mock_result(scalar=existing_record)

    payload = {
        "feature_key": "social.post.publish",
        "units_consumed": 1,
        "idempotency_key": "msg_idem_999",
    }

    with fastapi_dependency_overrides(
        app,
        user=user,
        org=org,
        role="OWNER",
        delegated_permissions=[Permission.BILLING_MANAGE.value],
        mock_db=mock_db,
    ):
        res = client.post("/api/v1/usage/record", json=payload)

    assert res.status_code == 201
    body = res.json()
    assert body["data"]["idempotency_key"] == "msg_idem_999"
    # Ensure commit was not called again for duplicate
    assert not mock_db.commit.called


def test_two_phase_quota_reservation_lifecycle(client: TestClient) -> None:
    """Verifies complete reservation lifecycle: Phase 1 Reserve -> Phase 2/3 Confirm -> Settle."""
    user = create_mock_user()
    org = create_mock_organization()
    plan = create_mock_plan(
        code="PRO_TIER",
        features=[{"feature_key": "ai.tokens.gemini", "allowance": 50000, "is_unlimited": False}],
    )
    sub = create_mock_subscription(org.id, plan, status=SubscriptionStatus.ACTIVE.value)

    mock_db = create_mock_db_session()

    # Step 1: Reserve quota
    # check_entitlement: sub, override (None), plan_feat, agg (None)
    # sub for reservation insert
    # agg for aggregate lookup
    mock_db.execute.side_effect = [
        create_mock_result(scalar=sub),
        create_mock_result(scalar=None),
        create_mock_result(scalar=plan.plan_features[0]),
        create_mock_result(scalar=None),
        create_mock_result(scalar=sub),
        create_mock_result(scalar=None),
    ]

    reserve_payload = {
        "feature_key": "ai.tokens.gemini",
        "units": 1000,
        "ttl_minutes": 30,
    }

    with fastapi_dependency_overrides(
        app,
        user=user,
        org=org,
        role="OWNER",
        delegated_permissions=[Permission.BILLING_MANAGE.value],
        mock_db=mock_db,
    ):
        res_reserve = client.post("/api/v1/usage/reserve", json=reserve_payload)

    assert res_reserve.status_code == 201
    body_res = res_reserve.json()
    assert body_res["success"] is True
    assert body_res["data"]["status"] == "PENDING"
    assert body_res["data"]["reserved_units"] == 1000
    res_id = uuid.UUID(body_res["data"]["id"])

    # Step 2: Confirm quota settlement
    mock_reservation = UsageReservation(
        id=res_id,
        organization_id=org.id,
        subscription_id=sub.id,
        feature_key="ai.tokens.gemini",
        reserved_units=1000,
        confirmed_units=0,
        status=ReservationStatus.PENDING.value,
        expires_at=datetime.now(timezone.utc),
    )

    mock_db.execute.side_effect = [
        create_mock_result(scalar=mock_reservation),  # lookup reservation
        create_mock_result(scalar=None),  # aggregate adjustment
    ]

    with fastapi_dependency_overrides(
        app,
        user=user,
        org=org,
        role="OWNER",
        delegated_permissions=[Permission.BILLING_MANAGE.value],
        mock_db=mock_db,
    ):
        res_confirm = client.post(f"/api/v1/usage/confirm/{res_id}?actual_units=850")

    assert res_confirm.status_code == 200
    body_confirm = res_confirm.json()
    assert body_confirm["success"] is True
    assert body_confirm["data"]["units_confirmed"] == 850
    assert mock_reservation.status == "CONFIRMED"


def test_release_quota_reservation(client: TestClient) -> None:
    """Releasing a pending reservation marks RELEASED and frees reserved counter."""
    user = create_mock_user()
    org = create_mock_organization()
    res_id = uuid.uuid4()
    mock_reservation = UsageReservation(
        id=res_id,
        organization_id=org.id,
        subscription_id=uuid.uuid4(),
        feature_key="ai.image.generate",
        reserved_units=5,
        confirmed_units=0,
        status=ReservationStatus.PENDING.value,
        expires_at=datetime.now(timezone.utc),
    )

    mock_db = create_mock_db_session()
    mock_db.execute.side_effect = [
        create_mock_result(scalar=mock_reservation),
        create_mock_result(scalar=None),  # aggregate
    ]

    with fastapi_dependency_overrides(
        app,
        user=user,
        org=org,
        role="OWNER",
        delegated_permissions=[Permission.BILLING_MANAGE.value],
        mock_db=mock_db,
    ):
        res = client.post(f"/api/v1/usage/release/{res_id}")

    assert res.status_code == 200
    assert res.json()["data"]["status"] == "RELEASED"
    assert mock_reservation.status == "RELEASED"


def test_usage_summary_warning_threshold_detection(client: TestClient) -> None:
    """Usage summary flags warning_threshold_exceeded=True when consumed >= 80%."""
    user = create_mock_user()
    org = create_mock_organization()
    plan = create_mock_plan(
        code="PRO_TIER",
        features=[{"feature_key": "social.post.monthly", "allowance": 100, "is_unlimited": False}],
    )
    sub = create_mock_subscription(org.id, plan, status=SubscriptionStatus.ACTIVE.value)

    # 85 consumed out of 100 allowance -> 85% >= 80%
    agg = UsageAggregate(
        id=uuid.uuid4(),
        organization_id=org.id,
        subscription_id=sub.id,
        feature_key="social.post.monthly",
        billing_period_start=sub.current_period_start,
        billing_period_end=sub.current_period_end,
        units_consumed=85,
        units_reserved=0,
    )

    mock_db = create_mock_db_session()
    # 1. get_tenant_subscription
    # 2. plan with plan_features
    # 3. aggregates
    # 4. overrides
    mock_db.execute.side_effect = [
        create_mock_result(scalar=sub),
        create_mock_result(scalar=plan),
        create_mock_result(scalars=[agg]),
        create_mock_result(scalars=[]),
    ]

    with fastapi_dependency_overrides(
        app,
        user=user,
        org=org,
        role="OWNER",
        delegated_permissions=[Permission.BILLING_VIEW.value],
        mock_db=mock_db,
    ):
        res = client.get("/api/v1/usage/summary")

    assert res.status_code == 200
    body = res.json()
    assert body["success"] is True
    item = body["data"]["items"][0]
    assert item["consumed"] == 85
    assert item["allowance"] == 100
    assert item["warning_threshold_exceeded"] is True
