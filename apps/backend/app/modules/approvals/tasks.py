"""
Celery Background Sweep & Org Tasks for Content Approval Deadlines,
Deduplicated Reminders, Overdue Escalation, and Optional Expiration.
"""

from __future__ import annotations

import asyncio
import uuid
from datetime import datetime, timedelta, timezone
from typing import Any

from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.pool import NullPool

from app.core.celery_app import celery_app
from app.core.config import get_settings
from app.core.logging import get_logger
from app.modules.integrations.tasks import _with_tenant_async_session

logger = get_logger("socionai.approvals.tasks")


async def process_org_approval_deadlines(
    db: AsyncSession, *, organization_id: uuid.UUID, now: datetime | None = None
) -> dict[str, int]:
    """Evaluates due dates on open approval tasks and emits deduplicated reminders & overdue alerts."""
    from app.modules.approvals.models import (
        ApprovalAuditLog,
        ApprovalInstance,
        ApprovalLifecycleStatus,
        ApprovalTask,
        ApprovalTaskStatus,
        ApprovalWorkflowStage,
    )
    from app.modules.approvals.state_machine import ACTIONABLE_TASK_STATUSES
    from app.modules.publishing.models import ContentSchedule, PublishingNotificationType
    from app.modules.publishing.notifications import emit_publishing_notification

    current_time = now or datetime.now(timezone.utc)
    reminders_sent = 0
    overdue_flagged = 0
    expired_count = 0

    rows = (
        await db.execute(
            select(ApprovalTask, ApprovalInstance, ApprovalWorkflowStage)
            .join(ApprovalInstance, ApprovalInstance.id == ApprovalTask.instance_id)
            .outerjoin(ApprovalWorkflowStage, ApprovalWorkflowStage.id == ApprovalTask.stage_id)
            .where(
                ApprovalTask.organization_id == organization_id,
                ApprovalTask.status.in_(list(ACTIONABLE_TASK_STATUSES)),
                ApprovalInstance.is_deleted.is_(False),
                ApprovalTask.due_at.is_not(None),
            )
        )
    ).all()

    for task, inst, stage in rows:
        assert task.due_at is not None
        content_title = str((inst.content_snapshot_json or {}).get("title") or "Untitled Content")
        recipient = task.delegated_to_user_id or task.assigned_user_id

        # Check upcoming reminder trigger
        rem_hours = (
            stage.reminder_hours_before_due
            if stage and stage.reminder_hours_before_due is not None
            else 4
        )
        reminder_at = task.due_at - timedelta(hours=rem_hours)
        if task.reminder_sent_at is None and reminder_at <= current_time < task.due_at:
            task.reminder_sent_at = current_time
            reminders_sent += 1
            await emit_publishing_notification(
                db,
                organization_id=organization_id,
                notification_type=PublishingNotificationType.APPROVAL_REMINDER.value,
                title=f"Approval Reminder: {content_title}",
                message=f"Approval task for stage '{task.stage_name}' is due at {task.due_at.isoformat()}.",
                severity="WARNING",
                business_id=inst.business_id,
                recipient_user_id=recipient,
                schedule_id=inst.content_schedule_id,
                approval_instance_id=inst.id,
                dedup_key=f"appr_rem:{task.id}:v{task.content_version_number}",
                metadata={"task_id": str(task.id), "stage_order": task.stage_order},
                request_email_hook=True,
            )

        # Check overdue escalation
        if task.due_at <= current_time:
            if task.overdue_notified_at is None:
                task.overdue_notified_at = current_time
                overdue_flagged += 1
                await emit_publishing_notification(
                    db,
                    organization_id=organization_id,
                    notification_type=PublishingNotificationType.APPROVAL_OVERDUE.value,
                    title=f"Overdue Approval: {content_title}",
                    message=f"Approval task '{task.stage_name}' passed its deadline ({task.due_at.isoformat()}).",
                    severity="ERROR",
                    business_id=inst.business_id,
                    recipient_user_id=recipient,
                    schedule_id=inst.content_schedule_id,
                    approval_instance_id=inst.id,
                    dedup_key=f"appr_overdue:{task.id}:v{task.content_version_number}",
                    metadata={"task_id": str(task.id), "stage_order": task.stage_order},
                    request_email_hook=True,
                )
                db.add(
                    ApprovalAuditLog(
                        organization_id=organization_id,
                        business_id=inst.business_id,
                        location_id=inst.location_id,
                        instance_id=inst.id,
                        workflow_id=inst.workflow_id,
                        action="APPROVAL_TASK_OVERDUE",
                        resource_type="approval_task",
                        resource_id=str(task.id),
                        severity="WARNING",
                        details_json={"due_at": task.due_at.isoformat()},
                    )
                )

            # Auto-expire only if explicitly configured in instance metadata
            expire_after_hours = (inst.metadata_json or {}).get("auto_expire_after_overdue_hours")
            if expire_after_hours is not None:
                cutoff = task.due_at + timedelta(hours=float(expire_after_hours))
                if current_time >= cutoff:
                    task.status = ApprovalTaskStatus.EXPIRED.value
                    inst.status = ApprovalLifecycleStatus.EXPIRED.value
                    inst.completed_at = current_time
                    expired_count += 1
                    if inst.content_schedule_id is not None:
                        sched = (
                            await db.execute(
                                select(ContentSchedule).where(
                                    ContentSchedule.id == inst.content_schedule_id,
                                    ContentSchedule.organization_id == organization_id,
                                )
                            )
                        ).scalar_one_or_none()
                        if sched is not None:
                            sched.approval_status = ApprovalLifecycleStatus.EXPIRED.value

    await db.flush()
    return {
        "reminders_sent": reminders_sent,
        "overdue_flagged": overdue_flagged,
        "expired_count": expired_count,
    }


async def _find_orgs_with_pending_approvals() -> list[str]:
    settings = get_settings()
    engine = create_async_engine(settings.DATABASE_URL, poolclass=NullPool)
    session_factory = async_sessionmaker(bind=engine, class_=AsyncSession, expire_on_commit=False)
    try:
        async with session_factory() as db:
            from app.modules.approvals.models import ApprovalTask
            from app.modules.approvals.state_machine import ACTIONABLE_TASK_STATUSES
            from app.modules.tenancy.models import Organization

            org_ids = list(
                (
                    await db.execute(
                        select(Organization.id).where(Organization.is_deleted.is_(False))
                    )
                )
                .scalars()
                .all()
            )
            active_orgs: list[str] = []
            for oid in org_ids:
                await db.execute(
                    text("SELECT set_config('app.current_organization_id', :org_id, true);"),
                    {"org_id": str(oid)},
                )
                found = (
                    await db.execute(
                        select(ApprovalTask.id)
                        .where(
                            ApprovalTask.organization_id == oid,
                            ApprovalTask.status.in_(list(ACTIONABLE_TASK_STATUSES)),
                            ApprovalTask.due_at.is_not(None),
                        )
                        .limit(1)
                    )
                ).scalar_one_or_none()
                if found is not None:
                    active_orgs.append(str(oid))
            return active_orgs
    finally:
        await engine.dispose()


@celery_app.task(
    name="app.modules.approvals.tasks.process_org_approval_deadlines_task",
    bind=True,
)
def process_org_approval_deadlines_task(self, organization_id: str) -> dict[str, Any]:
    async def _run(db: AsyncSession) -> dict[str, Any]:
        res = await process_org_approval_deadlines(db, organization_id=uuid.UUID(organization_id))
        await db.commit()
        return res

    return asyncio.run(_with_tenant_async_session(organization_id, _run))


@celery_app.task(
    name="app.modules.approvals.tasks.run_approval_reminders_and_expirations_sweep_task",
    bind=True,
)
def run_approval_reminders_and_expirations_sweep_task(self) -> dict[str, Any]:
    org_ids = asyncio.run(_find_orgs_with_pending_approvals())
    for oid in org_ids:
        process_org_approval_deadlines_task.delay(oid)
    return {"dispatched_orgs": len(org_ids)}
