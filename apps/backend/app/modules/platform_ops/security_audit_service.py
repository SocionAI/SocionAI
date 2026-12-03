"""
Security Operations Center (SOC) & Consolidated Audit Governance Service for Prompt 38.
"""

from __future__ import annotations

import uuid
from datetime import datetime, timezone
from typing import Any

from sqlalchemy import desc, select, text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.exceptions import ResourceNotFoundException, ValidationException
from app.modules.identity.models import EmailDeliveryLog, User
from app.modules.integrations.models import (
    ConnectionLifecycleStatus,
    HealthCheckStatus,
    IntegrationConnection,
)
from app.modules.platform_ops.incidents_service import create_incident
from app.modules.platform_ops.models import (
    IncidentCategory,
    IncidentSeverity,
    PlatformOpsAuditLog,
    PlatformSecurityEvent,
)
from app.modules.platform_ops.telemetry_collector import redact_sensitive_dict
from app.modules.tenancy import services as tenancy_service
from app.modules.tenancy.models import OrganizationAuditLog


def _record_security_audit(
    db: AsyncSession,
    *,
    env_key: str,
    actor: User,
    action: str,
    resource_type: str,
    resource_id: str,
    details: dict[str, Any],
) -> None:
    db.add(
        PlatformOpsAuditLog(
            id=uuid.uuid4(),
            environment_key=env_key,
            actor_user_id=actor.id,
            actor_role=getattr(actor, "platform_role", None) or "SECURITY_ADMIN",
            action=action,
            resource_type=resource_type,
            resource_id=resource_id,
            details_json=redact_sensitive_dict(details),
        )
    )


async def record_security_event(
    db: AsyncSession,
    *,
    environment_key: str,
    event_type: str,
    severity: str = "MEDIUM",
    actor_user_id: uuid.UUID | None = None,
    target_user_id: uuid.UUID | None = None,
    organization_id: uuid.UUID | None = None,
    ip_address: str | None = None,
    user_agent: str | None = None,
    details_json: dict[str, Any] | None = None,
) -> PlatformSecurityEvent:
    row = PlatformSecurityEvent(
        id=uuid.uuid4(),
        environment_key=environment_key,
        event_type=event_type.upper(),
        severity=severity.upper(),
        actor_user_id=actor_user_id,
        target_user_id=target_user_id,
        organization_id=organization_id,
        ip_address=ip_address,
        user_agent=user_agent[:255] if user_agent else None,
        details_json=redact_sensitive_dict(details_json or {}),
        recorded_at=datetime.now(timezone.utc),
    )
    db.add(row)
    await db.flush()
    return row


async def list_security_events(
    db: AsyncSession,
    *,
    environment_key: str | None = None,
    severity: str | None = None,
    event_type: str | None = None,
    limit: int = 100,
) -> list[PlatformSecurityEvent]:
    stmt = (
        select(PlatformSecurityEvent).order_by(desc(PlatformSecurityEvent.recorded_at)).limit(limit)
    )
    if environment_key:
        stmt = stmt.where(PlatformSecurityEvent.environment_key == environment_key.upper())
    if severity:
        stmt = stmt.where(PlatformSecurityEvent.severity == severity.upper())
    if event_type:
        stmt = stmt.where(PlatformSecurityEvent.event_type == event_type.upper())
    return list((await db.execute(stmt)).scalars().all())


async def create_incident_from_security_event(
    db: AsyncSession, *, event_id: uuid.UUID, actor: User
) -> dict[str, Any]:
    event = (
        await db.execute(select(PlatformSecurityEvent).where(PlatformSecurityEvent.id == event_id))
    ).scalar_one_or_none()
    if event is None:
        raise ResourceNotFoundException("PlatformSecurityEvent", str(event_id))

    sev_map = {
        "CRITICAL": IncidentSeverity.SEV1_CRITICAL.value,
        "HIGH": IncidentSeverity.SEV2_HIGH.value,
        "MEDIUM": IncidentSeverity.SEV3_MEDIUM.value,
        "LOW": IncidentSeverity.SEV4_LOW.value,
    }
    inc, deduplicated = await create_incident(
        db,
        dto_data={
            "environment_key": event.environment_key,
            "title": f"Security Incident: {event.event_type}",
            "category": IncidentCategory.SECURITY_INCIDENT.value,
            "severity": sev_map.get(event.severity, IncidentSeverity.SEV2_HIGH.value),
            "priority": "URGENT" if event.severity in ("HIGH", "CRITICAL") else "HIGH",
            "affected_services": ["identity", "api-gateway"],
            "dedup_key": f"sec:{event.id}",
            "summary": f"Escalated from security event {event.event_type} ({event.severity}).",
            "is_customer_visible": False,
        },
        actor=actor,
    )
    event.related_incident_id = inc.id
    await db.flush()
    return {
        "incident_id": str(inc.id),
        "incident_number": inc.incident_number,
        "deduplicated": deduplicated,
    }


async def revoke_user_sessions(
    db: AsyncSession, *, target_user_id: uuid.UUID, reason: str, actor: User
) -> dict[str, Any]:
    user = (
        await db.execute(select(User).where(User.id == target_user_id, User.is_deleted.is_(False)))
    ).scalar_one_or_none()
    if user is None:
        raise ResourceNotFoundException("User", str(target_user_id))
    user.token_version = int(getattr(user, "token_version", 1) or 1) + 1
    env_key = get_settings().normalized_env_tier
    await record_security_event(
        db,
        environment_key=env_key,
        event_type="SESSIONS_REVOKED",
        severity="HIGH",
        actor_user_id=actor.id,
        target_user_id=user.id,
        details_json={"reason": reason, "new_token_version": user.token_version},
    )
    _record_security_audit(
        db,
        env_key=env_key,
        actor=actor,
        action="platform.security.sessions_revoked",
        resource_type="User",
        resource_id=str(user.id),
        details={"reason": reason, "new_token_version": user.token_version},
    )
    await db.flush()
    return {"user_id": str(user.id), "token_version": user.token_version}


async def set_user_account_status(
    db: AsyncSession,
    *,
    target_user_id: uuid.UUID,
    is_active: bool,
    reason: str,
    actor: User,
) -> dict[str, Any]:
    if target_user_id == actor.id and not is_active:
        raise ValidationException("Administrators cannot disable their own account.")
    user = (
        await db.execute(select(User).where(User.id == target_user_id, User.is_deleted.is_(False)))
    ).scalar_one_or_none()
    if user is None:
        raise ResourceNotFoundException("User", str(target_user_id))
    user.is_active = is_active
    if not is_active:
        user.token_version = int(getattr(user, "token_version", 1) or 1) + 1
    env_key = get_settings().normalized_env_tier
    await record_security_event(
        db,
        environment_key=env_key,
        event_type="ACCOUNT_DISABLED" if not is_active else "ACCOUNT_ENABLED",
        severity="HIGH" if not is_active else "MEDIUM",
        actor_user_id=actor.id,
        target_user_id=user.id,
        details_json={"reason": reason, "is_active": is_active},
    )
    _record_security_audit(
        db,
        env_key=env_key,
        actor=actor,
        action="platform.security.account_status_changed",
        resource_type="User",
        resource_id=str(user.id),
        details={"is_active": is_active, "reason": reason},
    )
    await db.flush()
    return {"user_id": str(user.id), "is_active": user.is_active}


async def force_user_password_reset(
    db: AsyncSession, *, target_user_id: uuid.UUID, reason: str, actor: User
) -> dict[str, Any]:
    user = (
        await db.execute(select(User).where(User.id == target_user_id, User.is_deleted.is_(False)))
    ).scalar_one_or_none()
    if user is None:
        raise ResourceNotFoundException("User", str(target_user_id))
    user.force_password_reset = True
    user.token_version = int(getattr(user, "token_version", 1) or 1) + 1
    env_key = get_settings().normalized_env_tier
    await record_security_event(
        db,
        environment_key=env_key,
        event_type="FORCE_PASSWORD_RESET",
        severity="HIGH",
        actor_user_id=actor.id,
        target_user_id=user.id,
        details_json={"reason": reason},
    )
    _record_security_audit(
        db,
        env_key=env_key,
        actor=actor,
        action="platform.security.force_password_reset",
        resource_type="User",
        resource_id=str(user.id),
        details={"reason": reason},
    )
    await db.flush()
    return {"user_id": str(user.id), "force_password_reset": True}


async def revoke_integration_connection_admin(
    db: AsyncSession,
    *,
    organization_id: uuid.UUID,
    connection_id: uuid.UUID,
    reason: str,
    actor: User,
) -> dict[str, Any]:
    await db.execute(
        text("SELECT set_config('app.current_organization_id', :org_id, true);"),
        {"org_id": str(organization_id)},
    )
    conn = (
        await db.execute(
            select(IntegrationConnection).where(
                IntegrationConnection.id == connection_id,
                IntegrationConnection.organization_id == organization_id,
                IntegrationConnection.is_deleted.is_(False),
            )
        )
    ).scalar_one_or_none()
    if conn is None:
        raise ResourceNotFoundException("IntegrationConnection", str(connection_id))

    conn.status = ConnectionLifecycleStatus.DISCONNECTED.value
    conn.health_status = HealthCheckStatus.UNKNOWN.value
    conn.disconnected_at = datetime.now(timezone.utc)
    conn.next_sync_at = None

    env_key = get_settings().normalized_env_tier
    await record_security_event(
        db,
        environment_key=env_key,
        event_type="INTEGRATION_CONNECTION_REVOKED",
        severity="HIGH",
        actor_user_id=actor.id,
        organization_id=organization_id,
        details_json={"connection_id": str(connection_id), "reason": reason},
    )
    _record_security_audit(
        db,
        env_key=env_key,
        actor=actor,
        action="platform.security.integration_revoked",
        resource_type="IntegrationConnection",
        resource_id=str(connection_id),
        details={"organization_id": str(organization_id), "reason": reason},
    )
    await db.flush()
    return {"connection_id": str(conn.id), "status": conn.status}


async def query_consolidated_audit_logs(
    db: AsyncSession,
    *,
    environment_key: str | None = None,
    action: str | None = None,
    resource_type: str | None = None,
    organization_id: uuid.UUID | None = None,
    search: str | None = None,
    limit: int = 100,
) -> list[dict[str, Any]]:
    """Read-only consolidated audit view across platform ops, orgs, and email delivery logs."""
    records: list[dict[str, Any]] = []

    ops_stmt = (
        select(PlatformOpsAuditLog).order_by(desc(PlatformOpsAuditLog.created_at)).limit(limit)
    )
    if environment_key:
        ops_stmt = ops_stmt.where(PlatformOpsAuditLog.environment_key == environment_key.upper())
    if action:
        ops_stmt = ops_stmt.where(PlatformOpsAuditLog.action.ilike(f"%{action}%"))
    if resource_type:
        ops_stmt = ops_stmt.where(PlatformOpsAuditLog.resource_type.ilike(f"%{resource_type}%"))

    for row in (await db.execute(ops_stmt)).scalars().all():
        records.append(
            {
                "id": str(row.id),
                "source": "platform_ops",
                "environment_key": row.environment_key,
                "organization_id": None,
                "actor_user_id": str(row.actor_user_id) if row.actor_user_id else None,
                "actor_role": row.actor_role,
                "action": row.action,
                "resource_type": row.resource_type,
                "resource_id": row.resource_id,
                "details": redact_sensitive_dict(row.details_json),
                "created_at": row.created_at.isoformat(),
            }
        )

    # Organization audit logs (RLS-safe)
    if organization_id is not None:
        orgs_to_scan = [organization_id]
    else:
        orgs_to_scan = [o.id for o in await tenancy_service.list_all_organizations(db)][:10]

    for oid in orgs_to_scan:
        await db.execute(
            text("SELECT set_config('app.current_organization_id', :org_id, true);"),
            {"org_id": str(oid)},
        )
        org_stmt = (
            select(OrganizationAuditLog)
            .where(OrganizationAuditLog.organization_id == oid)
            .order_by(desc(OrganizationAuditLog.created_at))
            .limit(20)
        )
        for row in (await db.execute(org_stmt)).scalars().all():
            if action and action.lower() not in row.action.lower():
                continue
            if resource_type and resource_type.lower() not in row.resource_type.lower():
                continue
            records.append(
                {
                    "id": str(row.id),
                    "source": "organization",
                    "environment_key": get_settings().normalized_env_tier,
                    "organization_id": str(row.organization_id),
                    "actor_user_id": str(row.actor_user_id) if row.actor_user_id else None,
                    "actor_role": None,
                    "action": row.action,
                    "resource_type": row.resource_type,
                    "resource_id": row.resource_id,
                    "details": redact_sensitive_dict(row.payload or {}),
                    "created_at": row.created_at.isoformat(),
                }
            )

    # Email audit logs (non-OTP metadata)
    email_rows = (
        (
            await db.execute(
                select(EmailDeliveryLog).order_by(desc(EmailDeliveryLog.created_at)).limit(25)
            )
        )
        .scalars()
        .all()
    )
    for er in email_rows:
        act = f"email.{er.status.lower()}"
        if action and action.lower() not in act.lower():
            continue
        if resource_type and resource_type.lower() != "emaildeliverylog":
            continue
        records.append(
            {
                "id": str(er.id),
                "source": "email_delivery",
                "environment_key": get_settings().normalized_env_tier,
                "organization_id": str(er.organization_id) if er.organization_id else None,
                "actor_user_id": str(er.user_id) if er.user_id else None,
                "actor_role": None,
                "action": act,
                "resource_type": "EmailDeliveryLog",
                "resource_id": str(er.id),
                "details": {
                    "category": er.category,
                    "template": er.template_key,
                    "status": er.status,
                },
                "created_at": er.created_at.isoformat(),
            }
        )

    if search:
        s = search.strip().lower()
        records = [
            r
            for r in records
            if s in r["action"].lower()
            or s in r["resource_type"].lower()
            or s in str(r["resource_id"] or "").lower()
        ]

    records.sort(key=lambda x: x["created_at"], reverse=True)
    return records[:limit]
