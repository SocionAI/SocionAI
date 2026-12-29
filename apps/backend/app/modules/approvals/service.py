"""
Core Service Layer for Content Approval Workflows, Stage Execution, Delegations,
Centralized Task Inbox, Validated Bulk Actions, Version Invalidation, Metrics & Audit.
"""

from __future__ import annotations

import csv
import io
import re
import uuid
from datetime import datetime, timedelta, timezone
from typing import Any

from sqlalchemy import desc, func, select
from sqlalchemy import inspect as sa_inspect
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.authorization import Permission
from app.core.entitlements import (
    EntitlementDecision,
    EntitlementDeniedException,
    QuotaExhaustedException,
    check_entitlement,
)
from app.core.exceptions import (
    ConflictException,
    ForbiddenException,
    ResourceNotFoundException,
    ValidationException,
)
from app.core.tenancy import TenantContext
from app.modules.ai_engine.models import AiGeneratedContent
from app.modules.approvals.collaboration import (
    _load_user_map,
    build_collaboration_timeline,
    list_comments,
    list_content_versions,
)
from app.modules.approvals.engine import (
    _user_allowed_for_business,
    evaluate_stage_condition,
    evaluate_stage_outcome,
    resolve_stage_reviewers,
    select_applicable_workflow,
)
from app.modules.approvals.gatekeeper import (
    check_publish_readiness,
    compute_content_snapshot_hash,
)
from app.modules.approvals.models import (
    ApprovalAuditLog,
    ApprovalComment,
    ApprovalDecision,
    ApprovalDelegation,
    ApprovalInstance,
    ApprovalLifecycleStatus,
    ApprovalPriority,
    ApprovalStageType,
    ApprovalTargetType,
    ApprovalTask,
    ApprovalTaskStatus,
    ApprovalWorkflow,
    ApprovalWorkflowStage,
    ApprovalWorkflowVersion,
    ContentScheduleRevision,
    DelegationStatus,
    ReviewerTargetType,
    RevisionBehavior,
)
from app.modules.approvals.schemas import (
    ApprovalActionRequestDTO,
    ApprovalAuditLogDTO,
    ApprovalBulkActionItemResultDTO,
    ApprovalBulkActionRequestDTO,
    ApprovalBulkActionResponseDTO,
    ApprovalDecisionDTO,
    ApprovalDelegationCreateDTO,
    ApprovalDelegationResponseDTO,
    ApprovalInstanceDetailDTO,
    ApprovalInstanceSummaryDTO,
    ApprovalMetricsResponseDTO,
    ApprovalReassignRequestDTO,
    ApprovalResubmitRequestDTO,
    ApprovalReviewerModifyDTO,
    ApprovalSubmitRequestDTO,
    ApprovalTaskResponseDTO,
    ApprovalWithdrawRequestDTO,
    ApprovalWorkflowCreateDTO,
    ApprovalWorkflowResponseDTO,
    ApprovalWorkflowStageDTO,
    ApprovalWorkflowUpdateDTO,
    ApprovalWorkflowVersionDTO,
    InstantiateTemplateRequestDTO,
    ReviewerTargetSpecDTO,
)
from app.modules.approvals.state_machine import (
    ACTIONABLE_TASK_STATUSES,
    ACTIVE_INSTANCE_STATUSES,
    assert_valid_approval_transition,
)
from app.modules.approvals.templates import get_workflow_template
from app.modules.approvals.validators import validate_workflow_definition
from app.modules.business.models import Business, BusinessLocation, BusinessMemberAssignment
from app.modules.business.services import authorize_business_access
from app.modules.publishing.models import (
    ContentSchedule,
    PublishingLifecycleStatus,
    PublishingNotificationType,
    PublishingTarget,
)
from app.modules.publishing.notifications import emit_publishing_notification
from app.modules.tenancy.models import (
    MembershipStatus,
    OrganizationMembership,
    Team,
    TeamMembership,
)

_SLUG_CLEAN_RE = re.compile(r"[^a-z0-9]+")


def _slugify(name: str) -> str:
    base = _SLUG_CLEAN_RE.sub("-", name.strip().lower()).strip("-") or "workflow"
    return f"{base[:90]}-{uuid.uuid4().hex[:6]}"


async def count_workflows_for_organization(db: AsyncSession, organization_id: uuid.UUID) -> int:
    """Counts all non-deleted approval workflows for a tenant."""
    count = await db.scalar(
        select(func.count(ApprovalWorkflow.id)).where(
            ApprovalWorkflow.organization_id == organization_id,
            ApprovalWorkflow.is_deleted.is_(False),
        )
    )
    return int(count or 0)


async def check_workflow_entitlement(
    db: AsyncSession, organization_id: uuid.UUID, requested_units: int = 1
) -> EntitlementDecision:
    """Evaluates workflow limits against current tenant workflows, not metered usage."""
    current_workflows = await count_workflows_for_organization(db, organization_id)
    return await check_entitlement(
        db,
        organization_id,
        "approvals.workflows.max",
        requested_units=requested_units,
        consumed_override=current_workflows,
    )


async def _enforce_feature(
    db: AsyncSession,
    *,
    organization_id: uuid.UUID,
    feature_key: str,
    requested_units: int = 1,
) -> None:
    """Checks plan entitlement when subscription & feature are configured."""
    decision = (
        await check_workflow_entitlement(db, organization_id, requested_units)
        if feature_key == "approvals.workflows.max"
        else await check_entitlement(
            db, organization_id, feature_key, requested_units=requested_units
        )
    )
    if not decision.is_allowed:
        if decision.code == "QUOTA_EXHAUSTED":
            raise QuotaExhaustedException(
                message=decision.message,
                feature_key=feature_key,
                allowance=decision.allowance or 0,
                consumed=decision.consumed,
            )
        raise EntitlementDeniedException(
            code=decision.code, message=decision.message, feature_key=feature_key
        )


def _serialize_workflow(wf: ApprovalWorkflow) -> ApprovalWorkflowResponseDTO:
    active_ver = None
    for ver in wf.versions or []:
        if ver.id == wf.active_version_id or ver.version_number == wf.current_version_number:
            active_ver = ver
            break
    stages = (
        [
            ApprovalWorkflowStageDTO.model_validate(s)
            for s in sorted(active_ver.stages, key=lambda x: x.stage_order)
        ]
        if active_ver and active_ver.stages
        else []
    )
    return ApprovalWorkflowResponseDTO(
        id=wf.id,
        organization_id=wf.organization_id,
        business_id=wf.business_id,
        location_id=wf.location_id,
        name=wf.name,
        slug=wf.slug,
        description=wf.description,
        template_key=wf.template_key,
        applicable_content_types_json=list(wf.applicable_content_types_json or []),
        applicable_platforms_json=list(wf.applicable_platforms_json or []),
        is_active=wf.is_active,
        is_default=wf.is_default,
        priority=wf.priority,
        effective_from=wf.effective_from,
        effective_to=wf.effective_to,
        current_version_number=wf.current_version_number,
        active_version_id=wf.active_version_id,
        allow_self_approval=wf.allow_self_approval,
        allow_bulk_approval=wf.allow_bulk_approval,
        auto_invalidate_on_edit=wf.auto_invalidate_on_edit,
        rejection_behavior=wf.rejection_behavior,
        revision_behavior=wf.revision_behavior,
        created_by_user_id=wf.created_by_user_id,
        created_at=wf.created_at,
        updated_at=wf.updated_at,
        stages=stages,
    )


async def _clear_conflicting_defaults(
    db: AsyncSession,
    *,
    organization_id: uuid.UUID,
    business_id: uuid.UUID | None,
    location_id: uuid.UUID | None,
    exclude_workflow_id: uuid.UUID | None = None,
) -> None:
    stmt = select(ApprovalWorkflow).where(
        ApprovalWorkflow.organization_id == organization_id,
        ApprovalWorkflow.is_deleted.is_(False),
        ApprovalWorkflow.is_default.is_(True),
        ApprovalWorkflow.business_id == business_id
        if business_id is not None
        else ApprovalWorkflow.business_id.is_(None),
        ApprovalWorkflow.location_id == location_id
        if location_id is not None
        else ApprovalWorkflow.location_id.is_(None),
    )
    if exclude_workflow_id is not None:
        stmt = stmt.where(ApprovalWorkflow.id != exclude_workflow_id)
    rows = list((await db.execute(stmt)).scalars().all())
    for row in rows:
        row.is_default = False


async def _create_workflow_version_rows(
    db: AsyncSession,
    *,
    organization_id: uuid.UUID,
    workflow: ApprovalWorkflow,
    version_number: int,
    stages_dto: list[Any],
    actor_user_id: uuid.UUID,
    change_summary: str | None,
) -> ApprovalWorkflowVersion:
    ver_id = uuid.uuid4()
    snapshot = {
        "name": workflow.name,
        "applicable_content_types": workflow.applicable_content_types_json,
        "applicable_platforms": workflow.applicable_platforms_json,
        "rejection_behavior": workflow.rejection_behavior,
        "revision_behavior": workflow.revision_behavior,
        "allow_self_approval": workflow.allow_self_approval,
        "allow_bulk_approval": workflow.allow_bulk_approval,
        "auto_invalidate_on_edit": workflow.auto_invalidate_on_edit,
        "stages": [
            s.model_dump(mode="json") for s in sorted(stages_dto, key=lambda x: x.stage_order)
        ],
    }
    ver = ApprovalWorkflowVersion(
        id=ver_id,
        organization_id=organization_id,
        workflow_id=workflow.id,
        created_by_user_id=actor_user_id,
        version_number=version_number,
        change_summary=change_summary,
        definition_snapshot_json=snapshot,
        is_published=True,
    )
    db.add(ver)
    await db.flush()

    for st in sorted(stages_dto, key=lambda x: x.stage_order):
        db.add(
            ApprovalWorkflowStage(
                id=uuid.uuid4(),
                organization_id=organization_id,
                workflow_id=workflow.id,
                workflow_version_id=ver_id,
                mandatory_final_approver_user_id=st.mandatory_final_approver_user_id,
                stage_order=st.stage_order,
                stage_key=st.stage_key,
                name=st.name,
                description=st.description,
                stage_type=st.stage_type,
                is_mandatory=st.is_mandatory,
                approval_rule=st.approval_rule,
                required_approvals_count=st.required_approvals_count,
                condition_json=st.condition.model_dump(mode="json"),
                reviewer_targets_json=[t.model_dump(mode="json") for t in st.reviewer_targets],
                sla_hours=st.sla_hours,
                reminder_hours_before_due=st.reminder_hours_before_due,
                allow_delegation=st.allow_delegation,
                allow_reassignment=st.allow_reassignment,
                allow_bulk=st.allow_bulk,
            )
        )
    await db.flush()
    return ver


# ── Workflow Management ────────────────────────────────────────────────────────


async def list_workflows(
    db: AsyncSession,
    *,
    tenant_context: TenantContext,
    business_id: uuid.UUID | None = None,
    active_only: bool = False,
) -> list[ApprovalWorkflowResponseDTO]:
    if not tenant_context.has_permission(Permission.APPROVALS_WORKFLOWS_VIEW.value):
        raise ForbiddenException("Missing approvals:workflows_view permission.")
    org_id = tenant_context.organization.id
    if business_id is not None:
        await authorize_business_access(
            db, tenant_context, business_id, Permission.APPROVALS_WORKFLOWS_VIEW.value
        )

    stmt = select(ApprovalWorkflow).where(
        ApprovalWorkflow.organization_id == org_id,
        ApprovalWorkflow.is_deleted.is_(False),
    )
    if business_id is not None:
        stmt = stmt.where(
            (ApprovalWorkflow.business_id == business_id) | (ApprovalWorkflow.business_id.is_(None))
        )
    if active_only:
        stmt = stmt.where(ApprovalWorkflow.is_active.is_(True))
    if tenant_context.is_agency_delegate and tenant_context.restricted_business_ids:
        allowed_ids = [uuid.UUID(b) for b in tenant_context.restricted_business_ids]
        stmt = stmt.where(
            (ApprovalWorkflow.business_id.is_(None))
            | (ApprovalWorkflow.business_id.in_(allowed_ids))
        )

    rows = list(
        (
            await db.execute(
                stmt.order_by(ApprovalWorkflow.priority.asc(), desc(ApprovalWorkflow.created_at))
            )
        )
        .scalars()
        .all()
    )
    return [_serialize_workflow(w) for w in rows]


async def create_workflow(
    db: AsyncSession,
    *,
    tenant_context: TenantContext,
    dto: ApprovalWorkflowCreateDTO,
) -> ApprovalWorkflowResponseDTO:
    org_id = tenant_context.organization.id
    if dto.business_id is not None:
        await authorize_business_access(
            db,
            tenant_context,
            dto.business_id,
            Permission.APPROVALS_WORKFLOWS_MANAGE.value,
            dto.location_id,
        )
    elif not tenant_context.has_permission(Permission.APPROVALS_WORKFLOWS_MANAGE.value):
        raise ForbiddenException("Missing approvals:workflows_manage permission.")

    await _enforce_feature(
        db,
        organization_id=org_id,
        feature_key="approvals.workflows.max",
    )
    if len(dto.stages) > 1 or any(
        s.stage_type in {ApprovalStageType.PARALLEL.value, ApprovalStageType.CONDITIONAL.value}
        for s in dto.stages
    ):
        await _enforce_feature(
            db, organization_id=org_id, feature_key="approvals.multistage.enabled"
        )

    await validate_workflow_definition(
        db,
        organization_id=org_id,
        business_id=dto.business_id,
        location_id=dto.location_id,
        applicable_content_types=dto.applicable_content_types,
        applicable_platforms=dto.applicable_platforms,
        effective_from=dto.effective_from,
        effective_to=dto.effective_to,
        rejection_behavior=dto.rejection_behavior,
        revision_behavior=dto.revision_behavior,
        stages=dto.stages,
        raise_on_error=True,
    )

    if dto.is_default:
        await _clear_conflicting_defaults(
            db,
            organization_id=org_id,
            business_id=dto.business_id,
            location_id=dto.location_id,
        )

    wf = ApprovalWorkflow(
        id=uuid.uuid4(),
        organization_id=org_id,
        business_id=dto.business_id,
        location_id=dto.location_id,
        created_by_user_id=tenant_context.user.id,
        updated_by_user_id=tenant_context.user.id,
        name=dto.name.strip(),
        slug=_slugify(dto.name),
        description=dto.description,
        template_key=dto.template_key,
        applicable_content_types_json=list(dto.applicable_content_types),
        applicable_platforms_json=list(dto.applicable_platforms),
        is_active=dto.is_active,
        is_default=dto.is_default,
        priority=dto.priority,
        effective_from=dto.effective_from,
        effective_to=dto.effective_to,
        current_version_number=1,
        allow_self_approval=dto.allow_self_approval,
        allow_bulk_approval=dto.allow_bulk_approval,
        auto_invalidate_on_edit=dto.auto_invalidate_on_edit,
        rejection_behavior=dto.rejection_behavior,
        revision_behavior=dto.revision_behavior,
    )
    db.add(wf)
    await db.flush()

    ver = await _create_workflow_version_rows(
        db,
        organization_id=org_id,
        workflow=wf,
        version_number=1,
        stages_dto=dto.stages,
        actor_user_id=tenant_context.user.id,
        change_summary=dto.change_summary or "Initial version",
    )
    wf.active_version_id = ver.id

    db.add(
        ApprovalAuditLog(
            organization_id=org_id,
            business_id=wf.business_id,
            location_id=wf.location_id,
            actor_user_id=tenant_context.user.id,
            workflow_id=wf.id,
            action="WORKFLOW_CREATED",
            resource_type="approval_workflow",
            resource_id=str(wf.id),
            severity="INFO",
            details_json={"version_number": 1, "stage_count": len(dto.stages)},
        )
    )
    await db.commit()
    refreshed = (
        await db.execute(select(ApprovalWorkflow).where(ApprovalWorkflow.id == wf.id))
    ).scalar_one()
    return _serialize_workflow(refreshed)


async def instantiate_workflow_from_template(
    db: AsyncSession,
    *,
    tenant_context: TenantContext,
    template_key: str,
    dto: InstantiateTemplateRequestDTO,
) -> ApprovalWorkflowResponseDTO:
    tpl = get_workflow_template(template_key)
    if tpl is None:
        raise ResourceNotFoundException("WorkflowTemplate", template_key)

    stages = list(tpl.stages)
    if dto.default_reviewer_user_id is not None and stages:
        first = stages[0].model_copy(
            update={
                "reviewer_targets": [
                    ReviewerTargetSpecDTO(
                        target_type="USER", target_id=dto.default_reviewer_user_id
                    )
                ]
            }
        )
        stages[0] = first

    payload = ApprovalWorkflowCreateDTO(
        name=dto.name or tpl.name,
        description=tpl.description,
        business_id=dto.business_id,
        location_id=dto.location_id,
        template_key=tpl.template_key,
        applicable_content_types=tpl.applicable_content_types,
        applicable_platforms=tpl.applicable_platforms,
        is_active=dto.is_active,
        is_default=dto.is_default,
        allow_self_approval=tpl.allow_self_approval,
        allow_bulk_approval=tpl.allow_bulk_approval,
        rejection_behavior=tpl.rejection_behavior,
        revision_behavior=tpl.revision_behavior,
        change_summary=f"Created from template '{tpl.template_key}'",
        stages=stages,
    )
    return await create_workflow(db, tenant_context=tenant_context, dto=payload)


async def update_workflow(
    db: AsyncSession,
    *,
    tenant_context: TenantContext,
    workflow_id: uuid.UUID,
    dto: ApprovalWorkflowUpdateDTO,
) -> ApprovalWorkflowResponseDTO:
    org_id = tenant_context.organization.id
    wf = (
        await db.execute(
            select(ApprovalWorkflow).where(
                ApprovalWorkflow.id == workflow_id,
                ApprovalWorkflow.organization_id == org_id,
                ApprovalWorkflow.is_deleted.is_(False),
            )
        )
    ).scalar_one_or_none()
    if wf is None:
        raise ResourceNotFoundException("ApprovalWorkflow", str(workflow_id))

    if wf.business_id is not None:
        await authorize_business_access(
            db,
            tenant_context,
            wf.business_id,
            Permission.APPROVALS_WORKFLOWS_MANAGE.value,
            wf.location_id,
        )
    elif not tenant_context.has_permission(Permission.APPROVALS_WORKFLOWS_MANAGE.value):
        raise ForbiddenException("Missing approvals:workflows_manage permission.")

    next_biz = dto.business_id if dto.business_id is not None else wf.business_id
    next_loc = dto.location_id if dto.location_id is not None else wf.location_id
    next_types = (
        dto.applicable_content_types
        if dto.applicable_content_types is not None
        else wf.applicable_content_types_json
    )
    next_plats = (
        dto.applicable_platforms
        if dto.applicable_platforms is not None
        else wf.applicable_platforms_json
    )
    next_from = dto.effective_from if dto.effective_from is not None else wf.effective_from
    next_to = dto.effective_to if dto.effective_to is not None else wf.effective_to
    next_rej = dto.rejection_behavior or wf.rejection_behavior
    next_rev = dto.revision_behavior or wf.revision_behavior

    if dto.stages is not None:
        if len(dto.stages) > 1 or any(
            s.stage_type in {ApprovalStageType.PARALLEL.value, ApprovalStageType.CONDITIONAL.value}
            for s in dto.stages
        ):
            await _enforce_feature(
                db, organization_id=org_id, feature_key="approvals.multistage.enabled"
            )
        await validate_workflow_definition(
            db,
            organization_id=org_id,
            business_id=next_biz,
            location_id=next_loc,
            applicable_content_types=next_types,
            applicable_platforms=next_plats,
            effective_from=next_from,
            effective_to=next_to,
            rejection_behavior=next_rej,
            revision_behavior=next_rev,
            stages=dto.stages,
            raise_on_error=True,
        )

    if dto.name is not None:
        wf.name = dto.name.strip()
    if dto.description is not None:
        wf.description = dto.description
    wf.business_id = next_biz
    wf.location_id = next_loc
    wf.applicable_content_types_json = list(next_types)
    wf.applicable_platforms_json = list(next_plats)
    wf.effective_from = next_from
    wf.effective_to = next_to
    wf.rejection_behavior = next_rej
    wf.revision_behavior = next_rev
    if dto.is_active is not None:
        wf.is_active = dto.is_active
    if dto.is_default is not None:
        if dto.is_default:
            await _clear_conflicting_defaults(
                db,
                organization_id=org_id,
                business_id=wf.business_id,
                location_id=wf.location_id,
                exclude_workflow_id=wf.id,
            )
        wf.is_default = dto.is_default
    if dto.priority is not None:
        wf.priority = dto.priority
    if dto.allow_self_approval is not None:
        wf.allow_self_approval = dto.allow_self_approval
    if dto.allow_bulk_approval is not None:
        wf.allow_bulk_approval = dto.allow_bulk_approval
    if dto.auto_invalidate_on_edit is not None:
        wf.auto_invalidate_on_edit = dto.auto_invalidate_on_edit
    wf.updated_by_user_id = tenant_context.user.id

    if dto.stages is not None:
        wf.current_version_number += 1
        new_ver = await _create_workflow_version_rows(
            db,
            organization_id=org_id,
            workflow=wf,
            version_number=wf.current_version_number,
            stages_dto=dto.stages,
            actor_user_id=tenant_context.user.id,
            change_summary=dto.change_summary or f"Updated workflow v{wf.current_version_number}",
        )
        wf.active_version_id = new_ver.id

    db.add(
        ApprovalAuditLog(
            organization_id=org_id,
            business_id=wf.business_id,
            location_id=wf.location_id,
            actor_user_id=tenant_context.user.id,
            workflow_id=wf.id,
            action="WORKFLOW_UPDATED",
            resource_type="approval_workflow",
            resource_id=str(wf.id),
            severity="INFO",
            details_json={"version_number": wf.current_version_number, "is_active": wf.is_active},
        )
    )
    await db.commit()
    refreshed = (
        await db.execute(select(ApprovalWorkflow).where(ApprovalWorkflow.id == wf.id))
    ).scalar_one()
    return _serialize_workflow(refreshed)


async def list_workflow_versions(
    db: AsyncSession,
    *,
    tenant_context: TenantContext,
    workflow_id: uuid.UUID,
) -> list[ApprovalWorkflowVersionDTO]:
    if not tenant_context.has_permission(Permission.APPROVALS_WORKFLOWS_VIEW.value):
        raise ForbiddenException("Missing approvals:workflows_view permission.")
    org_id = tenant_context.organization.id
    vers = list(
        (
            await db.execute(
                select(ApprovalWorkflowVersion)
                .where(
                    ApprovalWorkflowVersion.organization_id == org_id,
                    ApprovalWorkflowVersion.workflow_id == workflow_id,
                )
                .order_by(desc(ApprovalWorkflowVersion.version_number))
            )
        )
        .scalars()
        .all()
    )
    return [ApprovalWorkflowVersionDTO.model_validate(v) for v in vers]


async def delete_workflow(
    db: AsyncSession,
    *,
    tenant_context: TenantContext,
    workflow_id: uuid.UUID,
) -> None:
    org_id = tenant_context.organization.id
    wf = (
        await db.execute(
            select(ApprovalWorkflow).where(
                ApprovalWorkflow.id == workflow_id,
                ApprovalWorkflow.organization_id == org_id,
                ApprovalWorkflow.is_deleted.is_(False),
            )
        )
    ).scalar_one_or_none()
    if wf is None:
        raise ResourceNotFoundException("ApprovalWorkflow", str(workflow_id))
    if wf.business_id is not None:
        await authorize_business_access(
            db, tenant_context, wf.business_id, Permission.APPROVALS_WORKFLOWS_MANAGE.value
        )
    elif not tenant_context.has_permission(Permission.APPROVALS_WORKFLOWS_MANAGE.value):
        raise ForbiddenException("Missing approvals:workflows_manage permission.")

    wf.is_active = False
    wf.is_deleted = True
    wf.deleted_at = datetime.now(timezone.utc)
    wf.updated_by_user_id = tenant_context.user.id
    db.add(
        ApprovalAuditLog(
            organization_id=org_id,
            business_id=wf.business_id,
            actor_user_id=tenant_context.user.id,
            workflow_id=wf.id,
            action="WORKFLOW_ARCHIVED",
            resource_type="approval_workflow",
            resource_id=str(wf.id),
            severity="INFO",
            details_json={},
        )
    )
    await db.commit()


# ── Reviewer Delegation Management ────────────────────────────────────────────


async def create_delegation(
    db: AsyncSession,
    *,
    tenant_context: TenantContext,
    dto: ApprovalDelegationCreateDTO,
) -> ApprovalDelegationResponseDTO:
    org_id = tenant_context.organization.id
    if not tenant_context.has_permission(Permission.APPROVALS_DELEGATE.value):
        raise ForbiddenException("Missing approvals:delegate permission.")
    await _enforce_feature(db, organization_id=org_id, feature_key="approvals.delegation.enabled")

    delegator_id = dto.delegator_user_id or tenant_context.user.id
    if delegator_id != tenant_context.user.id and not tenant_context.has_permission(
        Permission.APPROVALS_WORKFLOWS_MANAGE.value
    ):
        raise ForbiddenException("Only administrators can create delegations for another approver.")

    if dto.delegate_user_id == delegator_id:
        raise ValidationException("Delegator and delegate must be different users.")
    if dto.ends_at <= dto.starts_at:
        raise ValidationException("Delegation ends_at must be after starts_at.")
    if (dto.ends_at - dto.starts_at) > timedelta(days=180):
        raise ValidationException("Delegation window cannot exceed 180 days.")

    if dto.business_id is not None:
        await authorize_business_access(
            db, tenant_context, dto.business_id, Permission.APPROVALS_DELEGATE.value
        )

    # Verify both delegator & delegate belong cleanly to the organization and business scope
    for uid in (delegator_id, dto.delegate_user_id):
        mem = (
            await db.execute(
                select(OrganizationMembership).where(
                    OrganizationMembership.organization_id == org_id,
                    OrganizationMembership.user_id == uid,
                    OrganizationMembership.status == MembershipStatus.ACTIVE.value,
                )
            )
        ).scalar_one_or_none()
        if mem is None:
            raise ValidationException(
                f"User {uid} is not an active member of organization {org_id}."
            )
        if dto.business_id is not None and not await _user_allowed_for_business(
            db, organization_id=org_id, user_id=uid, business_id=dto.business_id
        ):
            raise ForbiddenException(
                f"User {uid} does not have authorized access to business {dto.business_id}."
            )

    # Enforce strict anti-chaining rule:
    # 1. Delegator cannot currently be a delegate for anyone else in overlapping window (X -> A then A -> B disallowed)
    # 2. Delegate cannot currently be delegating to someone else in overlapping window (A -> B when B -> C active disallowed)
    existing_active = list(
        (
            await db.execute(
                select(ApprovalDelegation).where(
                    ApprovalDelegation.organization_id == org_id,
                    ApprovalDelegation.status == DelegationStatus.ACTIVE.value,
                    ApprovalDelegation.ends_at >= dto.starts_at,
                    ApprovalDelegation.starts_at <= dto.ends_at,
                )
            )
        )
        .scalars()
        .all()
    )
    for row in existing_active:
        if row.delegate_user_id == delegator_id:
            raise ConflictException(
                "Unauthorized delegation chain: delegator holds active delegated authority and cannot re-delegate."
            )
        if row.delegator_user_id == dto.delegate_user_id:
            raise ConflictException(
                "Unauthorized delegation chain: target delegate has an active outgoing delegation."
            )

    del_row = ApprovalDelegation(
        id=uuid.uuid4(),
        organization_id=org_id,
        business_id=dto.business_id,
        workflow_id=dto.workflow_id,
        delegator_user_id=delegator_id,
        delegate_user_id=dto.delegate_user_id,
        authorized_by_user_id=tenant_context.user.id,
        starts_at=dto.starts_at,
        ends_at=dto.ends_at,
        status=DelegationStatus.ACTIVE.value,
        allow_subdelegation=False,
        reason=dto.reason,
    )
    db.add(del_row)
    db.add(
        ApprovalAuditLog(
            organization_id=org_id,
            business_id=dto.business_id,
            actor_user_id=tenant_context.user.id,
            workflow_id=dto.workflow_id,
            action="DELEGATION_CREATED",
            resource_type="approval_delegation",
            resource_id=str(del_row.id),
            severity="INFO",
            details_json={
                "delegator_user_id": str(delegator_id),
                "delegate_user_id": str(dto.delegate_user_id),
                "starts_at": dto.starts_at.isoformat(),
                "ends_at": dto.ends_at.isoformat(),
            },
        )
    )
    await emit_publishing_notification(
        db,
        organization_id=org_id,
        notification_type=PublishingNotificationType.APPROVAL_DELEGATED.value,
        title="Approval authority delegated to you",
        message=(
            f"You have been designated as an authorized approval delegate from "
            f"{dto.starts_at.date().isoformat()} to {dto.ends_at.date().isoformat()}."
        ),
        severity="INFO",
        business_id=dto.business_id,
        recipient_user_id=dto.delegate_user_id,
        dedup_key=f"appr_del:{del_row.id}",
        request_email_hook=True,
    )
    await db.commit()
    await db.refresh(del_row)
    umap = await _load_user_map(db, {delegator_id, dto.delegate_user_id})
    d_name, d_email = umap.get(delegator_id, (None, None))
    t_name, t_email = umap.get(dto.delegate_user_id, (None, None))
    return ApprovalDelegationResponseDTO(
        id=del_row.id,
        organization_id=del_row.organization_id,
        business_id=del_row.business_id,
        workflow_id=del_row.workflow_id,
        delegator_user_id=del_row.delegator_user_id,
        delegator_name=d_name,
        delegator_email=d_email,
        delegate_user_id=del_row.delegate_user_id,
        delegate_name=t_name,
        delegate_email=t_email,
        authorized_by_user_id=del_row.authorized_by_user_id,
        starts_at=del_row.starts_at,
        ends_at=del_row.ends_at,
        status=del_row.status,
        allow_subdelegation=del_row.allow_subdelegation,
        reason=del_row.reason,
        created_at=del_row.created_at,
    )


async def list_delegations(
    db: AsyncSession,
    *,
    tenant_context: TenantContext,
    active_only: bool = False,
) -> list[ApprovalDelegationResponseDTO]:
    if not tenant_context.has_permission(Permission.APPROVALS_WORKFLOWS_VIEW.value):
        raise ForbiddenException("Missing approvals:workflows_view permission.")
    org_id = tenant_context.organization.id
    stmt = select(ApprovalDelegation).where(ApprovalDelegation.organization_id == org_id)
    if active_only:
        stmt = stmt.where(ApprovalDelegation.status == DelegationStatus.ACTIVE.value)
    rows = list(
        (await db.execute(stmt.order_by(desc(ApprovalDelegation.created_at)))).scalars().all()
    )
    uids = {r.delegator_user_id for r in rows} | {r.delegate_user_id for r in rows}
    umap = await _load_user_map(db, uids)
    return [
        ApprovalDelegationResponseDTO(
            id=r.id,
            organization_id=r.organization_id,
            business_id=r.business_id,
            workflow_id=r.workflow_id,
            delegator_user_id=r.delegator_user_id,
            delegator_name=umap.get(r.delegator_user_id, (None, None))[0],
            delegator_email=umap.get(r.delegator_user_id, (None, None))[1],
            delegate_user_id=r.delegate_user_id,
            delegate_name=umap.get(r.delegate_user_id, (None, None))[0],
            delegate_email=umap.get(r.delegate_user_id, (None, None))[1],
            authorized_by_user_id=r.authorized_by_user_id,
            starts_at=r.starts_at,
            ends_at=r.ends_at,
            status=r.status,
            allow_subdelegation=r.allow_subdelegation,
            reason=r.reason,
            created_at=r.created_at,
        )
        for r in rows
    ]


async def revoke_delegation(
    db: AsyncSession,
    *,
    tenant_context: TenantContext,
    delegation_id: uuid.UUID,
) -> ApprovalDelegationResponseDTO:
    org_id = tenant_context.organization.id
    row = (
        await db.execute(
            select(ApprovalDelegation).where(
                ApprovalDelegation.id == delegation_id,
                ApprovalDelegation.organization_id == org_id,
            )
        )
    ).scalar_one_or_none()
    if row is None:
        raise ResourceNotFoundException("ApprovalDelegation", str(delegation_id))
    if row.delegator_user_id != tenant_context.user.id and not tenant_context.has_permission(
        Permission.APPROVALS_WORKFLOWS_MANAGE.value
    ):
        raise ForbiddenException("Only the delegator or an admin may revoke this delegation.")
    row.status = DelegationStatus.REVOKED.value
    db.add(
        ApprovalAuditLog(
            organization_id=org_id,
            business_id=row.business_id,
            actor_user_id=tenant_context.user.id,
            action="DELEGATION_REVOKED",
            resource_type="approval_delegation",
            resource_id=str(row.id),
            severity="INFO",
            details_json={},
        )
    )
    await db.commit()
    await db.refresh(row)
    umap = await _load_user_map(db, {row.delegator_user_id, row.delegate_user_id})
    return ApprovalDelegationResponseDTO(
        id=row.id,
        organization_id=row.organization_id,
        business_id=row.business_id,
        workflow_id=row.workflow_id,
        delegator_user_id=row.delegator_user_id,
        delegator_name=umap.get(row.delegator_user_id, (None, None))[0],
        delegator_email=umap.get(row.delegator_user_id, (None, None))[1],
        delegate_user_id=row.delegate_user_id,
        delegate_name=umap.get(row.delegate_user_id, (None, None))[0],
        delegate_email=umap.get(row.delegate_user_id, (None, None))[1],
        authorized_by_user_id=row.authorized_by_user_id,
        starts_at=row.starts_at,
        ends_at=row.ends_at,
        status=row.status,
        allow_subdelegation=row.allow_subdelegation,
        reason=row.reason,
        created_at=row.created_at,
    )


# ── Versioning Snapshots & Mutation Invalidation Hooks ─────────────────────────


async def _load_schedule_targets_safe(
    db: AsyncSession,
    schedule: ContentSchedule,
    explicit_targets: list[PublishingTarget] | None = None,
) -> list[PublishingTarget]:
    """Safely returns active schedule targets without triggering sync AsyncSession lazy loading."""
    if explicit_targets is not None:
        return [t for t in explicit_targets if not t.is_deleted]
    state = sa_inspect(schedule)
    if state.session is not None and "targets" in state.unloaded:
        rows = list(
            (
                await db.execute(
                    select(PublishingTarget).where(
                        PublishingTarget.schedule_id == schedule.id,
                        PublishingTarget.organization_id == schedule.organization_id,
                        PublishingTarget.is_deleted.is_(False),
                    )
                )
            )
            .scalars()
            .all()
        )
        return rows
    return [t for t in (schedule.targets or []) if not t.is_deleted]


def _serialize_targets_list(targets: list[PublishingTarget]) -> list[dict[str, Any]]:
    return [
        {
            "id": str(t.id),
            "provider_key": t.provider_key,
            "external_account_ref_id": t.external_account_ref_id,
            "destination_label": t.destination_label,
            "platform_variant_payload": dict(t.platform_variant_payload_json or {}),
            "media_asset_ids": list(t.media_asset_ids_json or []),
        }
        for t in targets
        if not t.is_deleted
    ]


def _schedule_targets_snapshot(schedule: ContentSchedule) -> list[dict[str, Any]]:
    return _serialize_targets_list(list(schedule.targets or []))


async def record_schedule_revision(
    db: AsyncSession,
    *,
    schedule: ContentSchedule,
    edit_action: str,
    actor_user_id: uuid.UUID | None,
    change_summary: str | None = None,
    ai_content_version_number: int | None = None,
    targets: list[PublishingTarget] | None = None,
) -> tuple[int, str, dict[str, Any]]:
    """Persists an immutable ContentScheduleRevision snapshot matching current_version_number."""
    loaded_targets = await _load_schedule_targets_safe(db, schedule, targets)
    targets_snap = _serialize_targets_list(loaded_targets)
    snap_hash = compute_content_snapshot_hash(
        title=schedule.title,
        base_body=schedule.base_body,
        link_url=schedule.link_url,
        hashtags=schedule.hashtags_json,
        media_asset_ids=schedule.media_asset_ids_json,
        targets_payload=targets_snap,
        ai_content_version_number=ai_content_version_number,
    )
    existing = (
        await db.execute(
            select(ContentScheduleRevision).where(
                ContentScheduleRevision.schedule_id == schedule.id,
                ContentScheduleRevision.revision_number == schedule.current_version_number,
            )
        )
    ).scalar_one_or_none()
    if existing is None:
        db.add(
            ContentScheduleRevision(
                id=uuid.uuid4(),
                organization_id=schedule.organization_id,
                schedule_id=schedule.id,
                created_by_user_id=actor_user_id,
                revision_number=schedule.current_version_number,
                edit_action=edit_action,
                title=schedule.title,
                base_body=schedule.base_body,
                link_url=schedule.link_url,
                hashtags_json=list(schedule.hashtags_json or []),
                media_asset_ids_json=list(schedule.media_asset_ids_json or []),
                targets_snapshot_json=targets_snap,
                ai_content_version_number=ai_content_version_number,
                content_snapshot_hash=snap_hash,
                change_summary=change_summary,
            )
        )
        await db.flush()
    snap_json = {
        "title": schedule.title,
        "base_body": schedule.base_body,
        "link_url": schedule.link_url,
        "hashtags": list(schedule.hashtags_json or []),
        "media_asset_ids": list(schedule.media_asset_ids_json or []),
        "platforms": sorted(
            {str(t.get("provider_key")) for t in targets_snap if t.get("provider_key")}
        ),
        "targets": targets_snap,
        "content_type": schedule.content_type,
        "scheduled_at_utc": (
            schedule.scheduled_at_utc.isoformat()
            if schedule.scheduled_at_utc
            else (
                schedule.reserved_publish_at.isoformat() if schedule.reserved_publish_at else None
            )
        ),
    }
    return schedule.current_version_number, snap_hash, snap_json


async def handle_content_mutated(
    db: AsyncSession,
    *,
    organization_id: uuid.UUID,
    schedule: ContentSchedule | None = None,
    ai_content: AiGeneratedContent | None = None,
    actor_user_id: uuid.UUID | None = None,
    reason: str = "Content modified after submission/approval",
) -> None:
    """
    Invalidates active or previously approved workflows whenever underlying content changes
    after submission, preserving historical approval records and blocking stale publishing.
    """
    now = datetime.now(timezone.utc)
    if schedule is not None:
        instances = list(
            (
                await db.execute(
                    select(ApprovalInstance).where(
                        ApprovalInstance.organization_id == organization_id,
                        ApprovalInstance.content_schedule_id == schedule.id,
                        ApprovalInstance.is_deleted.is_(False),
                        ApprovalInstance.status.in_(
                            list(
                                ACTIVE_INSTANCE_STATUSES | {ApprovalLifecycleStatus.APPROVED.value}
                            )
                        ),
                    )
                )
            )
            .scalars()
            .all()
        )
        for inst in instances:
            if inst.submitted_version_number == schedule.current_version_number:
                continue
            if inst.status == ApprovalLifecycleStatus.REVISION_REQUESTED.value:
                # Creator is revising while revision requested; keep awaiting resubmit
                schedule.approval_status = ApprovalLifecycleStatus.REVISION_REQUESTED.value
                continue
            wf = (
                await db.execute(
                    select(ApprovalWorkflow).where(ApprovalWorkflow.id == inst.workflow_id)
                )
            ).scalar_one_or_none()
            if wf is not None and not wf.auto_invalidate_on_edit:
                continue

            # Cancel open tasks while keeping completed decision history intact
            open_tasks = list(
                (
                    await db.execute(
                        select(ApprovalTask).where(
                            ApprovalTask.instance_id == inst.id,
                            ApprovalTask.status.in_(list(ACTIONABLE_TASK_STATUSES)),
                        )
                    )
                )
                .scalars()
                .all()
            )
            for t in open_tasks:
                t.status = ApprovalTaskStatus.CANCELLED.value
            inst.status = ApprovalLifecycleStatus.REVISION_REQUESTED.value
            inst.approved_version_number = None
            inst.completed_at = None
            inst.invalidated_reason = reason
            inst.last_activity_at = now
            db.add(
                ApprovalDecision(
                    id=uuid.uuid4(),
                    organization_id=organization_id,
                    business_id=inst.business_id,
                    location_id=inst.location_id,
                    instance_id=inst.id,
                    stage_order=inst.current_stage_order,
                    stage_key="version_guard",
                    action="INVALIDATED",
                    actor_user_id=actor_user_id,
                    comment=reason,
                    content_version_number=schedule.current_version_number,
                    snapshot_hash=inst.content_snapshot_hash,
                )
            )
            db.add(
                ApprovalAuditLog(
                    organization_id=organization_id,
                    business_id=inst.business_id,
                    location_id=inst.location_id,
                    actor_user_id=actor_user_id,
                    instance_id=inst.id,
                    workflow_id=inst.workflow_id,
                    action="APPROVAL_INVALIDATED_BY_EDIT",
                    resource_type="content_schedule",
                    resource_id=str(schedule.id),
                    severity="WARNING",
                    details_json={
                        "reason": reason,
                        "previous_version": inst.submitted_version_number,
                        "new_version": schedule.current_version_number,
                    },
                )
            )
            schedule.approval_status = "INVALIDATED"
            schedule.approved_version_number = None
            schedule.approved_at = None
            for tgt in await _load_schedule_targets_safe(db, schedule):
                if tgt.status in {
                    PublishingLifecycleStatus.SCHEDULED.value,
                    PublishingLifecycleStatus.QUEUED.value,
                    PublishingLifecycleStatus.PAUSED.value,
                }:
                    tgt.status = PublishingLifecycleStatus.PENDING_APPROVAL.value
            if schedule.aggregate_status in {
                PublishingLifecycleStatus.SCHEDULED.value,
                PublishingLifecycleStatus.QUEUED.value,
                PublishingLifecycleStatus.PAUSED.value,
            }:
                schedule.aggregate_status = PublishingLifecycleStatus.PENDING_APPROVAL.value

    if ai_content is not None:
        ai_instances = list(
            (
                await db.execute(
                    select(ApprovalInstance).where(
                        ApprovalInstance.organization_id == organization_id,
                        ApprovalInstance.ai_content_id == ai_content.id,
                        ApprovalInstance.is_deleted.is_(False),
                        ApprovalInstance.status.in_(
                            list(
                                ACTIVE_INSTANCE_STATUSES | {ApprovalLifecycleStatus.APPROVED.value}
                            )
                        ),
                    )
                )
            )
            .scalars()
            .all()
        )
        for inst in ai_instances:
            if inst.submitted_version_number == ai_content.current_version_number:
                continue
            if inst.status == ApprovalLifecycleStatus.REVISION_REQUESTED.value:
                ai_content.approval_status = ApprovalLifecycleStatus.REVISION_REQUESTED.value
                continue
            open_tasks = list(
                (
                    await db.execute(
                        select(ApprovalTask).where(
                            ApprovalTask.instance_id == inst.id,
                            ApprovalTask.status.in_(list(ACTIONABLE_TASK_STATUSES)),
                        )
                    )
                )
                .scalars()
                .all()
            )
            for t in open_tasks:
                t.status = ApprovalTaskStatus.CANCELLED.value
            inst.status = ApprovalLifecycleStatus.REVISION_REQUESTED.value
            inst.approved_version_number = None
            inst.completed_at = None
            inst.invalidated_reason = reason
            inst.last_activity_at = now
            db.add(
                ApprovalDecision(
                    id=uuid.uuid4(),
                    organization_id=organization_id,
                    business_id=inst.business_id,
                    location_id=inst.location_id,
                    instance_id=inst.id,
                    stage_order=inst.current_stage_order,
                    stage_key="version_guard",
                    action="INVALIDATED",
                    actor_user_id=actor_user_id,
                    comment=reason,
                    content_version_number=ai_content.current_version_number,
                    snapshot_hash=inst.content_snapshot_hash,
                )
            )
            ai_content.approval_status = "INVALIDATED"
            ai_content.approved_version_number = None

        linked_schedules = list(
            (
                await db.execute(
                    select(ContentSchedule)
                    .options(selectinload(ContentSchedule.targets))
                    .where(
                        ContentSchedule.organization_id == organization_id,
                        ContentSchedule.ai_content_id == ai_content.id,
                        ContentSchedule.is_deleted.is_(False),
                    )
                )
            )
            .scalars()
            .all()
        )
        for l_sched in linked_schedules:
            l_sched.current_version_number += 1
            await record_schedule_revision(
                db,
                schedule=l_sched,
                edit_action="AI_DRAFT_UPDATED",
                actor_user_id=actor_user_id,
                change_summary=reason,
                ai_content_version_number=ai_content.current_version_number,
            )
            await handle_content_mutated(
                db,
                organization_id=organization_id,
                schedule=l_sched,
                actor_user_id=actor_user_id,
                reason=reason,
            )


# ── Stage Progression Helpers ──────────────────────────────────────────────────


async def _load_version_stages(
    db: AsyncSession, workflow_version_id: uuid.UUID
) -> list[ApprovalWorkflowStage]:
    return list(
        (
            await db.execute(
                select(ApprovalWorkflowStage)
                .where(ApprovalWorkflowStage.workflow_version_id == workflow_version_id)
                .order_by(ApprovalWorkflowStage.stage_order.asc())
            )
        )
        .scalars()
        .all()
    )


async def _spawn_stage_tasks_from(
    db: AsyncSession,
    *,
    instance: ApprovalInstance,
    stages: list[ApprovalWorkflowStage],
    start_stage_order: int,
    content_meta: dict[str, Any],
    default_due_at: datetime | None,
) -> tuple[int, list[ApprovalTask]]:
    """
    Activates the next applicable stage(s) starting at start_stage_order.
    Consecutive PARALLEL stages are activated simultaneously before hitting a sequential barrier.
    """
    now = datetime.now(timezone.utc)
    applicable_stages = [
        s
        for s in stages
        if s.stage_order >= start_stage_order
        and evaluate_stage_condition(
            s,
            content_type=str(content_meta.get("content_type", "SOCIAL_POST")),
            platforms=list(content_meta.get("platforms", [])),
            body_text=str(content_meta.get("base_body", "")),
            title=str(content_meta.get("title", "")),
            is_ai_generated=bool(instance.ai_content_id is not None),
            target_count=len(content_meta.get("targets", [])) or 1,
            schedule_mode=str(content_meta.get("schedule_mode", "SCHEDULED")),
        )
    ]
    if not applicable_stages:
        return start_stage_order, []

    first_stage = applicable_stages[0]
    batch_stages: list[ApprovalWorkflowStage] = [first_stage]
    if first_stage.stage_type == ApprovalStageType.PARALLEL.value:
        for nxt in applicable_stages[1:]:
            if nxt.stage_type == ApprovalStageType.PARALLEL.value:
                batch_stages.append(nxt)
            else:
                break

    created_tasks: list[ApprovalTask] = []
    title_str = str(content_meta.get("title") or "Submitted Content")
    for st in batch_stages:
        reviewers = await resolve_stage_reviewers(
            db,
            organization_id=instance.organization_id,
            business_id=instance.business_id,
            location_id=instance.location_id,
            stage=st,
        )
        due = default_due_at or (now + timedelta(hours=st.sla_hours) if st.sla_hours else None)
        if not reviewers:
            # Fallback to role-based org ADMIN assignment if dynamic pool resolved 0 concrete users
            reviewers = await resolve_stage_reviewers(
                db,
                organization_id=instance.organization_id,
                business_id=instance.business_id,
                location_id=instance.location_id,
                stage=ApprovalWorkflowStage(
                    stage_order=st.stage_order,
                    stage_key=st.stage_key,
                    name=st.name,
                    stage_type=st.stage_type,
                    is_mandatory=st.is_mandatory,
                    approval_rule=st.approval_rule,
                    reviewer_targets_json=[{"target_type": "ROLE", "role": "ADMIN"}],
                ),
            )
        for ass in reviewers:
            task = ApprovalTask(
                id=uuid.uuid4(),
                organization_id=instance.organization_id,
                business_id=instance.business_id,
                location_id=instance.location_id,
                instance_id=instance.id,
                stage_id=st.id,
                assigned_user_id=ass.assigned_user_id,
                assigned_team_id=ass.assigned_team_id,
                original_assigned_user_id=ass.assigned_user_id,
                stage_order=st.stage_order,
                stage_key=st.stage_key,
                stage_name=st.name,
                assignment_type=ass.assignment_type,
                assigned_role=ass.assigned_role,
                is_optional_reviewer=ass.is_optional,
                is_mandatory_final=ass.is_mandatory_final,
                status=ApprovalTaskStatus.PENDING.value,
                due_at=due,
                content_version_number=instance.submitted_version_number,
            )
            db.add(task)
            created_tasks.append(task)

            db.add(
                ApprovalAuditLog(
                    organization_id=instance.organization_id,
                    business_id=instance.business_id,
                    location_id=instance.location_id,
                    instance_id=instance.id,
                    workflow_id=instance.workflow_id,
                    action="REVIEWER_ASSIGNED",
                    resource_type="approval_task",
                    resource_id=str(task.id),
                    severity="INFO",
                    details_json={
                        "stage_order": st.stage_order,
                        "assignment_type": ass.assignment_type,
                        "assigned_user_id": str(ass.assigned_user_id)
                        if ass.assigned_user_id
                        else None,
                        "assigned_role": ass.assigned_role,
                        "assigned_team_id": str(ass.assigned_team_id)
                        if ass.assigned_team_id
                        else None,
                    },
                )
            )

            # Notify directly assigned user (if user-level assignment)
            if ass.assigned_user_id is not None:
                await emit_publishing_notification(
                    db,
                    organization_id=instance.organization_id,
                    notification_type=PublishingNotificationType.APPROVAL_REQUESTED.value,
                    title=f"Review Requested: {title_str}",
                    message=f"You have been assigned stage '{st.name}' for v{instance.submitted_version_number}.",
                    severity="INFO",
                    business_id=instance.business_id,
                    recipient_user_id=ass.assigned_user_id,
                    schedule_id=instance.content_schedule_id,
                    approval_instance_id=instance.id,
                    dedup_key=f"appr_req:{instance.id}:{task.id}:v{instance.submitted_version_number}",
                    request_email_hook=True,
                )
    await db.flush()
    return first_stage.stage_order, created_tasks


async def _sync_channel_entity_approval(
    db: AsyncSession,
    *,
    organization_id: uuid.UUID,
    provider_key: str,
    entity_id: uuid.UUID,
    status_value: str,
    actor_user_id: uuid.UUID | None,
) -> None:
    """Updates linked legacy channel entity workflow status cleanly upon workflow state transitions."""
    now = datetime.now(timezone.utc)
    pk = provider_key.lower()
    if pk == "meta":
        from app.modules.integrations.meta.models import MetaSocialPost

        obj = (
            await db.execute(
                select(MetaSocialPost).where(
                    MetaSocialPost.id == entity_id,
                    MetaSocialPost.organization_id == organization_id,
                )
            )
        ).scalar_one_or_none()
        if obj is not None:
            obj.workflow_status = status_value
            if status_value == "APPROVED" and actor_user_id is not None:
                obj.approved_by_user_id = actor_user_id
                obj.approved_at = now
    elif pk == "linkedin":
        from app.modules.integrations.linkedin.models import LinkedInPost

        obj = (
            await db.execute(
                select(LinkedInPost).where(
                    LinkedInPost.id == entity_id,
                    LinkedInPost.organization_id == organization_id,
                )
            )
        ).scalar_one_or_none()
        if obj is not None:
            obj.workflow_status = status_value
            if status_value == "APPROVED" and actor_user_id is not None:
                obj.approved_by_user_id = actor_user_id
    elif pk == "x":
        from app.modules.integrations.x.models import XPost

        obj = (
            await db.execute(
                select(XPost).where(
                    XPost.id == entity_id,
                    XPost.organization_id == organization_id,
                )
            )
        ).scalar_one_or_none()
        if obj is not None:
            obj.status = status_value
            if status_value == "APPROVED" and actor_user_id is not None:
                obj.approved_by_user_id = actor_user_id
    elif pk == "youtube":
        from app.modules.integrations.youtube.models import YouTubeVideo

        obj = (
            await db.execute(
                select(YouTubeVideo).where(
                    YouTubeVideo.id == entity_id,
                    YouTubeVideo.organization_id == organization_id,
                )
            )
        ).scalar_one_or_none()
        if obj is not None:
            obj.lifecycle_status = status_value
            if status_value == "APPROVED" and actor_user_id is not None:
                obj.approved_by_user_id = actor_user_id
    elif pk.startswith("inbox:"):
        from app.modules.inbox.service import handle_inbox_reply_approval_transition

        await handle_inbox_reply_approval_transition(
            db,
            organization_id=organization_id,
            inbox_item_id=entity_id,
            approval_status=status_value,
            actor_user_id=actor_user_id,
        )
    elif pk == "pinterest":
        from app.modules.integrations.pinterest.models import PinterestPin

        obj = (
            await db.execute(
                select(PinterestPin).where(
                    PinterestPin.id == entity_id,
                    PinterestPin.organization_id == organization_id,
                )
            )
        ).scalar_one_or_none()
        if obj is not None:
            obj.lifecycle_status = status_value
            if status_value == "APPROVED" and actor_user_id is not None:
                obj.approved_by_user_id = actor_user_id


async def _load_submission_target(
    db: AsyncSession,
    *,
    tenant_context: TenantContext,
    dto: ApprovalSubmitRequestDTO,
) -> tuple[
    uuid.UUID,
    uuid.UUID | None,
    int,
    str,
    dict[str, Any],
    ContentSchedule | None,
    AiGeneratedContent | None,
]:
    org_id = tenant_context.organization.id
    ttype = dto.target_type.upper()

    if ttype == ApprovalTargetType.CONTENT_SCHEDULE.value:
        if dto.content_schedule_id is None:
            raise ValidationException("content_schedule_id is required.")
        sched = (
            await db.execute(
                select(ContentSchedule)
                .options(selectinload(ContentSchedule.targets))
                .where(
                    ContentSchedule.id == dto.content_schedule_id,
                    ContentSchedule.organization_id == org_id,
                    ContentSchedule.is_deleted.is_(False),
                )
            )
        ).scalar_one_or_none()
        if sched is None:
            raise ResourceNotFoundException("ContentSchedule", str(dto.content_schedule_id))
        await authorize_business_access(
            db,
            tenant_context,
            sched.business_id,
            Permission.APPROVALS_SUBMIT.value,
            sched.location_id,
        )
        ver_num, snap_hash, snap_json = await record_schedule_revision(
            db,
            schedule=sched,
            edit_action="SUBMITTED",
            actor_user_id=tenant_context.user.id,
            change_summary="Captured snapshot for approval submission",
        )
        return sched.business_id, sched.location_id, ver_num, snap_hash, snap_json, sched, None

    if ttype == ApprovalTargetType.AI_CONTENT.value:
        if dto.ai_content_id is None:
            raise ValidationException("ai_content_id is required.")
        ai_item = (
            await db.execute(
                select(AiGeneratedContent).where(
                    AiGeneratedContent.id == dto.ai_content_id,
                    AiGeneratedContent.organization_id == org_id,
                    AiGeneratedContent.is_deleted.is_(False),
                )
            )
        ).scalar_one_or_none()
        if ai_item is None:
            raise ResourceNotFoundException("AiGeneratedContent", str(dto.ai_content_id))
        if ai_item.business_id is None:
            raise ValidationException(
                "AI draft must belong to a Business before submitting to an approval workflow."
            )
        await authorize_business_access(
            db,
            tenant_context,
            ai_item.business_id,
            Permission.APPROVALS_SUBMIT.value,
            ai_item.location_id,
        )
        snap_hash = compute_content_snapshot_hash(
            title=ai_item.title,
            base_body=ai_item.body_text,
            hashtags=ai_item.hashtags_json,
            ai_content_version_number=ai_item.current_version_number,
        )
        snap_json = {
            "title": ai_item.title,
            "base_body": ai_item.body_text,
            "hashtags": list(ai_item.hashtags_json or []),
            "platforms": [ai_item.platform],
            "content_type": ai_item.content_type,
            "targets": [],
        }
        return (
            ai_item.business_id,
            ai_item.location_id,
            ai_item.current_version_number,
            snap_hash,
            snap_json,
            None,
            ai_item,
        )

    if ttype == ApprovalTargetType.CHANNEL_POST.value:
        if not dto.channel_provider_key or dto.channel_entity_id is None:
            raise ValidationException(
                "channel_provider_key and channel_entity_id are required for CHANNEL_POST."
            )
        pk = dto.channel_provider_key.lower()
        biz_id: uuid.UUID | None = None
        loc_id: uuid.UUID | None = None
        title = ""
        body = ""
        if pk == "meta":
            from app.modules.integrations.meta.models import MetaSocialPost

            obj = (
                await db.execute(
                    select(MetaSocialPost).where(
                        MetaSocialPost.id == dto.channel_entity_id,
                        MetaSocialPost.organization_id == org_id,
                    )
                )
            ).scalar_one_or_none()
            if obj:
                biz_id, loc_id, title, body = (
                    obj.business_id,
                    obj.location_id,
                    obj.title or "Meta Post",
                    obj.caption or "",
                )
        elif pk == "linkedin":
            from app.modules.integrations.linkedin.models import LinkedInPost

            obj = (
                await db.execute(
                    select(LinkedInPost).where(
                        LinkedInPost.id == dto.channel_entity_id,
                        LinkedInPost.organization_id == org_id,
                    )
                )
            ).scalar_one_or_none()
            if obj:
                biz_id, loc_id, title, body = (
                    obj.business_id,
                    obj.location_id,
                    obj.article_title or "LinkedIn Post",
                    obj.commentary or "",
                )
        elif pk == "x":
            from app.modules.integrations.x.models import XPost

            obj = (
                await db.execute(
                    select(XPost).where(
                        XPost.id == dto.channel_entity_id,
                        XPost.organization_id == org_id,
                    )
                )
            ).scalar_one_or_none()
            if obj:
                biz_id, loc_id, title, body = (
                    obj.business_id,
                    obj.location_id,
                    "X Post",
                    obj.text or "",
                )
        elif pk == "youtube":
            from app.modules.integrations.youtube.models import YouTubeVideo

            obj = (
                await db.execute(
                    select(YouTubeVideo).where(
                        YouTubeVideo.id == dto.channel_entity_id,
                        YouTubeVideo.organization_id == org_id,
                    )
                )
            ).scalar_one_or_none()
            if obj:
                biz_id, loc_id, title, body = (
                    obj.business_id,
                    obj.location_id,
                    obj.title,
                    obj.description or "",
                )
        elif pk == "pinterest":
            from app.modules.integrations.pinterest.models import PinterestPin

            obj = (
                await db.execute(
                    select(PinterestPin).where(
                        PinterestPin.id == dto.channel_entity_id,
                        PinterestPin.organization_id == org_id,
                    )
                )
            ).scalar_one_or_none()
            if obj:
                biz_id, loc_id, title, body = (
                    obj.business_id,
                    obj.location_id,
                    obj.title or "Pinterest Pin",
                    obj.description or "",
                )
        if biz_id is None:
            raise ResourceNotFoundException("ChannelPost", str(dto.channel_entity_id))
        await authorize_business_access(
            db, tenant_context, biz_id, Permission.APPROVALS_SUBMIT.value, loc_id
        )
        snap_hash = compute_content_snapshot_hash(
            title=title,
            base_body=body,
            targets_payload=[
                {"provider_key": pk, "external_account_ref_id": str(dto.channel_entity_id)}
            ],
        )
        snap_json = {
            "title": title,
            "base_body": body,
            "hashtags": [],
            "platforms": [pk],
            "content_type": "SOCIAL_POST",
            "targets": [],
        }
        return biz_id, loc_id, 1, snap_hash, snap_json, None, None

    if ttype == ApprovalTargetType.INBOX_REPLY.value:
        if dto.channel_entity_id is None:
            raise ValidationException("channel_entity_id is required for INBOX_REPLY.")
        from app.modules.business.models import Business
        from app.modules.inbox.models import InboxItem

        item = (
            await db.execute(
                select(InboxItem).where(
                    InboxItem.id == dto.channel_entity_id,
                    InboxItem.organization_id == org_id,
                )
            )
        ).scalar_one_or_none()
        if item is None:
            raise ResourceNotFoundException("InboxItem", str(dto.channel_entity_id))

        target_biz_id = item.business_id
        if target_biz_id is None:
            target_biz_id = (
                await db.execute(
                    select(Business.id)
                    .where(
                        Business.organization_id == org_id,
                        Business.is_deleted.is_(False),
                    )
                    .limit(1)
                )
            ).scalar_one_or_none()
        if target_biz_id is None:
            raise ValidationException(
                "Inbox reply must belong to a Business before submitting to an approval workflow."
            )
        await authorize_business_access(
            db,
            tenant_context,
            target_biz_id,
            Permission.APPROVALS_SUBMIT.value,
            item.location_id,
        )
        title = f"Inbox Reply ({item.platform})"
        snap_hash = compute_content_snapshot_hash(
            title=title,
            base_body=item.body_text or "",
            targets_payload=[
                {
                    "provider_key": f"inbox:{item.platform}",
                    "external_account_ref_id": str(item.id),
                }
            ],
        )
        snap_json = {
            "title": title,
            "base_body": item.body_text or "",
            "hashtags": [],
            "platforms": [item.platform],
            "content_type": "INBOX_REPLY",
            "targets": [],
        }
        return target_biz_id, item.location_id, 1, snap_hash, snap_json, None, None

    if ttype == ApprovalTargetType.CAMPAIGN.value:
        if dto.channel_entity_id is None:
            raise ValidationException("channel_entity_id is required for CAMPAIGN.")
        from app.modules.campaigns.models import Campaign

        campaign = (
            await db.execute(
                select(Campaign).where(
                    Campaign.id == dto.channel_entity_id,
                    Campaign.organization_id == org_id,
                    Campaign.is_deleted.is_(False),
                )
            )
        ).scalar_one_or_none()
        if campaign is None:
            raise ResourceNotFoundException("Campaign", str(dto.channel_entity_id))
        await authorize_business_access(
            db,
            tenant_context,
            campaign.business_id,
            Permission.APPROVALS_SUBMIT.value,
            campaign.location_id,
        )
        platforms = sorted({ch.provider_key for ch in (campaign.channels or [])}) or ["campaign"]
        snap_hash = compute_content_snapshot_hash(
            title=campaign.name,
            base_body=f"{campaign.objective}|{campaign.description or ''}|{campaign.start_at}|{campaign.end_at}",
            targets_payload=[
                {"provider_key": pk, "external_account_ref_id": str(campaign.id)}
                for pk in platforms
            ],
        )
        snap_json = {
            "title": campaign.name,
            "base_body": campaign.description or "",
            "objective": campaign.objective,
            "hashtags": list(campaign.tags_json or []),
            "platforms": platforms,
            "content_type": "CAMPAIGN",
            "targets": [],
        }
        return campaign.business_id, campaign.location_id, 1, snap_hash, snap_json, None, None

    if ttype == ApprovalTargetType.AUTOMATION_STEP.value:
        if dto.channel_entity_id is None:
            raise ValidationException("An automation approval step is required.")
        from app.modules.automation.service import approval_target_snapshot

        business_id, snapshot = await approval_target_snapshot(
            db, tenant_context, dto.channel_entity_id
        )
        snapshot_hash = compute_content_snapshot_hash(
            title=snapshot["title"], base_body=snapshot["base_body"]
        )
        return business_id, None, 1, snapshot_hash, snapshot, None, None

    if ttype == ApprovalTargetType.CREATIVE_DOCUMENT.value:
        if dto.channel_entity_id is None:
            raise ValidationException("channel_entity_id is required for CREATIVE_DOCUMENT.")
        from app.modules.creative_studio.models import CreativeDocument

        doc = (
            await db.execute(
                select(CreativeDocument).where(
                    CreativeDocument.id == dto.channel_entity_id,
                    CreativeDocument.organization_id == org_id,
                    CreativeDocument.is_deleted.is_(False),
                )
            )
        ).scalar_one_or_none()
        if doc is None:
            raise ResourceNotFoundException("CreativeDocument", str(dto.channel_entity_id))
        await authorize_business_access(
            db,
            tenant_context,
            doc.business_id,
            Permission.APPROVALS_SUBMIT.value,
            doc.location_id,
        )
        snap_hash = compute_content_snapshot_hash(
            title=doc.title,
            base_body=f"{doc.category}|{doc.target_platform}|{doc.width}x{doc.height}|v{doc.current_version_number}",
            ai_content_version_number=doc.current_version_number,
        )
        snap_json = {
            "title": doc.title,
            "base_body": f"Visual creative ({doc.width}x{doc.height}) for {doc.target_platform}",
            "platforms": [doc.target_platform],
            "content_type": "CREATIVE_DOCUMENT",
            "version_number": doc.current_version_number,
            "targets": [],
        }
        return (
            doc.business_id,
            doc.location_id,
            doc.current_version_number,
            snap_hash,
            snap_json,
            None,
            None,
        )

    if ttype == ApprovalTargetType.BRAND_ASSET.value:
        if dto.channel_entity_id is None:
            raise ValidationException("channel_entity_id is required for BRAND_ASSET.")
        from app.modules.creative_studio.models import CreativeBrandAsset

        asset = (
            await db.execute(
                select(CreativeBrandAsset).where(
                    CreativeBrandAsset.id == dto.channel_entity_id,
                    CreativeBrandAsset.organization_id == org_id,
                    CreativeBrandAsset.is_deleted.is_(False),
                )
            )
        ).scalar_one_or_none()
        if asset is None:
            raise ResourceNotFoundException("CreativeBrandAsset", str(dto.channel_entity_id))
        await authorize_business_access(
            db,
            tenant_context,
            asset.business_id,
            Permission.APPROVALS_SUBMIT.value,
        )
        snap_hash = compute_content_snapshot_hash(
            title=asset.name,
            base_body=f"{asset.category}|{asset.mime_type}|v{asset.current_version_number}|{asset.sha256_checksum or ''}",
            ai_content_version_number=asset.current_version_number,
        )
        snap_json = {
            "title": asset.name,
            "base_body": f"Brand asset ({asset.category}, {asset.mime_type})",
            "platforms": ["general"],
            "content_type": "BRAND_ASSET",
            "version_number": asset.current_version_number,
            "targets": [],
        }
        return (
            asset.business_id,
            None,
            asset.current_version_number,
            snap_hash,
            snap_json,
            None,
            None,
        )

    if ttype == ApprovalTargetType.DESIGN_TEMPLATE.value:
        if dto.channel_entity_id is None:
            raise ValidationException("channel_entity_id is required for DESIGN_TEMPLATE.")
        from app.modules.creative_studio.models import CreativeDesignTemplate

        tpl = (
            await db.execute(
                select(CreativeDesignTemplate).where(
                    CreativeDesignTemplate.id == dto.channel_entity_id,
                    CreativeDesignTemplate.organization_id == org_id,
                    CreativeDesignTemplate.is_deleted.is_(False),
                )
            )
        ).scalar_one_or_none()
        if tpl is None:
            raise ResourceNotFoundException("CreativeDesignTemplate", str(dto.channel_entity_id))
        snap_hash = compute_content_snapshot_hash(
            title=tpl.name,
            base_body=f"{tpl.category}|{tpl.target_platform}|v{tpl.current_version_number}",
            ai_content_version_number=tpl.current_version_number,
        )
        snap_json = {
            "title": tpl.name,
            "base_body": f"Design template ({tpl.category}) for {tpl.target_platform}",
            "platforms": [tpl.target_platform],
            "content_type": "DESIGN_TEMPLATE",
            "version_number": tpl.current_version_number,
            "targets": [],
        }
        return tpl.business_id, None, tpl.current_version_number, snap_hash, snap_json, None, None

    raise ValidationException(f"Unsupported target_type '{dto.target_type}'.")


async def submit_for_approval(
    db: AsyncSession,
    *,
    tenant_context: TenantContext,
    dto: ApprovalSubmitRequestDTO,
) -> ApprovalInstanceDetailDTO:
    org_id = tenant_context.organization.id
    if not tenant_context.has_permission(Permission.APPROVALS_SUBMIT.value):
        raise ForbiddenException("Missing approvals:submit permission.")
    await _enforce_feature(db, organization_id=org_id, feature_key="approvals.submissions.monthly")

    biz_id, loc_id, ver_num, snap_hash, snap_json, sched, ai_item = await _load_submission_target(
        db, tenant_context=tenant_context, dto=dto
    )

    wf_pair = await select_applicable_workflow(
        db,
        organization_id=org_id,
        business_id=biz_id,
        location_id=loc_id,
        content_type=str(snap_json.get("content_type", "SOCIAL_POST")),
        platforms=list(snap_json.get("platforms", [])),
        workflow_id=dto.workflow_id,
    )
    if wf_pair is None:
        raise ValidationException(
            "No active approval workflow applies to this business, platform, or content type."
        )
    wf, wf_ver = wf_pair
    stages = await _load_version_stages(db, wf_ver.id)
    if not stages:
        raise ValidationException("Selected approval workflow contains no stages.")

    # Check existing in-flight instance for this content target
    existing_stmt = select(ApprovalInstance).where(
        ApprovalInstance.organization_id == org_id,
        ApprovalInstance.is_deleted.is_(False),
        ApprovalInstance.status.in_(list(ACTIVE_INSTANCE_STATUSES)),
    )
    if sched is not None:
        existing_stmt = existing_stmt.where(ApprovalInstance.content_schedule_id == sched.id)
    elif ai_item is not None:
        existing_stmt = existing_stmt.where(ApprovalInstance.ai_content_id == ai_item.id)
    elif dto.channel_entity_id is not None:
        existing_stmt = existing_stmt.where(
            ApprovalInstance.channel_entity_id == dto.channel_entity_id
        )
    existing = (await db.execute(existing_stmt)).scalar_one_or_none()
    if existing is not None:
        if existing.status == ApprovalLifecycleStatus.REVISION_REQUESTED.value:
            return await resubmit_approval_instance(
                db,
                tenant_context=tenant_context,
                instance_id=existing.id,
                dto=ApprovalResubmitRequestDTO(
                    submission_notes=dto.submission_notes,
                    priority=dto.priority,
                ),
            )
        raise ConflictException(
            f"An active approval workflow instance ({existing.status}) already exists for this content."
        )

    now = datetime.now(timezone.utc)
    inst = ApprovalInstance(
        id=uuid.uuid4(),
        organization_id=org_id,
        business_id=biz_id,
        location_id=loc_id,
        workflow_id=wf.id,
        workflow_version_id=wf_ver.id,
        content_schedule_id=sched.id if sched else None,
        ai_content_id=ai_item.id if ai_item else None,
        submitted_by_user_id=tenant_context.user.id,
        target_type=dto.target_type.upper(),
        channel_provider_key=dto.channel_provider_key.lower() if dto.channel_provider_key else None,
        channel_entity_id=dto.channel_entity_id,
        workflow_version_number=wf_ver.version_number,
        submitted_version_number=ver_num,
        approved_version_number=None,
        content_snapshot_hash=snap_hash,
        content_snapshot_json=snap_json,
        status=ApprovalLifecycleStatus.PENDING_APPROVAL.value,
        current_stage_order=1,
        total_stages=len(stages),
        priority=(
            dto.priority.upper()
            if dto.priority.upper() in {p.value for p in ApprovalPriority}
            else ApprovalPriority.NORMAL.value
        ),
        submitted_at=now,
        due_at=dto.due_at,
        last_activity_at=now,
        submission_notes=dto.submission_notes,
    )
    db.add(inst)
    await db.flush()

    content_meta = {
        **snap_json,
        "schedule_mode": "IMMEDIATE" if (sched and sched.is_immediate) else "SCHEDULED",
    }
    first_order, created_tasks = await _spawn_stage_tasks_from(
        db,
        instance=inst,
        stages=stages,
        start_stage_order=1,
        content_meta=content_meta,
        default_due_at=dto.due_at,
    )
    inst.current_stage_order = first_order
    if created_tasks and all(t.due_at is not None for t in created_tasks) and inst.due_at is None:
        inst.due_at = max(t.due_at for t in created_tasks if t.due_at is not None)

    db.add(
        ApprovalDecision(
            id=uuid.uuid4(),
            organization_id=org_id,
            business_id=biz_id,
            location_id=loc_id,
            instance_id=inst.id,
            stage_order=first_order,
            stage_key="submission",
            action="SUBMITTED",
            actor_user_id=tenant_context.user.id,
            comment=dto.submission_notes,
            content_version_number=ver_num,
            snapshot_hash=snap_hash,
        )
    )
    db.add(
        ApprovalAuditLog(
            organization_id=org_id,
            business_id=biz_id,
            location_id=loc_id,
            actor_user_id=tenant_context.user.id,
            instance_id=inst.id,
            workflow_id=wf.id,
            action="CONTENT_SUBMITTED_FOR_APPROVAL",
            resource_type=dto.target_type.lower(),
            resource_id=str(
                sched.id if sched else (ai_item.id if ai_item else dto.channel_entity_id)
            ),
            severity="INFO",
            details_json={"version_number": ver_num, "workflow_name": wf.name},
        )
    )

    if sched is not None:
        sched.approval_status = ApprovalLifecycleStatus.PENDING_APPROVAL.value
        sched.active_approval_instance_id = inst.id
        sched.approved_version_number = None
        sched.approved_at = None
        if dto.reserve_scheduled_slot and sched.scheduled_at_utc is not None:
            sched.reserved_publish_at = sched.scheduled_at_utc
        if sched.aggregate_status != PublishingLifecycleStatus.PUBLISHED.value:
            sched.aggregate_status = PublishingLifecycleStatus.PENDING_APPROVAL.value
            for tgt in await _load_schedule_targets_safe(db, sched):
                if tgt.status != PublishingLifecycleStatus.PUBLISHED.value:
                    tgt.status = PublishingLifecycleStatus.PENDING_APPROVAL.value

    if ai_item is not None:
        ai_item.status = "READY_FOR_REVIEW"
        ai_item.approval_status = ApprovalLifecycleStatus.PENDING_APPROVAL.value
        ai_item.active_approval_instance_id = inst.id
        ai_item.approved_version_number = None

    if dto.channel_provider_key and dto.channel_entity_id:
        await _sync_channel_entity_approval(
            db,
            organization_id=org_id,
            provider_key=dto.channel_provider_key,
            entity_id=dto.channel_entity_id,
            status_value="PENDING_APPROVAL",
            actor_user_id=tenant_context.user.id,
        )

    await db.commit()
    return await get_instance_detail(db, tenant_context=tenant_context, instance_id=inst.id)


async def _authorize_actor_for_task(
    db: AsyncSession,
    *,
    tenant_context: TenantContext,
    task: ApprovalTask,
    instance: ApprovalInstance,
) -> tuple[bool, uuid.UUID | None, uuid.UUID | None]:
    """
    Verifies whether the authenticated user is explicitly authorized to act on a task,
    either directly (user, role, team, business/branch manager) or via valid non-chained delegation.
    Returns (is_authorized, on_behalf_of_user_id, delegation_id).
    """
    actor = tenant_context.user
    org_id = tenant_context.organization.id
    now = datetime.now(timezone.utc)

    if task.assigned_user_id is not None and task.assigned_user_id == actor.id:
        return True, None, None

    if task.assignment_type == ReviewerTargetType.ROLE.value and task.assigned_role:
        if tenant_context.role == task.assigned_role:
            return True, None, None
        biz_match = (
            await db.execute(
                select(BusinessMemberAssignment.id).where(
                    BusinessMemberAssignment.business_id == task.business_id,
                    BusinessMemberAssignment.user_id == actor.id,
                    BusinessMemberAssignment.role == task.assigned_role,
                    BusinessMemberAssignment.is_active.is_(True),
                )
            )
        ).scalar_one_or_none()
        if biz_match is not None:
            return True, None, None

    if task.assignment_type == ReviewerTargetType.TEAM.value and task.assigned_team_id is not None:
        in_team = (
            await db.execute(
                select(TeamMembership.id)
                .join(Team, TeamMembership.team_id == Team.id)
                .where(
                    Team.organization_id == org_id,
                    TeamMembership.team_id == task.assigned_team_id,
                    TeamMembership.user_id == actor.id,
                )
            )
        ).scalar_one_or_none()
        if in_team is not None:
            return True, None, None

    if task.assignment_type in {
        ReviewerTargetType.BUSINESS_MANAGER.value,
        ReviewerTargetType.BRANCH_MANAGER.value,
    }:
        mgr_stmt = select(BusinessMemberAssignment.id).where(
            BusinessMemberAssignment.business_id == task.business_id,
            BusinessMemberAssignment.user_id == actor.id,
            BusinessMemberAssignment.is_active.is_(True),
        )
        if task.assignment_type == ReviewerTargetType.BUSINESS_MANAGER.value:
            mgr_stmt = mgr_stmt.where(
                BusinessMemberAssignment.role.in_(
                    ["BUSINESS_OWNER", "BUSINESS_ADMIN", "BUSINESS_MANAGER"]
                ),
                BusinessMemberAssignment.location_id.is_(None),
            )
        else:
            mgr_stmt = mgr_stmt.where(
                BusinessMemberAssignment.role.in_(
                    ["BRANCH_MANAGER", "BUSINESS_MANAGER", "BUSINESS_ADMIN", "BUSINESS_OWNER"]
                )
            )
            if task.location_id is not None:
                mgr_stmt = mgr_stmt.where(
                    (BusinessMemberAssignment.location_id == task.location_id)
                    | (BusinessMemberAssignment.location_id.is_(None))
                )
        if (await db.execute(mgr_stmt)).scalar_one_or_none() is not None:
            return True, None, None

    # Check active non-chained delegation where actor is the delegate for task.assigned_user_id
    if task.assigned_user_id is not None:
        del_rows = list(
            (
                await db.execute(
                    select(ApprovalDelegation).where(
                        ApprovalDelegation.organization_id == org_id,
                        ApprovalDelegation.delegator_user_id == task.assigned_user_id,
                        ApprovalDelegation.delegate_user_id == actor.id,
                        ApprovalDelegation.status == DelegationStatus.ACTIVE.value,
                        ApprovalDelegation.starts_at <= now,
                        ApprovalDelegation.ends_at >= now,
                        ApprovalDelegation.allow_subdelegation.is_(False),
                    )
                )
            )
            .scalars()
            .all()
        )
        for d in del_rows:
            if d.business_id is not None and d.business_id != task.business_id:
                continue
            if d.workflow_id is not None and d.workflow_id != instance.workflow_id:
                continue
            if await _user_allowed_for_business(
                db, organization_id=org_id, user_id=actor.id, business_id=task.business_id
            ):
                return True, task.assigned_user_id, d.id

    return False, None, None


async def _get_current_content_version_and_hash(
    db: AsyncSession, *, instance: ApprovalInstance
) -> tuple[int, str, dict[str, Any]]:
    org_id = instance.organization_id
    if instance.content_schedule_id is not None:
        sched = (
            await db.execute(
                select(ContentSchedule)
                .options(selectinload(ContentSchedule.targets))
                .where(
                    ContentSchedule.id == instance.content_schedule_id,
                    ContentSchedule.organization_id == org_id,
                )
            )
        ).scalar_one_or_none()
        if sched is not None:
            loaded_tgts = await _load_schedule_targets_safe(db, sched)
            tgts = _serialize_targets_list(loaded_tgts)
            snap_hash = compute_content_snapshot_hash(
                title=sched.title,
                base_body=sched.base_body,
                link_url=sched.link_url,
                hashtags=sched.hashtags_json,
                media_asset_ids=sched.media_asset_ids_json,
                targets_payload=tgts,
            )
            snap_json = {
                "title": sched.title,
                "base_body": sched.base_body,
                "link_url": sched.link_url,
                "hashtags": list(sched.hashtags_json or []),
                "media_asset_ids": list(sched.media_asset_ids_json or []),
                "platforms": sorted(
                    {str(t.get("provider_key")) for t in tgts if t.get("provider_key")}
                ),
                "targets": tgts,
                "content_type": sched.content_type,
                "schedule_mode": "IMMEDIATE" if sched.is_immediate else "SCHEDULED",
            }
            return sched.current_version_number, snap_hash, snap_json

    if instance.ai_content_id is not None:
        ai_item = (
            await db.execute(
                select(AiGeneratedContent).where(
                    AiGeneratedContent.id == instance.ai_content_id,
                    AiGeneratedContent.organization_id == org_id,
                )
            )
        ).scalar_one_or_none()
        if ai_item is not None:
            snap_hash = compute_content_snapshot_hash(
                title=ai_item.title,
                base_body=ai_item.body_text,
                hashtags=ai_item.hashtags_json,
                ai_content_version_number=ai_item.current_version_number,
            )
            snap_json = {
                "title": ai_item.title,
                "base_body": ai_item.body_text,
                "hashtags": list(ai_item.hashtags_json or []),
                "platforms": [ai_item.platform],
                "content_type": ai_item.content_type,
                "targets": [],
                "schedule_mode": "SCHEDULED",
            }
            return ai_item.current_version_number, snap_hash, snap_json

    return (
        instance.submitted_version_number,
        instance.content_snapshot_hash,
        dict(instance.content_snapshot_json or {}),
    )


async def act_on_approval_instance(
    db: AsyncSession,
    *,
    tenant_context: TenantContext,
    instance_id: uuid.UUID,
    dto: ApprovalActionRequestDTO,
    _auto_commit: bool = True,
) -> ApprovalInstanceDetailDTO:
    org_id = tenant_context.organization.id
    if not tenant_context.has_permission(Permission.APPROVALS_REVIEW.value):
        raise ForbiddenException("Missing approvals:review permission.")

    action = dto.action.strip().upper()
    if action not in {"APPROVE", "REJECT", "REQUEST_REVISION"}:
        raise ValidationException("action must be APPROVE, REJECT, or REQUEST_REVISION.")
    if action in {"REJECT", "REQUEST_REVISION"} and not (dto.comment and dto.comment.strip()):
        raise ValidationException(
            f"A review comment explaining your reasoning is required when choosing '{action}'."
        )

    inst = (
        await db.execute(
            select(ApprovalInstance).where(
                ApprovalInstance.id == instance_id,
                ApprovalInstance.organization_id == org_id,
                ApprovalInstance.is_deleted.is_(False),
            )
        )
    ).scalar_one_or_none()
    if inst is None:
        raise ResourceNotFoundException("ApprovalInstance", str(instance_id))

    await authorize_business_access(
        db, tenant_context, inst.business_id, Permission.APPROVALS_REVIEW.value, inst.location_id
    )
    if (
        inst.status not in ACTIVE_INSTANCE_STATUSES
        or inst.status == ApprovalLifecycleStatus.REVISION_REQUESTED.value
    ):
        raise ConflictException(
            f"Approval instance status '{inst.status}' is not currently reviewable."
        )

    cur_ver, cur_hash, cur_meta = await _get_current_content_version_and_hash(db, instance=inst)
    if dto.expected_version_number is not None and dto.expected_version_number != cur_ver:
        raise ConflictException(
            f"Stale review target: expected v{dto.expected_version_number}, current content is v{cur_ver}."
        )
    if inst.submitted_version_number != cur_ver or inst.content_snapshot_hash != cur_hash:
        raise ConflictException(
            "Content changed after submission; creator must resubmit the updated version before reviewing."
        )

    wf = (
        await db.execute(select(ApprovalWorkflow).where(ApprovalWorkflow.id == inst.workflow_id))
    ).scalar_one()

    open_tasks = list(
        (
            await db.execute(
                select(ApprovalTask).where(
                    ApprovalTask.instance_id == inst.id,
                    ApprovalTask.status.in_(list(ACTIONABLE_TASK_STATUSES)),
                )
            )
        )
        .scalars()
        .all()
    )

    candidate_tasks = [t for t in open_tasks if t.id == dto.task_id] if dto.task_id else open_tasks
    if not candidate_tasks:
        raise ConflictException("No actionable pending review task found for this instance.")

    selected_task: ApprovalTask | None = None
    behalf_of: uuid.UUID | None = None
    delegation_id: uuid.UUID | None = None
    for t in candidate_tasks:
        ok, ob_uid, del_id = await _authorize_actor_for_task(
            db, tenant_context=tenant_context, task=t, instance=inst
        )
        if ok:
            selected_task = t
            behalf_of = ob_uid
            delegation_id = del_id
            break

    if selected_task is None:
        raise ForbiddenException(
            "You are not an authorized reviewer or active delegate for any open task on this approval stage."
        )

    if (
        not wf.allow_self_approval
        and inst.submitted_by_user_id == tenant_context.user.id
        and behalf_of is None
        and action == "APPROVE"
    ):
        raise ForbiddenException("Workflow rules prohibit self-approval by the content submitter.")

    now = datetime.now(timezone.utc)
    if action == "APPROVE":
        selected_task.status = ApprovalTaskStatus.APPROVED.value
    elif action == "REJECT":
        selected_task.status = ApprovalTaskStatus.REJECTED.value
    else:
        selected_task.status = ApprovalTaskStatus.REVISION_REQUESTED.value

    selected_task.acted_by_user_id = tenant_context.user.id
    selected_task.acted_at = now
    selected_task.decision_comment = dto.comment
    if delegation_id is not None:
        selected_task.delegated_to_user_id = tenant_context.user.id
        selected_task.delegation_id = delegation_id

    db.add(
        ApprovalDecision(
            id=uuid.uuid4(),
            organization_id=org_id,
            business_id=inst.business_id,
            location_id=inst.location_id,
            instance_id=inst.id,
            task_id=selected_task.id,
            actor_user_id=tenant_context.user.id,
            on_behalf_of_user_id=behalf_of,
            delegation_id=delegation_id,
            stage_order=selected_task.stage_order,
            stage_key=selected_task.stage_key,
            action=(
                "APPROVED"
                if action == "APPROVE"
                else ("REJECTED" if action == "REJECT" else "REVISION_REQUESTED")
            ),
            comment=dto.comment,
            content_version_number=inst.submitted_version_number,
            snapshot_hash=inst.content_snapshot_hash,
            metadata_json={"via_delegation": delegation_id is not None},
        )
    )
    inst.last_activity_at = now

    stages = await _load_version_stages(db, inst.workflow_version_id)
    stage_by_order = {s.stage_order: s for s in stages}
    title_str = str((inst.content_snapshot_json or {}).get("title") or "Content")

    if action == "REJECT":
        for t in open_tasks:
            if t.id != selected_task.id:
                t.status = ApprovalTaskStatus.CANCELLED.value
        assert_valid_approval_transition(inst.status, ApprovalLifecycleStatus.REJECTED.value)
        inst.status = ApprovalLifecycleStatus.REJECTED.value
        inst.completed_at = now
        inst.approved_version_number = None
        await _sync_linked_targets_after_transition(
            db,
            instance=inst,
            new_status=ApprovalLifecycleStatus.REJECTED.value,
            actor_user_id=tenant_context.user.id,
        )
        if inst.submitted_by_user_id:
            await emit_publishing_notification(
                db,
                organization_id=org_id,
                notification_type=PublishingNotificationType.APPROVAL_REJECTED.value,
                title=f"Content Rejected: {title_str}",
                message=f"Rejected at stage '{selected_task.stage_name}': {dto.comment}",
                severity="ERROR",
                business_id=inst.business_id,
                recipient_user_id=inst.submitted_by_user_id,
                schedule_id=inst.content_schedule_id,
                approval_instance_id=inst.id,
                dedup_key=f"appr_rej:{inst.id}:{selected_task.id}",
                request_email_hook=True,
            )

    elif action == "REQUEST_REVISION":
        for t in open_tasks:
            if t.id != selected_task.id:
                t.status = ApprovalTaskStatus.CANCELLED.value
        assert_valid_approval_transition(
            inst.status, ApprovalLifecycleStatus.REVISION_REQUESTED.value
        )
        inst.status = ApprovalLifecycleStatus.REVISION_REQUESTED.value
        inst.approved_version_number = None
        await _sync_linked_targets_after_transition(
            db,
            instance=inst,
            new_status=ApprovalLifecycleStatus.REVISION_REQUESTED.value,
            actor_user_id=tenant_context.user.id,
        )
        if inst.submitted_by_user_id:
            await emit_publishing_notification(
                db,
                organization_id=org_id,
                notification_type=PublishingNotificationType.APPROVAL_REVISION_REQUESTED.value,
                title=f"Revision Requested: {title_str}",
                message=f"Reviewer requested changes at '{selected_task.stage_name}': {dto.comment}",
                severity="WARNING",
                business_id=inst.business_id,
                recipient_user_id=inst.submitted_by_user_id,
                schedule_id=inst.content_schedule_id,
                approval_instance_id=inst.id,
                dedup_key=f"appr_rev:{inst.id}:{selected_task.id}",
                request_email_hook=True,
            )

    else:
        # Evaluate all currently active stage(s) belonging to this wave
        all_inst_tasks = list(
            (await db.execute(select(ApprovalTask).where(ApprovalTask.instance_id == inst.id)))
            .scalars()
            .all()
        )
        # Active wave = stages having non-cancelled tasks at or above current_stage_order
        wave_orders = sorted(
            {
                t.stage_order
                for t in all_inst_tasks
                if t.stage_order >= inst.current_stage_order
                and t.content_version_number == inst.submitted_version_number
                and t.status != ApprovalTaskStatus.CANCELLED.value
            }
        )
        stage_outcomes: list[tuple[ApprovalWorkflowStage, str]] = []
        for s_ord in wave_orders:
            st = stage_by_order.get(s_ord)
            if st is None:
                continue
            st_tasks = [
                t
                for t in all_inst_tasks
                if t.stage_order == s_ord
                and t.content_version_number == inst.submitted_version_number
            ]
            outcome = evaluate_stage_outcome(st, st_tasks)
            stage_outcomes.append((st, outcome))

        all_wave_done = all(
            out in {"APPROVED", "OPTIONAL_NON_BLOCKING"} for _, out in stage_outcomes
        )
        if not all_wave_done:
            inst.status = ApprovalLifecycleStatus.PARTIALLY_APPROVED.value
        else:
            # Close remaining ANY_ONE / non-blocking open tasks in completed stages cleanly
            for st, _out in stage_outcomes:
                for t in all_inst_tasks:
                    if t.stage_order == st.stage_order and t.status in ACTIONABLE_TASK_STATUSES:
                        t.status = ApprovalTaskStatus.SKIPPED.value

            max_done_order = max(wave_orders) if wave_orders else inst.current_stage_order
            next_start = max_done_order + 1
            spawn_order, spawned = await _spawn_stage_tasks_from(
                db,
                instance=inst,
                stages=stages,
                start_stage_order=next_start,
                content_meta=cur_meta,
                default_due_at=None,
            )
            # If the newly spawned stage is solely non-blocking optional and nothing after it, check remaining mandatory
            if spawned:
                inst.current_stage_order = spawn_order
                inst.status = ApprovalLifecycleStatus.PARTIALLY_APPROVED.value
            else:
                # Re-verify every mandatory applicable stage has satisfied approvals before sealing APPROVED
                assert_valid_approval_transition(
                    inst.status, ApprovalLifecycleStatus.APPROVED.value
                )
                inst.status = ApprovalLifecycleStatus.APPROVED.value
                inst.approved_version_number = inst.submitted_version_number
                inst.completed_at = now
                inst.invalidated_reason = None
                db.add(
                    ApprovalAuditLog(
                        organization_id=org_id,
                        business_id=inst.business_id,
                        location_id=inst.location_id,
                        actor_user_id=tenant_context.user.id,
                        instance_id=inst.id,
                        workflow_id=inst.workflow_id,
                        action="WORKFLOW_COMPLETED",
                        resource_type="approval_instance",
                        resource_id=str(inst.id),
                        severity="INFO",
                        details_json={"approved_version_number": inst.approved_version_number},
                    )
                )
                await _sync_linked_targets_after_transition(
                    db,
                    instance=inst,
                    new_status=ApprovalLifecycleStatus.APPROVED.value,
                    actor_user_id=tenant_context.user.id,
                )
                if inst.submitted_by_user_id:
                    await emit_publishing_notification(
                        db,
                        organization_id=org_id,
                        notification_type=PublishingNotificationType.APPROVAL_APPROVED.value,
                        title=f"Content Approved: {title_str}",
                        message=f"All mandatory approvals granted for v{inst.approved_version_number}. Ready to schedule/publish.",
                        severity="INFO",
                        business_id=inst.business_id,
                        recipient_user_id=inst.submitted_by_user_id,
                        schedule_id=inst.content_schedule_id,
                        approval_instance_id=inst.id,
                        dedup_key=f"appr_ok:{inst.id}:v{inst.approved_version_number}",
                        request_email_hook=True,
                    )

    if _auto_commit:
        await db.commit()
    else:
        await db.flush()
    return await get_instance_detail(db, tenant_context=tenant_context, instance_id=inst.id)


async def _sync_linked_targets_after_transition(
    db: AsyncSession,
    *,
    instance: ApprovalInstance,
    new_status: str,
    actor_user_id: uuid.UUID | None,
) -> None:
    """Propagates workflow outcomes onto linked ContentSchedule, AiGeneratedContent, or Channel Post."""
    if instance.business_id and new_status in {"APPROVED", "REJECTED"}:
        from app.common.events import stage_business_event

        lineage = None
        if (
            instance.target_type == ApprovalTargetType.AUTOMATION_STEP.value
            and instance.channel_entity_id
        ):
            from app.modules.automation.service import approval_event_lineage

            lineage = await approval_event_lineage(
                db, instance.organization_id, instance.channel_entity_id
            )
        stage_business_event(
            db,
            organization_id=instance.organization_id,
            business_id=instance.business_id,
            lineage=lineage,
            event_type="approval.completed" if new_status == "APPROVED" else "approval.rejected",
            facts={
                "business_id": str(instance.business_id),
                "approval_instance_id": str(instance.id),
                "status": new_status,
            },
        )
    now = datetime.now(timezone.utc)
    if instance.content_schedule_id is not None:
        sched = (
            await db.execute(
                select(ContentSchedule)
                .options(selectinload(ContentSchedule.targets))
                .where(
                    ContentSchedule.id == instance.content_schedule_id,
                    ContentSchedule.organization_id == instance.organization_id,
                )
            )
        ).scalar_one_or_none()
        if sched is not None:
            sched_targets = await _load_schedule_targets_safe(db, sched)
            sched.approval_status = new_status
            if new_status == ApprovalLifecycleStatus.APPROVED.value:
                sched.approved_version_number = instance.approved_version_number
                sched.approved_at = now
                if sched.reserved_publish_at is not None or sched.scheduled_at_utc is not None:
                    sched.scheduled_at_utc = sched.scheduled_at_utc or sched.reserved_publish_at
                    if sched.aggregate_status in {
                        PublishingLifecycleStatus.PENDING_APPROVAL.value,
                        PublishingLifecycleStatus.REVISION_REQUESTED.value,
                    }:
                        sched.aggregate_status = PublishingLifecycleStatus.SCHEDULED.value
                    for tgt in sched_targets:
                        if tgt.status in {
                            PublishingLifecycleStatus.PENDING_APPROVAL.value,
                            PublishingLifecycleStatus.REVISION_REQUESTED.value,
                        }:
                            tgt.status = PublishingLifecycleStatus.SCHEDULED.value
                            if sched.scheduled_at_utc is not None:
                                tgt.scheduled_at_utc = sched.scheduled_at_utc
                elif sched.aggregate_status in {
                    PublishingLifecycleStatus.PENDING_APPROVAL.value,
                    PublishingLifecycleStatus.REVISION_REQUESTED.value,
                }:
                    sched.aggregate_status = PublishingLifecycleStatus.DRAFT.value
                    for tgt in sched_targets:
                        if tgt.status in {
                            PublishingLifecycleStatus.PENDING_APPROVAL.value,
                            PublishingLifecycleStatus.REVISION_REQUESTED.value,
                        }:
                            tgt.status = PublishingLifecycleStatus.DRAFT.value
            elif new_status == ApprovalLifecycleStatus.REVISION_REQUESTED.value:
                sched.approved_version_number = None
                sched.approved_at = None
                if sched.aggregate_status != PublishingLifecycleStatus.PUBLISHED.value:
                    sched.aggregate_status = PublishingLifecycleStatus.REVISION_REQUESTED.value
                    for tgt in sched_targets:
                        if tgt.status != PublishingLifecycleStatus.PUBLISHED.value:
                            tgt.status = PublishingLifecycleStatus.REVISION_REQUESTED.value
            elif new_status in {
                ApprovalLifecycleStatus.REJECTED.value,
                ApprovalLifecycleStatus.WITHDRAWN.value,
                ApprovalLifecycleStatus.CANCELLED.value,
                ApprovalLifecycleStatus.EXPIRED.value,
            }:
                sched.approved_version_number = None
                sched.approved_at = None
                if sched.aggregate_status != PublishingLifecycleStatus.PUBLISHED.value:
                    sched.aggregate_status = PublishingLifecycleStatus.DRAFT.value
                    for tgt in sched_targets:
                        if tgt.status != PublishingLifecycleStatus.PUBLISHED.value:
                            tgt.status = PublishingLifecycleStatus.DRAFT.value

    if instance.ai_content_id is not None:
        ai_item = (
            await db.execute(
                select(AiGeneratedContent).where(
                    AiGeneratedContent.id == instance.ai_content_id,
                    AiGeneratedContent.organization_id == instance.organization_id,
                )
            )
        ).scalar_one_or_none()
        if ai_item is not None:
            ai_item.approval_status = new_status
            if new_status == ApprovalLifecycleStatus.APPROVED.value:
                ai_item.approved_version_number = instance.approved_version_number
                ai_item.status = "READY_FOR_REVIEW"
            else:
                ai_item.approved_version_number = None

    if (
        instance.target_type == ApprovalTargetType.CAMPAIGN.value
        and instance.channel_entity_id is not None
    ):
        from app.modules.campaigns.service import handle_campaign_approval_transition

        await handle_campaign_approval_transition(
            db,
            organization_id=instance.organization_id,
            campaign_id=instance.channel_entity_id,
            approval_status=new_status,
            approval_instance_id=instance.id,
            actor_user_id=actor_user_id,
        )

    if (
        instance.target_type
        in {
            ApprovalTargetType.CREATIVE_DOCUMENT.value,
            ApprovalTargetType.BRAND_ASSET.value,
            ApprovalTargetType.DESIGN_TEMPLATE.value,
        }
        and instance.channel_entity_id is not None
    ):
        from app.modules.creative_studio.models import (
            CreativeBrandAsset,
            CreativeDesignTemplate,
            CreativeDocument,
            CreativeDocumentStatus,
        )

        model_cls = {
            ApprovalTargetType.CREATIVE_DOCUMENT.value: CreativeDocument,
            ApprovalTargetType.BRAND_ASSET.value: CreativeBrandAsset,
            ApprovalTargetType.DESIGN_TEMPLATE.value: CreativeDesignTemplate,
        }[instance.target_type]
        target_row = (
            await db.execute(
                select(model_cls).where(
                    model_cls.id == instance.channel_entity_id,
                    model_cls.organization_id == instance.organization_id,
                )
            )
        ).scalar_one_or_none()
        if target_row is not None:
            target_row.approval_status = new_status
            target_row.active_approval_instance_id = instance.id
            if new_status == ApprovalLifecycleStatus.APPROVED.value:
                target_row.approved_version_number = (
                    instance.approved_version_number or target_row.current_version_number
                )
                if isinstance(target_row, CreativeDocument):
                    target_row.status = CreativeDocumentStatus.APPROVED.value
            else:
                target_row.approved_version_number = None
                if isinstance(target_row, CreativeDocument):
                    target_row.status = (
                        CreativeDocumentStatus.REVISION_REQUESTED.value
                        if new_status == ApprovalLifecycleStatus.REVISION_REQUESTED.value
                        else (
                            CreativeDocumentStatus.REJECTED.value
                            if new_status == ApprovalLifecycleStatus.REJECTED.value
                            else (
                                CreativeDocumentStatus.PENDING_APPROVAL.value
                                if new_status in ACTIVE_INSTANCE_STATUSES
                                else CreativeDocumentStatus.DRAFT.value
                            )
                        )
                    )

    if instance.channel_provider_key and instance.channel_entity_id:
        mapped_ch_status = (
            "APPROVED"
            if new_status == ApprovalLifecycleStatus.APPROVED.value
            else ("PENDING_APPROVAL" if new_status in ACTIVE_INSTANCE_STATUSES else "DRAFT")
        )
        await _sync_channel_entity_approval(
            db,
            organization_id=instance.organization_id,
            provider_key=instance.channel_provider_key,
            entity_id=instance.channel_entity_id,
            status_value=mapped_ch_status,
            actor_user_id=actor_user_id,
        )


async def resubmit_approval_instance(
    db: AsyncSession,
    *,
    tenant_context: TenantContext,
    instance_id: uuid.UUID,
    dto: ApprovalResubmitRequestDTO,
) -> ApprovalInstanceDetailDTO:
    org_id = tenant_context.organization.id
    if not tenant_context.has_permission(Permission.APPROVALS_SUBMIT.value):
        raise ForbiddenException("Missing approvals:submit permission.")

    inst = (
        await db.execute(
            select(ApprovalInstance).where(
                ApprovalInstance.id == instance_id,
                ApprovalInstance.organization_id == org_id,
                ApprovalInstance.is_deleted.is_(False),
            )
        )
    ).scalar_one_or_none()
    if inst is None:
        raise ResourceNotFoundException("ApprovalInstance", str(instance_id))

    await authorize_business_access(
        db, tenant_context, inst.business_id, Permission.APPROVALS_SUBMIT.value, inst.location_id
    )
    if inst.status not in {
        ApprovalLifecycleStatus.REVISION_REQUESTED.value,
        ApprovalLifecycleStatus.PENDING_APPROVAL.value,
    }:
        raise ConflictException(
            f"Only instances in REVISION_REQUESTED status can be resubmitted (got '{inst.status}')."
        )

    cur_ver, cur_hash, cur_meta = await _get_current_content_version_and_hash(db, instance=inst)
    if inst.content_schedule_id is not None:
        sched = (
            await db.execute(
                select(ContentSchedule)
                .options(selectinload(ContentSchedule.targets))
                .where(ContentSchedule.id == inst.content_schedule_id)
            )
        ).scalar_one_or_none()
        if sched is not None:
            await record_schedule_revision(
                db,
                schedule=sched,
                edit_action="RESUBMITTED",
                actor_user_id=tenant_context.user.id,
                change_summary=dto.submission_notes or "Resubmitted after revisions",
            )

    wf = (
        await db.execute(select(ApprovalWorkflow).where(ApprovalWorkflow.id == inst.workflow_id))
    ).scalar_one()
    stages = await _load_version_stages(db, inst.workflow_version_id)

    open_tasks = list(
        (
            await db.execute(
                select(ApprovalTask).where(
                    ApprovalTask.instance_id == inst.id,
                    ApprovalTask.status.in_(list(ACTIONABLE_TASK_STATUSES)),
                )
            )
        )
        .scalars()
        .all()
    )
    for t in open_tasks:
        t.status = ApprovalTaskStatus.CANCELLED.value

    start_order = (
        1
        if wf.revision_behavior == RevisionBehavior.RESET_ALL_STAGES.value
        else inst.current_stage_order
    )
    now = datetime.now(timezone.utc)
    inst.submitted_version_number = cur_ver
    inst.approved_version_number = None
    inst.content_snapshot_hash = cur_hash
    inst.content_snapshot_json = cur_meta
    inst.status = ApprovalLifecycleStatus.RESUBMITTED.value
    inst.invalidated_reason = None
    inst.last_activity_at = now
    if dto.submission_notes is not None:
        inst.submission_notes = dto.submission_notes
    if dto.priority:
        inst.priority = dto.priority.upper()

    spawned_order, _ = await _spawn_stage_tasks_from(
        db,
        instance=inst,
        stages=stages,
        start_stage_order=start_order,
        content_meta=cur_meta,
        default_due_at=inst.due_at,
    )
    inst.current_stage_order = spawned_order
    inst.status = ApprovalLifecycleStatus.PENDING_APPROVAL.value

    db.add(
        ApprovalDecision(
            id=uuid.uuid4(),
            organization_id=org_id,
            business_id=inst.business_id,
            location_id=inst.location_id,
            instance_id=inst.id,
            stage_order=spawned_order,
            stage_key="resubmission",
            action="RESUBMITTED",
            actor_user_id=tenant_context.user.id,
            comment=dto.submission_notes,
            content_version_number=cur_ver,
            snapshot_hash=cur_hash,
        )
    )
    await _sync_linked_targets_after_transition(
        db,
        instance=inst,
        new_status=ApprovalLifecycleStatus.PENDING_APPROVAL.value,
        actor_user_id=tenant_context.user.id,
    )
    await db.commit()
    return await get_instance_detail(db, tenant_context=tenant_context, instance_id=inst.id)


async def withdraw_approval_instance(
    db: AsyncSession,
    *,
    tenant_context: TenantContext,
    instance_id: uuid.UUID,
    dto: ApprovalWithdrawRequestDTO,
) -> ApprovalInstanceDetailDTO:
    org_id = tenant_context.organization.id
    if not tenant_context.has_permission(Permission.APPROVALS_WITHDRAW.value):
        raise ForbiddenException("Missing approvals:withdraw permission.")

    inst = (
        await db.execute(
            select(ApprovalInstance).where(
                ApprovalInstance.id == instance_id,
                ApprovalInstance.organization_id == org_id,
                ApprovalInstance.is_deleted.is_(False),
            )
        )
    ).scalar_one_or_none()
    if inst is None:
        raise ResourceNotFoundException("ApprovalInstance", str(instance_id))

    await authorize_business_access(
        db, tenant_context, inst.business_id, Permission.APPROVALS_WITHDRAW.value, inst.location_id
    )
    if inst.submitted_by_user_id != tenant_context.user.id and not tenant_context.has_permission(
        Permission.APPROVALS_WORKFLOWS_MANAGE.value
    ):
        raise ForbiddenException(
            "Only the submitter or an administrator can withdraw this request."
        )

    assert_valid_approval_transition(inst.status, ApprovalLifecycleStatus.WITHDRAWN.value)
    now = datetime.now(timezone.utc)
    open_tasks = list(
        (
            await db.execute(
                select(ApprovalTask).where(
                    ApprovalTask.instance_id == inst.id,
                    ApprovalTask.status.in_(list(ACTIONABLE_TASK_STATUSES)),
                )
            )
        )
        .scalars()
        .all()
    )
    for t in open_tasks:
        t.status = ApprovalTaskStatus.CANCELLED.value

    inst.status = ApprovalLifecycleStatus.WITHDRAWN.value
    inst.approved_version_number = None
    inst.completed_at = now
    inst.last_activity_at = now

    db.add(
        ApprovalDecision(
            id=uuid.uuid4(),
            organization_id=org_id,
            business_id=inst.business_id,
            location_id=inst.location_id,
            instance_id=inst.id,
            stage_order=inst.current_stage_order,
            stage_key="withdrawn",
            action="WITHDRAWN",
            actor_user_id=tenant_context.user.id,
            comment=dto.reason,
            content_version_number=inst.submitted_version_number,
            snapshot_hash=inst.content_snapshot_hash,
        )
    )
    await _sync_linked_targets_after_transition(
        db,
        instance=inst,
        new_status=ApprovalLifecycleStatus.WITHDRAWN.value,
        actor_user_id=tenant_context.user.id,
    )
    await db.commit()
    return await get_instance_detail(db, tenant_context=tenant_context, instance_id=inst.id)


async def reassign_approval_task(
    db: AsyncSession,
    *,
    tenant_context: TenantContext,
    instance_id: uuid.UUID,
    dto: ApprovalReassignRequestDTO,
) -> ApprovalInstanceDetailDTO:
    org_id = tenant_context.organization.id
    if not tenant_context.has_permission(Permission.APPROVALS_REASSIGN.value):
        raise ForbiddenException("Missing approvals:reassign permission.")

    inst = (
        await db.execute(
            select(ApprovalInstance).where(
                ApprovalInstance.id == instance_id,
                ApprovalInstance.organization_id == org_id,
                ApprovalInstance.is_deleted.is_(False),
            )
        )
    ).scalar_one_or_none()
    if inst is None:
        raise ResourceNotFoundException("ApprovalInstance", str(instance_id))
    await authorize_business_access(
        db, tenant_context, inst.business_id, Permission.APPROVALS_REASSIGN.value, inst.location_id
    )

    task = (
        await db.execute(
            select(ApprovalTask).where(
                ApprovalTask.id == dto.task_id,
                ApprovalTask.instance_id == inst.id,
                ApprovalTask.organization_id == org_id,
            )
        )
    ).scalar_one_or_none()
    if task is None:
        raise ResourceNotFoundException("ApprovalTask", str(dto.task_id))
    if task.status not in ACTIONABLE_TASK_STATUSES:
        raise ConflictException("Only pending review tasks can be reassigned.")
    if dto.new_assigned_user_id is None and dto.new_assigned_team_id is None:
        raise ValidationException("Specify new_assigned_user_id or new_assigned_team_id.")

    if dto.new_assigned_user_id is not None:
        mem = (
            await db.execute(
                select(OrganizationMembership).where(
                    OrganizationMembership.organization_id == org_id,
                    OrganizationMembership.user_id == dto.new_assigned_user_id,
                    OrganizationMembership.status == MembershipStatus.ACTIVE.value,
                )
            )
        ).scalar_one_or_none()
        if mem is None:
            raise ValidationException("Target reviewer is not an active organization member.")
        if not await _user_allowed_for_business(
            db,
            organization_id=org_id,
            user_id=dto.new_assigned_user_id,
            business_id=inst.business_id,
        ):
            raise ForbiddenException("Target reviewer does not have access to this business.")

    task.status = ApprovalTaskStatus.REASSIGNED.value
    new_task = ApprovalTask(
        id=uuid.uuid4(),
        organization_id=org_id,
        business_id=inst.business_id,
        location_id=inst.location_id,
        instance_id=inst.id,
        stage_id=task.stage_id,
        assigned_user_id=dto.new_assigned_user_id,
        assigned_team_id=dto.new_assigned_team_id,
        original_assigned_user_id=task.original_assigned_user_id or task.assigned_user_id,
        reassigned_from_task_id=task.id,
        stage_order=task.stage_order,
        stage_key=task.stage_key,
        stage_name=task.stage_name,
        assignment_type=(
            ReviewerTargetType.USER.value
            if dto.new_assigned_user_id
            else ReviewerTargetType.TEAM.value
        ),
        is_optional_reviewer=task.is_optional_reviewer,
        is_mandatory_final=task.is_mandatory_final,
        status=ApprovalTaskStatus.PENDING.value,
        due_at=task.due_at,
        content_version_number=inst.submitted_version_number,
    )
    db.add(new_task)
    db.add(
        ApprovalDecision(
            id=uuid.uuid4(),
            organization_id=org_id,
            business_id=inst.business_id,
            location_id=inst.location_id,
            instance_id=inst.id,
            task_id=new_task.id,
            actor_user_id=tenant_context.user.id,
            on_behalf_of_user_id=task.assigned_user_id,
            stage_order=task.stage_order,
            stage_key=task.stage_key,
            action="REASSIGNED",
            comment=dto.reason,
            content_version_number=inst.submitted_version_number,
            snapshot_hash=inst.content_snapshot_hash,
        )
    )
    if dto.new_assigned_user_id is not None:
        await emit_publishing_notification(
            db,
            organization_id=org_id,
            notification_type=PublishingNotificationType.APPROVAL_REQUESTED.value,
            title="Approval Task Reassigned to You",
            message=f"You were reassigned stage '{task.stage_name}'.",
            severity="INFO",
            business_id=inst.business_id,
            recipient_user_id=dto.new_assigned_user_id,
            schedule_id=inst.content_schedule_id,
            approval_instance_id=inst.id,
            dedup_key=f"appr_reass:{new_task.id}",
            request_email_hook=True,
        )
    await db.commit()
    return await get_instance_detail(db, tenant_context=tenant_context, instance_id=inst.id)


async def add_stage_reviewer(
    db: AsyncSession,
    *,
    tenant_context: TenantContext,
    instance_id: uuid.UUID,
    dto: ApprovalReviewerModifyDTO,
) -> ApprovalInstanceDetailDTO:
    org_id = tenant_context.organization.id
    if not tenant_context.has_permission(Permission.APPROVALS_REASSIGN.value):
        raise ForbiddenException("Missing approvals:reassign permission.")

    inst = (
        await db.execute(
            select(ApprovalInstance).where(
                ApprovalInstance.id == instance_id,
                ApprovalInstance.organization_id == org_id,
                ApprovalInstance.is_deleted.is_(False),
            )
        )
    ).scalar_one_or_none()
    if inst is None:
        raise ResourceNotFoundException("ApprovalInstance", str(instance_id))
    await authorize_business_access(
        db, tenant_context, inst.business_id, Permission.APPROVALS_REASSIGN.value, inst.location_id
    )
    if inst.status not in ACTIVE_INSTANCE_STATUSES:
        raise ConflictException("Reviewers can only be added to active approval instances.")
    if dto.user_id is None and dto.team_id is None:
        raise ValidationException("Specify user_id or team_id.")

    if dto.user_id is not None:
        if not await _user_allowed_for_business(
            db, organization_id=org_id, user_id=dto.user_id, business_id=inst.business_id
        ):
            raise ForbiddenException("Selected reviewer lacks access to this business.")

    stages = await _load_version_stages(db, inst.workflow_version_id)
    st = next((s for s in stages if s.stage_order == dto.stage_order), None)
    if st is None:
        raise ResourceNotFoundException("ApprovalWorkflowStage", str(dto.stage_order))

    task = ApprovalTask(
        id=uuid.uuid4(),
        organization_id=org_id,
        business_id=inst.business_id,
        location_id=inst.location_id,
        instance_id=inst.id,
        stage_id=st.id,
        assigned_user_id=dto.user_id,
        assigned_team_id=dto.team_id,
        original_assigned_user_id=dto.user_id,
        stage_order=st.stage_order,
        stage_key=st.stage_key,
        stage_name=st.name,
        assignment_type=(
            ReviewerTargetType.USER.value if dto.user_id else ReviewerTargetType.TEAM.value
        ),
        is_optional_reviewer=dto.is_optional,
        is_mandatory_final=False,
        status=ApprovalTaskStatus.PENDING.value,
        due_at=dto.due_at or inst.due_at,
        content_version_number=inst.submitted_version_number,
    )
    db.add(task)
    db.add(
        ApprovalAuditLog(
            organization_id=org_id,
            business_id=inst.business_id,
            location_id=inst.location_id,
            actor_user_id=tenant_context.user.id,
            instance_id=inst.id,
            workflow_id=inst.workflow_id,
            action="REVIEWER_ADDED",
            resource_type="approval_task",
            resource_id=str(task.id),
            severity="INFO",
            details_json={"is_optional": dto.is_optional, "reason": dto.reason},
        )
    )
    await db.commit()
    return await get_instance_detail(db, tenant_context=tenant_context, instance_id=inst.id)


async def remove_stage_reviewer(
    db: AsyncSession,
    *,
    tenant_context: TenantContext,
    instance_id: uuid.UUID,
    task_id: uuid.UUID,
) -> ApprovalInstanceDetailDTO:
    org_id = tenant_context.organization.id
    if not tenant_context.has_permission(Permission.APPROVALS_REASSIGN.value):
        raise ForbiddenException("Missing approvals:reassign permission.")

    task = (
        await db.execute(
            select(ApprovalTask).where(
                ApprovalTask.id == task_id,
                ApprovalTask.instance_id == instance_id,
                ApprovalTask.organization_id == org_id,
            )
        )
    ).scalar_one_or_none()
    if task is None:
        raise ResourceNotFoundException("ApprovalTask", str(task_id))
    await authorize_business_access(
        db, tenant_context, task.business_id, Permission.APPROVALS_REASSIGN.value, task.location_id
    )
    if task.is_mandatory_final:
        raise ForbiddenException("Cannot remove a mandatory final approver task.")

    remaining = int(
        (
            await db.execute(
                select(func.count(ApprovalTask.id)).where(
                    ApprovalTask.instance_id == instance_id,
                    ApprovalTask.stage_order == task.stage_order,
                    ApprovalTask.status.in_(list(ACTIONABLE_TASK_STATUSES)),
                    ApprovalTask.id != task.id,
                )
            )
        ).scalar_one()
        or 0
    )
    if not task.is_optional_reviewer and remaining == 0:
        raise ConflictException("Cannot remove the last required reviewer from an active stage.")

    task.status = ApprovalTaskStatus.CANCELLED.value
    db.add(
        ApprovalAuditLog(
            organization_id=org_id,
            business_id=task.business_id,
            location_id=task.location_id,
            actor_user_id=tenant_context.user.id,
            instance_id=instance_id,
            action="REVIEWER_REMOVED",
            resource_type="approval_task",
            resource_id=str(task.id),
            severity="INFO",
            details_json={"stage_order": task.stage_order},
        )
    )
    await db.commit()
    return await get_instance_detail(db, tenant_context=tenant_context, instance_id=instance_id)


# ── Enrichment, Task Inbox, Bulk Operations, Metrics & Audit ───────────────────


async def _enrich_tasks(
    db: AsyncSession,
    *,
    organization_id: uuid.UUID,
    rows: list[tuple[ApprovalTask, ApprovalInstance]],
) -> list[ApprovalTaskResponseDTO]:
    if not rows:
        return []
    now = datetime.now(timezone.utc)
    biz_ids = {inst.business_id for _, inst in rows}
    loc_ids = {inst.location_id for _, inst in rows if inst.location_id is not None}
    team_ids = {t.assigned_team_id for t, _ in rows if t.assigned_team_id is not None}
    inst_ids = [inst.id for _, inst in rows]
    user_ids: set[uuid.UUID] = set()
    for t, inst in rows:
        if t.assigned_user_id:
            user_ids.add(t.assigned_user_id)
        if inst.submitted_by_user_id:
            user_ids.add(inst.submitted_by_user_id)

    biz_map = {
        r[0]: r[1]
        for r in (
            await db.execute(
                select(Business.id, Business.name).where(Business.id.in_(list(biz_ids)))
            )
        ).all()
    }
    loc_map = (
        {
            r[0]: r[1]
            for r in (
                await db.execute(
                    select(BusinessLocation.id, BusinessLocation.name).where(
                        BusinessLocation.id.in_(list(loc_ids))
                    )
                )
            ).all()
        }
        if loc_ids
        else {}
    )
    team_map = (
        {
            r[0]: r[1]
            for r in (
                await db.execute(select(Team.id, Team.name).where(Team.id.in_(list(team_ids))))
            ).all()
        }
        if team_ids
        else {}
    )
    umap = await _load_user_map(db, user_ids)

    cmt_rows = (
        (
            await db.execute(
                select(ApprovalComment)
                .where(
                    ApprovalComment.organization_id == organization_id,
                    ApprovalComment.instance_id.in_(inst_ids),
                    ApprovalComment.is_deleted.is_(False),
                )
                .order_by(desc(ApprovalComment.created_at))
            )
        )
        .scalars()
        .all()
    )
    latest_cmt_map: dict[uuid.UUID, str] = {}
    for c in cmt_rows:
        if c.instance_id and c.instance_id not in latest_cmt_map:
            latest_cmt_map[c.instance_id] = c.body[:200]

    result: list[ApprovalTaskResponseDTO] = []
    for t, inst in rows:
        snap = inst.content_snapshot_json or {}
        is_overdue = bool(
            t.due_at is not None and t.due_at <= now and t.status in ACTIONABLE_TASK_STATUSES
        )
        result.append(
            ApprovalTaskResponseDTO(
                id=t.id,
                organization_id=t.organization_id,
                business_id=t.business_id,
                business_name=biz_map.get(t.business_id),
                location_id=t.location_id,
                location_name=loc_map.get(t.location_id) if t.location_id else None,
                instance_id=t.instance_id,
                stage_id=t.stage_id,
                stage_order=t.stage_order,
                stage_key=t.stage_key,
                stage_name=t.stage_name,
                assignment_type=t.assignment_type,
                assigned_user_id=t.assigned_user_id,
                assigned_user_name=umap.get(t.assigned_user_id, (None, None))[0]
                if t.assigned_user_id
                else None,
                assigned_role=t.assigned_role,
                assigned_team_id=t.assigned_team_id,
                assigned_team_name=team_map.get(t.assigned_team_id) if t.assigned_team_id else None,
                original_assigned_user_id=t.original_assigned_user_id,
                delegated_to_user_id=t.delegated_to_user_id,
                delegation_id=t.delegation_id,
                is_optional_reviewer=t.is_optional_reviewer,
                is_mandatory_final=t.is_mandatory_final,
                status=t.status,
                due_at=t.due_at,
                is_overdue=is_overdue,
                acted_by_user_id=t.acted_by_user_id,
                acted_at=t.acted_at,
                decision_comment=t.decision_comment,
                content_version_number=t.content_version_number,
                content_title=str(snap.get("title") or "Untitled"),
                content_type=str(snap.get("content_type") or "SOCIAL_POST"),
                target_platforms=list(snap.get("platforms") or []),
                creator_user_id=inst.submitted_by_user_id,
                creator_name=umap.get(inst.submitted_by_user_id, (None, None))[0]
                if inst.submitted_by_user_id
                else None,
                submitted_at=inst.submitted_at,
                approval_status=inst.status,
                priority=inst.priority,
                latest_comment=latest_cmt_map.get(inst.id) or t.decision_comment,
                created_at=t.created_at,
            )
        )
    return result


async def list_tasks(
    db: AsyncSession,
    *,
    tenant_context: TenantContext,
    category: str = "pending_my_approval",
    business_id: uuid.UUID | None = None,
    location_id: uuid.UUID | None = None,
    platform: str | None = None,
    content_type: str | None = None,
    priority: str | None = None,
    limit: int = 100,
) -> list[ApprovalTaskResponseDTO]:
    """
    Returns enriched approval tasks filtered cleanly by all 8 centralized task categories.
    """
    if not tenant_context.has_permission(Permission.APPROVALS_WORKFLOWS_VIEW.value):
        raise ForbiddenException("Missing approvals:workflows_view permission.")
    org_id = tenant_context.organization.id
    actor_id = tenant_context.user.id
    if business_id is not None:
        await authorize_business_access(
            db, tenant_context, business_id, Permission.APPROVALS_WORKFLOWS_VIEW.value, location_id
        )

    stmt = (
        select(ApprovalTask, ApprovalInstance)
        .join(ApprovalInstance, ApprovalInstance.id == ApprovalTask.instance_id)
        .where(
            ApprovalTask.organization_id == org_id,
            ApprovalInstance.is_deleted.is_(False),
        )
    )
    if business_id is not None:
        stmt = stmt.where(ApprovalTask.business_id == business_id)
    if location_id is not None:
        stmt = stmt.where(ApprovalTask.location_id == location_id)
    if priority:
        stmt = stmt.where(ApprovalInstance.priority == priority.upper())
    if tenant_context.is_agency_delegate and tenant_context.restricted_business_ids:
        allowed_ids = [uuid.UUID(b) for b in tenant_context.restricted_business_ids]
        stmt = stmt.where(ApprovalTask.business_id.in_(allowed_ids))

    rows = list(
        (await db.execute(stmt.order_by(desc(ApprovalTask.created_at)).limit(limit * 3))).all()
    )

    my_team_ids = set(
        (
            await db.execute(
                select(TeamMembership.team_id)
                .join(Team, TeamMembership.team_id == Team.id)
                .where(
                    Team.organization_id == org_id,
                    TeamMembership.user_id == actor_id,
                )
            )
        )
        .scalars()
        .all()
    )
    my_biz_roles = {
        (r[0], r[1], r[2])
        for r in (
            await db.execute(
                select(
                    BusinessMemberAssignment.business_id,
                    BusinessMemberAssignment.location_id,
                    BusinessMemberAssignment.role,
                )
                .join(Business, BusinessMemberAssignment.business_id == Business.id)
                .where(
                    Business.organization_id == org_id,
                    BusinessMemberAssignment.user_id == actor_id,
                    BusinessMemberAssignment.is_active.is_(True),
                )
            )
        ).all()
    }
    now = datetime.now(timezone.utc)
    active_delegations_to_me = {
        d.delegator_user_id
        for d in (
            await db.execute(
                select(ApprovalDelegation).where(
                    ApprovalDelegation.organization_id == org_id,
                    ApprovalDelegation.delegate_user_id == actor_id,
                    ApprovalDelegation.status == DelegationStatus.ACTIVE.value,
                    ApprovalDelegation.starts_at <= now,
                    ApprovalDelegation.ends_at >= now,
                )
            )
        )
        .scalars()
        .all()
    }
    active_delegations_from_me = {
        d.delegate_user_id
        for d in (
            await db.execute(
                select(ApprovalDelegation).where(
                    ApprovalDelegation.organization_id == org_id,
                    ApprovalDelegation.delegator_user_id == actor_id,
                    ApprovalDelegation.status == DelegationStatus.ACTIVE.value,
                    ApprovalDelegation.starts_at <= now,
                    ApprovalDelegation.ends_at >= now,
                )
            )
        )
        .scalars()
        .all()
    }

    def _is_assigned_to_me(t: ApprovalTask) -> bool:
        if t.assigned_user_id == actor_id:
            return True
        if t.assigned_user_id in active_delegations_to_me:
            return True
        if t.assigned_team_id in my_team_ids:
            return True
        if t.assignment_type == ReviewerTargetType.ROLE.value and t.assigned_role:
            if tenant_context.role == t.assigned_role:
                return True
            if any(b == t.business_id and r == t.assigned_role for b, _, r in my_biz_roles):
                return True
        if t.assignment_type == ReviewerTargetType.BUSINESS_MANAGER.value:
            return any(
                biz_id == t.business_id
                and loc_id is None
                and role_name in {"BUSINESS_OWNER", "BUSINESS_ADMIN", "BUSINESS_MANAGER"}
                for biz_id, loc_id, role_name in my_biz_roles
            )
        if t.assignment_type == ReviewerTargetType.BRANCH_MANAGER.value:
            return any(
                biz_id == t.business_id
                and (loc_id is None or loc_id == t.location_id)
                and role_name
                in {"BRANCH_MANAGER", "BUSINESS_MANAGER", "BUSINESS_ADMIN", "BUSINESS_OWNER"}
                for biz_id, loc_id, role_name in my_biz_roles
            )
        return False

    cat = category.strip().lower()
    filtered: list[tuple[ApprovalTask, ApprovalInstance]] = []
    for t, inst in rows:
        snap = inst.content_snapshot_json or {}
        if platform and platform.lower() not in [str(p).lower() for p in snap.get("platforms", [])]:
            continue
        if content_type and str(snap.get("content_type", "")).lower() != content_type.lower():
            continue

        if cat == "pending_my_approval":
            if t.status in ACTIONABLE_TASK_STATUSES and _is_assigned_to_me(t):
                filtered.append((t, inst))
        elif cat == "assigned_to_my_team":
            if t.status in ACTIONABLE_TASK_STATUSES and (
                t.assigned_team_id in my_team_ids
                or t.assignment_type == ReviewerTargetType.TEAM.value
            ):
                filtered.append((t, inst))
        elif cat == "awaiting_other_reviewers":
            if t.status in ACTIONABLE_TASK_STATUSES and not _is_assigned_to_me(t):
                filtered.append((t, inst))
        elif cat == "overdue":
            if t.status in ACTIONABLE_TASK_STATUSES and t.due_at is not None and t.due_at <= now:
                filtered.append((t, inst))
        elif cat == "completed":
            if (
                t.status == ApprovalTaskStatus.APPROVED.value
                or inst.status == ApprovalLifecycleStatus.APPROVED.value
            ):
                filtered.append((t, inst))
        elif cat == "rejected":
            if (
                t.status == ApprovalTaskStatus.REJECTED.value
                or inst.status == ApprovalLifecycleStatus.REJECTED.value
            ):
                filtered.append((t, inst))
        elif cat == "revision_requests":
            if (
                t.status == ApprovalTaskStatus.REVISION_REQUESTED.value
                or inst.status == ApprovalLifecycleStatus.REVISION_REQUESTED.value
            ):
                filtered.append((t, inst))
        elif cat == "delegated":
            if (
                t.delegation_id is not None
                or t.assigned_user_id in active_delegations_to_me
                or (t.assigned_user_id == actor_id and bool(active_delegations_from_me))
            ):
                filtered.append((t, inst))
        else:
            filtered.append((t, inst))

        if len(filtered) >= limit:
            break

    return await _enrich_tasks(db, organization_id=org_id, rows=filtered)


async def list_instances(
    db: AsyncSession,
    *,
    tenant_context: TenantContext,
    business_id: uuid.UUID | None = None,
    status: str | None = None,
    limit: int = 100,
) -> list[ApprovalInstanceSummaryDTO]:
    if not tenant_context.has_permission(Permission.APPROVALS_WORKFLOWS_VIEW.value):
        raise ForbiddenException("Missing approvals:workflows_view permission.")
    org_id = tenant_context.organization.id
    if business_id is not None:
        await authorize_business_access(
            db, tenant_context, business_id, Permission.APPROVALS_WORKFLOWS_VIEW.value
        )

    stmt = select(ApprovalInstance).where(
        ApprovalInstance.organization_id == org_id,
        ApprovalInstance.is_deleted.is_(False),
    )
    if business_id is not None:
        stmt = stmt.where(ApprovalInstance.business_id == business_id)
    if status:
        stmt = stmt.where(ApprovalInstance.status == status.upper())
    if tenant_context.is_agency_delegate and tenant_context.restricted_business_ids:
        allowed_ids = [uuid.UUID(b) for b in tenant_context.restricted_business_ids]
        stmt = stmt.where(ApprovalInstance.business_id.in_(allowed_ids))

    rows = list(
        (await db.execute(stmt.order_by(desc(ApprovalInstance.last_activity_at)).limit(limit)))
        .scalars()
        .all()
    )
    if not rows:
        return []

    biz_ids = {r.business_id for r in rows}
    wf_ids = {r.workflow_id for r in rows}
    user_ids = {r.submitted_by_user_id for r in rows if r.submitted_by_user_id}
    biz_map = {
        r[0]: r[1]
        for r in (
            await db.execute(
                select(Business.id, Business.name).where(Business.id.in_(list(biz_ids)))
            )
        ).all()
    }
    wf_map = {
        r[0]: r[1]
        for r in (
            await db.execute(
                select(ApprovalWorkflow.id, ApprovalWorkflow.name).where(
                    ApprovalWorkflow.id.in_(list(wf_ids))
                )
            )
        ).all()
    }
    umap = await _load_user_map(db, user_ids)
    now = datetime.now(timezone.utc)
    summaries: list[ApprovalInstanceSummaryDTO] = []
    for inst in rows:
        cur_ver, _, _ = await _get_current_content_version_and_hash(db, instance=inst)
        summaries.append(
            ApprovalInstanceSummaryDTO(
                id=inst.id,
                organization_id=inst.organization_id,
                business_id=inst.business_id,
                business_name=biz_map.get(inst.business_id),
                location_id=inst.location_id,
                workflow_id=inst.workflow_id,
                workflow_name=wf_map.get(inst.workflow_id),
                workflow_version_id=inst.workflow_version_id,
                workflow_version_number=inst.workflow_version_number,
                target_type=inst.target_type,
                content_schedule_id=inst.content_schedule_id,
                ai_content_id=inst.ai_content_id,
                channel_provider_key=inst.channel_provider_key,
                channel_entity_id=inst.channel_entity_id,
                submitted_version_number=inst.submitted_version_number,
                approved_version_number=inst.approved_version_number,
                current_content_version_number=cur_ver,
                version_is_current=inst.submitted_version_number == cur_ver
                and not inst.invalidated_reason,
                content_snapshot_hash=inst.content_snapshot_hash,
                content_snapshot_json=dict(inst.content_snapshot_json or {}),
                status=inst.status,
                current_stage_order=inst.current_stage_order,
                total_stages=inst.total_stages,
                priority=inst.priority,
                submitted_by_user_id=inst.submitted_by_user_id,
                submitted_by_name=umap.get(inst.submitted_by_user_id, (None, None))[0]
                if inst.submitted_by_user_id
                else None,
                submitted_at=inst.submitted_at,
                due_at=inst.due_at,
                is_overdue=bool(
                    inst.due_at is not None
                    and inst.due_at <= now
                    and inst.status in ACTIVE_INSTANCE_STATUSES
                ),
                completed_at=inst.completed_at,
                last_activity_at=inst.last_activity_at,
                invalidated_reason=inst.invalidated_reason,
                submission_notes=inst.submission_notes,
                created_at=inst.created_at,
            )
        )
    return summaries


async def get_instance_detail(
    db: AsyncSession,
    *,
    tenant_context: TenantContext,
    instance_id: uuid.UUID,
) -> ApprovalInstanceDetailDTO:
    org_id = tenant_context.organization.id
    inst = (
        await db.execute(
            select(ApprovalInstance).where(
                ApprovalInstance.id == instance_id,
                ApprovalInstance.organization_id == org_id,
                ApprovalInstance.is_deleted.is_(False),
            )
        )
    ).scalar_one_or_none()
    if inst is None:
        raise ResourceNotFoundException("ApprovalInstance", str(instance_id))

    await authorize_business_access(
        db,
        tenant_context,
        inst.business_id,
        Permission.APPROVALS_WORKFLOWS_VIEW.value,
        inst.location_id,
    )
    biz = (
        await db.execute(select(Business).where(Business.id == inst.business_id))
    ).scalar_one_or_none()
    loc = (
        (
            await db.execute(
                select(BusinessLocation).where(BusinessLocation.id == inst.location_id)
            )
        ).scalar_one_or_none()
        if inst.location_id
        else None
    )
    wf = (
        await db.execute(select(ApprovalWorkflow).where(ApprovalWorkflow.id == inst.workflow_id))
    ).scalar_one_or_none()

    cur_ver, cur_hash, _ = await _get_current_content_version_and_hash(db, instance=inst)
    sched_obj = (
        (
            await db.execute(
                select(ContentSchedule).where(ContentSchedule.id == inst.content_schedule_id)
            )
        ).scalar_one_or_none()
        if inst.content_schedule_id
        else None
    )
    ai_obj = (
        (
            await db.execute(
                select(AiGeneratedContent).where(AiGeneratedContent.id == inst.ai_content_id)
            )
        ).scalar_one_or_none()
        if inst.ai_content_id
        else None
    )
    gate = await check_publish_readiness(
        db,
        organization_id=org_id,
        business_id=inst.business_id,
        location_id=inst.location_id,
        content_type=str((inst.content_snapshot_json or {}).get("content_type") or "SOCIAL_POST"),
        platforms=list((inst.content_snapshot_json or {}).get("platforms") or []),
        content_schedule_id=inst.content_schedule_id,
        ai_content_id=inst.ai_content_id,
        channel_provider_key=inst.channel_provider_key,
        channel_entity_id=inst.channel_entity_id,
        current_version_number=cur_ver,
        current_snapshot_hash=cur_hash,
        schedule_obj=sched_obj,
        ai_content_obj=ai_obj,
    )

    task_rows = [
        (t, inst) for t in sorted(inst.tasks or [], key=lambda x: (x.stage_order, x.created_at))
    ]
    enriched_tasks = await _enrich_tasks(db, organization_id=org_id, rows=task_rows)

    dec_users: set[uuid.UUID] = set()
    for d in inst.decisions or []:
        if d.actor_user_id:
            dec_users.add(d.actor_user_id)
        if d.on_behalf_of_user_id:
            dec_users.add(d.on_behalf_of_user_id)
    if inst.submitted_by_user_id:
        dec_users.add(inst.submitted_by_user_id)
    umap = await _load_user_map(db, dec_users)

    decisions_dto = [
        ApprovalDecisionDTO(
            id=d.id,
            instance_id=d.instance_id,
            task_id=d.task_id,
            stage_order=d.stage_order,
            stage_key=d.stage_key,
            action=d.action,
            actor_user_id=d.actor_user_id,
            actor_name=umap.get(d.actor_user_id, (None, None))[0] if d.actor_user_id else None,
            actor_email=umap.get(d.actor_user_id, (None, None))[1] if d.actor_user_id else None,
            on_behalf_of_user_id=d.on_behalf_of_user_id,
            on_behalf_of_name=umap.get(d.on_behalf_of_user_id, (None, None))[0]
            if d.on_behalf_of_user_id
            else None,
            delegation_id=d.delegation_id,
            comment=d.comment,
            content_version_number=d.content_version_number,
            snapshot_hash=d.snapshot_hash,
            metadata_json=dict(d.metadata_json or {}),
            created_at=d.created_at,
        )
        for d in sorted(inst.decisions or [], key=lambda x: x.created_at)
    ]

    comments_dto = await list_comments(db, tenant_context=tenant_context, instance_id=inst.id)
    versions_dto = await list_content_versions(
        db,
        organization_id=org_id,
        content_schedule_id=inst.content_schedule_id,
        ai_content_id=inst.ai_content_id,
    )
    timeline_dto = await build_collaboration_timeline(
        db,
        organization_id=org_id,
        instance=inst,
        versions=versions_dto,
        comments=comments_dto,
    )
    now = datetime.now(timezone.utc)

    return ApprovalInstanceDetailDTO(
        id=inst.id,
        organization_id=inst.organization_id,
        business_id=inst.business_id,
        business_name=biz.name if biz else None,
        location_id=inst.location_id,
        location_name=loc.name if loc else None,
        workflow_id=inst.workflow_id,
        workflow_name=wf.name if wf else None,
        workflow_version_id=inst.workflow_version_id,
        workflow_version_number=inst.workflow_version_number,
        target_type=inst.target_type,
        content_schedule_id=inst.content_schedule_id,
        ai_content_id=inst.ai_content_id,
        channel_provider_key=inst.channel_provider_key,
        channel_entity_id=inst.channel_entity_id,
        submitted_version_number=inst.submitted_version_number,
        approved_version_number=inst.approved_version_number,
        current_content_version_number=cur_ver,
        version_is_current=inst.submitted_version_number == cur_ver and not inst.invalidated_reason,
        content_snapshot_hash=inst.content_snapshot_hash,
        content_snapshot_json=dict(inst.content_snapshot_json or {}),
        status=inst.status,
        current_stage_order=inst.current_stage_order,
        total_stages=inst.total_stages,
        priority=inst.priority,
        submitted_by_user_id=inst.submitted_by_user_id,
        submitted_by_name=umap.get(inst.submitted_by_user_id, (None, None))[0]
        if inst.submitted_by_user_id
        else None,
        submitted_at=inst.submitted_at,
        due_at=inst.due_at,
        is_overdue=bool(
            inst.due_at is not None
            and inst.due_at <= now
            and inst.status in ACTIVE_INSTANCE_STATUSES
        ),
        completed_at=inst.completed_at,
        last_activity_at=inst.last_activity_at,
        invalidated_reason=inst.invalidated_reason,
        submission_notes=inst.submission_notes,
        created_at=inst.created_at,
        tasks=enriched_tasks,
        decisions=decisions_dto,
        comments=comments_dto,
        versions=versions_dto,
        timeline=timeline_dto,
        publish_gate_allowed=gate.allowed,
        publish_gate_reason=gate.message if not gate.allowed else None,
    )


async def execute_bulk_action(
    db: AsyncSession,
    *,
    tenant_context: TenantContext,
    dto: ApprovalBulkActionRequestDTO,
) -> ApprovalBulkActionResponseDTO:
    """
    Performs bulk approval/rejection ONLY when workflow rules allow it, validating every item
    independently in its own savepoint without bypassing stages or mandatory final reviewers.
    """
    org_id = tenant_context.organization.id
    if not tenant_context.has_permission(Permission.APPROVALS_BULK_APPROVE.value):
        raise ForbiddenException("Missing approvals:bulk_approve permission.")
    await _enforce_feature(db, organization_id=org_id, feature_key="approvals.bulk.enabled")

    action = dto.action.strip().upper()
    if action not in {"APPROVE", "REJECT", "REQUEST_REVISION"}:
        raise ValidationException("Bulk action must be APPROVE, REJECT, or REQUEST_REVISION.")
    if action in {"REJECT", "REQUEST_REVISION"} and not (dto.comment and dto.comment.strip()):
        raise ValidationException("A comment is required for bulk REJECT or REQUEST_REVISION.")

    results: list[ApprovalBulkActionItemResultDTO] = []
    succeeded = 0
    failed = 0

    for tid in dto.task_ids:
        row = (
            await db.execute(
                select(ApprovalTask, ApprovalInstance, ApprovalWorkflow)
                .join(ApprovalInstance, ApprovalInstance.id == ApprovalTask.instance_id)
                .join(ApprovalWorkflow, ApprovalWorkflow.id == ApprovalInstance.workflow_id)
                .where(
                    ApprovalTask.id == tid,
                    ApprovalTask.organization_id == org_id,
                    ApprovalInstance.is_deleted.is_(False),
                )
            )
        ).first()
        if row is None:
            failed += 1
            results.append(
                ApprovalBulkActionItemResultDTO(
                    task_id=tid,
                    success=False,
                    error_code="NOT_FOUND",
                    error_message="Task not found in this organization.",
                )
            )
            continue

        task, inst, wf = row
        if not wf.allow_bulk_approval:
            failed += 1
            results.append(
                ApprovalBulkActionItemResultDTO(
                    task_id=tid,
                    instance_id=inst.id,
                    success=False,
                    error_code="BULK_DISABLED_BY_WORKFLOW",
                    error_message=f"Workflow '{wf.name}' disallows bulk operations.",
                )
            )
            continue
        if task.stage_id is not None:
            st = (
                await db.execute(
                    select(ApprovalWorkflowStage).where(ApprovalWorkflowStage.id == task.stage_id)
                )
            ).scalar_one_or_none()
            if st is not None and not st.allow_bulk:
                failed += 1
                results.append(
                    ApprovalBulkActionItemResultDTO(
                        task_id=tid,
                        instance_id=inst.id,
                        success=False,
                        error_code="BULK_DISABLED_BY_STAGE",
                        error_message=f"Stage '{st.name}' requires individual verification.",
                    )
                )
                continue
        if task.is_mandatory_final and action == "APPROVE":
            failed += 1
            results.append(
                ApprovalBulkActionItemResultDTO(
                    task_id=tid,
                    instance_id=inst.id,
                    success=False,
                    error_code="MANDATORY_FINAL_REQUIRES_INDIVIDUAL_REVIEW",
                    error_message="Mandatory final approver stages cannot be bulk-approved.",
                )
            )
            continue

        try:
            async with db.begin_nested():
                detail = await act_on_approval_instance(
                    db,
                    tenant_context=tenant_context,
                    instance_id=inst.id,
                    dto=ApprovalActionRequestDTO(
                        action=action,
                        task_id=task.id,
                        comment=dto.comment,
                    ),
                    _auto_commit=False,
                )
            succeeded += 1
            results.append(
                ApprovalBulkActionItemResultDTO(
                    task_id=tid,
                    instance_id=inst.id,
                    success=True,
                    status=detail.status,
                )
            )
        except Exception as exc:
            failed += 1
            results.append(
                ApprovalBulkActionItemResultDTO(
                    task_id=tid,
                    instance_id=inst.id,
                    success=False,
                    error_code=getattr(exc, "code", "ACTION_FAILED"),
                    error_message=str(getattr(exc, "message", str(exc))),
                )
            )

    db.add(
        ApprovalAuditLog(
            organization_id=org_id,
            actor_user_id=tenant_context.user.id,
            action="BULK_APPROVAL_ACTION",
            resource_type="approval_task",
            resource_id="bulk",
            severity="INFO",
            details_json={
                "action": action,
                "total": len(dto.task_ids),
                "succeeded": succeeded,
                "failed": failed,
            },
        )
    )
    await db.commit()
    return ApprovalBulkActionResponseDTO(
        total_requested=len(dto.task_ids),
        succeeded_count=succeeded,
        failed_count=failed,
        results=results,
    )


async def get_approval_metrics(
    db: AsyncSession,
    *,
    tenant_context: TenantContext,
    business_id: uuid.UUID | None = None,
    days: int = 30,
) -> ApprovalMetricsResponseDTO:
    if not tenant_context.has_permission(Permission.APPROVALS_WORKFLOWS_VIEW.value):
        raise ForbiddenException("Missing approvals:workflows_view permission.")
    org_id = tenant_context.organization.id
    if business_id is not None:
        await authorize_business_access(
            db, tenant_context, business_id, Permission.APPROVALS_WORKFLOWS_VIEW.value
        )

    cutoff = datetime.now(timezone.utc) - timedelta(days=days)
    stmt = select(ApprovalInstance).where(
        ApprovalInstance.organization_id == org_id,
        ApprovalInstance.is_deleted.is_(False),
        ApprovalInstance.created_at >= cutoff,
    )
    if business_id is not None:
        stmt = stmt.where(ApprovalInstance.business_id == business_id)
    instances = list((await db.execute(stmt)).scalars().all())

    total = len(instances)
    pending = sum(
        1
        for i in instances
        if i.status
        in {
            ApprovalLifecycleStatus.SUBMITTED_FOR_REVIEW.value,
            ApprovalLifecycleStatus.PENDING_APPROVAL.value,
            ApprovalLifecycleStatus.RESUBMITTED.value,
            ApprovalLifecycleStatus.PARTIALLY_APPROVED.value,
        }
    )
    in_review = sum(1 for i in instances if i.status == ApprovalLifecycleStatus.IN_REVIEW.value)
    rev_req = sum(
        1 for i in instances if i.status == ApprovalLifecycleStatus.REVISION_REQUESTED.value
    )
    approved = sum(1 for i in instances if i.status == ApprovalLifecycleStatus.APPROVED.value)
    rejected = sum(1 for i in instances if i.status == ApprovalLifecycleStatus.REJECTED.value)
    withdrawn = sum(1 for i in instances if i.status == ApprovalLifecycleStatus.WITHDRAWN.value)

    durations = [
        (i.completed_at - i.submitted_at).total_seconds() / 3600.0
        for i in instances
        if i.completed_at is not None and i.submitted_at is not None
    ]
    avg_hours = round(sum(durations) / len(durations), 2) if durations else 0.0

    now = datetime.now(timezone.utc)
    overdue_stmt = select(ApprovalTask).where(
        ApprovalTask.organization_id == org_id,
        ApprovalTask.status.in_(list(ACTIONABLE_TASK_STATUSES)),
        ApprovalTask.due_at.is_not(None),
        ApprovalTask.due_at <= now,
    )
    if business_id is not None:
        overdue_stmt = overdue_stmt.where(ApprovalTask.business_id == business_id)
    overdue_tasks = list((await db.execute(overdue_stmt)).scalars().all())

    stage_buckets: dict[str, int] = {}
    open_tasks = list(
        (
            await db.execute(
                select(ApprovalTask).where(
                    ApprovalTask.organization_id == org_id,
                    ApprovalTask.status.in_(list(ACTIONABLE_TASK_STATUSES)),
                )
            )
        )
        .scalars()
        .all()
    )
    for t in open_tasks:
        stage_buckets[t.stage_name] = stage_buckets.get(t.stage_name, 0) + 1
    bottlenecks = [
        {"stage_name": k, "pending_tasks": v}
        for k, v in sorted(stage_buckets.items(), key=lambda item: item[1], reverse=True)[:5]
    ]

    denom = max(1, approved + rejected + rev_req)
    return ApprovalMetricsResponseDTO(
        total_instances=total,
        pending_count=pending,
        in_review_count=in_review,
        revision_requested_count=rev_req,
        approved_count=approved,
        rejected_count=rejected,
        withdrawn_count=withdrawn,
        overdue_tasks_count=len(overdue_tasks),
        average_turnaround_hours=avg_hours,
        approval_rate_percent=round((approved / denom) * 100.0, 2)
        if (approved + rejected + rev_req)
        else 0.0,
        rejection_rate_percent=round((rejected / denom) * 100.0, 2)
        if (approved + rejected + rev_req)
        else 0.0,
        revision_rate_percent=round((rev_req / denom) * 100.0, 2)
        if (approved + rejected + rev_req)
        else 0.0,
        bottleneck_stages=bottlenecks,
    )


async def list_audit_logs(
    db: AsyncSession,
    *,
    tenant_context: TenantContext,
    business_id: uuid.UUID | None = None,
    instance_id: uuid.UUID | None = None,
    limit: int = 100,
) -> list[ApprovalAuditLogDTO]:
    if not tenant_context.has_permission(Permission.APPROVALS_AUDIT_READ.value):
        raise ForbiddenException("Missing approvals:audit_read permission.")
    org_id = tenant_context.organization.id
    if business_id is not None:
        await authorize_business_access(
            db, tenant_context, business_id, Permission.APPROVALS_AUDIT_READ.value
        )

    stmt = select(ApprovalAuditLog).where(ApprovalAuditLog.organization_id == org_id)
    if business_id is not None:
        stmt = stmt.where(ApprovalAuditLog.business_id == business_id)
    if instance_id is not None:
        stmt = stmt.where(ApprovalAuditLog.instance_id == instance_id)
    if tenant_context.is_agency_delegate and tenant_context.restricted_business_ids:
        allowed_ids = [uuid.UUID(b) for b in tenant_context.restricted_business_ids]
        stmt = stmt.where(
            (ApprovalAuditLog.business_id.is_(None))
            | (ApprovalAuditLog.business_id.in_(allowed_ids))
        )
    rows = list(
        (await db.execute(stmt.order_by(desc(ApprovalAuditLog.created_at)).limit(limit)))
        .scalars()
        .all()
    )
    return [ApprovalAuditLogDTO.model_validate(r) for r in rows]


async def export_audit_logs_csv(
    db: AsyncSession,
    *,
    tenant_context: TenantContext,
    business_id: uuid.UUID | None = None,
) -> str:
    org_id = tenant_context.organization.id
    await _enforce_feature(db, organization_id=org_id, feature_key="approvals.audit_export.enabled")
    logs = await list_audit_logs(
        db, tenant_context=tenant_context, business_id=business_id, limit=500
    )
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(
        [
            "id",
            "created_at",
            "action",
            "resource_type",
            "resource_id",
            "severity",
            "actor_user_id",
            "business_id",
        ]
    )
    for row in logs:
        writer.writerow(
            [
                str(row.id),
                row.created_at.isoformat(),
                row.action,
                row.resource_type,
                row.resource_id or "",
                row.severity,
                str(row.actor_user_id) if row.actor_user_id else "",
                str(row.business_id) if row.business_id else "",
            ]
        )
    return buf.getvalue()


async def get_admin_approvals_summary(db: AsyncSession) -> dict[str, Any]:
    """Aggregated content approval pipeline counters for Platform Control Center."""
    inst_rows = (
        await db.execute(
            select(ApprovalInstance.status, func.count(ApprovalInstance.id)).group_by(
                ApprovalInstance.status
            )
        )
    ).all()
    by_status = {str(st): int(cnt) for st, cnt in inst_rows}
    pending_tasks = int(
        (
            await db.execute(
                select(func.count(ApprovalTask.id)).where(
                    ApprovalTask.status == ApprovalTaskStatus.PENDING.value
                )
            )
        ).scalar()
        or 0
    )
    return {
        "total_instances": sum(by_status.values()),
        "pending_instances": by_status.get(ApprovalLifecycleStatus.IN_REVIEW.value, 0)
        + by_status.get(ApprovalLifecycleStatus.SUBMITTED_FOR_REVIEW.value, 0)
        + by_status.get(ApprovalLifecycleStatus.PARTIALLY_APPROVED.value, 0),
        "revision_requested": by_status.get(ApprovalLifecycleStatus.REVISION_REQUESTED.value, 0),
        "approved_instances": by_status.get(ApprovalLifecycleStatus.APPROVED.value, 0),
        "rejected_instances": by_status.get(ApprovalLifecycleStatus.REJECTED.value, 0),
        "pending_tasks": pending_tasks,
    }


async def get_org_approvals_dashboard_metrics(
    db: AsyncSession, *, organization_id: uuid.UUID, user_id: uuid.UUID
) -> dict[str, Any]:
    """Organization & actor-scoped pending approval task counters for Customer Dashboard."""
    my_pending = int(
        (
            await db.execute(
                select(func.count(ApprovalTask.id)).where(
                    ApprovalTask.organization_id == organization_id,
                    ApprovalTask.assigned_user_id == user_id,
                    ApprovalTask.status == ApprovalTaskStatus.PENDING.value,
                )
            )
        ).scalar()
        or 0
    )
    org_in_review = int(
        (
            await db.execute(
                select(func.count(ApprovalInstance.id)).where(
                    ApprovalInstance.organization_id == organization_id,
                    ApprovalInstance.status.in_(
                        [
                            ApprovalLifecycleStatus.SUBMITTED_FOR_REVIEW.value,
                            ApprovalLifecycleStatus.IN_REVIEW.value,
                            ApprovalLifecycleStatus.PARTIALLY_APPROVED.value,
                        ]
                    ),
                )
            )
        ).scalar()
        or 0
    )
    return {
        "my_pending_tasks": my_pending,
        "org_in_review": org_in_review,
    }


async def ensure_automation_approval(
    db: AsyncSession,
    *,
    tenant_context: TenantContext,
    operation_id: uuid.UUID,
    workflow_id: uuid.UUID | None = None,
) -> dict:
    """One existing approval instance per immutable automation step, including terminals."""
    from app.modules.automation.service import approval_target_snapshot

    await approval_target_snapshot(db, tenant_context, operation_id)
    if not tenant_context.has_permission(Permission.APPROVALS_SUBMIT.value):
        raise ForbiddenException("Approval submission is not permitted.")
    existing = (
        await db.execute(
            select(ApprovalInstance)
            .where(
                ApprovalInstance.organization_id == tenant_context.organization.id,
                ApprovalInstance.target_type == ApprovalTargetType.AUTOMATION_STEP.value,
                ApprovalInstance.channel_entity_id == operation_id,
                ApprovalInstance.is_deleted.is_(False),
            )
            .order_by(ApprovalInstance.created_at)
            .limit(1)
        )
    ).scalar_one_or_none()
    if existing:
        return {"approval_instance_id": str(existing.id), "status": existing.status}
    instance = await submit_for_approval(
        db,
        tenant_context=tenant_context,
        dto=ApprovalSubmitRequestDTO(
            target_type=ApprovalTargetType.AUTOMATION_STEP.value,
            channel_entity_id=operation_id,
            workflow_id=workflow_id,
            submission_notes="Approval requested by a Marketing Automation workflow.",
        ),
    )
    return {"approval_instance_id": str(instance.id), "status": instance.status}
