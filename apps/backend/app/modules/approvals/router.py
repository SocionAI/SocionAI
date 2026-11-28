"""
FastAPI Router for Content Approval Workflows, Task Inbox, Delegation,
Review Actions, Threaded Collaboration Comments, Version Diff & Audit Exports.
"""

from __future__ import annotations

import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Query, Response, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.common.schemas import StandardResponseEnvelope
from app.core.database import get_db_session
from app.core.tenancy import TenantContext, get_current_tenant_context
from app.modules.approvals import collaboration, service
from app.modules.approvals.schemas import (
    ApprovalActionRequestDTO,
    ApprovalAuditLogDTO,
    ApprovalBulkActionRequestDTO,
    ApprovalBulkActionResponseDTO,
    ApprovalCommentCreateDTO,
    ApprovalCommentResponseDTO,
    ApprovalCommentUpdateDTO,
    ApprovalDelegationCreateDTO,
    ApprovalDelegationResponseDTO,
    ApprovalInstanceDetailDTO,
    ApprovalInstanceSummaryDTO,
    ApprovalMentionCandidateDTO,
    ApprovalMetricsResponseDTO,
    ApprovalReassignRequestDTO,
    ApprovalResubmitRequestDTO,
    ApprovalReviewerModifyDTO,
    ApprovalSubmitRequestDTO,
    ApprovalTaskResponseDTO,
    ApprovalWithdrawRequestDTO,
    ApprovalWorkflowCreateDTO,
    ApprovalWorkflowResponseDTO,
    ApprovalWorkflowUpdateDTO,
    ApprovalWorkflowVersionDTO,
    ContentVersionDiffResponseDTO,
    InstantiateTemplateRequestDTO,
    WorkflowTemplateDTO,
    WorkflowValidationResultDTO,
)
from app.modules.approvals.templates import list_workflow_templates
from app.modules.approvals.validators import validate_workflow_definition

router = APIRouter(prefix="/approvals", tags=["Content Approvals & Collaboration"])


# ── Workflows & Templates ─────────────────────────────────────────────────────


@router.get(
    "/workflows/templates",
    response_model=StandardResponseEnvelope[list[WorkflowTemplateDTO]],
    summary="List Built-in Workflow Templates",
)
async def get_workflow_templates_endpoint(
    tenant_context: Annotated[TenantContext, Depends(get_current_tenant_context)],
) -> StandardResponseEnvelope[list[WorkflowTemplateDTO]]:
    return StandardResponseEnvelope(data=list_workflow_templates())


@router.post(
    "/workflows/validate",
    response_model=StandardResponseEnvelope[WorkflowValidationResultDTO],
    summary="Validate Approval Workflow Definition",
)
async def validate_workflow_endpoint(
    dto: ApprovalWorkflowCreateDTO,
    tenant_context: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[WorkflowValidationResultDTO]:
    res = await validate_workflow_definition(
        db,
        organization_id=tenant_context.organization.id,
        business_id=dto.business_id,
        location_id=dto.location_id,
        applicable_content_types=dto.applicable_content_types,
        applicable_platforms=dto.applicable_platforms,
        effective_from=dto.effective_from,
        effective_to=dto.effective_to,
        rejection_behavior=dto.rejection_behavior,
        revision_behavior=dto.revision_behavior,
        stages=dto.stages,
        raise_on_error=False,
    )
    return StandardResponseEnvelope(data=res)


@router.get(
    "/workflows",
    response_model=StandardResponseEnvelope[list[ApprovalWorkflowResponseDTO]],
    summary="List Approval Workflows",
)
async def list_workflows_endpoint(
    tenant_context: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
    business_id: uuid.UUID | None = Query(default=None),
    active_only: bool = Query(default=False),
) -> StandardResponseEnvelope[list[ApprovalWorkflowResponseDTO]]:
    rows = await service.list_workflows(
        db, tenant_context=tenant_context, business_id=business_id, active_only=active_only
    )
    return StandardResponseEnvelope(data=rows, meta={"total": len(rows)})


@router.post(
    "/workflows",
    response_model=StandardResponseEnvelope[ApprovalWorkflowResponseDTO],
    status_code=status.HTTP_201_CREATED,
    summary="Create Approval Workflow",
)
async def create_workflow_endpoint(
    dto: ApprovalWorkflowCreateDTO,
    tenant_context: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[ApprovalWorkflowResponseDTO]:
    row = await service.create_workflow(db, tenant_context=tenant_context, dto=dto)
    return StandardResponseEnvelope(data=row)


@router.post(
    "/workflows/from-template/{template_key}",
    response_model=StandardResponseEnvelope[ApprovalWorkflowResponseDTO],
    status_code=status.HTTP_201_CREATED,
    summary="Instantiate Approval Workflow From Template",
)
async def instantiate_workflow_template_endpoint(
    template_key: str,
    dto: InstantiateTemplateRequestDTO,
    tenant_context: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[ApprovalWorkflowResponseDTO]:
    row = await service.instantiate_workflow_from_template(
        db, tenant_context=tenant_context, template_key=template_key, dto=dto
    )
    return StandardResponseEnvelope(data=row)


@router.patch(
    "/workflows/{workflow_id}",
    response_model=StandardResponseEnvelope[ApprovalWorkflowResponseDTO],
    summary="Update Approval Workflow",
)
async def update_workflow_endpoint(
    workflow_id: uuid.UUID,
    dto: ApprovalWorkflowUpdateDTO,
    tenant_context: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[ApprovalWorkflowResponseDTO]:
    row = await service.update_workflow(
        db, tenant_context=tenant_context, workflow_id=workflow_id, dto=dto
    )
    return StandardResponseEnvelope(data=row)


@router.get(
    "/workflows/{workflow_id}/versions",
    response_model=StandardResponseEnvelope[list[ApprovalWorkflowVersionDTO]],
    summary="List Workflow Immutable Versions",
)
async def list_workflow_versions_endpoint(
    workflow_id: uuid.UUID,
    tenant_context: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[list[ApprovalWorkflowVersionDTO]]:
    rows = await service.list_workflow_versions(
        db, tenant_context=tenant_context, workflow_id=workflow_id
    )
    return StandardResponseEnvelope(data=rows)


@router.delete(
    "/workflows/{workflow_id}",
    response_model=StandardResponseEnvelope[dict[str, str]],
    summary="Archive Approval Workflow",
)
async def delete_workflow_endpoint(
    workflow_id: uuid.UUID,
    tenant_context: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[dict[str, str]]:
    await service.delete_workflow(db, tenant_context=tenant_context, workflow_id=workflow_id)
    return StandardResponseEnvelope(data={"message": "Workflow archived."})


# ── Delegations ───────────────────────────────────────────────────────────────


@router.get(
    "/delegations",
    response_model=StandardResponseEnvelope[list[ApprovalDelegationResponseDTO]],
    summary="List Approval Delegations",
)
async def list_delegations_endpoint(
    tenant_context: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
    active_only: bool = Query(default=False),
) -> StandardResponseEnvelope[list[ApprovalDelegationResponseDTO]]:
    rows = await service.list_delegations(
        db, tenant_context=tenant_context, active_only=active_only
    )
    return StandardResponseEnvelope(data=rows)


@router.post(
    "/delegations",
    response_model=StandardResponseEnvelope[ApprovalDelegationResponseDTO],
    status_code=status.HTTP_201_CREATED,
    summary="Create Bounded Reviewer Delegation",
)
async def create_delegation_endpoint(
    dto: ApprovalDelegationCreateDTO,
    tenant_context: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[ApprovalDelegationResponseDTO]:
    row = await service.create_delegation(db, tenant_context=tenant_context, dto=dto)
    return StandardResponseEnvelope(data=row)


@router.post(
    "/delegations/{delegation_id}/revoke",
    response_model=StandardResponseEnvelope[ApprovalDelegationResponseDTO],
    summary="Revoke Approval Delegation",
)
async def revoke_delegation_endpoint(
    delegation_id: uuid.UUID,
    tenant_context: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[ApprovalDelegationResponseDTO]:
    row = await service.revoke_delegation(
        db, tenant_context=tenant_context, delegation_id=delegation_id
    )
    return StandardResponseEnvelope(data=row)


# ── Tasks Inbox & Bulk Actions ────────────────────────────────────────────────


@router.get(
    "/tasks",
    response_model=StandardResponseEnvelope[list[ApprovalTaskResponseDTO]],
    summary="Centralized Approval Task Inbox",
)
async def list_tasks_endpoint(
    tenant_context: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
    category: str = Query(default="pending_my_approval"),
    business_id: uuid.UUID | None = Query(default=None),
    location_id: uuid.UUID | None = Query(default=None),
    platform: str | None = Query(default=None),
    content_type: str | None = Query(default=None),
    priority: str | None = Query(default=None),
    limit: int = Query(default=100, ge=1, le=200),
) -> StandardResponseEnvelope[list[ApprovalTaskResponseDTO]]:
    rows = await service.list_tasks(
        db,
        tenant_context=tenant_context,
        category=category,
        business_id=business_id,
        location_id=location_id,
        platform=platform,
        content_type=content_type,
        priority=priority,
        limit=limit,
    )
    return StandardResponseEnvelope(data=rows, meta={"total": len(rows), "category": category})


@router.post(
    "/tasks/bulk",
    response_model=StandardResponseEnvelope[ApprovalBulkActionResponseDTO],
    summary="Execute Guarded Bulk Approval Actions",
)
async def bulk_tasks_action_endpoint(
    dto: ApprovalBulkActionRequestDTO,
    tenant_context: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[ApprovalBulkActionResponseDTO]:
    res = await service.execute_bulk_action(db, tenant_context=tenant_context, dto=dto)
    return StandardResponseEnvelope(data=res)


# ── Approval Instances & Lifecycle Actions ────────────────────────────────────


@router.get(
    "/instances",
    response_model=StandardResponseEnvelope[list[ApprovalInstanceSummaryDTO]],
    summary="List Content Approval Instances",
)
async def list_instances_endpoint(
    tenant_context: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
    business_id: uuid.UUID | None = Query(default=None),
    status_filter: str | None = Query(default=None, alias="status"),
    limit: int = Query(default=100, ge=1, le=200),
) -> StandardResponseEnvelope[list[ApprovalInstanceSummaryDTO]]:
    rows = await service.list_instances(
        db,
        tenant_context=tenant_context,
        business_id=business_id,
        status=status_filter,
        limit=limit,
    )
    return StandardResponseEnvelope(data=rows, meta={"total": len(rows)})


@router.post(
    "/instances/submit",
    response_model=StandardResponseEnvelope[ApprovalInstanceDetailDTO],
    status_code=status.HTTP_201_CREATED,
    summary="Submit Content for Approval",
)
async def submit_approval_endpoint(
    dto: ApprovalSubmitRequestDTO,
    tenant_context: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[ApprovalInstanceDetailDTO]:
    row = await service.submit_for_approval(db, tenant_context=tenant_context, dto=dto)
    return StandardResponseEnvelope(data=row)


@router.get(
    "/instances/{instance_id}",
    response_model=StandardResponseEnvelope[ApprovalInstanceDetailDTO],
    summary="Get Full Approval Review Detail, Versions & Timeline",
)
async def get_instance_detail_endpoint(
    instance_id: uuid.UUID,
    tenant_context: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[ApprovalInstanceDetailDTO]:
    row = await service.get_instance_detail(
        db, tenant_context=tenant_context, instance_id=instance_id
    )
    return StandardResponseEnvelope(data=row)


@router.post(
    "/instances/{instance_id}/act",
    response_model=StandardResponseEnvelope[ApprovalInstanceDetailDTO],
    summary="Approve, Reject, or Request Revision on Approval Instance",
)
async def act_on_instance_endpoint(
    instance_id: uuid.UUID,
    dto: ApprovalActionRequestDTO,
    tenant_context: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[ApprovalInstanceDetailDTO]:
    row = await service.act_on_approval_instance(
        db, tenant_context=tenant_context, instance_id=instance_id, dto=dto
    )
    return StandardResponseEnvelope(data=row)


@router.post(
    "/instances/{instance_id}/resubmit",
    response_model=StandardResponseEnvelope[ApprovalInstanceDetailDTO],
    summary="Resubmit Updated Content Version After Revision Request",
)
async def resubmit_instance_endpoint(
    instance_id: uuid.UUID,
    dto: ApprovalResubmitRequestDTO,
    tenant_context: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[ApprovalInstanceDetailDTO]:
    row = await service.resubmit_approval_instance(
        db, tenant_context=tenant_context, instance_id=instance_id, dto=dto
    )
    return StandardResponseEnvelope(data=row)


@router.post(
    "/instances/{instance_id}/withdraw",
    response_model=StandardResponseEnvelope[ApprovalInstanceDetailDTO],
    summary="Withdraw Content From Approval",
)
async def withdraw_instance_endpoint(
    instance_id: uuid.UUID,
    dto: ApprovalWithdrawRequestDTO,
    tenant_context: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[ApprovalInstanceDetailDTO]:
    row = await service.withdraw_approval_instance(
        db, tenant_context=tenant_context, instance_id=instance_id, dto=dto
    )
    return StandardResponseEnvelope(data=row)


@router.post(
    "/instances/{instance_id}/reassign",
    response_model=StandardResponseEnvelope[ApprovalInstanceDetailDTO],
    summary="Reassign Pending Approval Task",
)
async def reassign_instance_task_endpoint(
    instance_id: uuid.UUID,
    dto: ApprovalReassignRequestDTO,
    tenant_context: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[ApprovalInstanceDetailDTO]:
    row = await service.reassign_approval_task(
        db, tenant_context=tenant_context, instance_id=instance_id, dto=dto
    )
    return StandardResponseEnvelope(data=row)


@router.post(
    "/instances/{instance_id}/reviewers",
    response_model=StandardResponseEnvelope[ApprovalInstanceDetailDTO],
    summary="Add Optional/Ad-Hoc Reviewer to Active Stage",
)
async def add_stage_reviewer_endpoint(
    instance_id: uuid.UUID,
    dto: ApprovalReviewerModifyDTO,
    tenant_context: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[ApprovalInstanceDetailDTO]:
    row = await service.add_stage_reviewer(
        db, tenant_context=tenant_context, instance_id=instance_id, dto=dto
    )
    return StandardResponseEnvelope(data=row)


@router.delete(
    "/instances/{instance_id}/reviewers/{task_id}",
    response_model=StandardResponseEnvelope[ApprovalInstanceDetailDTO],
    summary="Remove Permitted Reviewer Task From Stage",
)
async def remove_stage_reviewer_endpoint(
    instance_id: uuid.UUID,
    task_id: uuid.UUID,
    tenant_context: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[ApprovalInstanceDetailDTO]:
    row = await service.remove_stage_reviewer(
        db, tenant_context=tenant_context, instance_id=instance_id, task_id=task_id
    )
    return StandardResponseEnvelope(data=row)


@router.get(
    "/instances/{instance_id}/versions/compare",
    response_model=StandardResponseEnvelope[ContentVersionDiffResponseDTO],
    summary="Compare Two Versions of Reviewed Content",
)
async def compare_versions_endpoint(
    instance_id: uuid.UUID,
    tenant_context: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
    from_version: int = Query(ge=1),
    to_version: int = Query(ge=1),
) -> StandardResponseEnvelope[ContentVersionDiffResponseDTO]:
    res = await collaboration.compare_content_versions(
        db,
        tenant_context=tenant_context,
        instance_id=instance_id,
        from_version=from_version,
        to_version=to_version,
    )
    return StandardResponseEnvelope(data=res)


@router.post(
    "/instances/{instance_id}/versions/{version_number}/restore",
    response_model=StandardResponseEnvelope[dict[str, int]],
    summary="Restore Previous Content Version",
)
async def restore_version_endpoint(
    instance_id: uuid.UUID,
    version_number: int,
    tenant_context: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[dict[str, int]]:
    res = await collaboration.restore_instance_content_version(
        db,
        tenant_context=tenant_context,
        instance_id=instance_id,
        version_number=version_number,
    )
    return StandardResponseEnvelope(data=res)


# ── Comments & Mentions ───────────────────────────────────────────────────────


@router.get(
    "/mentions/candidates",
    response_model=StandardResponseEnvelope[list[ApprovalMentionCandidateDTO]],
    summary="List Authorized Organization Members Available for @Mentions",
)
async def list_mention_candidates_endpoint(
    business_id: uuid.UUID,
    tenant_context: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[list[ApprovalMentionCandidateDTO]]:
    rows = await collaboration.list_mention_candidates(
        db, tenant_context=tenant_context, business_id=business_id
    )
    return StandardResponseEnvelope(data=rows)


@router.get(
    "/comments",
    response_model=StandardResponseEnvelope[list[ApprovalCommentResponseDTO]],
    summary="List Threaded Collaboration Comments",
)
async def list_comments_endpoint(
    tenant_context: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
    instance_id: uuid.UUID | None = Query(default=None),
    content_schedule_id: uuid.UUID | None = Query(default=None),
    ai_content_id: uuid.UUID | None = Query(default=None),
) -> StandardResponseEnvelope[list[ApprovalCommentResponseDTO]]:
    rows = await collaboration.list_comments(
        db,
        tenant_context=tenant_context,
        instance_id=instance_id,
        content_schedule_id=content_schedule_id,
        ai_content_id=ai_content_id,
    )
    return StandardResponseEnvelope(data=rows)


@router.post(
    "/comments",
    response_model=StandardResponseEnvelope[ApprovalCommentResponseDTO],
    status_code=status.HTTP_201_CREATED,
    summary="Create Review / General / Revision Comment with @Mentions",
)
async def create_comment_endpoint(
    dto: ApprovalCommentCreateDTO,
    tenant_context: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[ApprovalCommentResponseDTO]:
    row = await collaboration.create_comment(db, tenant_context=tenant_context, dto=dto)
    return StandardResponseEnvelope(data=row)


@router.patch(
    "/comments/{comment_id}",
    response_model=StandardResponseEnvelope[ApprovalCommentResponseDTO],
    summary="Edit Collaboration Comment (With Edit History)",
)
async def update_comment_endpoint(
    comment_id: uuid.UUID,
    dto: ApprovalCommentUpdateDTO,
    tenant_context: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[ApprovalCommentResponseDTO]:
    row = await collaboration.update_comment(
        db, tenant_context=tenant_context, comment_id=comment_id, dto=dto
    )
    return StandardResponseEnvelope(data=row)


@router.delete(
    "/comments/{comment_id}",
    response_model=StandardResponseEnvelope[ApprovalCommentResponseDTO],
    summary="Soft Delete Collaboration Comment",
)
async def delete_comment_endpoint(
    comment_id: uuid.UUID,
    tenant_context: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[ApprovalCommentResponseDTO]:
    row = await collaboration.delete_comment(
        db, tenant_context=tenant_context, comment_id=comment_id
    )
    return StandardResponseEnvelope(data=row)


@router.post(
    "/comments/{comment_id}/resolve",
    response_model=StandardResponseEnvelope[ApprovalCommentResponseDTO],
    summary="Resolve or Reopen Discussion Comment Thread",
)
async def resolve_comment_endpoint(
    comment_id: uuid.UUID,
    tenant_context: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
    resolved: bool = Query(default=True),
) -> StandardResponseEnvelope[ApprovalCommentResponseDTO]:
    row = await collaboration.set_comment_resolution(
        db, tenant_context=tenant_context, comment_id=comment_id, resolved=resolved
    )
    return StandardResponseEnvelope(data=row)


# ── Reporting Metrics & Audit Logs ────────────────────────────────────────────


@router.get(
    "/metrics",
    response_model=StandardResponseEnvelope[ApprovalMetricsResponseDTO],
    summary="Get Approval SLA, Turnaround & Bottleneck Metrics",
)
async def get_metrics_endpoint(
    tenant_context: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
    business_id: uuid.UUID | None = Query(default=None),
    days: int = Query(default=30, ge=1, le=365),
) -> StandardResponseEnvelope[ApprovalMetricsResponseDTO]:
    metrics = await service.get_approval_metrics(
        db, tenant_context=tenant_context, business_id=business_id, days=days
    )
    return StandardResponseEnvelope(data=metrics)


@router.get(
    "/audit-logs",
    response_model=StandardResponseEnvelope[list[ApprovalAuditLogDTO]],
    summary="List Immutable Approval Audit Logs",
)
async def list_audit_logs_endpoint(
    tenant_context: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
    business_id: uuid.UUID | None = Query(default=None),
    instance_id: uuid.UUID | None = Query(default=None),
    limit: int = Query(default=100, ge=1, le=500),
) -> StandardResponseEnvelope[list[ApprovalAuditLogDTO]]:
    rows = await service.list_audit_logs(
        db,
        tenant_context=tenant_context,
        business_id=business_id,
        instance_id=instance_id,
        limit=limit,
    )
    return StandardResponseEnvelope(data=rows, meta={"total": len(rows)})


@router.get(
    "/audit-logs/export",
    summary="Export Approval Audit History as CSV",
)
async def export_audit_logs_endpoint(
    tenant_context: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
    business_id: uuid.UUID | None = Query(default=None),
) -> Response:
    csv_body = await service.export_audit_logs_csv(
        db, tenant_context=tenant_context, business_id=business_id
    )
    return Response(
        content=csv_body,
        media_type="text/csv",
        headers={"Content-Disposition": 'attachment; filename="approval_audit_history.csv"'},
    )
