"""
Incident Management, Alert Rules, Storm-Safe Alert Notifications,
Maintenance Announcements & Customer-Safe Status Page Service for Prompt 38.
"""

from __future__ import annotations

import secrets
import uuid
from datetime import datetime, timedelta, timezone
from typing import Any

from sqlalchemy import desc, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.common.email import EmailSendRequest, EmailService
from app.core.config import get_settings
from app.core.exceptions import ResourceNotFoundException, ValidationException
from app.modules.identity.models import User
from app.modules.platform_ops.models import (
    AlertStatus,
    IncidentStatus,
    MaintenanceStatus,
    PlatformAlertNotification,
    PlatformAlertRule,
    PlatformIncident,
    PlatformIncidentUpdate,
    PlatformMaintenanceAnnouncement,
    PlatformMonitoringAlert,
    PlatformOpsAuditLog,
    PlatformServiceHealthHistory,
)

_VALID_INCIDENT_TRANSITIONS: dict[str, set[str]] = {
    IncidentStatus.DETECTED.value: {
        IncidentStatus.ACKNOWLEDGED.value,
        IncidentStatus.INVESTIGATING.value,
        IncidentStatus.MITIGATING.value,
        IncidentStatus.RESOLVED.value,
    },
    IncidentStatus.ACKNOWLEDGED.value: {
        IncidentStatus.INVESTIGATING.value,
        IncidentStatus.IDENTIFIED.value,
        IncidentStatus.MITIGATING.value,
        IncidentStatus.RESOLVED.value,
    },
    IncidentStatus.INVESTIGATING.value: {
        IncidentStatus.IDENTIFIED.value,
        IncidentStatus.MITIGATING.value,
        IncidentStatus.RESOLVED.value,
    },
    IncidentStatus.IDENTIFIED.value: {
        IncidentStatus.MITIGATING.value,
        IncidentStatus.RESOLVED.value,
    },
    IncidentStatus.MITIGATING.value: {
        IncidentStatus.RESOLVED.value,
    },
    IncidentStatus.RESOLVED.value: {
        IncidentStatus.CLOSED.value,
        IncidentStatus.INVESTIGATING.value,
    },
    IncidentStatus.CLOSED.value: set(),
}


def _audit(
    db: AsyncSession,
    *,
    env_key: str,
    actor: User | None,
    action: str,
    resource_type: str,
    resource_id: str,
    details: dict[str, Any] | None = None,
) -> None:
    db.add(
        PlatformOpsAuditLog(
            id=uuid.uuid4(),
            environment_key=env_key,
            actor_user_id=actor.id if actor else None,
            actor_role=getattr(actor, "platform_role", None) if actor else "SYSTEM",
            action=action,
            resource_type=resource_type,
            resource_id=resource_id,
            details_json=details or {},
        )
    )


async def create_incident(
    db: AsyncSession, *, dto_data: dict[str, Any], actor: User | None
) -> tuple[PlatformIncident, bool]:
    """Creates an incident or returns an existing open incident matching dedup_key."""
    dedup_key = dto_data.get("dedup_key")
    env_key = dto_data.get("environment_key", "DEV")
    if dedup_key:
        existing = (
            await db.execute(
                select(PlatformIncident)
                .where(
                    PlatformIncident.dedup_key == dedup_key,
                    PlatformIncident.environment_key == env_key,
                    PlatformIncident.is_deleted.is_(False),
                    PlatformIncident.status.notin_(
                        [IncidentStatus.RESOLVED.value, IncidentStatus.CLOSED.value]
                    ),
                )
                .limit(1)
            )
        ).scalar_one_or_none()
        if existing is not None:
            return existing, True

    now = datetime.now(timezone.utc)
    incident = PlatformIncident(
        id=uuid.uuid4(),
        incident_number=f"INC-{secrets.token_hex(3).upper()}",
        environment_key=env_key,
        title=dto_data["title"].strip(),
        category=dto_data["category"],
        severity=dto_data["severity"],
        priority=dto_data.get("priority", "NORMAL"),
        status=IncidentStatus.DETECTED.value,
        affected_services_json=dto_data.get("affected_services", []),
        dedup_key=dedup_key,
        owner_user_id=actor.id if actor else None,
        assigned_to_user_id=dto_data.get("assigned_to_user_id"),
        source_alert_id=dto_data.get("source_alert_id"),
        summary=dto_data["summary"].strip(),
        is_customer_visible=bool(dto_data.get("is_customer_visible", False)),
        customer_summary=dto_data.get("customer_summary"),
        detected_at=now,
    )
    db.add(incident)
    db.add(
        PlatformIncidentUpdate(
            id=uuid.uuid4(),
            incident_id=incident.id,
            actor_user_id=actor.id if actor else None,
            update_type="STATUS_CHANGE",
            status_snapshot=IncidentStatus.DETECTED.value,
            body=f"Incident detected: {incident.title}",
            is_internal=True,
        )
    )
    _audit(
        db,
        env_key=env_key,
        actor=actor,
        action="platform.incident.created",
        resource_type="PlatformIncident",
        resource_id=str(incident.id),
        details={"incident_number": incident.incident_number, "severity": incident.severity},
    )
    await db.flush()
    return incident, False


async def list_incidents(
    db: AsyncSession,
    *,
    environment_key: str | None = None,
    status: str | None = None,
    severity: str | None = None,
    limit: int = 50,
) -> list[PlatformIncident]:
    stmt = (
        select(PlatformIncident)
        .where(PlatformIncident.is_deleted.is_(False))
        .order_by(desc(PlatformIncident.detected_at))
        .limit(limit)
    )
    if environment_key:
        stmt = stmt.where(PlatformIncident.environment_key == environment_key.upper())
    if status:
        stmt = stmt.where(PlatformIncident.status == status.upper())
    if severity:
        stmt = stmt.where(PlatformIncident.severity == severity.upper())
    return list((await db.execute(stmt)).scalars().all())


async def get_incident_detail(
    db: AsyncSession, *, incident_id: uuid.UUID
) -> tuple[PlatformIncident, list[PlatformIncidentUpdate]]:
    incident = (
        await db.execute(
            select(PlatformIncident).where(
                PlatformIncident.id == incident_id, PlatformIncident.is_deleted.is_(False)
            )
        )
    ).scalar_one_or_none()
    if incident is None:
        raise ResourceNotFoundException("PlatformIncident", str(incident_id))
    updates = list(
        (
            await db.execute(
                select(PlatformIncidentUpdate)
                .where(PlatformIncidentUpdate.incident_id == incident.id)
                .order_by(PlatformIncidentUpdate.created_at.asc())
            )
        )
        .scalars()
        .all()
    )
    return incident, updates


async def update_incident(
    db: AsyncSession, *, incident_id: uuid.UUID, dto_data: dict[str, Any], actor: User
) -> tuple[PlatformIncident, list[PlatformIncidentUpdate]]:
    incident, updates = await get_incident_detail(db, incident_id=incident_id)
    now = datetime.now(timezone.utc)
    new_status = dto_data.get("status")
    if new_status and new_status != incident.status:
        allowed = _VALID_INCIDENT_TRANSITIONS.get(incident.status, set())
        if new_status not in allowed:
            raise ValidationException(
                f"Invalid incident status transition {incident.status} -> {new_status}."
            )
        incident.status = new_status
        if new_status == IncidentStatus.ACKNOWLEDGED.value and incident.acknowledged_at is None:
            incident.acknowledged_at = now
        elif new_status == IncidentStatus.RESOLVED.value:
            incident.resolved_at = now
        elif new_status == IncidentStatus.CLOSED.value:
            incident.closed_at = now

    for field in (
        "severity",
        "priority",
        "assigned_to_user_id",
        "root_cause_analysis",
        "resolution_notes",
        "post_incident_report",
        "is_customer_visible",
        "customer_summary",
    ):
        if field in dto_data and dto_data[field] is not None:
            setattr(incident, field, dto_data[field])

    comment_body = dto_data.get("comment")
    if comment_body or new_status:
        upd = PlatformIncidentUpdate(
            id=uuid.uuid4(),
            incident_id=incident.id,
            actor_user_id=actor.id,
            update_type="STATUS_CHANGE" if new_status else "COMMENT",
            status_snapshot=incident.status,
            body=comment_body or f"Status transitioned to {incident.status}",
            is_internal=bool(dto_data.get("is_internal_comment", True)),
        )
        db.add(upd)
        updates.append(upd)

    _audit(
        db,
        env_key=incident.environment_key,
        actor=actor,
        action="platform.incident.updated",
        resource_type="PlatformIncident",
        resource_id=str(incident.id),
        details={"status": incident.status},
    )
    await db.flush()
    return incident, updates


async def upsert_alert_rule(
    db: AsyncSession, *, dto_data: dict[str, Any], actor: User
) -> PlatformAlertRule:
    rule = (
        await db.execute(
            select(PlatformAlertRule).where(
                PlatformAlertRule.rule_key == dto_data["rule_key"],
                PlatformAlertRule.environment_key == dto_data["environment_key"],
            )
        )
    ).scalar_one_or_none()
    if rule is None:
        rule = PlatformAlertRule(
            id=uuid.uuid4(),
            environment_key=dto_data["environment_key"],
            rule_key=dto_data["rule_key"],
            name=dto_data["name"],
            category=dto_data["category"],
            condition_type=dto_data["condition_type"],
            threshold_value=dto_data["threshold_value"],
            window_seconds=dto_data["window_seconds"],
            severity=dto_data["severity"],
            cooldown_seconds=dto_data["cooldown_seconds"],
            channels_json=dto_data["channels_json"],
            escalation_minutes=dto_data["escalation_minutes"],
            is_enabled=dto_data["is_enabled"],
            updated_by_user_id=actor.id,
        )
        db.add(rule)
    else:
        for k in (
            "name",
            "category",
            "condition_type",
            "threshold_value",
            "window_seconds",
            "severity",
            "cooldown_seconds",
            "channels_json",
            "escalation_minutes",
            "is_enabled",
        ):
            setattr(rule, k, dto_data[k])
        rule.updated_by_user_id = actor.id

    _audit(
        db,
        env_key=rule.environment_key,
        actor=actor,
        action="platform.alert_rule.upserted",
        resource_type="PlatformAlertRule",
        resource_id=rule.rule_key,
        details={"is_enabled": rule.is_enabled, "threshold": rule.threshold_value},
    )
    await db.flush()
    return rule


async def list_alert_rules(
    db: AsyncSession, *, environment_key: str | None = None
) -> list[PlatformAlertRule]:
    stmt = select(PlatformAlertRule).order_by(PlatformAlertRule.rule_key.asc())
    if environment_key:
        stmt = stmt.where(PlatformAlertRule.environment_key == environment_key.upper())
    return list((await db.execute(stmt)).scalars().all())


async def trigger_deduplicated_alert(
    db: AsyncSession,
    *,
    environment_key: str,
    category: str,
    severity: str,
    title: str,
    dedup_key: str,
    cooldown_seconds: int = 900,
    details: dict[str, Any] | None = None,
    notify_email: str | None = None,
) -> tuple[PlatformMonitoringAlert, bool]:
    """Creates an alert with storm suppression within cooldown_seconds."""
    now = datetime.now(timezone.utc)
    cutoff = now - timedelta(seconds=cooldown_seconds)
    recent = (
        await db.execute(
            select(PlatformMonitoringAlert)
            .where(
                PlatformMonitoringAlert.environment_key == environment_key,
                PlatformMonitoringAlert.category == category.upper(),
                PlatformMonitoringAlert.title == title,
                PlatformMonitoringAlert.status != AlertStatus.RESOLVED.value,
                PlatformMonitoringAlert.created_at >= cutoff,
            )
            .limit(1)
        )
    ).scalar_one_or_none()
    if recent is not None:
        return recent, True

    alert = PlatformMonitoringAlert(
        id=uuid.uuid4(),
        environment_key=environment_key,
        category=category.upper(),
        severity=severity.upper(),
        title=title,
        details_json={**(details or {}), "dedup_key": dedup_key},
        status=AlertStatus.OPEN.value,
    )
    db.add(alert)
    await db.flush()

    db.add(
        PlatformAlertNotification(
            id=uuid.uuid4(),
            alert_id=alert.id,
            channel="IN_APP",
            recipient="platform_ops_admins",
            status="SENT",
            sent_at=now,
        )
    )
    if notify_email:
        email_res = await EmailService.send(
            db,
            EmailSendRequest(
                to_emails=[notify_email],
                subject=f"[{severity.upper()}] SocionAI Alert: {title}",
                text_body=f"Environment: {environment_key}\nCategory: {category}\nTitle: {title}",
                category="ALERT",
                template_key="platform_alert",
            ),
        )
        db.add(
            PlatformAlertNotification(
                id=uuid.uuid4(),
                alert_id=alert.id,
                channel="EMAIL",
                recipient=notify_email,
                status=email_res.status,
                error_message=email_res.error_message,
                sent_at=now,
            )
        )
    await db.flush()
    return alert, False


async def list_alert_notifications(
    db: AsyncSession, *, limit: int = 100
) -> list[PlatformAlertNotification]:
    return list(
        (
            await db.execute(
                select(PlatformAlertNotification)
                .order_by(desc(PlatformAlertNotification.sent_at))
                .limit(limit)
            )
        )
        .scalars()
        .all()
    )


async def create_maintenance_announcement(
    db: AsyncSession, *, dto_data: dict[str, Any], actor: User
) -> PlatformMaintenanceAnnouncement:
    if dto_data["scheduled_end_at"] <= dto_data["scheduled_start_at"]:
        raise ValidationException("Maintenance scheduled_end_at must be after scheduled_start_at.")
    row = PlatformMaintenanceAnnouncement(
        id=uuid.uuid4(),
        environment_key=dto_data["environment_key"],
        title=dto_data["title"].strip(),
        message=dto_data["message"].strip(),
        status=dto_data.get("status", MaintenanceStatus.SCHEDULED.value),
        affected_services_json=dto_data.get("affected_services", []),
        scheduled_start_at=dto_data["scheduled_start_at"],
        scheduled_end_at=dto_data["scheduled_end_at"],
        is_public=bool(dto_data.get("is_public", True)),
        created_by_user_id=actor.id,
    )
    db.add(row)
    _audit(
        db,
        env_key=row.environment_key,
        actor=actor,
        action="platform.maintenance.created",
        resource_type="PlatformMaintenanceAnnouncement",
        resource_id=str(row.id),
        details={"title": row.title},
    )
    await db.flush()
    return row


async def list_maintenance_announcements(
    db: AsyncSession, *, public_only: bool = False, limit: int = 50
) -> list[PlatformMaintenanceAnnouncement]:
    stmt = (
        select(PlatformMaintenanceAnnouncement)
        .order_by(desc(PlatformMaintenanceAnnouncement.scheduled_start_at))
        .limit(limit)
    )
    if public_only:
        stmt = stmt.where(PlatformMaintenanceAnnouncement.is_public.is_(True))
    return list((await db.execute(stmt)).scalars().all())


async def get_public_status_page(db: AsyncSession) -> dict[str, Any]:
    """Customer-safe system status page omitting internal infra, PII, and security investigations."""
    settings = get_settings()
    env_key = settings.normalized_env_tier

    # Latest known availability per core customer-facing service (excludes internal Admin/Partner services)
    core_services = (
        ("backend-api", "API Gateway"),
        ("web-customer", "Customer Portal"),
        ("email-service", "Email & Notifications"),
        ("celery-worker", "Publishing & Automation Workers"),
    )
    service_statuses: list[dict[str, Any]] = []
    for key, label in core_services:
        latest = (
            await db.execute(
                select(PlatformServiceHealthHistory)
                .where(
                    PlatformServiceHealthHistory.service_key == key,
                    PlatformServiceHealthHistory.environment_key == env_key,
                )
                .order_by(desc(PlatformServiceHealthHistory.checked_at))
                .limit(1)
            )
        ).scalar_one_or_none()
        total_cnt = int(
            (
                await db.execute(
                    select(func.count(PlatformServiceHealthHistory.id)).where(
                        PlatformServiceHealthHistory.service_key == key,
                        PlatformServiceHealthHistory.environment_key == env_key,
                    )
                )
            ).scalar()
            or 0
        )
        healthy_cnt = int(
            (
                await db.execute(
                    select(func.count(PlatformServiceHealthHistory.id)).where(
                        PlatformServiceHealthHistory.service_key == key,
                        PlatformServiceHealthHistory.environment_key == env_key,
                        PlatformServiceHealthHistory.status == "HEALTHY",
                    )
                )
            ).scalar()
            or 0
        )
        service_statuses.append(
            {
                "service_key": key,
                "display_name": label,
                "status": latest.status if latest else "PENDING",
                "last_checked_at": latest.checked_at.isoformat() if latest else None,
                "historical_availability_pct": round((healthy_cnt / total_cnt) * 100, 2)
                if total_cnt
                else None,
            }
        )

    public_incidents = list(
        (
            await db.execute(
                select(PlatformIncident)
                .where(
                    PlatformIncident.is_deleted.is_(False),
                    PlatformIncident.is_customer_visible.is_(True),
                )
                .order_by(desc(PlatformIncident.detected_at))
                .limit(20)
            )
        )
        .scalars()
        .all()
    )
    active_incidents = [
        {
            "incident_number": inc.incident_number,
            "title": inc.title,
            "status": inc.status,
            "severity": inc.severity,
            "affected_services": inc.affected_services_json,
            "summary": inc.customer_summary or inc.summary,
            "detected_at": inc.detected_at.isoformat(),
        }
        for inc in public_incidents
        if inc.status not in (IncidentStatus.RESOLVED.value, IncidentStatus.CLOSED.value)
    ]
    resolved_incidents = [
        {
            "incident_number": inc.incident_number,
            "title": inc.title,
            "status": inc.status,
            "affected_services": inc.affected_services_json,
            "summary": inc.customer_summary or inc.summary,
            "resolved_at": inc.resolved_at.isoformat() if inc.resolved_at else None,
        }
        for inc in public_incidents
        if inc.status in (IncidentStatus.RESOLVED.value, IncidentStatus.CLOSED.value)
    ]

    maintenances = await list_maintenance_announcements(db, public_only=True, limit=10)
    service_statuses_only = [s["status"] for s in service_statuses]
    if any(i["severity"] == "SEV1_CRITICAL" for i in active_incidents) or any(
        st in ("OUTAGE", "DOWN") for st in service_statuses_only
    ):
        overall = "MAJOR_OUTAGE"
    elif active_incidents or any(st in ("DEGRADED", "UNHEALTHY") for st in service_statuses_only):
        overall = "DEGRADED_PERFORMANCE"
    elif any(m.status == MaintenanceStatus.IN_PROGRESS.value for m in maintenances) or any(
        st == "MAINTENANCE" for st in service_statuses_only
    ):
        overall = "MAINTENANCE"
    elif all(s["last_checked_at"] is None for s in service_statuses):
        overall = "PENDING"
    else:
        overall = "OPERATIONAL"

    return {
        "overall_status": overall,
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "services": service_statuses,
        "active_incidents": active_incidents,
        "resolved_incidents": resolved_incidents,
        "scheduled_maintenance": [
            {
                "id": str(m.id),
                "title": m.title,
                "message": m.message,
                "status": m.status,
                "affected_services": m.affected_services_json,
                "scheduled_start_at": m.scheduled_start_at.isoformat(),
                "scheduled_end_at": m.scheduled_end_at.isoformat(),
            }
            for m in maintenances
        ],
    }
