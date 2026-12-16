"""Authorized workflow lifecycle, quotas, monitoring and immutable versions."""

from __future__ import annotations

import hashlib
import json
import uuid
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

from sqlalchemy import func, select, text, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.common.events import EVENT_TYPES, DomainEvent, publish_business_event
from app.common.pagination import ListQueryParams, paginate_select
from app.core.authorization import PermissionDeniedException
from app.core.config import get_settings
from app.core.entitlements import check_entitlement
from app.core.exceptions import (
    ConflictException,
    ForbiddenException,
    ResourceNotFoundException,
    ValidationException,
)
from app.core.tenancy import TenantContext
from app.modules.automation.models import (
    AutomationCommand,
    AutomationRun,
    AutomationStep,
    AutomationVersion,
    AutomationWorkflow,
)
from app.modules.automation.schemas import (
    ACTION_PERMISSIONS,
    AsmrYouTubeShortsPresetRequest,
    Graph,
    LandingPageCroPresetRequest,
    Lifecycle,
    LinkedInAutopilotPresetRequest,
    ProcessImprovementPresetRequest,
    RunControl,
    WorkflowCreate,
    WorkflowUpdate,
)
from app.modules.business.services import (
    authorize_business_access,
    automation_business_scope,
    get_business,
)

TERMINAL = frozenset({"COMPLETED", "FAILED", "DEAD_LETTER", "CANCELLED", "BLOCKED"})
LIMITS = {
    "max_nodes": 40,
    "max_attempts": 3,
    "workflows": 100,
    "runs_per_day": 1000,
    "concurrent_runs": 20,
}
AVAILABLE_TRIGGERS = set(EVENT_TYPES)


def allowed(ctx: TenantContext, permission: str) -> bool:
    return ctx.has_permission(permission) and (
        not ctx.is_agency_delegate or permission in ctx.delegated_permissions
    )


def require(ctx: TenantContext, permission: str) -> None:
    if not allowed(ctx, permission):
        raise PermissionDeniedException(permission)


def serialize(row: object) -> dict:
    """Return persisted scalars only; credentials and internal lease tokens stay private."""
    data = {}
    for column in row.__table__.columns:
        if column.name in {
            "tenant_id",
            "organization_id",
            "lease_token",
            "lease_until",
            "idempotency_key",
        }:
            continue
        value = getattr(row, column.name)
        data[column.name] = (
            value.isoformat()
            if isinstance(value, datetime)
            else str(value)
            if isinstance(value, uuid.UUID)
            else value
        )
    return data


async def tenant_lock(db: AsyncSession, organization_id: uuid.UUID) -> None:
    await db.execute(
        text("SELECT pg_advisory_xact_lock(hashtextextended(:key, 0))"),
        {"key": f"automation:{organization_id}"},
    )


async def command_receipt(
    db: AsyncSession, ctx: TenantContext, key: uuid.UUID, operation: str, payload: dict
) -> tuple[str, dict | None]:
    await tenant_lock(db, ctx.organization.id)
    digest = hashlib.sha256(
        json.dumps(
            {"operation": operation, "payload": payload}, sort_keys=True, default=str
        ).encode()
    ).hexdigest()
    row = (
        await db.execute(
            select(AutomationCommand).where(
                AutomationCommand.organization_id == ctx.organization.id,
                AutomationCommand.command_key == key,
            )
        )
    ).scalar_one_or_none()
    if row:
        if row.actor_user_id != ctx.user.id or row.request_hash != digest:
            raise ConflictException("This request key belongs to a different operation.")
        return digest, row.response
    return digest, None


async def save_receipt(
    db: AsyncSession, ctx: TenantContext, key: uuid.UUID, digest: str, response: dict
) -> dict:
    db.add(
        AutomationCommand(
            organization_id=ctx.organization.id,
            tenant_id=ctx.organization.id,
            command_key=key,
            request_hash=digest,
            actor_user_id=ctx.user.id,
            response=response,
        )
    )
    await db.flush()
    return response


async def get_workflow(
    db: AsyncSession, ctx: TenantContext, workflow_id: uuid.UUID, *, lock: bool = False
) -> AutomationWorkflow:
    require(ctx, "automation:view")
    stmt = select(AutomationWorkflow).where(
        AutomationWorkflow.organization_id == ctx.organization.id,
        AutomationWorkflow.id == workflow_id,
    )
    if lock:
        stmt = stmt.with_for_update()
    row = (await db.execute(stmt)).scalar_one_or_none()
    if row is None:
        raise ResourceNotFoundException("Workflow")
    if row.business_id not in await automation_business_scope(db, ctx, "automation:view"):
        raise ForbiddenException("Business-wide automation access is required.")
    return row


async def validate_permissions(
    db: AsyncSession, ctx: TenantContext, business_id: uuid.UUID, graph: Graph
) -> None:
    await get_business(db, business_id, organization_id=ctx.organization.id)
    if business_id not in await automation_business_scope(db, ctx, "automation:manage"):
        raise ForbiddenException("Business-wide automation management is required.")
    if graph.trigger not in AVAILABLE_TRIGGERS:
        raise ValidationException("This trigger is not connected to a verified event producer.")
    for node in graph.nodes:
        if node.type == "ACTION":
            require(ctx, ACTION_PERMISSIONS[node.config["action"]])
            target_business = node.config["payload"].get("business_id")
            if target_business and str(target_business) != str(business_id):
                raise ValidationException("Action business must match the workflow business.")
        elif node.type == "APPROVAL":
            require(ctx, "approvals:submit")


async def authorize_workflow_operation(
    db: AsyncSession, ctx: TenantContext, workflow: AutomationWorkflow, permission: str
) -> None:
    require(ctx, permission)
    if workflow.business_id not in await automation_business_scope(db, ctx, permission):
        raise ForbiddenException("Your business role does not allow this workflow operation.")


async def check_run_quota(db: AsyncSession, organization_id: uuid.UUID) -> None:
    now = datetime.now(timezone.utc)
    count = int(
        (
            await db.scalar(
                select(func.count())
                .select_from(AutomationRun)
                .where(
                    AutomationRun.organization_id == organization_id,
                    AutomationRun.created_at
                    >= now.replace(hour=0, minute=0, second=0, microsecond=0),
                )
            )
        )
        or 0
    )
    if count >= LIMITS["runs_per_day"]:
        raise ConflictException("The daily automation execution limit has been reached.")
    await ensure_execution_entitlement(db, organization_id, requested_units=1)


async def ensure_execution_entitlement(
    db: AsyncSession, organization_id: uuid.UUID, *, requested_units: int = 0
) -> None:
    if get_settings().ENABLE_SANDBOX_MODE:
        return
    from app.modules.tenancy.services import get_organization_by_id

    organization = await get_organization_by_id(db, organization_id)
    decision = await check_entitlement(
        db, organization_id, "automation.runs.monthly", requested_units=requested_units
    )
    if decision.code == "SUBSCRIPTION_REQUIRED" and organization.org_type in {
        "INTERNAL",
        "ENTERPRISE",
        "INTERNAL_ENTERPRISE",
    }:
        return
    if not decision.is_allowed:
        raise ForbiddenException("Your plan does not currently allow automation executions.")


async def create_workflow(
    db: AsyncSession, ctx: TenantContext, dto: WorkflowCreate, key: uuid.UUID
) -> dict:
    require(ctx, "automation:manage")
    await validate_permissions(db, ctx, dto.business_id, dto.graph)
    digest, receipt = await command_receipt(db, ctx, key, "create", dto.model_dump(mode="json"))
    if receipt is not None:
        return receipt
    count = int(
        (
            await db.scalar(
                select(func.count())
                .select_from(AutomationWorkflow)
                .where(
                    AutomationWorkflow.organization_id == ctx.organization.id,
                    AutomationWorkflow.status != "ARCHIVED",
                )
            )
        )
        or 0
    )
    if count >= LIMITS["workflows"]:
        raise ConflictException("The workflow limit has been reached.")
    row = AutomationWorkflow(
        organization_id=ctx.organization.id,
        tenant_id=ctx.organization.id,
        business_id=dto.business_id,
        owner_user_id=ctx.user.id,
        name=dto.name.strip(),
        description=dto.description,
        draft_graph=dto.graph.model_dump(mode="json"),
        idempotency_key=str(key),
    )
    db.add(row)
    await db.flush()
    return await save_receipt(db, ctx, key, digest, serialize(row))


async def update_workflow(
    db: AsyncSession,
    ctx: TenantContext,
    workflow_id: uuid.UUID,
    dto: WorkflowUpdate,
    key: uuid.UUID,
) -> dict:
    require(ctx, "automation:manage")
    row = await get_workflow(db, ctx, workflow_id)
    await validate_permissions(db, ctx, row.business_id, dto.graph)
    digest, receipt = await command_receipt(
        db, ctx, key, f"update:{workflow_id}", dto.model_dump(mode="json")
    )
    if receipt is not None:
        return receipt
    await db.refresh(row, with_for_update=True)
    if row.revision != dto.expected_revision or row.status == "ARCHIVED":
        raise ConflictException("The workflow changed. Reload it before saving.")
    row.name, row.description, row.draft_graph = (
        dto.name.strip(),
        dto.description,
        dto.graph.model_dump(mode="json"),
    )
    row.revision += 1
    await db.flush()
    return await save_receipt(db, ctx, key, digest, serialize(row))


async def lifecycle(
    db: AsyncSession, ctx: TenantContext, workflow_id: uuid.UUID, dto: Lifecycle, key: uuid.UUID
) -> dict:
    require(ctx, "automation:manage")
    row = await get_workflow(db, ctx, workflow_id)
    await authorize_workflow_operation(db, ctx, row, "automation:manage")
    digest, receipt = await command_receipt(
        db, ctx, key, f"lifecycle:{workflow_id}", dto.model_dump(mode="json")
    )
    if receipt is not None:
        return receipt
    await db.refresh(row, with_for_update=True)
    if row.revision != dto.expected_revision or row.status == "ARCHIVED":
        raise ConflictException("The workflow changed or was archived. Reload it first.")
    if dto.action == "duplicate":
        copy = await create_workflow(
            db,
            ctx,
            WorkflowCreate(
                business_id=row.business_id,
                name=f"{row.name[:150]} copy",
                description=row.description,
                graph=Graph.model_validate(row.draft_graph),
            ),
            uuid.uuid5(key, "duplicate"),
        )
        return await save_receipt(db, ctx, key, digest, copy)
    if dto.action == "activate":
        await ensure_execution_entitlement(db, ctx.organization.id)
        graph = Graph.model_validate(row.draft_graph)
        await validate_permissions(db, ctx, row.business_id, graph)
        if row.active_revision != row.revision:
            db.add(
                AutomationVersion(
                    organization_id=ctx.organization.id,
                    tenant_id=ctx.organization.id,
                    workflow_id=row.id,
                    revision=row.revision,
                    graph=graph.model_dump(mode="json"),
                    published_by_user_id=ctx.user.id,
                )
            )
        row.active_revision = row.revision
        row.owner_user_id = ctx.user.id
        row.status = "ACTIVE"
        root = next(n for n in graph.nodes if n.type == "TRIGGER")
        row.next_scheduled_at = (
            datetime.fromisoformat(root.config["scheduled_at"])
            if graph.trigger == "schedule"
            else None
        )
        if row.next_scheduled_at and row.next_scheduled_at <= datetime.now(timezone.utc):
            raise ValidationException("Choose a future scheduled time before activation.")
    else:
        row.status = "PAUSED" if dto.action == "pause" else "ARCHIVED"
        row.next_scheduled_at = None
        if dto.action == "archive":
            await db.execute(
                update(AutomationRun)
                .where(
                    AutomationRun.organization_id == ctx.organization.id,
                    AutomationRun.workflow_id == row.id,
                    AutomationRun.status.not_in(TERMINAL),
                )
                .values(
                    status="CANCELLED",
                    completed_at=datetime.now(timezone.utc),
                    lease_token=None,
                    lease_until=None,
                )
            )
    await db.flush()
    return await save_receipt(db, ctx, key, digest, serialize(row))


async def create_run(
    db: AsyncSession, ctx: TenantContext, workflow_id: uuid.UUID, facts: dict, key: uuid.UUID
) -> dict:
    require(ctx, "automation:execute")
    row = await get_workflow(db, ctx, workflow_id)
    await authorize_workflow_operation(db, ctx, row, "automation:execute")
    digest, receipt = await command_receipt(db, ctx, key, f"run:{workflow_id}", facts)
    if receipt is not None:
        return receipt
    await db.refresh(row, with_for_update=True)
    if row.status != "ACTIVE" or row.active_revision is None:
        raise ConflictException("Activate this workflow before starting a run.")
    version = (
        await db.execute(
            select(AutomationVersion).where(
                AutomationVersion.organization_id == ctx.organization.id,
                AutomationVersion.workflow_id == row.id,
                AutomationVersion.revision == row.active_revision,
            )
        )
    ).scalar_one()
    if version.graph["trigger"] != "manual":
        raise ValidationException("This workflow starts from its configured event source.")
    if facts.get("business_id") and facts["business_id"] != str(row.business_id):
        raise ValidationException("Event business must match the workflow business.")
    event_id = await publish_business_event(
        db,
        organization_id=ctx.organization.id,
        business_id=row.business_id,
        event_type="manual",
        event_key=f"manual:{key}",
        facts={**facts, "business_id": str(row.business_id)},
    )
    event = await db.get(DomainEvent, event_id)
    run = await enqueue_run(db, row, version, event)
    return await save_receipt(db, ctx, key, digest, serialize(run))


async def enqueue_run(
    db: AsyncSession, workflow: AutomationWorkflow, version: AutomationVersion, event: DomainEvent
) -> AutomationRun:
    existing = (
        await db.execute(
            select(AutomationRun).where(
                AutomationRun.organization_id == workflow.organization_id,
                AutomationRun.workflow_id == workflow.id,
                AutomationRun.root_event_id == event.root_event_id,
            )
        )
    ).scalar_one_or_none()
    if existing:
        return existing
    await check_run_quota(db, workflow.organization_id)
    graph = Graph.model_validate(version.graph)
    run = AutomationRun(
        organization_id=workflow.organization_id,
        tenant_id=workflow.organization_id,
        workflow_id=workflow.id,
        version_id=version.id,
        event_id=event.id,
        root_event_id=event.root_event_id,
        actor_user_id=workflow.owner_user_id,
        cursor=next(n.id for n in graph.nodes if n.type == "TRIGGER"),
    )
    db.add(run)
    await db.flush()
    if not get_settings().ENABLE_SANDBOX_MODE:
        from app.modules.billing.schemas import UsageRecordCreateDTO
        from app.modules.billing.services import get_tenant_subscription, record_usage_event

        if await get_tenant_subscription(db, workflow.organization_id):
            await record_usage_event(
                db,
                workflow.organization_id,
                UsageRecordCreateDTO(
                    feature_key="automation.runs.monthly",
                    units_consumed=1,
                    idempotency_key=f"automation-run:{run.id}",
                    metadata={"run_id": str(run.id)},
                ),
                actor_user_id=run.actor_user_id,
                auto_commit=False,
            )
    return run


async def get_run(
    db: AsyncSession, ctx: TenantContext, run_id: uuid.UUID, *, lock: bool = False
) -> AutomationRun:
    stmt = select(AutomationRun).where(
        AutomationRun.organization_id == ctx.organization.id, AutomationRun.id == run_id
    )
    if lock:
        stmt = stmt.with_for_update()
    run = (await db.execute(stmt)).scalar_one_or_none()
    if run is None:
        raise ResourceNotFoundException("Execution")
    await get_workflow(db, ctx, run.workflow_id)
    return run


async def run_detail(db: AsyncSession, ctx: TenantContext, run_id: uuid.UUID) -> dict:
    run = await get_run(db, ctx, run_id)
    steps = (
        (
            await db.execute(
                select(AutomationStep)
                .where(
                    AutomationStep.organization_id == ctx.organization.id,
                    AutomationStep.run_id == run.id,
                )
                .order_by(AutomationStep.created_at)
            )
        )
        .scalars()
        .all()
    )
    version = await db.get(AutomationVersion, run.version_id)
    labels = {
        node["id"]: node.get("label") or node["type"].title() for node in version.graph["nodes"]
    }
    return {
        "run": {**serialize(run), "workflow_revision": version.revision},
        "steps": [
            {**serialize(step), "node_label": labels.get(step.node_id, step.node_type.title())}
            for step in steps
        ],
    }


async def control_run(
    db: AsyncSession, ctx: TenantContext, run_id: uuid.UUID, dto: RunControl, key: uuid.UUID
) -> dict:
    require(ctx, "automation:execute")
    run = await get_run(db, ctx, run_id)
    workflow = await get_workflow(db, ctx, run.workflow_id)
    await authorize_workflow_operation(db, ctx, workflow, "automation:execute")
    digest, receipt = await command_receipt(db, ctx, key, f"control:{run_id}", dto.model_dump())
    if receipt is not None:
        return receipt
    run = await get_run(db, ctx, run_id, lock=True)
    if dto.action == "cancel" and run.status not in TERMINAL:
        run.status, run.completed_at = "CANCELLED", datetime.now(timezone.utc)
    elif dto.action == "pause" and run.status not in TERMINAL:
        run.status = "PAUSED"
    elif dto.action == "resume" and run.status == "PAUSED":
        run.status = "QUEUED"
    elif dto.action == "retry" and run.status in {"FAILED", "DEAD_LETTER"}:
        step = (
            await db.execute(
                select(AutomationStep).where(
                    AutomationStep.organization_id == ctx.organization.id,
                    AutomationStep.run_id == run.id,
                    AutomationStep.node_id == run.cursor,
                )
            )
        ).scalar_one_or_none()
        if run.retry_count >= 3 or (step and step.error_code == "ACTION_OUTCOME_UNCERTAIN"):
            raise ConflictException("This execution requires review and cannot be safely retried.")
        if step:
            step.status, step.attempts, step.error_code, step.completed_at = (
                "PENDING",
                0,
                None,
                None,
            )
        run.status, run.completed_at, run.error_code, run.wake_at = "QUEUED", None, None, None
        run.retry_count += 1
    else:
        raise ConflictException("This control is unavailable for the execution's current state.")
    run.lease_token, run.lease_until = None, None
    await db.flush()
    return await save_receipt(db, ctx, key, digest, serialize(run))


async def list_rows(
    db: AsyncSession,
    ctx: TenantContext,
    model: type,
    params: ListQueryParams,
    *,
    workflow_id: uuid.UUID | None = None,
    status: str | None = None,
) -> tuple[list[dict], dict]:
    require(ctx, "automation:view")
    stmt = select(model).where(model.organization_id == ctx.organization.id)
    visible = await automation_business_scope(db, ctx, "automation:view")
    if model is AutomationWorkflow:
        stmt = stmt.where(AutomationWorkflow.business_id.in_(visible))
        if params.search:
            stmt = stmt.where(AutomationWorkflow.name.ilike(f"%{params.search}%"))
    else:
        stmt = stmt.join(
            AutomationWorkflow,
            (AutomationWorkflow.id == AutomationRun.workflow_id)
            & (AutomationWorkflow.organization_id == AutomationRun.organization_id),
        )
        stmt = stmt.where(AutomationWorkflow.business_id.in_(visible))
        if workflow_id:
            await get_workflow(db, ctx, workflow_id)
            stmt = stmt.where(AutomationRun.workflow_id == workflow_id)
    if status:
        stmt = stmt.where(model.status == status)
    rows, meta = await paginate_select(
        db,
        stmt,
        params=params,
        allowed_sort_columns={
            "created_at": model.created_at,
            "updated_at": model.updated_at,
            "status": model.status,
            "id": model.id,
        },
    )
    return [serialize(row) for row in rows], meta.model_dump(mode="json")


async def dashboard(db: AsyncSession, ctx: TenantContext) -> dict:
    require(ctx, "automation:view")
    visible = await automation_business_scope(db, ctx, "automation:view")
    workflow_ids = select(AutomationWorkflow.id).where(
        AutomationWorkflow.organization_id == ctx.organization.id,
        AutomationWorkflow.business_id.in_(visible),
    )
    workflow_counts = dict(
        (
            await db.execute(
                select(AutomationWorkflow.status, func.count())
                .where(
                    AutomationWorkflow.organization_id == ctx.organization.id,
                    AutomationWorkflow.business_id.in_(visible),
                )
                .group_by(AutomationWorkflow.status)
            )
        ).all()
    )
    counts = dict(
        (
            await db.execute(
                select(AutomationRun.status, func.count())
                .where(
                    AutomationRun.organization_id == ctx.organization.id,
                    AutomationRun.workflow_id.in_(workflow_ids),
                )
                .group_by(AutomationRun.status)
            )
        ).all()
    )
    runs, _ = await list_rows(db, ctx, AutomationRun, ListQueryParams(page_size=10))
    return {
        "workflows": sum(workflow_counts.values()),
        "active_workflows": workflow_counts.get("ACTIVE", 0),
        "total_runs": sum(counts.values()),
        "failed_runs": sum(counts.get(s, 0) for s in {"FAILED", "DEAD_LETTER", "BLOCKED"}),
        "pending_approvals": counts.get("WAITING_APPROVAL", 0),
        "completed_runs": counts.get("COMPLETED", 0),
        "recent_runs": runs,
    }


def capabilities(ctx: TenantContext) -> dict:
    return {
        "triggers": [
            {
                "key": key,
                "label": key.replace(".", " ").replace("_", " ").title(),
                "available": key in AVAILABLE_TRIGGERS,
                "reason": None
                if key in AVAILABLE_TRIGGERS
                else "An event producer has not been connected.",
            }
            for key in sorted(EVENT_TYPES)
        ],
        "actions": [
            {
                "key": key,
                "label": key.replace("_", " ").title(),
                "available": allowed(ctx, permission),
                "reason": None
                if allowed(ctx, permission)
                else "Your role does not allow this action.",
            }
            for key, permission in ACTION_PERMISSIONS.items()
        ]
        + [
            {"key": key, "label": label, "available": False, "reason": reason}
            for key, label, reason in [
                (
                    "email",
                    "Marketing email",
                    "A verified marketing consent and delivery contract is required.",
                ),
                (
                    "whatsapp",
                    "WhatsApp template",
                    "Template, opt-in and wallet checks must be connected.",
                ),
                ("webhook", "Outbound webhook", "An approved destination contract is required."),
            ]
        ],
        "permissions": {
            name: allowed(ctx, f"automation:{name}") for name in ("view", "manage", "execute")
        },
        "limits": LIMITS,
    }


async def approval_target_snapshot(
    db: AsyncSession, ctx: TenantContext, operation_id: uuid.UUID
) -> tuple[uuid.UUID, dict]:
    """Public read contract used by the approvals domain; no cross-module table query."""
    step = (
        await db.execute(
            select(AutomationStep).where(
                AutomationStep.organization_id == ctx.organization.id,
                AutomationStep.id == operation_id,
                AutomationStep.node_type == "APPROVAL",
            )
        )
    ).scalar_one_or_none()
    if step is None:
        raise ResourceNotFoundException("Automation approval step")
    run = await get_run(db, ctx, step.run_id)
    workflow = await get_workflow(db, ctx, run.workflow_id)
    await authorize_business_access(db, ctx, workflow.business_id, "approvals:submit")
    return workflow.business_id, {
        "title": f"Approve automation: {workflow.name}",
        "base_body": f"Execution {run.id}; approval step {step.node_id}; version {run.version_id}.",
        "content_type": "AUTOMATION",
        "platforms": ["automation"],
        "hashtags": [],
        "targets": [],
    }


async def approval_event_lineage(
    db: AsyncSession, organization_id: uuid.UUID, operation_id: uuid.UUID
) -> tuple[uuid.UUID, int]:
    """Keep a human approval's resulting event in the original automation lineage."""
    step = (
        await db.execute(
            select(AutomationStep).where(
                AutomationStep.organization_id == organization_id, AutomationStep.id == operation_id
            )
        )
    ).scalar_one()
    run = (
        await db.execute(
            select(AutomationRun).where(
                AutomationRun.organization_id == organization_id, AutomationRun.id == step.run_id
            )
        )
    ).scalar_one()
    event = (
        await db.execute(
            select(DomainEvent).where(
                DomainEvent.organization_id == organization_id, DomainEvent.id == run.event_id
            )
        )
    ).scalar_one()
    return event.root_event_id, event.depth


async def admin_overview(db: AsyncSession) -> dict:
    """Bounded aggregate inspection under the caller's verified platform permission."""
    from app.core.database import bind_organization_context
    from app.modules.tenancy.services import list_all_organizations

    organizations = await list_all_organizations(db, limit=501)
    result = {
        key: 0
        for key in (
            "workflows",
            "active_workflows",
            "total_runs",
            "failed_runs",
            "pending_approvals",
            "completed_runs",
            "queued_runs",
        )
    }
    for organization in organizations[:500]:
        await bind_organization_context(db, organization.id)
        workflows = dict(
            (
                await db.execute(
                    select(AutomationWorkflow.status, func.count())
                    .where(AutomationWorkflow.organization_id == organization.id)
                    .group_by(AutomationWorkflow.status)
                )
            ).all()
        )
        runs = dict(
            (
                await db.execute(
                    select(AutomationRun.status, func.count())
                    .where(AutomationRun.organization_id == organization.id)
                    .group_by(AutomationRun.status)
                )
            ).all()
        )
        result["workflows"] += sum(workflows.values())
        result["active_workflows"] += workflows.get("ACTIVE", 0)
        result["total_runs"] += sum(runs.values())
        result["failed_runs"] += sum(runs.get(s, 0) for s in {"FAILED", "DEAD_LETTER", "BLOCKED"})
        result["pending_approvals"] += runs.get("WAITING_APPROVAL", 0)
        result["completed_runs"] += runs.get("COMPLETED", 0)
        result["queued_runs"] += sum(
            runs.get(s, 0) for s in {"QUEUED", "RUNNING", "RETRYING", "WAITING"}
        )
    return {
        **result,
        "organizations_scanned": min(len(organizations), 500),
        "partial": len(organizations) > 500,
    }


def build_landing_page_cro_graph(dto: LandingPageCroPresetRequest) -> Graph:
    """Build a 4-node n8n-3100-compatible Landing Page CRO Audit workflow graph."""
    trigger_config: dict = {}
    if dto.cadence in ("daily", "weekly"):
        try:
            tz = ZoneInfo(dto.timezone)
        except Exception:
            tz = timezone.utc
        now_local = datetime.now(tz)
        candidate = now_local.replace(hour=dto.hour, minute=dto.minute, second=0, microsecond=0)
        if candidate <= now_local:
            candidate += timedelta(days=1)
        trigger_config["scheduled_at"] = candidate.isoformat()

    nodes: list[dict] = [
        {
            "id": "trigger",
            "type": "TRIGGER",
            "label": "Landing Page URL Trigger",
            "config": trigger_config,
            "next": "fetch",
        },
        {
            "id": "fetch",
            "type": "ACTION",
            "label": "Fetch & Extract Landing Page HTML",
            "config": {
                "action": "fetch_landing_page",
                "payload": {"url": dto.url},
            },
            "next": "analyze",
        },
        {
            "id": "analyze",
            "type": "ACTION",
            "label": "Analyze Landing Page with OpenAI (CRO)",
            "config": {
                "action": "analyze_landing_page_cro",
                "payload": {
                    "business_id": str(dto.business_id),
                    "url": dto.url,
                    "fetched_page": {
                        "url": dto.url,
                        "final_url": "$steps.fetch.final_url",
                        "signals": "$steps.fetch.signals",
                    },
                    **({"website_id": str(dto.website_id)} if dto.website_id else {}),
                    **({"target_audience": dto.target_audience} if dto.target_audience else {}),
                    **({"conversion_goal": dto.conversion_goal} if dto.conversion_goal else {}),
                    "provider_key": dto.provider_key,
                    "model_key": dto.model_key,
                    "save_recommendations": dto.save_recommendations,
                },
            },
            "next": "notify",
        },
        {
            "id": "notify",
            "type": "ACTION",
            "label": "Send CRO Audit Notification",
            "config": {
                "action": "notification",
                "payload": {
                    "title": f"Landing Page CRO Audit Ready ({dto.url[:80]})",
                    "message": "$steps.analyze.roast_summary",
                },
            },
            "next": "done",
        },
        {
            "id": "done",
            "type": "COMPLETE",
            "label": "CRO Audit Complete",
            "config": {},
        },
    ]
    trigger_type = "schedule" if dto.cadence in ("daily", "weekly") else "manual"
    return Graph.model_validate({"trigger": trigger_type, "nodes": nodes})


async def create_landing_page_cro_preset(
    db: AsyncSession,
    ctx: TenantContext,
    dto: LandingPageCroPresetRequest,
    key: uuid.UUID,
) -> dict:
    """Create (and optionally activate) a turnkey Landing Page CRO Analyzer workflow."""
    graph = build_landing_page_cro_graph(dto)
    created = await create_workflow(
        db,
        ctx,
        WorkflowCreate(
            business_id=dto.business_id,
            name=dto.name,
            description=(
                "Fetches landing page HTML safely, runs an OpenAI CRO roast & 10-point "
                "optimization audit, and delivers actionable recommendations."
            ),
            graph=graph,
        ),
        key,
    )
    if dto.activate_immediately and created.get("status") != "ACTIVE":
        wf_id = uuid.UUID(str(created["id"]))
        return await lifecycle(
            db,
            ctx,
            wf_id,
            Lifecycle(action="activate", expected_revision=int(created["revision"])),
            uuid.uuid5(key, "activate"),
        )
    return created


def build_linkedin_autopilot_graph(dto: LinkedInAutopilotPresetRequest) -> Graph:
    """Build a scheduled or manual LinkedIn AI Autopilot workflow graph."""
    trigger_type = "schedule" if dto.cadence in ("daily", "weekly") else "manual"
    trigger_config: dict = {}
    if dto.cadence in ("daily", "weekly"):
        trigger_config = {
            "cadence": dto.cadence,
            "recurrence": {
                "cadence": dto.cadence,
                "timezone": dto.timezone,
                "hour": dto.hour,
                "minute": dto.minute,
                "days_of_week": sorted(set(dto.days_of_week)) if dto.cadence == "weekly" else [],
            },
        }
    nodes: list[dict] = [
        {
            "id": "trigger",
            "type": "TRIGGER",
            "label": "LinkedIn Autopilot Schedule",
            "config": trigger_config,
            "next": "research",
        },
        {
            "id": "research",
            "type": "ACTION",
            "label": "Research LinkedIn Topic & Hook",
            "config": {
                "action": "research_linkedin_topic",
                "payload": {
                    "business_id": str(dto.business_id),
                    **({"industry": dto.industry} if dto.industry else {}),
                    **({"audience": dto.audience} if dto.audience else {}),
                    **({"tone": dto.tone} if dto.tone else {}),
                    **({"writing_style": dto.writing_style} if dto.writing_style else {}),
                    "provider_key": dto.provider_key,
                    **({"model_key": dto.model_key} if dto.model_key else {}),
                },
            },
            "next": "copy",
        },
        {
            "id": "copy",
            "type": "ACTION",
            "label": "Write LinkedIn Post Copy",
            "config": {
                "action": "generate_copy",
                "payload": {
                    "business_id": str(dto.business_id),
                    "platform": "linkedin",
                    "target_platforms": ["linkedin"],
                    "topic": "$steps.research.topic",
                    **({"tone_override": dto.tone} if dto.tone else {}),
                    **({"target_audience_override": dto.audience} if dto.audience else {}),
                    **({"additional_instructions": dto.writing_style} if dto.writing_style else {}),
                    **({"provider_key": dto.provider_key} if dto.provider_key else {}),
                    **({"model_key": dto.model_key} if dto.model_key else {}),
                },
            },
            "next": "image",
        },
        {
            "id": "image",
            "type": "ACTION",
            "label": "Generate LinkedIn Visual",
            "config": {
                "action": "generate_image",
                "payload": {
                    "business_id": str(dto.business_id),
                    "prompt": "$steps.research.image_prompt",
                    "style_preset": dto.image_style,
                    "format_preset": "SQUARE_SOCIAL",
                },
            },
            "next": "approval" if dto.require_approval else "schedule",
        },
    ]
    if dto.require_approval:
        nodes.append(
            {
                "id": "approval",
                "type": "APPROVAL",
                "label": "Review LinkedIn Post",
                "config": {},
                "next": "schedule",
            }
        )
    nodes.extend(
        [
            {
                "id": "schedule",
                "type": "ACTION",
                "label": "Schedule LinkedIn Post",
                "config": {
                    "action": "schedule_content",
                    "payload": {
                        "business_id": str(dto.business_id),
                        "ai_content_id": "$steps.copy.ai_content_id",
                        "title": "$steps.copy.title",
                        "base_body": "$steps.copy.body",
                        "hashtags": "$steps.research.hashtags",
                        "media_asset_ids": ["$steps.image.publishing_media_asset_id"],
                        "scheduled_at": "$run.next_publish_at",
                        "targets": [
                            {
                                "provider_key": "linkedin",
                                "external_account_ref_id": str(dto.destination_ref_id),
                                "destination_label": dto.destination_label,
                                "target_type": dto.target_type,
                            }
                        ],
                    },
                },
                "next": "complete",
            },
            {
                "id": "complete",
                "type": "COMPLETE",
                "label": "LinkedIn Autopilot Complete",
                "config": {},
            },
        ]
    )
    return Graph.model_validate({"trigger": trigger_type, "nodes": nodes})


async def create_linkedin_autopilot_preset(
    db: AsyncSession,
    ctx: TenantContext,
    dto: LinkedInAutopilotPresetRequest,
    key: uuid.UUID,
) -> dict:
    """Create (and optionally activate) a turnkey LinkedIn AI Autopilot workflow."""
    graph = build_linkedin_autopilot_graph(dto)
    created = await create_workflow(
        db,
        ctx,
        WorkflowCreate(
            business_id=dto.business_id,
            name=dto.name,
            description=(
                f"Automated LinkedIn AI Autopilot targeting {dto.destination_label}: "
                "researches trending topics, writes branded copy, generates visuals, and schedules posts."
            ),
            graph=graph,
        ),
        key,
    )
    if dto.activate_immediately and created.get("status") != "ACTIVE":
        wf_id = uuid.UUID(str(created["id"]))
        return await lifecycle(
            db,
            ctx,
            wf_id,
            Lifecycle(action="activate", expected_revision=int(created["revision"])),
            uuid.uuid5(key, "activate"),
        )
    return created


def build_asmr_youtube_shorts_graph(dto: AsmrYouTubeShortsPresetRequest) -> Graph:
    """Build a scheduled ASMR YouTube Shorts workflow graph mirroring n8n #5110."""
    trigger_type = "schedule" if dto.cadence in ("daily", "weekly") else "manual"
    trigger_config: dict = {}
    if dto.cadence in ("daily", "weekly"):
        trigger_config = {
            "cadence": dto.cadence,
            "recurrence": {
                "cadence": dto.cadence,
                "timezone": dto.timezone,
                "hour": dto.hour,
                "minute": dto.minute,
                "days_of_week": sorted(set(dto.days_of_week)) if dto.cadence == "weekly" else [],
            },
        }
    nodes = [
        {
            "id": "trigger_asmr",
            "type": "TRIGGER",
            "label": "ASMR Shorts Schedule",
            "config": trigger_config,
            "next": "generate_asmr_short",
        },
        {
            "id": "generate_asmr_short",
            "type": "ACTION",
            "label": "Generate & Upload ASMR Short (GPT-4 + Seedance + Fal AI)",
            "config": {
                "action": "generate_viral_video",
                "payload": {
                    "business_id": str(dto.business_id),
                    "topic": dto.topic,
                    "niche": dto.niche,
                    "preset_mode": "asmr_youtube_shorts",
                    "aspect_ratio": "9:16",
                    "scene_count": dto.scene_count,
                    "target_platforms": list(dto.target_platforms),
                    "auto_publish": True,
                    "privacy_status": dto.privacy_status,
                    "use_llm_planner": True,
                    "audio_model": dto.audio_model,
                },
            },
            "next": "done",
        },
        {
            "id": "done",
            "type": "COMPLETE",
            "label": "ASMR Short Complete",
            "config": {},
        },
    ]
    return Graph.model_validate({"trigger": trigger_type, "nodes": nodes})


async def create_asmr_youtube_shorts_preset(
    db: AsyncSession,
    ctx: TenantContext,
    dto: AsmrYouTubeShortsPresetRequest,
    key: uuid.UUID,
) -> dict:
    """Create (and optionally activate) an autonomous ASMR YouTube Shorts workflow (n8n #5110)."""
    graph = build_asmr_youtube_shorts_graph(dto)
    created = await create_workflow(
        db,
        ctx,
        WorkflowCreate(
            business_id=dto.business_id,
            name=dto.name,
            description=(
                "Autonomous ASMR YouTube Shorts pipeline: GPT-4 two-stage ideation & planning, "
                "Seedance 9:16 clips, Fal AI ASMR audio + FFmpeg stitch, S3 staging, and YouTube Shorts upload."
            ),
            graph=graph,
        ),
        key,
    )
    if dto.activate_immediately and created.get("status") != "ACTIVE":
        wf_id = uuid.UUID(str(created["id"]))
        return await lifecycle(
            db,
            ctx,
            wf_id,
            Lifecycle(action="activate", expected_revision=int(created["revision"])),
            uuid.uuid5(key, "activate"),
        )
    return created


async def create_lead_generation_agent_preset(
    db: AsyncSession,
    ctx: TenantContext,
    dto,
    key: uuid.UUID,
) -> dict:
    """Create (and optionally activate) a turnkey Lead Generation Agent workflow."""
    from app.modules.automation.lead_gen_agent import build_lead_generation_agent_graph

    graph = build_lead_generation_agent_graph(dto)
    created = await create_workflow(
        db,
        ctx,
        WorkflowCreate(
            business_id=dto.business_id,
            name=dto.name,
            description=(
                f"Automated Lead Generation Agent for {dto.industry} in {dto.location}: "
                "discovers businesses, extracts contact emails via Gemini, upserts CRM leads, "
                "and drafts personalized cold outreach emails."
            ),
            graph=graph,
        ),
        key,
    )
    if dto.activate_immediately and created.get("status") != "ACTIVE":
        wf_id = uuid.UUID(str(created["id"]))
        return await lifecycle(
            db,
            ctx,
            wf_id,
            Lifecycle(action="activate", expected_revision=int(created["revision"])),
            uuid.uuid5(key, "activate"),
        )
    return created


async def create_process_improvement_preset(
    db: AsyncSession,
    ctx: TenantContext,
    dto: ProcessImprovementPresetRequest,
    key: uuid.UUID,
) -> dict:
    """Create (and optionally activate) a turnkey SOP Process Improvement workflow (n8n-8677)."""
    from app.modules.automation.process_improvement import build_process_improvement_graph

    graph = build_process_improvement_graph(dto)
    created = await create_workflow(
        db,
        ctx,
        WorkflowCreate(
            business_id=dto.business_id,
            name=dto.name,
            description=(
                "Automates SOP process improvement: pulls unprocessed employee feedback "
                "(internal + optional Baserow), generates AI step updates/splits/merges, "
                "pauses for manager approval, and applies approved SOP changes."
            ),
            graph=graph,
        ),
        key,
    )
    if dto.activate_immediately and created.get("status") != "ACTIVE":
        wf_id = uuid.UUID(str(created["id"]))
        return await lifecycle(
            db,
            ctx,
            wf_id,
            Lifecycle(action="activate", expected_revision=int(created["revision"])),
            uuid.uuid5(key, "activate"),
        )
    return created
