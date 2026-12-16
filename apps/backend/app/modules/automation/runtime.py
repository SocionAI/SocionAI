"""Durable event fan-out and one-step worker execution with bounded recovery."""

from __future__ import annotations

import asyncio
import uuid
from datetime import datetime, timedelta, timezone

from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.common.events import DomainEvent, event_lineage, publish_business_event
from app.core.exceptions import BasePlatformException, ConflictException, ForbiddenException
from app.core.tenancy import resolve_active_tenant_context
from app.modules.automation.actions import execute_action, resolve_action_payload
from app.modules.automation.models import (
    AutomationRun,
    AutomationStep,
    AutomationVersion,
    AutomationWorkflow,
)
from app.modules.automation.schemas import Graph, compute_next_scheduled_at, evaluate_condition
from app.modules.automation.service import (
    LIMITS,
    TERMINAL,
    enqueue_run,
    ensure_execution_entitlement,
    require,
    tenant_lock,
)
from app.modules.business.services import authorize_business_access, automation_business_scope

LEASE_SECONDS = 240


async def dispatch_events(
    db: AsyncSession, organization_id: uuid.UUID, *, now: datetime | None = None
) -> int:
    """Outbox fan-out and due schedules commit atomically with execution identities."""
    now = now or datetime.now(timezone.utc)
    await tenant_lock(db, organization_id)
    workflows = list(
        (
            await db.execute(
                select(AutomationWorkflow)
                .where(
                    AutomationWorkflow.organization_id == organization_id,
                    AutomationWorkflow.status == "ACTIVE",
                )
                .with_for_update(skip_locked=True)
            )
        ).scalars()
    )
    versions = {}
    dispatched = 0
    for workflow in workflows:
        version = (
            await db.execute(
                select(AutomationVersion).where(
                    AutomationVersion.organization_id == organization_id,
                    AutomationVersion.workflow_id == workflow.id,
                    AutomationVersion.revision == workflow.active_revision,
                )
            )
        ).scalar_one()
        versions[workflow.id] = version
        if workflow.next_scheduled_at and workflow.next_scheduled_at <= now:
            scheduled_ts = workflow.next_scheduled_at
            event_id = await publish_business_event(
                db,
                organization_id=organization_id,
                business_id=workflow.business_id,
                event_type="schedule",
                event_key=f"schedule:{workflow.id}:{workflow.active_revision}:{scheduled_ts.isoformat()}",
                facts={
                    "business_id": str(workflow.business_id),
                    "occurred_at": scheduled_ts.isoformat(),
                },
            )
            event = await db.get(DomainEvent, event_id)
            try:
                await enqueue_run(db, workflow, version, event)
            except ConflictException, ForbiddenException:
                # Keep accepted predecessors and leave this event pending. A full
                # tenant allowance must not roll back an entire fan-out batch.
                await db.flush()
                return dispatched
            event.dispatched_at = now
            trigger_node = next(
                (n for n in version.graph.get("nodes", []) if n.get("type") == "TRIGGER"),
                {},
            )
            workflow.next_scheduled_at = compute_next_scheduled_at(
                trigger_node.get("config") or {}, after=now
            )
            dispatched += 1
    await db.flush()
    events = list(
        (
            await db.execute(
                select(DomainEvent)
                .where(
                    DomainEvent.organization_id == organization_id,
                    DomainEvent.dispatched_at.is_(None),
                )
                .order_by(DomainEvent.created_at)
                .limit(50)
                .with_for_update(skip_locked=True)
            )
        ).scalars()
    )
    for event in events:
        if event.event_type not in {"manual", "schedule"}:
            for workflow in workflows:
                version = versions[workflow.id]
                if (
                    version.graph["trigger"] == event.event_type
                    and workflow.business_id == event.business_id
                ):
                    try:
                        await enqueue_run(db, workflow, version, event)
                    except ConflictException, ForbiddenException:
                        await db.flush()
                        return dispatched
        event.dispatched_at = now
        dispatched += 1
    await db.flush()
    return dispatched


async def claim_run(
    db: AsyncSession, organization_id: uuid.UUID, *, now: datetime
) -> tuple[uuid.UUID, uuid.UUID] | None:
    """Tenant lock makes the configured concurrency cap atomic across workers."""
    await tenant_lock(db, organization_id)
    inactive = (
        await db.execute(
            select(AutomationRun, AutomationWorkflow.status)
            .join(
                AutomationWorkflow,
                (AutomationWorkflow.id == AutomationRun.workflow_id)
                & (AutomationWorkflow.organization_id == AutomationRun.organization_id),
            )
            .where(
                AutomationRun.organization_id == organization_id,
                AutomationRun.status == "RUNNING",
                AutomationRun.lease_until <= now,
                AutomationWorkflow.status != "ACTIVE",
            )
            .with_for_update(of=AutomationRun, skip_locked=True)
        )
    ).all()
    for stale_run, workflow_status in inactive:
        _finish(stale_run, "CANCELLED" if workflow_status == "ARCHIVED" else "QUEUED", now)
    await db.flush()
    active = int(
        (
            await db.scalar(
                select(func.count())
                .select_from(AutomationRun)
                .where(
                    AutomationRun.organization_id == organization_id,
                    AutomationRun.status == "RUNNING",
                )
            )
        )
        or 0
    )
    # Expired, still-locked effects consume capacity. Only an unlocked stale
    # RUNNING row can be recovered when the tenant is already at its limit.
    recovery_only = active >= LIMITS["concurrent_runs"]
    run = (
        await db.execute(
            select(AutomationRun)
            .join(
                AutomationWorkflow,
                (AutomationWorkflow.id == AutomationRun.workflow_id)
                & (AutomationWorkflow.organization_id == AutomationRun.organization_id),
            )
            .where(
                AutomationRun.organization_id == organization_id,
                AutomationWorkflow.status == "ACTIVE",
                AutomationRun.status == "RUNNING" if recovery_only else True,
                AutomationRun.status.in_(
                    ["QUEUED", "RUNNING", "WAITING", "WAITING_APPROVAL", "RETRYING"]
                ),
                or_(AutomationRun.wake_at.is_(None), AutomationRun.wake_at <= now),
                or_(AutomationRun.lease_until.is_(None), AutomationRun.lease_until <= now),
            )
            .order_by(AutomationRun.created_at)
            .limit(1)
            .with_for_update(of=AutomationRun, skip_locked=True)
        )
    ).scalar_one_or_none()
    if run is None:
        return None
    token = uuid.uuid4()
    run.status, run.lease_token, run.lease_until = (
        "RUNNING",
        token,
        now + timedelta(seconds=LEASE_SECONDS),
    )
    run.started_at = run.started_at or now
    await db.flush()
    return run.id, token


def _finish(run: AutomationRun, status: str, now: datetime, code: str | None = None) -> None:
    run.status, run.error_code = status, code
    run.lease_token, run.lease_until = None, None
    run.completed_at = now if status in TERMINAL else None


async def _domain_step(
    sessions: async_sessionmaker[AsyncSession],
    *,
    organization_id: uuid.UUID,
    actor_user_id: uuid.UUID,
    business_id: uuid.UUID,
    run_id: uuid.UUID | None = None,
    operation_id: uuid.UUID,
    node: object,
    event: DomainEvent,
) -> dict:
    from app.core.database import bind_organization_context

    async with sessions() as db:
        await bind_organization_context(db, organization_id)
        ctx = await resolve_active_tenant_context(
            db, organization_id=organization_id, user_id=actor_user_id
        )
        require(ctx, "automation:execute")
        await authorize_business_access(db, ctx, business_id, "automation:execute")
        token = event_lineage.set((event.root_event_id, event.depth))
        try:
            if node.type == "ACTION":
                step_outputs: dict[str, dict] = {}
                if run_id is not None:
                    prior_steps = (
                        await db.execute(
                            select(AutomationStep).where(
                                AutomationStep.organization_id == organization_id,
                                AutomationStep.run_id == run_id,
                                AutomationStep.status == "COMPLETED",
                            )
                        )
                    ).scalars()
                    step_outputs = {
                        s.node_id: dict(s.output) for s in prior_steps if isinstance(s.output, dict)
                    }
                result = await execute_action(
                    db,
                    tenant_context=ctx,
                    business_id=business_id,
                    action=node.config["action"],
                    payload=resolve_action_payload(
                        node.config["payload"], event.payload, step_outputs=step_outputs
                    ),
                    operation_id=operation_id,
                )
            else:
                require(ctx, "approvals:submit")
                from app.modules.approvals.service import ensure_automation_approval

                result = await ensure_automation_approval(
                    db,
                    tenant_context=ctx,
                    operation_id=operation_id,
                    workflow_id=uuid.UUID(node.config["workflow_id"])
                    if node.config.get("workflow_id")
                    else None,
                )
            await db.commit()
            return result
        finally:
            event_lineage.reset(token)


async def advance_claim(
    sessions: async_sessionmaker[AsyncSession],
    *,
    organization_id: uuid.UUID,
    run_id: uuid.UUID,
    token: uuid.UUID,
    now: datetime | None = None,
) -> str:
    """A controller row lock spans each action, while domain services own their commits.

    Recovery uses stable operation keys. Uncertain AI provider requests are held
    for review. Controller locks also prevent expired leases overlapping an action.
    """
    from app.core.database import bind_organization_context

    fixed_now = now
    now = now or datetime.now(timezone.utc)
    async with sessions() as db:
        await bind_organization_context(db, organization_id)
        run = (
            await db.execute(
                select(AutomationRun)
                .where(AutomationRun.organization_id == organization_id, AutomationRun.id == run_id)
                .with_for_update(skip_locked=True)
            )
        ).scalar_one_or_none()
        if run is None or run.lease_token != token or run.status != "RUNNING":
            return "STALE"
        workflow = await db.get(AutomationWorkflow, run.workflow_id)
        if workflow.status != "ACTIVE":
            _finish(run, "CANCELLED" if workflow.status == "ARCHIVED" else "QUEUED", now)
            await db.commit()
            return run.status
        version = await db.get(AutomationVersion, run.version_id)
        graph = Graph.model_validate(version.graph)
        node = next(n for n in graph.nodes if n.id == run.cursor)
        event = await db.get(DomainEvent, run.event_id)
        step = (
            await db.execute(
                select(AutomationStep).where(
                    AutomationStep.organization_id == organization_id,
                    AutomationStep.run_id == run.id,
                    AutomationStep.node_id == node.id,
                )
            )
        ).scalar_one_or_none()
        if step is None:
            # Stable identity is also the domain action's idempotency key.
            step = AutomationStep(
                id=uuid.uuid5(run.id, node.id),
                organization_id=organization_id,
                tenant_id=organization_id,
                run_id=run.id,
                node_id=node.id,
                node_type=node.type,
                started_at=now,
            )
            db.add(step)
            await db.flush()
        try:
            ctx = await resolve_active_tenant_context(
                db, organization_id=organization_id, user_id=run.actor_user_id
            )
            require(ctx, "automation:execute")
            await ensure_execution_entitlement(db, organization_id)
            if workflow.business_id not in await automation_business_scope(
                db, ctx, "automation:execute"
            ):
                from app.core.exceptions import ForbiddenException

                raise ForbiddenException("Business-wide automation execution access is required.")
        except BasePlatformException:
            step.status, step.error_code, step.completed_at = "FAILED", "ACTOR_ACCESS_REVOKED", now
            _finish(run, "BLOCKED", now, "ACTOR_ACCESS_REVOKED")
            await db.commit()
            return run.status
        # Persist the attempt before executing a separately committed public service.
        # The controller lock is reacquired immediately afterwards and token checked.
        if node.type not in {"ACTION", "APPROVAL"} and step.attempts == 0:
            step.attempts = 1
        previous_status = step.status
        if (
            previous_status == "RUNNING"
            and node.type == "ACTION"
            and node.config["action"] == "generate_copy"
        ):
            step.status, step.error_code, step.completed_at = (
                "FAILED",
                "ACTION_OUTCOME_UNCERTAIN",
                now,
            )
            _finish(run, "DEAD_LETTER", now, step.error_code)
            await db.commit()
            return run.status
        if node.type in {"ACTION", "APPROVAL"}:
            step.status = "RUNNING"
            if not (node.type == "APPROVAL" and previous_status == "WAITING"):
                step.attempts += 1
            step.started_at = step.started_at or now
            await db.commit()
            run = (
                await db.execute(
                    select(AutomationRun)
                    .where(
                        AutomationRun.id == run_id, AutomationRun.organization_id == organization_id
                    )
                    .with_for_update()
                )
            ).scalar_one()
            await db.refresh(step)
            if run.status != "RUNNING" or run.lease_token != token:
                return "STALE"
        try:
            if node.type in {"ACTION", "APPROVAL"}:
                result = await asyncio.wait_for(
                    _domain_step(
                        sessions,
                        organization_id=organization_id,
                        actor_user_id=run.actor_user_id,
                        business_id=workflow.business_id,
                        run_id=run.id,
                        operation_id=step.id,
                        node=node,
                        event=event,
                    ),
                    timeout=180,
                )
                now = fixed_now or datetime.now(timezone.utc)
                step.output = result
                if node.type == "APPROVAL" and result["status"] != "APPROVED":
                    if result["status"] in {"REJECTED", "EXPIRED", "WITHDRAWN", "CANCELLED"}:
                        raise ConflictException("Approval was not granted.")
                    step.status = "WAITING"
                    run.wake_at = now + timedelta(seconds=30)
                    _finish(run, "WAITING_APPROVAL", now)
                    await db.commit()
                    return run.status
                next_node = node.next
            elif node.type == "DELAY" and previous_status != "WAITING":
                step.status, step.started_at = "WAITING", now
                run.wake_at = now + timedelta(seconds=node.config["seconds"])
                _finish(run, "WAITING", now)
                await db.commit()
                return run.status
            elif node.type == "CONDITION":
                matched = evaluate_condition(node.config, event.payload)
                step.output = {"matched": matched}
                next_node = node.on_true if matched else node.on_false
            else:
                next_node = node.next
            step.status, step.completed_at = "COMPLETED", now
            step.error_code = None
            if node.type in {"COMPLETE", "FAIL"}:
                _finish(
                    run,
                    "COMPLETED" if node.type == "COMPLETE" else "FAILED",
                    now,
                    "WORKFLOW_FAILURE" if node.type == "FAIL" else None,
                )
            else:
                run.cursor, run.wake_at = next_node, None
                _finish(run, "QUEUED", now)
        except Exception as exc:
            now = fixed_now or datetime.now(timezone.utc)
            # Only classification is persisted. Provider exceptions may contain secrets.
            permanent = isinstance(exc, BasePlatformException) and exc.status_code < 500
            uncertain = node.type == "ACTION" and node.config["action"] == "generate_copy"
            step.error_code = (
                "ACTION_OUTCOME_UNCERTAIN"
                if uncertain
                else "ACTION_REJECTED"
                if permanent
                else "ACTION_TEMPORARILY_UNAVAILABLE"
            )
            step.status, step.completed_at = "FAILED", now
            run.error_code = step.error_code
            if (
                node.on_failure
                and (permanent or step.attempts >= LIMITS["max_attempts"])
                and not uncertain
            ):
                run.cursor, run.wake_at = node.on_failure, None
                _finish(run, "QUEUED", now)
            elif not permanent and not uncertain and step.attempts < LIMITS["max_attempts"]:
                run.wake_at = now + timedelta(seconds=min(900, 15 * 2 ** max(0, step.attempts - 1)))
                _finish(run, "RETRYING", now, step.error_code)
            else:
                _finish(
                    run,
                    "DEAD_LETTER" if uncertain or not permanent else "FAILED",
                    now,
                    step.error_code,
                )
        await db.commit()
        return run.status


async def process_organization(
    sessions: async_sessionmaker[AsyncSession],
    organization_id: uuid.UUID,
    *,
    budget: int = 20,
    now: datetime | None = None,
) -> dict:
    from app.core.database import bind_organization_context

    async with sessions() as db:
        await bind_organization_context(db, organization_id)
        try:
            dispatched = await dispatch_events(db, organization_id, now=now)
            await db.commit()
        except ConflictException, BasePlatformException:
            await db.rollback()
            dispatched = 0
    statuses = []
    for _ in range(min(budget, 40)):
        async with sessions() as db:
            await bind_organization_context(db, organization_id)
            claim = await claim_run(db, organization_id, now=now or datetime.now(timezone.utc))
            await db.commit()
        if claim is None:
            break
        statuses.append(
            await advance_claim(
                sessions, organization_id=organization_id, run_id=claim[0], token=claim[1], now=now
            )
        )
    return {"dispatched": dispatched, "steps_processed": len(statuses), "statuses": statuses}
