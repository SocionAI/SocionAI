"""
Unit Tests: Worker Distributed Locks, Partial Multi-Target Failure Isolation,
Crash Recovery & Ambiguous Reconciliation, Exponential Retry Backoff, and Notifications.
"""

from __future__ import annotations

import uuid
from datetime import datetime, timedelta, timezone
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from app.modules.billing.models import ReservationStatus, UsageReservation
from app.modules.publishing import service
from app.modules.publishing.models import ContentSchedule, PublishingTarget
from app.modules.publishing.ports import PublishingDispatchResult
from app.modules.publishing.state_machine import (
    FAILED,
    PARTIALLY_PUBLISHED,
    PUBLISHED,
    PUBLISHING,
    QUEUED,
    REQUIRES_ATTENTION,
    SCHEDULED,
)
from tests.tenancy_helpers import (
    create_mock_db_session,
    create_mock_organization,
    create_mock_result,
    create_mock_user,
)


def _sample_schedule_and_target(
    *, org_id: uuid.UUID, provider_key: str = "facebook", status: str = SCHEDULED
) -> tuple[ContentSchedule, PublishingTarget]:
    sched = ContentSchedule(
        id=uuid.uuid4(),
        organization_id=org_id,
        business_id=uuid.uuid4(),
        title="Omnichannel Release",
        base_body="Launch update",
        hashtags_json=["growth"],
        media_asset_ids_json=[],
        content_type="SOCIAL_POST",
        content_category="GENERAL",
        timezone="Asia/Kolkata",
        aggregate_status=status,
        source_mode="MANUAL",
        is_deleted=False,
        metadata_json={},
    )
    tgt = PublishingTarget(
        id=uuid.uuid4(),
        organization_id=org_id,
        schedule_id=sched.id,
        business_id=sched.business_id,
        provider_key=provider_key,
        external_account_ref_id=str(uuid.uuid4()),
        destination_label=f"Test {provider_key}",
        status=status,
        timezone="Asia/Kolkata",
        scheduled_at_utc=datetime.now(timezone.utc),
        attempt_count=0,
        max_attempts=3,
        is_deleted=False,
        platform_variant_payload_json={},
        media_asset_ids_json=[],
        warning_flags_json=[],
        provider_response_json={},
    )
    sched.targets = [tgt]
    return sched, tgt


@pytest.mark.asyncio
async def test_redis_lock_prevents_concurrent_duplicate_execution() -> None:
    db = create_mock_db_session()
    with patch.object(service, "_acquire_target_lock", new=AsyncMock(return_value=False)):
        res = await service._execute_target_internal(
            db, organization_id=uuid.uuid4(), target_id=uuid.uuid4()
        )
    assert res == "LOCKED_BY_OTHER_WORKER"
    db.execute.assert_not_called()


@pytest.mark.asyncio
async def test_partial_failure_isolation_and_retry_backoff() -> None:
    org = create_mock_organization()
    user = create_mock_user()
    from app.core.tenancy import TenantContext

    tc = TenantContext(user=user, organization=org, role="OWNER")
    sched, tgt_fb = _sample_schedule_and_target(
        org_id=org.id, provider_key="facebook", status=QUEUED
    )
    tgt_ig = PublishingTarget(
        id=uuid.uuid4(),
        organization_id=org.id,
        schedule_id=sched.id,
        business_id=sched.business_id,
        provider_key="instagram",
        external_account_ref_id=str(uuid.uuid4()),
        destination_label="@ig_demo",
        status=QUEUED,
        timezone="UTC",
        attempt_count=0,
        max_attempts=3,
        is_deleted=False,
        platform_variant_payload_json={},
        media_asset_ids_json=[],
        warning_flags_json=[],
        provider_response_json={},
    )
    tgt_fb.status = PUBLISHED
    tgt_fb.external_post_id = "fb_123"
    sched.targets = [tgt_fb, tgt_ig]

    db = create_mock_db_session()
    db.execute = AsyncMock(
        side_effect=[
            create_mock_result(scalar=tgt_ig),  # load target with FOR UPDATE
            create_mock_result(scalar=sched),  # load schedule
            create_mock_result(scalars=[]),  # approval gate workflow lookup
            create_mock_result(scalar=None),  # approval gate instance lookup
            create_mock_result(scalar=None),  # emit notification dedup lookup
        ]
    )
    q_res = UsageReservation(
        id=uuid.uuid4(),
        organization_id=org.id,
        subscription_id=uuid.uuid4(),
        feature_key="publishing.posts.monthly",
        reserved_units=1,
        status=ReservationStatus.PENDING.value,
        expires_at=datetime.now(timezone.utc),
    )

    ig_adapter = MagicMock()
    ig_adapter.publish = AsyncMock(
        return_value=PublishingDispatchResult(
            status="FAILED",
            error_code="RATE_LIMITED",
            error_message="429 Upstream limit reached",
            error_category="RATE_LIMITED",
            is_retryable=True,
            ambiguous_provider_state=False,
        )
    )

    with (
        patch.object(service, "_acquire_target_lock", new=AsyncMock(return_value=True)),
        patch.object(service, "_release_target_lock", new=AsyncMock()),
        patch.object(service.PublishingAdapterRegistry, "get_adapter", return_value=ig_adapter),
        patch.object(service, "reserve_quota", new=AsyncMock(return_value=q_res)),
        patch.object(service, "release_reservation", new=AsyncMock()) as release_mock,
    ):
        status_out = await service._execute_target_internal(
            db, organization_id=org.id, target_id=tgt_ig.id, tenant_context=tc
        )

    assert status_out == FAILED
    assert tgt_ig.attempt_count == 1
    assert tgt_ig.next_retry_at is not None  # Backoff scheduled (30s)
    # Parent keeps partial win!
    assert sched.aggregate_status == PARTIALLY_PUBLISHED
    assert tgt_fb.status == PUBLISHED
    release_mock.assert_awaited_once()


@pytest.mark.asyncio
async def test_permanent_auth_error_halts_retries_as_requires_attention() -> None:
    org = create_mock_organization()
    user = create_mock_user()
    from app.core.tenancy import TenantContext

    tc = TenantContext(user=user, organization=org, role="OWNER")
    sched, tgt = _sample_schedule_and_target(org_id=org.id, provider_key="linkedin", status=QUEUED)

    db = create_mock_db_session()
    db.execute = AsyncMock(
        side_effect=[
            create_mock_result(scalar=tgt),
            create_mock_result(scalar=sched),
            create_mock_result(scalars=[]),
            create_mock_result(scalar=None),
            create_mock_result(scalar=None),
        ]
    )
    q_res = UsageReservation(
        id=uuid.uuid4(),
        organization_id=org.id,
        subscription_id=uuid.uuid4(),
        feature_key="publishing.posts.monthly",
        reserved_units=1,
        status=ReservationStatus.PENDING.value,
        expires_at=datetime.now(timezone.utc),
    )

    adapter = MagicMock()
    adapter.publish = AsyncMock(
        return_value=PublishingDispatchResult(
            status="REQUIRES_ATTENTION",
            error_code="invalid_grant",
            error_message="Token expired",
            error_category="PERMANENT_AUTH",
            is_retryable=False,
            requires_reauth=True,
        )
    )

    with (
        patch.object(service, "_acquire_target_lock", new=AsyncMock(return_value=True)),
        patch.object(service, "_release_target_lock", new=AsyncMock()),
        patch.object(service.PublishingAdapterRegistry, "get_adapter", return_value=adapter),
        patch.object(service, "reserve_quota", new=AsyncMock(return_value=q_res)),
        patch.object(service, "release_reservation", new=AsyncMock()),
    ):
        status_out = await service._execute_target_internal(
            db, organization_id=org.id, target_id=tgt.id, tenant_context=tc
        )

    assert status_out == REQUIRES_ATTENTION
    assert tgt.next_retry_at is None
    assert sched.aggregate_status == REQUIRES_ATTENTION


@pytest.mark.asyncio
async def test_stale_recovery_and_ambiguous_reconcile_prevents_double_post() -> None:
    org = create_mock_organization()
    user = create_mock_user()
    from app.core.tenancy import TenantContext

    tc = TenantContext(user=user, organization=org, role="OWNER")
    sched, tgt = _sample_schedule_and_target(org_id=org.id, provider_key="x", status=PUBLISHING)
    tgt.started_at = datetime.now(timezone.utc) - timedelta(minutes=30)

    # Phase 1: Stale recovery sweep marks target SCHEDULED + ambiguous_provider_state=True
    db_rec = create_mock_db_session()
    db_rec.execute = AsyncMock(return_value=create_mock_result(scalars=[tgt]))
    rec_res = await service.recover_stale_targets_for_org(
        db_rec, organization_id=org.id, stale_minutes=15
    )
    assert rec_res["recovered_count"] == 1
    assert tgt.status == SCHEDULED
    assert tgt.ambiguous_provider_state is True

    # Phase 2: Re-execution reconciles FIRST and skips duplicate publish()!
    db_exec = create_mock_db_session()
    db_exec.execute = AsyncMock(
        side_effect=[
            create_mock_result(scalar=tgt),
            create_mock_result(scalar=sched),
            create_mock_result(scalars=[]),
            create_mock_result(scalar=None),
            create_mock_result(scalar=None),
        ]
    )
    x_adapter = MagicMock()
    x_adapter.reconcile = AsyncMock(
        return_value=PublishingDispatchResult(
            status=PUBLISHED,
            external_post_id="tweet_reconciled_99",
            external_post_url="https://x.com/i/web/status/tweet_reconciled_99",
            downstream_entity_type="XPost",
            downstream_entity_id=str(uuid.uuid4()),
        )
    )
    x_adapter.publish = AsyncMock()

    with (
        patch.object(service, "_acquire_target_lock", new=AsyncMock(return_value=True)),
        patch.object(service, "_release_target_lock", new=AsyncMock()),
        patch.object(service.PublishingAdapterRegistry, "get_adapter", return_value=x_adapter),
    ):
        status_out = await service._execute_target_internal(
            db_exec, organization_id=org.id, target_id=tgt.id, tenant_context=tc
        )

    assert status_out == PUBLISHED
    x_adapter.reconcile.assert_awaited_once()
    x_adapter.publish.assert_not_called()
    assert tgt.ambiguous_provider_state is False
    assert tgt.external_post_id == "tweet_reconciled_99"
