"""
FastAPI Router for Enterprise Environment Management, Release Governance,
Change Impact Analysis, Approval-Controlled Promotions, Deployments, Backups,
Test Execution, Monitoring, Admin Control Center, Customer/Agency Dashboards & Support.
Mounted at /api/v1/platform and /api/v1/support.
"""

from __future__ import annotations

import uuid
from html import escape as html_escape
from typing import Annotated, Any

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.common.email import EmailSendRequest, EmailService
from app.common.schemas import StandardResponseEnvelope
from app.core.authorization import PlatformPermission
from app.core.database import get_db_session
from app.core.tenancy import (
    TenantContext,
    get_current_tenant_context,
    require_platform_admin,
    require_platform_permission,
)
from app.modules.identity import services as identity_service
from app.modules.identity.models import User
from app.modules.identity.schemas import PlatformUserRoleUpdateDTO, UserResponseDTO
from app.modules.platform_ops import service
from app.modules.platform_ops.analyzer import analyze_release_impact
from app.modules.platform_ops.schemas import (
    BackupCreateDTO,
    ChangeImpactAnalysisDTO,
    ChangeImpactPreviewRequestDTO,
    DeploymentTriggerDTO,
    FeatureFlagUpsertDTO,
    MonitoringAlertCreateDTO,
    PlatformBackupRecordDTO,
    PlatformDeploymentDTO,
    PlatformEnvironmentDTO,
    PlatformEnvironmentUpdateDTO,
    PlatformFeatureFlagDTO,
    PlatformMonitoringAlertDTO,
    PlatformOpsAuditLogDTO,
    PlatformReleaseCreateDTO,
    PlatformReleaseDTO,
    PlatformTestRunDTO,
    PromotionDecisionDTO,
    PromotionRequestCreateDTO,
    PublicContactInquiryDTO,
    PublicContactInquiryResponseDTO,
    PublicEnvironmentBannerDTO,
    ReleasePromotionRequestDTO,
    RollbackTriggerDTO,
    SupportTicketAdminUpdateDTO,
    SupportTicketCreateDTO,
    SupportTicketDTO,
    TestRunCreateDTO,
    TopBannerConfigDTO,
)

router = APIRouter(prefix="/platform", tags=["Platform Control Center & Release Governance"])
support_router = APIRouter(prefix="/support", tags=["Tenant Support & Diagnostics"])


# ── Public Safe Environment Metadata & Operational Dashboards ─────────────────


@router.get(
    "/environment",
    response_model=StandardResponseEnvelope[PublicEnvironmentBannerDTO],
    summary="Get Active Non-Secret Environment & Release Banner Metadata",
)
async def get_public_environment_endpoint(
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[PublicEnvironmentBannerDTO]:
    data = await service.get_public_environment_banner(db)
    return StandardResponseEnvelope(data=PublicEnvironmentBannerDTO(**data))


@router.post(
    "/public/contact",
    status_code=status.HTTP_201_CREATED,
    response_model=StandardResponseEnvelope[PublicContactInquiryResponseDTO],
    summary="Submit Public Website Contact & Compliance Inquiry",
)
async def submit_public_contact_inquiry_endpoint(
    dto: PublicContactInquiryDTO,
) -> StandardResponseEnvelope[PublicContactInquiryResponseDTO]:
    inquiry_id = f"INQ-{uuid.uuid4().hex[:10].upper()}"
    topic_email_map = {
        "support": "support@socionai.com",
        "enterprise": "partners@socionai.com",
        "billing": "billing@socionai.com",
        "security": "privacy@socionai.com",
    }
    recipient = topic_email_map.get(dto.topic, "support@socionai.com")
    safe_name = html_escape(dto.full_name.strip())
    safe_email = html_escape(str(dto.email))
    safe_message = html_escape(dto.message.strip())

    await EmailService.send_email(
        None,
        EmailSendRequest(
            to_emails=[recipient],
            subject=f"[{inquiry_id}] SocionAI {dto.topic.title()} Inquiry from {dto.full_name.strip()}",
            html_body=(
                f"<p><strong>Inquiry ID:</strong> {inquiry_id}</p>"
                f"<p><strong>Topic:</strong> {dto.topic}</p>"
                f"<p><strong>From:</strong> {safe_name} ({safe_email})</p>"
                f"<p><strong>Message:</strong></p><pre>{safe_message}</pre>"
            ),
            text_body=(
                f"Inquiry ID: {inquiry_id}\n"
                f"Topic: {dto.topic}\n"
                f"From: {dto.full_name.strip()} ({dto.email})\n\n"
                f"{dto.message.strip()}"
            ),
        ),
        record_log=False,
    )

    return StandardResponseEnvelope(
        data=PublicContactInquiryResponseDTO(
            inquiry_id=inquiry_id,
            status="RECEIVED",
            message=f"Inquiry {inquiry_id} received and routed to {recipient}.",
        )
    )


@router.put(
    "/banner",
    response_model=StandardResponseEnvelope[TopBannerConfigDTO],
    summary="Configure Dynamic Top Banner (Environment / Notification / Coupon)",
)
async def upsert_top_banner_endpoint(
    dto: TopBannerConfigDTO,
    actor: Annotated[
        User, Depends(require_platform_permission(PlatformPermission.CONFIG_MANAGE.value))
    ],
    db: Annotated[AsyncSession, Depends(get_db_session)],
    environment_key: str = Query(default="ALL"),
) -> StandardResponseEnvelope[TopBannerConfigDTO]:
    payload = await service.upsert_top_banner_config(
        db, dto=dto, environment_key=environment_key, actor=actor
    )
    await db.commit()
    return StandardResponseEnvelope(data=TopBannerConfigDTO(**payload))


@router.get(
    "/dashboard/customer",
    response_model=StandardResponseEnvelope[dict[str, Any]],
    summary="Customer Operational Dashboard Summary",
)
async def get_customer_dashboard_endpoint(
    tenant_context: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
    business_id: uuid.UUID | None = Query(default=None),
) -> StandardResponseEnvelope[dict[str, Any]]:
    data = await service.get_customer_dashboard_summary(
        db, tenant_context=tenant_context, business_id=business_id
    )
    return StandardResponseEnvelope(data=data)


@router.get(
    "/dashboard/agency",
    response_model=StandardResponseEnvelope[dict[str, Any]],
    summary="Agency Portfolio Dashboard Summary",
)
async def get_agency_dashboard_endpoint(
    tenant_context: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[dict[str, Any]]:
    data = await service.get_agency_dashboard_summary(db, tenant_context=tenant_context)
    return StandardResponseEnvelope(data=data)


# ── Platform Admin Overview, Users, Roles & Environment Matrix ────────────────


@router.get(
    "/admin/overview",
    response_model=StandardResponseEnvelope[dict[str, Any]],
    summary="Platform Admin Unified Overview Dashboard",
)
async def get_admin_overview_endpoint(
    _: Annotated[User, Depends(require_platform_admin)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[dict[str, Any]]:
    data = await service.get_admin_platform_overview(db)
    return StandardResponseEnvelope(data=data)


@router.get(
    "/admin/users",
    response_model=StandardResponseEnvelope[dict[str, Any]],
    summary="List Platform Users & Role Governance Directory (Admin)",
)
async def list_platform_users_endpoint(
    _: Annotated[User, Depends(require_platform_permission(PlatformPermission.USERS_READ.value))],
    db: Annotated[AsyncSession, Depends(get_db_session)],
    limit: int = Query(default=100, ge=1, le=250),
    offset: int = Query(default=0, ge=0),
    search: str | None = Query(default=None),
) -> StandardResponseEnvelope[dict[str, Any]]:
    data = await identity_service.get_platform_users_overview(
        db, limit=limit, offset=offset, search=search
    )
    return StandardResponseEnvelope(data=data)


@router.patch(
    "/admin/users/{user_id}/platform-role",
    response_model=StandardResponseEnvelope[UserResponseDTO],
    summary="Update Platform Administrator Role (Super Admin)",
)
async def update_platform_user_role_endpoint(
    user_id: uuid.UUID,
    dto: PlatformUserRoleUpdateDTO,
    actor: Annotated[
        User, Depends(require_platform_permission(PlatformPermission.USERS_MANAGE.value))
    ],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[UserResponseDTO]:
    updated = await identity_service.update_platform_user_role(
        db,
        actor=actor,
        target_user_id=user_id,
        is_platform_admin=dto.is_platform_admin,
        platform_role=dto.platform_role,
    )
    return StandardResponseEnvelope(data=UserResponseDTO.model_validate(updated))


@router.get(
    "/environments",
    response_model=StandardResponseEnvelope[list[PlatformEnvironmentDTO]],
    summary="List DEV, QA & PROD Environment Configurations",
)
async def list_environments_endpoint(
    _: Annotated[User, Depends(require_platform_permission(PlatformPermission.ENV_READ.value))],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[list[PlatformEnvironmentDTO]]:
    rows = await service.list_environments(db)
    return StandardResponseEnvelope(data=[PlatformEnvironmentDTO.model_validate(r) for r in rows])


@router.patch(
    "/environments/{env_key}",
    response_model=StandardResponseEnvelope[PlatformEnvironmentDTO],
    summary="Update Non-Secret Environment Descriptor or Deployment Lock",
)
async def update_environment_endpoint(
    env_key: str,
    dto: PlatformEnvironmentUpdateDTO,
    actor: Annotated[
        User, Depends(require_platform_permission(PlatformPermission.ENV_MANAGE.value))
    ],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[PlatformEnvironmentDTO]:
    row = await service.update_environment(db, env_key=env_key, dto=dto, actor=actor)
    return StandardResponseEnvelope(data=PlatformEnvironmentDTO.model_validate(row))


# ── Releases, Change Impact Analysis & Promotion Approvals ───────────────────


@router.post(
    "/releases/analyze-impact",
    response_model=StandardResponseEnvelope[ChangeImpactAnalysisDTO],
    summary="Run Automated Change Impact & Risk Analysis",
)
async def preview_change_impact_endpoint(
    dto: ChangeImpactPreviewRequestDTO,
    _: Annotated[User, Depends(require_platform_permission(PlatformPermission.ENV_READ.value))],
) -> StandardResponseEnvelope[ChangeImpactAnalysisDTO]:
    result = analyze_release_impact(
        changed_files=dto.changed_files,
        migration_revisions=dto.migration_revisions,
        destructive_migration_declared=dto.destructive_migration_declared,
    )
    return StandardResponseEnvelope(data=ChangeImpactAnalysisDTO(**result))


@router.get(
    "/releases",
    response_model=StandardResponseEnvelope[list[PlatformReleaseDTO]],
    summary="List Tracked Platform Releases",
)
async def list_releases_endpoint(
    _: Annotated[User, Depends(require_platform_permission(PlatformPermission.ENV_READ.value))],
    db: Annotated[AsyncSession, Depends(get_db_session)],
    limit: int = Query(default=50, ge=1, le=200),
) -> StandardResponseEnvelope[list[PlatformReleaseDTO]]:
    rows = await service.list_releases(db, limit=limit)
    return StandardResponseEnvelope(data=[PlatformReleaseDTO.model_validate(r) for r in rows])


@router.post(
    "/releases",
    status_code=status.HTTP_201_CREATED,
    response_model=StandardResponseEnvelope[PlatformReleaseDTO],
    summary="Register Release Manifest & Persist Automated Impact Analysis",
)
async def create_release_endpoint(
    dto: PlatformReleaseCreateDTO,
    actor: Annotated[
        User, Depends(require_platform_permission(PlatformPermission.RELEASE_CREATE.value))
    ],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[PlatformReleaseDTO]:
    row = await service.create_release(db, dto=dto, actor=actor)
    return StandardResponseEnvelope(data=PlatformReleaseDTO.model_validate(row))


@router.get(
    "/promotions",
    response_model=StandardResponseEnvelope[list[ReleasePromotionRequestDTO]],
    summary="List Release Promotion Requests & Approvals",
)
async def list_promotions_endpoint(
    _: Annotated[User, Depends(require_platform_permission(PlatformPermission.ENV_READ.value))],
    db: Annotated[AsyncSession, Depends(get_db_session)],
    limit: int = Query(default=50, ge=1, le=200),
) -> StandardResponseEnvelope[list[ReleasePromotionRequestDTO]]:
    rows = await service.list_promotion_requests(db, limit=limit)
    return StandardResponseEnvelope(
        data=[ReleasePromotionRequestDTO.model_validate(r) for r in rows]
    )


@router.post(
    "/promotions",
    status_code=status.HTTP_201_CREATED,
    response_model=StandardResponseEnvelope[ReleasePromotionRequestDTO],
    summary="Submit DEV -> QA or QA -> PROD Release Promotion Request",
)
async def create_promotion_endpoint(
    dto: PromotionRequestCreateDTO,
    actor: Annotated[
        User, Depends(require_platform_permission(PlatformPermission.RELEASE_PROMOTE.value))
    ],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[ReleasePromotionRequestDTO]:
    row = await service.create_promotion_request(db, dto=dto, actor=actor)
    return StandardResponseEnvelope(data=ReleasePromotionRequestDTO.model_validate(row))


@router.post(
    "/promotions/{request_id}/decision",
    response_model=StandardResponseEnvelope[ReleasePromotionRequestDTO],
    summary="Approve or Reject Promotion Request (QA or PROD Gate)",
)
async def decide_promotion_endpoint(
    request_id: uuid.UUID,
    dto: PromotionDecisionDTO,
    actor: Annotated[User, Depends(require_platform_admin)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[ReleasePromotionRequestDTO]:
    from app.core.authorization import PermissionDeniedException, platform_role_has_permission

    existing_reqs = await service.list_promotion_requests(db, limit=100)
    target = next((r for r in existing_reqs if r["id"] == request_id), None)
    if target is None:
        from app.core.exceptions import ResourceNotFoundException

        raise ResourceNotFoundException("ReleasePromotionRequest", str(request_id))
    needed_perm = (
        PlatformPermission.RELEASE_APPROVE_PROD.value
        if target["to_env"] == "PROD"
        else PlatformPermission.RELEASE_APPROVE_QA.value
    )
    role = getattr(actor, "platform_role", None) or "SUPER_ADMIN"
    if not platform_role_has_permission(role, needed_perm):
        raise PermissionDeniedException(needed_perm)

    updated = await service.decide_promotion_request(
        db, request_id=request_id, dto=dto, actor=actor
    )
    return StandardResponseEnvelope(data=ReleasePromotionRequestDTO.model_validate(updated))


# ── Deployments, Rollbacks, Backups & Tests ───────────────────────────────────


@router.get(
    "/deployments",
    response_model=StandardResponseEnvelope[list[PlatformDeploymentDTO]],
    summary="List Deployment & Rollback Execution History",
)
async def list_deployments_endpoint(
    _: Annotated[User, Depends(require_platform_permission(PlatformPermission.ENV_READ.value))],
    db: Annotated[AsyncSession, Depends(get_db_session)],
    environment_key: str | None = Query(default=None),
) -> StandardResponseEnvelope[list[PlatformDeploymentDTO]]:
    rows = await service.list_deployments(db, environment_key=environment_key)
    return StandardResponseEnvelope(data=[PlatformDeploymentDTO.model_validate(r) for r in rows])


@router.post(
    "/deployments",
    status_code=status.HTTP_201_CREATED,
    response_model=StandardResponseEnvelope[PlatformDeploymentDTO],
    summary="Execute Approval-Gated Deployment or Workflow Dispatch",
)
async def trigger_deployment_endpoint(
    dto: DeploymentTriggerDTO,
    actor: Annotated[
        User, Depends(require_platform_permission(PlatformPermission.DEPLOY_EXECUTE.value))
    ],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[PlatformDeploymentDTO]:
    dep = await service.trigger_deployment(db, dto=dto, actor=actor)
    return StandardResponseEnvelope(data=PlatformDeploymentDTO.model_validate(dep))


@router.post(
    "/rollbacks",
    status_code=status.HTTP_201_CREATED,
    response_model=StandardResponseEnvelope[PlatformDeploymentDTO],
    summary="Execute Environment Rollback & Optional Backup Restoration",
)
async def trigger_rollback_endpoint(
    dto: RollbackTriggerDTO,
    actor: Annotated[
        User, Depends(require_platform_permission(PlatformPermission.ROLLBACK_EXECUTE.value))
    ],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[PlatformDeploymentDTO]:
    dep = await service.trigger_rollback(db, dto=dto, actor=actor)
    return StandardResponseEnvelope(data=PlatformDeploymentDTO.model_validate(dep))


@router.get(
    "/backups",
    response_model=StandardResponseEnvelope[list[PlatformBackupRecordDTO]],
    summary="List Verified PostgreSQL Backup Records",
)
async def list_backups_endpoint(
    _: Annotated[User, Depends(require_platform_permission(PlatformPermission.BACKUPS_READ.value))],
    db: Annotated[AsyncSession, Depends(get_db_session)],
    environment_key: str | None = Query(default=None),
) -> StandardResponseEnvelope[list[PlatformBackupRecordDTO]]:
    rows = await service.list_backup_records(db, environment_key=environment_key)
    return StandardResponseEnvelope(data=[PlatformBackupRecordDTO.model_validate(r) for r in rows])


@router.post(
    "/backups",
    status_code=status.HTTP_201_CREATED,
    response_model=StandardResponseEnvelope[PlatformBackupRecordDTO],
    summary="Record Pre-Deploy / Manual Backup Snapshot",
)
async def create_backup_endpoint(
    dto: BackupCreateDTO,
    actor: Annotated[
        User, Depends(require_platform_permission(PlatformPermission.BACKUPS_MANAGE.value))
    ],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[PlatformBackupRecordDTO]:
    row = await service.create_backup_record(db, dto=dto, actor=actor)
    return StandardResponseEnvelope(data=PlatformBackupRecordDTO.model_validate(row))


@router.get(
    "/tests",
    response_model=StandardResponseEnvelope[dict[str, Any]],
    summary="List Test Suite Catalog & Historical Executions",
)
async def list_test_runs_endpoint(
    _: Annotated[User, Depends(require_platform_permission(PlatformPermission.TESTS_READ.value))],
    db: Annotated[AsyncSession, Depends(get_db_session)],
    environment_key: str | None = Query(default=None),
) -> StandardResponseEnvelope[dict[str, Any]]:
    data = await service.list_test_runs(db, environment_key=environment_key)
    return StandardResponseEnvelope(
        data={
            "catalog": data["catalog"],
            "runs": [
                PlatformTestRunDTO.model_validate(r).model_dump(mode="json") for r in data["runs"]
            ],
        }
    )


@router.post(
    "/tests/runs",
    status_code=status.HTTP_201_CREATED,
    response_model=StandardResponseEnvelope[PlatformTestRunDTO],
    summary="Record Test Suite Execution & Evidence Link",
)
async def create_test_run_endpoint(
    dto: TestRunCreateDTO,
    actor: Annotated[
        User, Depends(require_platform_permission(PlatformPermission.TESTS_RUN.value))
    ],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[PlatformTestRunDTO]:
    run = await service.create_test_run_record(db, dto=dto, actor=actor)
    return StandardResponseEnvelope(data=PlatformTestRunDTO.model_validate(run))


# ── Monitoring, Alerts, Feature Flags & Audit Trail ───────────────────────────


@router.get(
    "/monitoring",
    response_model=StandardResponseEnvelope[dict[str, Any]],
    summary="Get Live Infrastructure Probes, Celery Queue Depth & Alert Stream",
)
async def get_monitoring_endpoint(
    _: Annotated[
        User, Depends(require_platform_permission(PlatformPermission.MONITORING_READ.value))
    ],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[dict[str, Any]]:
    data = await service.get_monitoring_telemetry(db)
    data["alerts"] = [
        PlatformMonitoringAlertDTO.model_validate(a).model_dump(mode="json") for a in data["alerts"]
    ]
    return StandardResponseEnvelope(data=data)


@router.post(
    "/monitoring/alerts",
    status_code=status.HTTP_201_CREATED,
    response_model=StandardResponseEnvelope[PlatformMonitoringAlertDTO],
    summary="Create Platform Monitoring Alert",
)
async def create_alert_endpoint(
    dto: MonitoringAlertCreateDTO,
    actor: Annotated[
        User, Depends(require_platform_permission(PlatformPermission.MONITORING_MANAGE.value))
    ],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[PlatformMonitoringAlertDTO]:
    alert = await service.create_monitoring_alert(db, dto=dto, actor=actor)
    return StandardResponseEnvelope(data=PlatformMonitoringAlertDTO.model_validate(alert))


@router.post(
    "/monitoring/alerts/{alert_id}/{action}",
    response_model=StandardResponseEnvelope[PlatformMonitoringAlertDTO],
    summary="Acknowledge or Resolve Monitoring Alert",
)
async def transition_alert_endpoint(
    alert_id: uuid.UUID,
    action: str,
    actor: Annotated[
        User, Depends(require_platform_permission(PlatformPermission.MONITORING_MANAGE.value))
    ],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[PlatformMonitoringAlertDTO]:
    alert = await service.transition_monitoring_alert(
        db, alert_id=alert_id, action=action, actor=actor
    )
    return StandardResponseEnvelope(data=PlatformMonitoringAlertDTO.model_validate(alert))


@router.get(
    "/feature-flags",
    response_model=StandardResponseEnvelope[list[PlatformFeatureFlagDTO]],
    summary="List Environment Feature Flags",
)
async def list_feature_flags_endpoint(
    _: Annotated[User, Depends(require_platform_permission(PlatformPermission.ENV_READ.value))],
    db: Annotated[AsyncSession, Depends(get_db_session)],
    environment_key: str | None = Query(default=None),
) -> StandardResponseEnvelope[list[PlatformFeatureFlagDTO]]:
    rows = await service.list_feature_flags(db, environment_key=environment_key)
    return StandardResponseEnvelope(data=[PlatformFeatureFlagDTO.model_validate(r) for r in rows])


@router.put(
    "/feature-flags",
    response_model=StandardResponseEnvelope[PlatformFeatureFlagDTO],
    summary="Create or Update Feature Flag for Target Environment",
)
async def upsert_feature_flag_endpoint(
    dto: FeatureFlagUpsertDTO,
    actor: Annotated[
        User, Depends(require_platform_permission(PlatformPermission.FLAGS_MANAGE.value))
    ],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[PlatformFeatureFlagDTO]:
    row = await service.upsert_feature_flag(db, dto=dto, actor=actor)
    return StandardResponseEnvelope(data=PlatformFeatureFlagDTO.model_validate(row))


@router.get(
    "/audit-logs",
    response_model=StandardResponseEnvelope[list[PlatformOpsAuditLogDTO]],
    summary="List Immutable Platform Operations & Release Audit Logs",
)
async def list_platform_audit_logs_endpoint(
    _: Annotated[User, Depends(require_platform_permission(PlatformPermission.AUDIT_READ.value))],
    db: Annotated[AsyncSession, Depends(get_db_session)],
    environment_key: str | None = Query(default=None),
    limit: int = Query(default=100, ge=1, le=250),
) -> StandardResponseEnvelope[list[PlatformOpsAuditLogDTO]]:
    rows = await service.list_platform_ops_audit_logs(
        db, environment_key=environment_key, limit=limit
    )
    return StandardResponseEnvelope(data=[PlatformOpsAuditLogDTO.model_validate(r) for r in rows])


# ── Tenant-Scoped Support & Admin Diagnostics ────────────────────────────────


@support_router.get(
    "/tickets",
    response_model=StandardResponseEnvelope[list[SupportTicketDTO]],
    summary="List Organization Support & Diagnostic Tickets",
)
async def list_tenant_support_tickets_endpoint(
    tenant_context: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[list[SupportTicketDTO]]:
    rows = await service.list_tenant_support_tickets(db, tenant_context=tenant_context)
    return StandardResponseEnvelope(data=[SupportTicketDTO.model_validate(r) for r in rows])


@support_router.post(
    "/tickets",
    status_code=status.HTTP_201_CREATED,
    response_model=StandardResponseEnvelope[SupportTicketDTO],
    summary="Submit Tenant Support & Diagnostic Ticket",
)
async def create_tenant_support_ticket_endpoint(
    dto: SupportTicketCreateDTO,
    tenant_context: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[SupportTicketDTO]:
    row = await service.create_support_ticket(db, tenant_context=tenant_context, dto=dto)
    return StandardResponseEnvelope(data=SupportTicketDTO.model_validate(row))


@router.get(
    "/admin/support-tickets",
    response_model=StandardResponseEnvelope[list[SupportTicketDTO]],
    summary="List Support Tickets Across Platform (Support Admin)",
)
async def admin_list_support_tickets_endpoint(
    _: Annotated[User, Depends(require_platform_permission(PlatformPermission.SUPPORT_READ.value))],
    db: Annotated[AsyncSession, Depends(get_db_session)],
    organization_id: uuid.UUID | None = Query(default=None),
) -> StandardResponseEnvelope[list[SupportTicketDTO]]:
    rows = await service.admin_list_support_tickets(db, organization_id=organization_id)
    return StandardResponseEnvelope(data=[SupportTicketDTO.model_validate(r) for r in rows])


@router.patch(
    "/admin/support-tickets/{organization_id}/{ticket_id}",
    response_model=StandardResponseEnvelope[SupportTicketDTO],
    summary="Update Support Ticket Triage Status (Support Admin)",
)
async def admin_update_support_ticket_endpoint(
    organization_id: uuid.UUID,
    ticket_id: uuid.UUID,
    dto: SupportTicketAdminUpdateDTO,
    actor: Annotated[
        User, Depends(require_platform_permission(PlatformPermission.SUPPORT_MANAGE.value))
    ],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[SupportTicketDTO]:
    row = await service.admin_update_support_ticket(
        db, organization_id=organization_id, ticket_id=ticket_id, dto=dto, actor=actor
    )
    return StandardResponseEnvelope(data=SupportTicketDTO.model_validate(row))


from app.modules.platform_ops.governance_ecosystem import ecosystem_router  # noqa: E402
from app.modules.platform_ops.ops_router import (  # noqa: E402
    ops_platform_router,
    ops_support_router,
)

router.include_router(ops_platform_router)
router.include_router(ecosystem_router)
support_router.include_router(ops_support_router)


@router.get(
    "/search",
    response_model=StandardResponseEnvelope[dict[str, Any]],
    summary="Tenant-Scoped Global Search (Businesses, Campaigns, CRM Leads)",
)
async def global_tenant_search_endpoint(
    tenant_context: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
    q: str = Query(min_length=1, max_length=120),
    limit: int = Query(default=5, ge=1, le=20),
) -> StandardResponseEnvelope[dict[str, Any]]:
    from sqlalchemy import select

    from app.modules.business.models import Business
    from app.modules.campaigns.models import Campaign
    from app.modules.crm.models import CrmLead

    pattern = f"%{q.strip()}%"
    org_id = tenant_context.organization.id
    results: list[dict[str, str]] = []

    biz_rows = (
        await db.execute(
            select(Business.id, Business.name, Business.brand_name)
            .where(
                Business.organization_id == org_id,
                Business.deleted_at.is_(None),
                Business.name.ilike(pattern),
            )
            .limit(limit)
        )
    ).all()
    for row in biz_rows:
        results.append(
            {
                "id": str(row.id),
                "type": "business",
                "title": row.name,
                "subtitle": row.brand_name or "Business Profile",
                "target_tab": "businesses",
            }
        )

    camp_rows = (
        await db.execute(
            select(Campaign.id, Campaign.name, Campaign.status)
            .where(
                Campaign.organization_id == org_id,
                Campaign.deleted_at.is_(None),
                Campaign.name.ilike(pattern),
            )
            .limit(limit)
        )
    ).all()
    for row in camp_rows:
        results.append(
            {
                "id": str(row.id),
                "type": "campaign",
                "title": row.name,
                "subtitle": f"Campaign • {row.status}",
                "target_tab": "campaigns",
            }
        )

    lead_rows = (
        await db.execute(
            select(CrmLead.id, CrmLead.full_name, CrmLead.email, CrmLead.status)
            .where(
                CrmLead.organization_id == org_id,
                CrmLead.deleted_at.is_(None),
                CrmLead.full_name.ilike(pattern),
            )
            .limit(limit)
        )
    ).all()
    for row in lead_rows:
        results.append(
            {
                "id": str(row.id),
                "type": "lead",
                "title": row.full_name,
                "subtitle": row.email or f"Lead • {row.status}",
                "target_tab": "crm",
            }
        )

    return StandardResponseEnvelope(
        data={
            "query": q.strip(),
            "results": results,
            "total": len(results),
        }
    )
