"""
Prompt 38 FastAPI Sub-Routers for Enterprise Control Center, Service/Infra Monitoring,
APM, Centralized Logging, Incidents, Alert Rules, Background Jobs, Integration Health,
Security Operations, Consolidated Audit, Support/SLA, Backup/DR, Configs & Public Status Page.
"""

from __future__ import annotations

import uuid
from typing import Annotated, Any

from fastapi import APIRouter, Depends, Header, Query, Request, Response, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.common.pagination import ListQueryParams, get_list_query_params
from app.common.schemas import StandardResponseEnvelope
from app.core.authorization import Permission, PermissionDeniedException, PlatformPermission
from app.core.database import get_db_session
from app.core.tenancy import (
    TenantContext,
    get_current_tenant_context,
    require_platform_admin,
    require_platform_permission,
)
from app.modules.identity.models import User
from app.modules.platform_ops import (
    incidents_service,
    monitoring_service,
    ops_config_service,
    security_audit_service,
    support_service,
    url_threat_service,
)
from app.modules.platform_ops.schemas import (
    AlertRuleUpsertDTO,
    BackgroundJobActionDTO,
    FrontendErrorReportDTO,
    IncidentCreateDTO,
    IncidentUpdateActionDTO,
    MaintenanceAnnouncementCreateDTO,
    OperationalConfigUpsertDTO,
    OperationalLogCreateDTO,
    PlatformAlertNotificationDTO,
    PlatformAlertRuleDTO,
    PlatformIncidentDTO,
    PlatformIncidentUpdateDTO,
    PlatformMaintenanceAnnouncementDTO,
    PlatformOperationalConfigDTO,
    PlatformRestoreRecordDTO,
    PlatformSecurityEventDTO,
    PlatformSlaPolicyDTO,
    RestoreRequestDTO,
    SecurityActionDTO,
    SecurityEventCreateDTO,
    ServiceHealthHistoryDTO,
    SlaPolicyUpsertDTO,
    SupportAttachmentCreateDTO,
    SupportAttachmentDTO,
    SupportCommentCreateDTO,
    SupportCommentDTO,
    SupportTicketDTO,
    UrlThreatAnalysisDTO,
    UrlThreatAnalyzeRequestDTO,
    UrlThreatWebhookPayloadDTO,
)

ops_platform_router = APIRouter()
ops_support_router = APIRouter()


# ── Public Status Page & Enterprise Control Center ────────────────────────────


@ops_platform_router.get(
    "/status",
    response_model=StandardResponseEnvelope[dict[str, Any]],
    summary="Public Customer-Safe System Status & Maintenance Page",
)
async def get_public_status_page_endpoint(
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[dict[str, Any]]:
    data = await incidents_service.get_public_status_page(db)
    return StandardResponseEnvelope(data=data)


@ops_platform_router.get(
    "/admin/control-center",
    response_model=StandardResponseEnvelope[dict[str, Any]],
    summary="Enterprise Admin Control Center Overview (Overview, Health & Activity)",
)
async def get_control_center_endpoint(
    _: Annotated[User, Depends(require_platform_admin)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[dict[str, Any]]:
    data = await monitoring_service.get_enterprise_control_center_overview(db)
    return StandardResponseEnvelope(data=data)


# ── Service Discovery, Health History, Infrastructure & APM ───────────────────


@ops_platform_router.get(
    "/monitoring/services",
    response_model=StandardResponseEnvelope[dict[str, Any]],
    summary="Service Health Probes Across Repository Services",
)
async def get_services_health_endpoint(
    _: Annotated[
        User, Depends(require_platform_permission(PlatformPermission.MONITORING_READ.value))
    ],
    db: Annotated[AsyncSession, Depends(get_db_session)],
    force_refresh: bool = Query(default=False),
) -> StandardResponseEnvelope[dict[str, Any]]:
    data = await monitoring_service.discover_and_check_services(
        db, force_refresh=force_refresh, persist_history=True
    )
    return StandardResponseEnvelope(
        data={
            **data,
            "services": [
                {**s, "checked_at": s["checked_at"].isoformat()} for s in data["services"]
            ],
        }
    )


@ops_platform_router.get(
    "/monitoring/services/history",
    response_model=StandardResponseEnvelope[list[ServiceHealthHistoryDTO]],
    summary="Service Availability & Health History",
)
async def get_services_history_endpoint(
    _: Annotated[
        User, Depends(require_platform_permission(PlatformPermission.MONITORING_READ.value))
    ],
    db: Annotated[AsyncSession, Depends(get_db_session)],
    service_key: str | None = Query(default=None),
    environment_key: str | None = Query(default=None),
    limit: int = Query(default=100, ge=1, le=250),
) -> StandardResponseEnvelope[list[ServiceHealthHistoryDTO]]:
    rows = await monitoring_service.get_service_health_history(
        db, service_key=service_key, environment_key=environment_key, limit=limit
    )
    return StandardResponseEnvelope(data=[ServiceHealthHistoryDTO.model_validate(r) for r in rows])


@ops_platform_router.get(
    "/monitoring/infrastructure",
    response_model=StandardResponseEnvelope[dict[str, Any]],
    summary="Infrastructure & Resource Telemetry (Honest Availability)",
)
async def get_infrastructure_endpoint(
    _: Annotated[
        User, Depends(require_platform_permission(PlatformPermission.MONITORING_READ.value))
    ],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[dict[str, Any]]:
    data = await monitoring_service.get_infrastructure_metrics(db)
    return StandardResponseEnvelope(data=data)


@ops_platform_router.get(
    "/monitoring/apm",
    response_model=StandardResponseEnvelope[dict[str, Any]],
    summary="Application Performance Monitoring (APM) Query",
)
async def get_apm_endpoint(
    _: Annotated[
        User, Depends(require_platform_permission(PlatformPermission.MONITORING_READ.value))
    ],
    db: Annotated[AsyncSession, Depends(get_db_session)],
    environment_key: str | None = Query(default=None),
    application: str | None = Query(default=None),
    service_key: str | None = Query(default=None),
    endpoint: str | None = Query(default=None),
    error_category: str | None = Query(default=None),
    minutes: int = Query(default=60, ge=1, le=1440),
) -> StandardResponseEnvelope[dict[str, Any]]:
    data = await monitoring_service.query_apm_metrics(
        db,
        environment_key=environment_key,
        application=application,
        service_key=service_key,
        endpoint=endpoint,
        error_category=error_category,
        minutes=minutes,
    )
    return StandardResponseEnvelope(data=data)


@ops_platform_router.post(
    "/telemetry/frontend-errors",
    status_code=status.HTTP_201_CREATED,
    response_model=StandardResponseEnvelope[dict[str, Any]],
    summary="Ingest Sanitized Frontend Application Error Telemetry",
)
async def report_frontend_error_endpoint(
    dto: FrontendErrorReportDTO,
    _: Annotated[User, Depends(require_platform_admin)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[dict[str, Any]]:
    row = await monitoring_service.record_frontend_apm_error(db, dto_data=dto.model_dump())
    return StandardResponseEnvelope(data={"id": str(row.id), "recorded": True})


# ── Centralized Logging ───────────────────────────────────────────────────────


@ops_platform_router.get(
    "/logs",
    response_model=StandardResponseEnvelope[dict[str, Any]],
    summary="Search & Filter Centralized Redacted Operational Logs",
)
async def list_operational_logs_endpoint(
    _: Annotated[User, Depends(require_platform_permission(PlatformPermission.LOGS_READ.value))],
    db: Annotated[AsyncSession, Depends(get_db_session)],
    environment_key: str | None = Query(default=None),
    log_category: str | None = Query(default=None),
    severity: str | None = Query(default=None),
    service_key: str | None = Query(default=None),
    correlation_id: str | None = Query(default=None),
    search: str | None = Query(default=None),
    limit: int = Query(default=100, ge=1, le=250),
) -> StandardResponseEnvelope[dict[str, Any]]:
    data = await monitoring_service.query_operational_logs(
        db,
        environment_key=environment_key,
        log_category=log_category,
        severity=severity,
        service_key=service_key,
        correlation_id=correlation_id,
        search=search,
        limit=limit,
    )
    return StandardResponseEnvelope(data=data)


@ops_platform_router.post(
    "/logs",
    status_code=status.HTTP_201_CREATED,
    response_model=StandardResponseEnvelope[dict[str, Any]],
    summary="Record Sanitized Operational Log Entry",
)
async def create_operational_log_endpoint(
    dto: OperationalLogCreateDTO,
    _: Annotated[
        User, Depends(require_platform_permission(PlatformPermission.MONITORING_MANAGE.value))
    ],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[dict[str, Any]]:
    row = await monitoring_service.create_operational_log(db, dto_data=dto.model_dump())
    return StandardResponseEnvelope(
        data={"id": str(row.id), "error_group_key": row.error_group_key}
    )


@ops_platform_router.get(
    "/logs/export",
    summary="Export Redacted Operational Logs CSV (Permission-Controlled)",
)
async def export_operational_logs_endpoint(
    _: Annotated[User, Depends(require_platform_permission(PlatformPermission.LOGS_EXPORT.value))],
    db: Annotated[AsyncSession, Depends(get_db_session)],
    environment_key: str | None = Query(default=None),
    severity: str | None = Query(default=None),
) -> Response:
    data = await monitoring_service.query_operational_logs(
        db, environment_key=environment_key, severity=severity, limit=250
    )
    csv_body = monitoring_service.export_operational_logs_csv(data["items"])
    return Response(
        content=csv_body,
        media_type="text/csv",
        headers={"Content-Disposition": 'attachment; filename="operational-logs.csv"'},
    )


# ── Incidents, Alert Rules & Maintenance Announcements ────────────────────────


@ops_platform_router.get(
    "/incidents",
    response_model=StandardResponseEnvelope[list[PlatformIncidentDTO]],
    summary="List Operational Incidents",
)
async def list_incidents_endpoint(
    _: Annotated[
        User, Depends(require_platform_permission(PlatformPermission.INCIDENTS_READ.value))
    ],
    db: Annotated[AsyncSession, Depends(get_db_session)],
    environment_key: str | None = Query(default=None),
    status_filter: str | None = Query(default=None, alias="status"),
    severity: str | None = Query(default=None),
    limit: int = Query(default=50, ge=1, le=200),
) -> StandardResponseEnvelope[list[PlatformIncidentDTO]]:
    rows = await incidents_service.list_incidents(
        db, environment_key=environment_key, status=status_filter, severity=severity, limit=limit
    )
    return StandardResponseEnvelope(data=[PlatformIncidentDTO.model_validate(r) for r in rows])


@ops_platform_router.post(
    "/incidents",
    status_code=status.HTTP_201_CREATED,
    response_model=StandardResponseEnvelope[dict[str, Any]],
    summary="Create Incident (With Alert Deduplication)",
)
async def create_incident_endpoint(
    dto: IncidentCreateDTO,
    actor: Annotated[
        User, Depends(require_platform_permission(PlatformPermission.INCIDENTS_MANAGE.value))
    ],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[dict[str, Any]]:
    inc, deduplicated = await incidents_service.create_incident(
        db, dto_data=dto.model_dump(), actor=actor
    )
    return StandardResponseEnvelope(
        data={
            "incident": PlatformIncidentDTO.model_validate(inc).model_dump(mode="json"),
            "deduplicated": deduplicated,
        }
    )


@ops_platform_router.get(
    "/incidents/{incident_id}",
    response_model=StandardResponseEnvelope[PlatformIncidentDTO],
    summary="Get Incident Detail & Timeline",
)
async def get_incident_detail_endpoint(
    incident_id: uuid.UUID,
    _: Annotated[
        User, Depends(require_platform_permission(PlatformPermission.INCIDENTS_READ.value))
    ],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[PlatformIncidentDTO]:
    inc, updates = await incidents_service.get_incident_detail(db, incident_id=incident_id)
    dto = PlatformIncidentDTO.model_validate(inc)
    dto.updates = [PlatformIncidentUpdateDTO.model_validate(u) for u in updates]
    return StandardResponseEnvelope(data=dto)


@ops_platform_router.patch(
    "/incidents/{incident_id}",
    response_model=StandardResponseEnvelope[PlatformIncidentDTO],
    summary="Transition Incident Status, Assign, Add Comment or Post-Incident Report",
)
async def update_incident_endpoint(
    incident_id: uuid.UUID,
    dto: IncidentUpdateActionDTO,
    actor: Annotated[
        User, Depends(require_platform_permission(PlatformPermission.INCIDENTS_MANAGE.value))
    ],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[PlatformIncidentDTO]:
    inc, updates = await incidents_service.update_incident(
        db, incident_id=incident_id, dto_data=dto.model_dump(), actor=actor
    )
    out = PlatformIncidentDTO.model_validate(inc)
    out.updates = [PlatformIncidentUpdateDTO.model_validate(u) for u in updates]
    return StandardResponseEnvelope(data=out)


@ops_platform_router.get(
    "/monitoring/alert-rules",
    response_model=StandardResponseEnvelope[list[PlatformAlertRuleDTO]],
    summary="List Operational Alert Rules",
)
async def list_alert_rules_endpoint(
    _: Annotated[
        User, Depends(require_platform_permission(PlatformPermission.MONITORING_READ.value))
    ],
    db: Annotated[AsyncSession, Depends(get_db_session)],
    environment_key: str | None = Query(default=None),
) -> StandardResponseEnvelope[list[PlatformAlertRuleDTO]]:
    rows = await incidents_service.list_alert_rules(db, environment_key=environment_key)
    return StandardResponseEnvelope(data=[PlatformAlertRuleDTO.model_validate(r) for r in rows])


@ops_platform_router.put(
    "/monitoring/alert-rules",
    response_model=StandardResponseEnvelope[PlatformAlertRuleDTO],
    summary="Create or Update Alert Rule & Escalation Policy",
)
async def upsert_alert_rule_endpoint(
    dto: AlertRuleUpsertDTO,
    actor: Annotated[
        User, Depends(require_platform_permission(PlatformPermission.ALERTS_MANAGE.value))
    ],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[PlatformAlertRuleDTO]:
    row = await incidents_service.upsert_alert_rule(db, dto_data=dto.model_dump(), actor=actor)
    return StandardResponseEnvelope(data=PlatformAlertRuleDTO.model_validate(row))


@ops_platform_router.get(
    "/monitoring/alert-notifications",
    response_model=StandardResponseEnvelope[list[PlatformAlertNotificationDTO]],
    summary="List Alert Notification History",
)
async def list_alert_notifications_endpoint(
    _: Annotated[
        User, Depends(require_platform_permission(PlatformPermission.MONITORING_READ.value))
    ],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[list[PlatformAlertNotificationDTO]]:
    rows = await incidents_service.list_alert_notifications(db)
    return StandardResponseEnvelope(
        data=[PlatformAlertNotificationDTO.model_validate(r) for r in rows]
    )


@ops_platform_router.get(
    "/maintenance",
    response_model=StandardResponseEnvelope[list[PlatformMaintenanceAnnouncementDTO]],
    summary="List Scheduled Maintenance Announcements",
)
async def list_maintenance_endpoint(
    _: Annotated[User, Depends(require_platform_permission(PlatformPermission.ENV_READ.value))],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[list[PlatformMaintenanceAnnouncementDTO]]:
    rows = await incidents_service.list_maintenance_announcements(db)
    return StandardResponseEnvelope(
        data=[PlatformMaintenanceAnnouncementDTO.model_validate(r) for r in rows]
    )


@ops_platform_router.post(
    "/maintenance",
    status_code=status.HTTP_201_CREATED,
    response_model=StandardResponseEnvelope[PlatformMaintenanceAnnouncementDTO],
    summary="Publish Scheduled Maintenance Announcement",
)
async def create_maintenance_endpoint(
    dto: MaintenanceAnnouncementCreateDTO,
    actor: Annotated[
        User, Depends(require_platform_permission(PlatformPermission.STATUS_PAGE_MANAGE.value))
    ],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[PlatformMaintenanceAnnouncementDTO]:
    row = await incidents_service.create_maintenance_announcement(
        db, dto_data=dto.model_dump(), actor=actor
    )
    return StandardResponseEnvelope(data=PlatformMaintenanceAnnouncementDTO.model_validate(row))


# ── Background Jobs, Integration Health & Usage Governance ────────────────────


@ops_platform_router.get(
    "/jobs",
    response_model=StandardResponseEnvelope[dict[str, Any]],
    summary="List Background Job Executions & Beat Schedules",
)
async def list_background_jobs_endpoint(
    _: Annotated[User, Depends(require_platform_permission(PlatformPermission.JOBS_READ.value))],
    db: Annotated[AsyncSession, Depends(get_db_session)],
    status_filter: str | None = Query(default=None, alias="status"),
    queue_name: str | None = Query(default=None),
    limit: int = Query(default=100, ge=1, le=250),
) -> StandardResponseEnvelope[dict[str, Any]]:
    data = await monitoring_service.list_background_jobs(
        db, status=status_filter, queue_name=queue_name, limit=limit
    )
    return StandardResponseEnvelope(data=data)


@ops_platform_router.post(
    "/jobs/{task_id}/{action}",
    response_model=StandardResponseEnvelope[dict[str, Any]],
    summary="Retry Allowlisted Job or Safely Cancel Pending Job",
)
async def action_background_job_endpoint(
    task_id: str,
    action: str,
    dto: BackgroundJobActionDTO,
    actor: Annotated[
        User, Depends(require_platform_permission(PlatformPermission.JOBS_MANAGE.value))
    ],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[dict[str, Any]]:
    data = await monitoring_service.retry_or_cancel_job(
        db, task_id=task_id, action=action, reason=dto.reason, actor=actor
    )
    return StandardResponseEnvelope(data=data)


@ops_platform_router.get(
    "/integrations/health",
    response_model=StandardResponseEnvelope[dict[str, Any]],
    summary="Centralized Integration, AI Provider & Email Health Dashboard",
)
async def get_integration_health_endpoint(
    _: Annotated[
        User, Depends(require_platform_permission(PlatformPermission.INTEGRATIONS_ADMIN_READ.value))
    ],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[dict[str, Any]]:
    data = await monitoring_service.get_integration_health_dashboard(db)
    return StandardResponseEnvelope(data=data)


@ops_platform_router.get(
    "/usage-governance",
    response_model=StandardResponseEnvelope[dict[str, Any]],
    summary="Platform Subscription, AI & Resource Governance Overview",
)
async def get_usage_governance_endpoint(
    _: Annotated[
        User, Depends(require_platform_permission(PlatformPermission.BILLING_ADMIN_READ.value))
    ],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[dict[str, Any]]:
    data = await monitoring_service.get_usage_and_resource_governance(db)
    return StandardResponseEnvelope(data=data)


# ── Security Operations Center (SOC) & Consolidated Audit Center ──────────────


@ops_platform_router.get(
    "/security/events",
    response_model=StandardResponseEnvelope[list[PlatformSecurityEventDTO]],
    summary="List Security Operations Events",
)
async def list_security_events_endpoint(
    _: Annotated[
        User, Depends(require_platform_permission(PlatformPermission.SECURITY_READ.value))
    ],
    db: Annotated[AsyncSession, Depends(get_db_session)],
    environment_key: str | None = Query(default=None),
    severity: str | None = Query(default=None),
    event_type: str | None = Query(default=None),
    limit: int = Query(default=100, ge=1, le=250),
) -> StandardResponseEnvelope[list[PlatformSecurityEventDTO]]:
    rows = await security_audit_service.list_security_events(
        db, environment_key=environment_key, severity=severity, event_type=event_type, limit=limit
    )
    return StandardResponseEnvelope(data=[PlatformSecurityEventDTO.model_validate(r) for r in rows])


@ops_platform_router.post(
    "/security/events",
    status_code=status.HTTP_201_CREATED,
    response_model=StandardResponseEnvelope[PlatformSecurityEventDTO],
    summary="Record Security Event",
)
async def record_security_event_endpoint(
    dto: SecurityEventCreateDTO,
    actor: Annotated[
        User, Depends(require_platform_permission(PlatformPermission.SECURITY_MANAGE.value))
    ],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[PlatformSecurityEventDTO]:
    row = await security_audit_service.record_security_event(
        db,
        environment_key=dto.environment_key,
        event_type=dto.event_type,
        severity=dto.severity,
        actor_user_id=actor.id,
        target_user_id=dto.target_user_id,
        organization_id=dto.organization_id,
        ip_address=dto.ip_address,
        details_json=dto.details_json,
    )
    return StandardResponseEnvelope(data=PlatformSecurityEventDTO.model_validate(row))


@ops_platform_router.post(
    "/security/events/{event_id}/incident",
    status_code=status.HTTP_201_CREATED,
    response_model=StandardResponseEnvelope[dict[str, Any]],
    summary="Escalate Security Event to Incident",
)
async def escalate_security_event_endpoint(
    event_id: uuid.UUID,
    actor: Annotated[
        User, Depends(require_platform_permission(PlatformPermission.SECURITY_MANAGE.value))
    ],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[dict[str, Any]]:
    data = await security_audit_service.create_incident_from_security_event(
        db, event_id=event_id, actor=actor
    )
    return StandardResponseEnvelope(data=data)


@ops_platform_router.post(
    "/security/users/{user_id}/revoke-sessions",
    response_model=StandardResponseEnvelope[dict[str, Any]],
    summary="Revoke Active Sessions for Compromised User",
)
async def revoke_user_sessions_endpoint(
    user_id: uuid.UUID,
    dto: SecurityActionDTO,
    actor: Annotated[
        User, Depends(require_platform_permission(PlatformPermission.SECURITY_MANAGE.value))
    ],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[dict[str, Any]]:
    data = await security_audit_service.revoke_user_sessions(
        db, target_user_id=user_id, reason=dto.reason, actor=actor
    )
    return StandardResponseEnvelope(data=data)


@ops_platform_router.post(
    "/security/users/{user_id}/disable",
    response_model=StandardResponseEnvelope[dict[str, Any]],
    summary="Disable Compromised User Account",
)
async def disable_user_endpoint(
    user_id: uuid.UUID,
    dto: SecurityActionDTO,
    actor: Annotated[
        User, Depends(require_platform_permission(PlatformPermission.SECURITY_MANAGE.value))
    ],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[dict[str, Any]]:
    data = await security_audit_service.set_user_account_status(
        db, target_user_id=user_id, is_active=False, reason=dto.reason, actor=actor
    )
    return StandardResponseEnvelope(data=data)


@ops_platform_router.post(
    "/security/users/{user_id}/force-password-reset",
    response_model=StandardResponseEnvelope[dict[str, Any]],
    summary="Force Password Reset & Revoke Sessions",
)
async def force_password_reset_endpoint(
    user_id: uuid.UUID,
    dto: SecurityActionDTO,
    actor: Annotated[
        User, Depends(require_platform_permission(PlatformPermission.SECURITY_MANAGE.value))
    ],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[dict[str, Any]]:
    data = await security_audit_service.force_user_password_reset(
        db, target_user_id=user_id, reason=dto.reason, actor=actor
    )
    return StandardResponseEnvelope(data=data)


@ops_platform_router.post(
    "/security/integrations/{organization_id}/{connection_id}/revoke",
    response_model=StandardResponseEnvelope[dict[str, Any]],
    summary="Revoke Integration Connection (Security Admin)",
)
async def revoke_integration_endpoint(
    organization_id: uuid.UUID,
    connection_id: uuid.UUID,
    dto: SecurityActionDTO,
    actor: Annotated[
        User, Depends(require_platform_permission(PlatformPermission.SECURITY_MANAGE.value))
    ],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[dict[str, Any]]:
    data = await security_audit_service.revoke_integration_connection_admin(
        db,
        organization_id=organization_id,
        connection_id=connection_id,
        reason=dto.reason,
        actor=actor,
    )
    return StandardResponseEnvelope(data=data)


@ops_platform_router.get(
    "/audit-center",
    response_model=StandardResponseEnvelope[list[dict[str, Any]]],
    summary="Consolidated Tamper-Resistant Audit & Governance Center",
)
async def get_audit_center_endpoint(
    _: Annotated[User, Depends(require_platform_permission(PlatformPermission.AUDIT_READ.value))],
    db: Annotated[AsyncSession, Depends(get_db_session)],
    environment_key: str | None = Query(default=None),
    action: str | None = Query(default=None),
    resource_type: str | None = Query(default=None),
    organization_id: uuid.UUID | None = Query(default=None),
    search: str | None = Query(default=None),
    limit: int = Query(default=100, ge=1, le=250),
) -> StandardResponseEnvelope[list[dict[str, Any]]]:
    data = await security_audit_service.query_consolidated_audit_logs(
        db,
        environment_key=environment_key,
        action=action,
        resource_type=resource_type,
        organization_id=organization_id,
        search=search,
        limit=limit,
    )
    return StandardResponseEnvelope(data=data)


# ── Automated URL Phishing & Threat Analysis SOAR (NixGuard AI / Hybrid) ──────


@ops_platform_router.post(
    "/security/url-threats/analyze",
    status_code=status.HTTP_201_CREATED,
    response_model=StandardResponseEnvelope[UrlThreatAnalysisDTO],
    summary="Analyze URL for Phishing, Malicious Redirects & Threat IOCs",
)
async def analyze_url_threat_endpoint(
    dto: UrlThreatAnalyzeRequestDTO,
    actor: Annotated[
        User, Depends(require_platform_permission(PlatformPermission.SECURITY_MANAGE.value))
    ],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[UrlThreatAnalysisDTO]:
    row = await url_threat_service.analyze_url_threat(
        db,
        url=dto.url,
        environment_key=dto.environment_key,
        organization_id=dto.organization_id,
        source_channel=dto.source_channel,
        engine_mode=dto.engine_mode,
        auto_escalate=dto.auto_escalate,
        probe_live=dto.probe_live,
        actor=actor,
    )
    return StandardResponseEnvelope(data=UrlThreatAnalysisDTO.model_validate(row))


@ops_platform_router.post(
    "/security/url-threats/webhook",
    status_code=status.HTTP_202_ACCEPTED,
    response_model=StandardResponseEnvelope[dict[str, Any]],
    summary="Inbound SOAR Webhook for Automated URL Phishing & Threat Triage",
)
async def url_threat_webhook_endpoint(
    request: Request,
    db: Annotated[AsyncSession, Depends(get_db_session)],
    x_threat_signature: str | None = Header(default=None, alias="X-Threat-Signature"),
    x_threat_timestamp: str | None = Header(default=None, alias="X-Threat-Timestamp"),
) -> StandardResponseEnvelope[dict[str, Any]]:
    raw_body = await request.body()
    url_threat_service.verify_url_threat_webhook_signature(
        raw_body=raw_body,
        signature_header=x_threat_signature,
        timestamp_header=x_threat_timestamp,
    )
    payload = UrlThreatWebhookPayloadDTO.model_validate_json(raw_body)
    if payload.async_mode:
        from app.modules.platform_ops.tasks import run_url_threat_analysis_task

        task = run_url_threat_analysis_task.delay(
            url=payload.url,
            environment_key=payload.environment_key,
            organization_id=str(payload.organization_id) if payload.organization_id else None,
            source_channel=payload.source_channel,
            engine_mode=payload.engine_mode,
            auto_escalate=payload.auto_escalate,
        )
        return StandardResponseEnvelope(data={"queued": True, "task_id": str(task.id)})

    row = await url_threat_service.analyze_url_threat(
        db,
        url=payload.url,
        environment_key=payload.environment_key,
        organization_id=payload.organization_id,
        source_channel=payload.source_channel,
        engine_mode=payload.engine_mode,
        auto_escalate=payload.auto_escalate,
    )
    return StandardResponseEnvelope(
        data={
            "queued": False,
            "analysis": UrlThreatAnalysisDTO.model_validate(row).model_dump(mode="json"),
        }
    )


@ops_platform_router.get(
    "/security/url-threats",
    response_model=StandardResponseEnvelope[list[UrlThreatAnalysisDTO]],
    summary="List URL Phishing & Threat Analysis Scans",
)
async def list_url_threats_endpoint(
    _: Annotated[
        User, Depends(require_platform_permission(PlatformPermission.SECURITY_READ.value))
    ],
    db: Annotated[AsyncSession, Depends(get_db_session)],
    params: Annotated[ListQueryParams, Depends(get_list_query_params)],
    organization_id: uuid.UUID | None = Query(default=None),
    severity: str | None = Query(default=None),
    verdict: str | None = Query(default=None),
) -> StandardResponseEnvelope[list[UrlThreatAnalysisDTO]]:
    rows, meta = await url_threat_service.list_url_threat_analyses(
        db,
        params=params,
        organization_id=organization_id,
        severity=severity,
        verdict=verdict,
    )
    return StandardResponseEnvelope(
        data=[UrlThreatAnalysisDTO.model_validate(r) for r in rows],
        meta=meta.model_dump(mode="json"),
    )


@ops_platform_router.get(
    "/security/url-threats/{scan_id}",
    response_model=StandardResponseEnvelope[UrlThreatAnalysisDTO],
    summary="Get URL Threat Analysis Detail & IOCs",
)
async def get_url_threat_detail_endpoint(
    scan_id: uuid.UUID,
    _: Annotated[
        User, Depends(require_platform_permission(PlatformPermission.SECURITY_READ.value))
    ],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[UrlThreatAnalysisDTO]:
    row = await url_threat_service.get_url_threat_analysis(db, scan_id=scan_id)
    return StandardResponseEnvelope(data=UrlThreatAnalysisDTO.model_validate(row))


@ops_platform_router.post(
    "/security/url-threats/{scan_id}/escalate",
    status_code=status.HTTP_201_CREATED,
    response_model=StandardResponseEnvelope[dict[str, Any]],
    summary="Escalate URL Threat Scan to SOC Incident",
)
async def escalate_url_threat_endpoint(
    scan_id: uuid.UUID,
    actor: Annotated[
        User, Depends(require_platform_permission(PlatformPermission.SECURITY_MANAGE.value))
    ],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[dict[str, Any]]:
    data = await url_threat_service.escalate_url_threat_to_incident(
        db, scan_id=scan_id, actor=actor
    )
    return StandardResponseEnvelope(data=data)


# ── Support Tickets Detail, Comments, Attachments & SLA Analytics ─────────────


@ops_support_router.get(
    "/tickets/search",
    response_model=StandardResponseEnvelope[list[SupportTicketDTO]],
    summary="Paginated & Filtered Organization Support Tickets",
)
async def search_tenant_tickets_endpoint(
    tenant_context: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
    params: Annotated[ListQueryParams, Depends(get_list_query_params)],
    status_filter: str | None = Query(default=None, alias="status"),
    category: str | None = Query(default=None),
    priority: str | None = Query(default=None),
) -> StandardResponseEnvelope[list[SupportTicketDTO]]:
    rows, meta = await support_service.list_tenant_tickets_paginated(
        db,
        tenant_context=tenant_context,
        params=params,
        status=status_filter,
        category=category,
        priority=priority,
    )
    return StandardResponseEnvelope(
        data=[SupportTicketDTO.model_validate(r) for r in rows], meta=meta
    )


@ops_support_router.get(
    "/tickets/{ticket_id}",
    response_model=StandardResponseEnvelope[dict[str, Any]],
    summary="Get Organization Support Ticket Detail (Customer-Visible Comments Only)",
)
async def get_tenant_ticket_detail_endpoint(
    ticket_id: uuid.UUID,
    tenant_context: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[dict[str, Any]]:
    if not tenant_context.has_permission(Permission.SUPPORT_VIEW.value):
        raise PermissionDeniedException(Permission.SUPPORT_VIEW.value)
    detail = await support_service.get_ticket_detail(
        db,
        organization_id=tenant_context.organization.id,
        ticket_id=ticket_id,
        include_internal=False,
    )
    return StandardResponseEnvelope(
        data={
            "ticket": SupportTicketDTO.model_validate(detail["ticket"]).model_dump(mode="json"),
            "comments": [
                SupportCommentDTO.model_validate(c).model_dump(mode="json")
                for c in detail["comments"]
            ],
            "attachments": [
                SupportAttachmentDTO.model_validate(a).model_dump(mode="json")
                for a in detail["attachments"]
            ],
        }
    )


@ops_support_router.post(
    "/tickets/{ticket_id}/comments",
    status_code=status.HTTP_201_CREATED,
    response_model=StandardResponseEnvelope[SupportCommentDTO],
    summary="Add Customer Reply to Organization Support Ticket",
)
async def add_tenant_ticket_comment_endpoint(
    ticket_id: uuid.UUID,
    dto: SupportCommentCreateDTO,
    tenant_context: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[SupportCommentDTO]:
    if not tenant_context.has_permission(Permission.SUPPORT_MANAGE.value):
        raise PermissionDeniedException(Permission.SUPPORT_MANAGE.value)
    row = await support_service.add_ticket_comment(
        db,
        organization_id=tenant_context.organization.id,
        ticket_id=ticket_id,
        author=tenant_context.user,
        author_role=tenant_context.role,
        body=dto.body,
        is_internal=False,
        is_admin_actor=False,
    )
    return StandardResponseEnvelope(data=SupportCommentDTO.model_validate(row))


@ops_support_router.post(
    "/tickets/{ticket_id}/attachments",
    status_code=status.HTTP_201_CREATED,
    response_model=StandardResponseEnvelope[SupportAttachmentDTO],
    summary="Register Support Ticket Attachment",
)
async def add_tenant_ticket_attachment_endpoint(
    ticket_id: uuid.UUID,
    dto: SupportAttachmentCreateDTO,
    tenant_context: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[SupportAttachmentDTO]:
    if not tenant_context.has_permission(Permission.SUPPORT_MANAGE.value):
        raise PermissionDeniedException(Permission.SUPPORT_MANAGE.value)
    row = await support_service.add_ticket_attachment(
        db,
        organization_id=tenant_context.organization.id,
        ticket_id=ticket_id,
        uploader=tenant_context.user,
        dto_data={**dto.model_dump(), "is_internal": False},
        is_admin_actor=False,
    )
    return StandardResponseEnvelope(data=SupportAttachmentDTO.model_validate(row))


@ops_platform_router.get(
    "/admin/support-tickets/{organization_id}/{ticket_id}",
    response_model=StandardResponseEnvelope[dict[str, Any]],
    summary="Get Support Ticket Detail Including Internal Notes (Support Admin)",
)
async def admin_get_ticket_detail_endpoint(
    organization_id: uuid.UUID,
    ticket_id: uuid.UUID,
    _: Annotated[User, Depends(require_platform_permission(PlatformPermission.SUPPORT_READ.value))],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[dict[str, Any]]:
    detail = await support_service.get_ticket_detail(
        db, organization_id=organization_id, ticket_id=ticket_id, include_internal=True
    )
    return StandardResponseEnvelope(
        data={
            "ticket": SupportTicketDTO.model_validate(detail["ticket"]).model_dump(mode="json"),
            "comments": [
                SupportCommentDTO.model_validate(c).model_dump(mode="json")
                for c in detail["comments"]
            ],
            "attachments": [
                SupportAttachmentDTO.model_validate(a).model_dump(mode="json")
                for a in detail["attachments"]
            ],
        }
    )


@ops_platform_router.post(
    "/admin/support-tickets/{organization_id}/{ticket_id}/comments",
    status_code=status.HTTP_201_CREATED,
    response_model=StandardResponseEnvelope[SupportCommentDTO],
    summary="Add Support Admin Reply or Internal Note",
)
async def admin_add_ticket_comment_endpoint(
    organization_id: uuid.UUID,
    ticket_id: uuid.UUID,
    dto: SupportCommentCreateDTO,
    actor: Annotated[
        User, Depends(require_platform_permission(PlatformPermission.SUPPORT_MANAGE.value))
    ],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[SupportCommentDTO]:
    row = await support_service.add_ticket_comment(
        db,
        organization_id=organization_id,
        ticket_id=ticket_id,
        author=actor,
        author_role=getattr(actor, "platform_role", None) or "SUPPORT_ADMIN",
        body=dto.body,
        is_internal=dto.is_internal,
        is_admin_actor=True,
    )
    return StandardResponseEnvelope(data=SupportCommentDTO.model_validate(row))


@ops_platform_router.get(
    "/support/sla-policies",
    response_model=StandardResponseEnvelope[list[PlatformSlaPolicyDTO]],
    summary="List Support SLA Policies",
)
async def list_sla_policies_endpoint(
    _: Annotated[User, Depends(require_platform_permission(PlatformPermission.SUPPORT_READ.value))],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[list[PlatformSlaPolicyDTO]]:
    rows = await support_service.list_sla_policies(db)
    return StandardResponseEnvelope(data=[PlatformSlaPolicyDTO.model_validate(r) for r in rows])


@ops_platform_router.put(
    "/support/sla-policies",
    response_model=StandardResponseEnvelope[PlatformSlaPolicyDTO],
    summary="Create or Update Support SLA Policy",
)
async def upsert_sla_policy_endpoint(
    dto: SlaPolicyUpsertDTO,
    actor: Annotated[
        User, Depends(require_platform_permission(PlatformPermission.SLA_MANAGE.value))
    ],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[PlatformSlaPolicyDTO]:
    row = await support_service.upsert_sla_policy(db, dto_data=dto.model_dump(), actor=actor)
    return StandardResponseEnvelope(data=PlatformSlaPolicyDTO.model_validate(row))


@ops_platform_router.get(
    "/support/sla-analytics",
    response_model=StandardResponseEnvelope[dict[str, Any]],
    summary="Support SLA & Workload Analytics",
)
async def get_sla_analytics_endpoint(
    _: Annotated[User, Depends(require_platform_permission(PlatformPermission.SUPPORT_READ.value))],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[dict[str, Any]]:
    data = await support_service.get_sla_analytics(db)
    return StandardResponseEnvelope(data=data)


# ── Backup Validation, Guarded Restore, DR Readiness, Configs & Release Diff ──


@ops_platform_router.post(
    "/backups/{backup_id}/validate",
    response_model=StandardResponseEnvelope[dict[str, Any]],
    summary="Validate Backup Checksum, Size & Artifact Existence",
)
async def validate_backup_endpoint(
    backup_id: uuid.UUID,
    actor: Annotated[
        User, Depends(require_platform_permission(PlatformPermission.BACKUPS_MANAGE.value))
    ],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[dict[str, Any]]:
    data = await ops_config_service.validate_backup_record(db, backup_id=backup_id, actor=actor)
    return StandardResponseEnvelope(data=data)


@ops_platform_router.post(
    "/dr/restore-requests",
    status_code=status.HTTP_201_CREATED,
    response_model=StandardResponseEnvelope[PlatformRestoreRecordDTO],
    summary="Submit Guarded Restore Readiness Request (Never Overwrites PROD Unverified)",
)
async def request_restore_endpoint(
    dto: RestoreRequestDTO,
    actor: Annotated[
        User, Depends(require_platform_permission(PlatformPermission.DR_MANAGE.value))
    ],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[PlatformRestoreRecordDTO]:
    row = await ops_config_service.request_restore_operation(
        db, dto_data=dto.model_dump(), actor=actor
    )
    return StandardResponseEnvelope(data=PlatformRestoreRecordDTO.model_validate(row))


@ops_platform_router.get(
    "/dr/readiness",
    response_model=StandardResponseEnvelope[dict[str, Any]],
    summary="Disaster Recovery Readiness, RPO/RTO Targets & Restore Ledger",
)
async def get_dr_readiness_endpoint(
    _: Annotated[User, Depends(require_platform_permission(PlatformPermission.DR_READ.value))],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[dict[str, Any]]:
    data = await ops_config_service.get_dr_readiness_summary(db)
    data["recent_restores"] = [
        PlatformRestoreRecordDTO.model_validate(r).model_dump(mode="json")
        for r in data["recent_restores"]
    ]
    return StandardResponseEnvelope(data=data)


@ops_platform_router.get(
    "/configs",
    response_model=StandardResponseEnvelope[list[PlatformOperationalConfigDTO]],
    summary="List Runtime Operational Configurations",
)
async def list_operational_configs_endpoint(
    _: Annotated[User, Depends(require_platform_permission(PlatformPermission.ENV_READ.value))],
    db: Annotated[AsyncSession, Depends(get_db_session)],
    environment_key: str | None = Query(default=None),
) -> StandardResponseEnvelope[list[PlatformOperationalConfigDTO]]:
    rows = await ops_config_service.list_operational_configs(db, environment_key=environment_key)
    return StandardResponseEnvelope(
        data=[PlatformOperationalConfigDTO.model_validate(r) for r in rows]
    )


@ops_platform_router.put(
    "/configs",
    response_model=StandardResponseEnvelope[PlatformOperationalConfigDTO],
    summary="Upsert Runtime Operational Configuration (Rejects Secrets)",
)
async def upsert_operational_config_endpoint(
    dto: OperationalConfigUpsertDTO,
    actor: Annotated[
        User, Depends(require_platform_permission(PlatformPermission.CONFIG_MANAGE.value))
    ],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[PlatformOperationalConfigDTO]:
    row = await ops_config_service.upsert_operational_config(
        db, dto_data=dto.model_dump(), actor=actor
    )
    return StandardResponseEnvelope(data=PlatformOperationalConfigDTO.model_validate(row))


@ops_platform_router.get(
    "/releases/compare",
    response_model=StandardResponseEnvelope[dict[str, Any]],
    summary="Compare Two Platform Releases (Modules, Migrations & Files)",
)
async def compare_releases_endpoint(
    base_release_id: uuid.UUID,
    target_release_id: uuid.UUID,
    _: Annotated[User, Depends(require_platform_permission(PlatformPermission.ENV_READ.value))],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[dict[str, Any]]:
    data = await ops_config_service.compare_releases(
        db, base_release_id=base_release_id, target_release_id=target_release_id
    )
    return StandardResponseEnvelope(data=data)
