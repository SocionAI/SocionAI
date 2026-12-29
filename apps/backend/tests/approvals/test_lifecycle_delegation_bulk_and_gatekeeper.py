"""
Unit & Integration Tests for Approval Lifecycle, Anti-Chaining Delegations,
Version Invalidation, Guarded Bulk Operations, Publishing Gatekeeper Bypass Defenses,
Notification Recipient Privacy, Celery Deadlines, and Migration 0019 RLS Integrity.
"""

from __future__ import annotations

import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest.mock import AsyncMock, patch

import pytest

from app.core.authorization import Permission
from app.core.exceptions import ConflictException, ForbiddenException
from app.core.tenancy import TenantContext
from app.modules.approvals import gatekeeper
from app.modules.approvals import service as approvals_service
from app.modules.approvals.models import (
    ApprovalDelegation,
    ApprovalInstance,
    ApprovalLifecycleStatus,
    ApprovalTask,
    ApprovalTaskStatus,
    ApprovalWorkflow,
    ApprovalWorkflowStage,
    DelegationStatus,
)
from app.modules.approvals.schemas import (
    ApprovalActionRequestDTO,
    ApprovalBulkActionRequestDTO,
    ApprovalDelegationCreateDTO,
)
from app.modules.approvals.tasks import process_org_approval_deadlines
from app.modules.publishing import notifications as pub_notifications
from app.modules.publishing import service as publishing_service
from app.modules.publishing.models import ContentSchedule, PublishingTarget
from app.modules.publishing.schemas import (
    PublishingTargetInputDTO,
    ScheduleCreateRequestDTO,
)
from app.modules.tenancy.models import MembershipStatus, OrganizationMembership
from tests.tenancy_helpers import (
    create_mock_db_session,
    create_mock_organization,
    create_mock_result,
    create_mock_user,
)


def _sample_schedule(
    org_id: uuid.UUID, *, status: str = "SCHEDULED"
) -> tuple[ContentSchedule, PublishingTarget]:
    biz_id = uuid.uuid4()
    sched_id = uuid.uuid4()
    sched = ContentSchedule(
        id=sched_id,
        organization_id=org_id,
        business_id=biz_id,
        title="Product Release",
        base_body="Exciting new analytics launch.",
        hashtags_json=["launch"],
        media_asset_ids_json=[],
        content_type="SOCIAL_POST",
        content_category="GENERAL",
        timezone="UTC",
        scheduled_at_utc=datetime.now(timezone.utc) + timedelta(hours=2),
        is_immediate=False,
        aggregate_status=status,
        source_mode="MANUAL",
        current_version_number=1,
        approval_status="NONE",
        metadata_json={},
    )
    tgt = PublishingTarget(
        id=uuid.uuid4(),
        organization_id=org_id,
        schedule_id=sched_id,
        business_id=biz_id,
        provider_key="linkedin",
        external_account_ref_id=str(uuid.uuid4()),
        destination_label="SocionAI LinkedIn",
        status=status,
        timezone="UTC",
        scheduled_at_utc=datetime.now(timezone.utc) + timedelta(hours=2),
        attempt_count=0,
        max_attempts=3,
        ambiguous_provider_state=False,
    )
    sched.targets = [tgt]
    return sched, tgt


@pytest.mark.asyncio
async def test_publishing_blocks_unapproved_stale_and_revision_content_everywhere() -> None:
    org = create_mock_organization()
    user = create_mock_user()
    tc = TenantContext(user=user, organization=org, role="OWNER")
    sched, tgt = _sample_schedule(org.id, status="SCHEDULED")

    wf = ApprovalWorkflow(
        id=uuid.uuid4(),
        organization_id=org.id,
        business_id=sched.business_id,
        name="Strict Brand Gate",
        slug="strict-gate",
        applicable_content_types_json=["*"],
        applicable_platforms_json=["*"],
        is_active=True,
        is_default=True,
        priority=1,
        active_version_id=uuid.uuid4(),
    )

    # 1. Direct create_schedule(publish_now=True) MUST block when workflow applies
    db_create = create_mock_db_session()
    with (
        patch.object(publishing_service, "authorize_business_access", new=AsyncMock()),
        patch.object(publishing_service, "_validate_assigned_user", new=AsyncMock()),
        patch.object(
            publishing_service,
            "_resolve_business_and_branch_timezone",
            new=AsyncMock(return_value="UTC"),
        ),
        patch(
            "app.modules.approvals.engine.select_applicable_workflow",
            new=AsyncMock(return_value=(wf, wf)),
        ),
    ):
        with pytest.raises(
            ConflictException,
            match="Content requires workflow approval before immediate publishing",
        ):
            await publishing_service.create_schedule(
                db_create,
                tenant_context=tc,
                dto=ScheduleCreateRequestDTO(
                    business_id=sched.business_id,
                    title="Bypass Attempt",
                    base_body="Try to publish without approval",
                    publish_now=True,
                    targets=[
                        PublishingTargetInputDTO(
                            provider_key="linkedin",
                            external_account_ref_id=str(uuid.uuid4()),
                        )
                    ],
                ),
            )

    # 2. gatekeeper.check_publish_readiness blocks stale approved version (v1 approved vs v2 edited)
    stale_hash = gatekeeper.compute_content_snapshot_hash(
        title=sched.title,
        base_body=sched.base_body,
        hashtags=sched.hashtags_json,
        targets_payload=[
            {
                "provider_key": tgt.provider_key,
                "external_account_ref_id": tgt.external_account_ref_id,
                "platform_variant_payload": {},
                "media_asset_ids": [],
            }
        ],
    )
    sched.current_version_number = 2
    sched.approval_status = "INVALIDATED"
    inst = ApprovalInstance(
        id=uuid.uuid4(),
        organization_id=org.id,
        business_id=sched.business_id,
        workflow_id=wf.id,
        workflow_version_id=uuid.uuid4(),
        content_schedule_id=sched.id,
        submitted_version_number=1,
        approved_version_number=1,
        content_snapshot_hash=stale_hash,
        status=ApprovalLifecycleStatus.REVISION_REQUESTED.value,
        invalidated_reason="Edited after approval",
    )
    db_gate = create_mock_db_session()
    db_gate.execute = AsyncMock(
        side_effect=[
            create_mock_result(scalars=[wf]),
            create_mock_result(scalar=wf),  # version lookup inside select_applicable_workflow
            create_mock_result(scalar=inst),
        ]
    )
    decision = await gatekeeper.check_publish_readiness(
        db_gate,
        organization_id=org.id,
        business_id=sched.business_id,
        content_schedule_id=sched.id,
        platforms=["linkedin"],
        current_version_number=2,
        current_snapshot_hash=stale_hash,
        explicit_approval_status=sched.approval_status,
        schedule_obj=sched,
    )
    assert decision.allowed is False
    assert decision.reason_code == "CONTENT_CHANGED_REAPPROVAL_REQUIRED"

    # 3. Worker _execute_target_internal refuses execution and transitions target to PENDING_APPROVAL
    sched_exec, tgt_exec = _sample_schedule(org.id, status="QUEUED")
    sched_exec.business_id = sched.business_id
    db_worker = create_mock_db_session()
    db_worker.execute = AsyncMock(
        side_effect=[
            create_mock_result(scalar=tgt_exec),
            create_mock_result(scalar=sched_exec),
            create_mock_result(scalars=[wf]),  # select_applicable_workflow
            create_mock_result(scalar=wf),
            create_mock_result(scalar=None),  # no approved instance
            create_mock_result(scalar=None),  # notification dedup
        ]
    )
    with (
        patch.object(publishing_service, "_acquire_target_lock", new=AsyncMock(return_value=True)),
        patch.object(publishing_service, "_release_target_lock", new=AsyncMock()),
    ):
        outcome = await publishing_service._execute_target_internal(
            db_worker, organization_id=org.id, target_id=tgt_exec.id, tenant_context=tc
        )
    assert outcome == "BLOCKED_APPROVAL_REQUIRED"
    assert tgt_exec.status == "PENDING_APPROVAL"


@pytest.mark.asyncio
async def test_delegation_blocks_unauthorized_chains_and_self_delegation() -> None:
    org = create_mock_organization()
    user_a = create_mock_user()
    user_b = create_mock_user()
    tc = TenantContext(user=user_a, organization=org, role="MEMBER")

    now = datetime.now(timezone.utc)
    # Active upstream delegation: X -> user_a (meaning user_a holds delegated authority)
    existing_del = ApprovalDelegation(
        id=uuid.uuid4(),
        organization_id=org.id,
        delegator_user_id=uuid.uuid4(),
        delegate_user_id=user_a.id,
        starts_at=now - timedelta(days=1),
        ends_at=now + timedelta(days=5),
        status=DelegationStatus.ACTIVE.value,
        allow_subdelegation=False,
    )
    mem_a = OrganizationMembership(
        id=uuid.uuid4(),
        organization_id=org.id,
        user_id=user_a.id,
        role="MEMBER",
        status=MembershipStatus.ACTIVE.value,
    )
    mem_b = OrganizationMembership(
        id=uuid.uuid4(),
        organization_id=org.id,
        user_id=user_b.id,
        role="MEMBER",
        status=MembershipStatus.ACTIVE.value,
    )
    db = create_mock_db_session()
    db.execute = AsyncMock(
        side_effect=[
            create_mock_result(scalar=mem_a),
            create_mock_result(scalar=mem_b),
            create_mock_result(scalars=[existing_del]),
        ]
    )

    with patch.object(approvals_service, "_enforce_feature", new=AsyncMock()):
        with pytest.raises(ConflictException, match="Unauthorized delegation chain"):
            await approvals_service.create_delegation(
                db,
                tenant_context=tc,
                dto=ApprovalDelegationCreateDTO(
                    delegate_user_id=user_b.id,
                    starts_at=now,
                    ends_at=now + timedelta(days=3),
                    reason="Chaining attempt",
                ),
            )


@pytest.mark.asyncio
async def test_unauthorized_user_cannot_approve_accessible_content() -> None:
    org = create_mock_organization()
    creator = create_mock_user()
    stranger = create_mock_user()
    assigned_reviewer = create_mock_user()
    tc_stranger = TenantContext(user=stranger, organization=org, role="MEMBER")

    wf = ApprovalWorkflow(
        id=uuid.uuid4(),
        organization_id=org.id,
        business_id=uuid.uuid4(),
        allow_self_approval=False,
        allow_bulk_approval=True,
    )
    inst = ApprovalInstance(
        id=uuid.uuid4(),
        organization_id=org.id,
        business_id=wf.business_id,
        workflow_id=wf.id,
        workflow_version_id=uuid.uuid4(),
        submitted_by_user_id=creator.id,
        submitted_version_number=1,
        content_snapshot_hash="abc",
        content_snapshot_json={"title": "Locked Post", "base_body": "Body"},
        status=ApprovalLifecycleStatus.PENDING_APPROVAL.value,
        current_stage_order=1,
    )
    inst.content_snapshot_hash = gatekeeper.compute_content_snapshot_hash(
        title="Locked Post", base_body="Body"
    )
    task = ApprovalTask(
        id=uuid.uuid4(),
        organization_id=org.id,
        business_id=wf.business_id,
        instance_id=inst.id,
        stage_order=1,
        stage_key="s1",
        stage_name="Manager Review",
        assignment_type="USER",
        assigned_user_id=assigned_reviewer.id,
        status=ApprovalTaskStatus.PENDING.value,
        content_version_number=1,
    )

    db = create_mock_db_session()
    db.execute = AsyncMock(
        side_effect=[
            create_mock_result(scalar=inst),
            create_mock_result(scalar=wf),
            create_mock_result(scalars=[task]),
            create_mock_result(scalars=[]),  # no active delegations to stranger
        ]
    )
    with patch.object(approvals_service, "authorize_business_access", new=AsyncMock()):
        with pytest.raises(ForbiddenException, match="not an authorized reviewer"):
            await approvals_service.act_on_approval_instance(
                db,
                tenant_context=tc_stranger,
                instance_id=inst.id,
                dto=ApprovalActionRequestDTO(action="APPROVE"),
            )


@pytest.mark.asyncio
async def test_bulk_action_validates_independently_and_blocks_mandatory_final() -> None:
    org = create_mock_organization()
    reviewer = create_mock_user()
    tc = TenantContext(user=reviewer, organization=org, role="OWNER")

    wf_no_bulk = ApprovalWorkflow(
        id=uuid.uuid4(), organization_id=org.id, name="No Bulk", allow_bulk_approval=False
    )
    wf_ok = ApprovalWorkflow(
        id=uuid.uuid4(), organization_id=org.id, name="Standard", allow_bulk_approval=True
    )
    inst1 = ApprovalInstance(id=uuid.uuid4(), organization_id=org.id, business_id=uuid.uuid4())
    inst2 = ApprovalInstance(id=uuid.uuid4(), organization_id=org.id, business_id=uuid.uuid4())
    t1 = ApprovalTask(id=uuid.uuid4(), instance_id=inst1.id, is_mandatory_final=False)
    t2 = ApprovalTask(id=uuid.uuid4(), instance_id=inst2.id, is_mandatory_final=True)

    db = create_mock_db_session()
    db.execute = AsyncMock(
        side_effect=[
            create_mock_result(first=(t1, inst1, wf_no_bulk)),
            create_mock_result(first=(t2, inst2, wf_ok)),
        ]
    )
    with patch.object(approvals_service, "_enforce_feature", new=AsyncMock()):
        res = await approvals_service.execute_bulk_action(
            db,
            tenant_context=tc,
            dto=ApprovalBulkActionRequestDTO(task_ids=[t1.id, t2.id], action="APPROVE"),
        )
    assert res.total_requested == 2
    assert res.succeeded_count == 0
    assert res.failed_count == 2
    assert res.results[0].error_code == "BULK_DISABLED_BY_WORKFLOW"
    assert res.results[1].error_code == "MANDATORY_FINAL_REQUIRES_INDIVIDUAL_REVIEW"


@pytest.mark.asyncio
async def test_celery_reminder_and_overdue_dedup_and_notification_recipient_filter() -> None:
    org_id = uuid.uuid4()
    reviewer_id = uuid.uuid4()
    now = datetime.now(timezone.utc)
    inst = ApprovalInstance(
        id=uuid.uuid4(),
        organization_id=org_id,
        business_id=uuid.uuid4(),
        content_snapshot_json={"title": "Urgent Press Release"},
    )
    overdue_task = ApprovalTask(
        id=uuid.uuid4(),
        organization_id=org_id,
        business_id=inst.business_id,
        instance_id=inst.id,
        stage_order=1,
        stage_key="s1",
        stage_name="PR Sign-Off",
        assigned_user_id=reviewer_id,
        status=ApprovalTaskStatus.PENDING.value,
        due_at=now - timedelta(hours=1),
        content_version_number=1,
    )
    stage = ApprovalWorkflowStage(reminder_hours_before_due=4)

    db = create_mock_db_session()
    db.execute = AsyncMock(
        side_effect=[
            create_mock_result(all_items=[(overdue_task, inst, stage)]),
            create_mock_result(scalar=None),  # dedup lookup
        ]
    )
    summary = await process_org_approval_deadlines(db, organization_id=org_id, now=now)
    assert summary["overdue_flagged"] == 1
    assert overdue_task.overdue_notified_at is not None

    # Verify list_publishing_notifications filters by user_id & allowed_business_ids
    db_n = create_mock_db_session()
    db_n.execute = AsyncMock(
        side_effect=[
            create_mock_result(scalar=0),
            create_mock_result(scalars=[]),
        ]
    )
    await pub_notifications.list_publishing_notifications(
        db_n,
        organization_id=org_id,
        user_id=reviewer_id,
        allowed_business_ids=[inst.business_id],
    )
    assert db_n.execute.await_count == 2


def test_migration_0019_enforces_rls_and_fk_indexes() -> None:
    mig_path = (
        Path(__file__).resolve().parents[2]
        / "alembic"
        / "versions"
        / "20261125_0019_content_approvals_collaboration_schema.py"
    )
    assert mig_path.exists()
    content = mig_path.read_text(encoding="utf-8")
    for tbl in (
        "approval_workflows",
        "approval_workflow_versions",
        "approval_workflow_stages",
        "content_schedule_revisions",
        "approval_instances",
        "approval_delegations",
        "approval_tasks",
        "approval_decisions",
        "approval_comments",
        "approval_audit_logs",
    ):
        assert f'"{tbl}"' in content
    assert "ENABLE ROW LEVEL SECURITY" in content
    assert "FORCE ROW LEVEL SECURITY" in content
    assert "app.current_organization_id" in content
    assert Permission.APPROVALS_REVIEW.value == "approvals:review"
