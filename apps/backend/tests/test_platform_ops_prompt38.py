"""
Comprehensive Automated Tests for Prompt 38:
Enterprise Platform Administration, Support, Monitoring, Incidents, Security,
Audit, SLA, Backup/DR, Operational Configs & Public Status Page.
"""

from __future__ import annotations

import uuid
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

import pytest

from app.core.authorization import (
    Permission,
    PlatformAdminRole,
    PlatformPermission,
    platform_role_has_permission,
)
from app.core.exceptions import BasePlatformException, ValidationException
from app.core.tenancy import TenantContext, get_current_user
from app.modules.identity.models import User
from app.modules.identity.schemas import UserLoginDTO
from app.modules.identity.services import authenticate_user, build_token_pair
from app.modules.platform_ops import (
    incidents_service,
    monitoring_service,
    ops_config_service,
    support_service,
)
from app.modules.platform_ops.models import (
    AlertStatus,
    BackupStatus,
    IncidentCategory,
    IncidentSeverity,
    IncidentStatus,
    PlatformBackupRecord,
    PlatformIncident,
    PlatformMonitoringAlert,
    PlatformSupportTicket,
    RestoreStatus,
    SupportTicketStatus,
)
from app.modules.platform_ops.telemetry_collector import (
    record_apm_sample,
    record_job_event,
    record_log_entry,
    redact_sensitive_dict,
    redact_sensitive_text,
)
from tests.tenancy_helpers import (
    create_mock_db_session,
    create_mock_organization,
    create_mock_result,
    create_mock_user,
)


def test_enterprise_admin_rbac_roles_and_least_privilege() -> None:
    assert platform_role_has_permission(
        PlatformAdminRole.SECURITY_ADMIN.value, PlatformPermission.SECURITY_MANAGE.value
    )
    assert not platform_role_has_permission(
        PlatformAdminRole.SECURITY_ADMIN.value, PlatformPermission.DEPLOY_EXECUTE.value
    )
    assert platform_role_has_permission(
        PlatformAdminRole.BILLING_ADMIN.value, PlatformPermission.BILLING_ADMIN_READ.value
    )
    assert not platform_role_has_permission(
        PlatformAdminRole.BILLING_ADMIN.value, PlatformPermission.SECURITY_MANAGE.value
    )
    assert platform_role_has_permission(
        PlatformAdminRole.OPS_ADMIN.value, PlatformPermission.INCIDENTS_MANAGE.value
    )
    assert platform_role_has_permission(
        PlatformAdminRole.SUPPORT_ADMIN.value, PlatformPermission.SLA_MANAGE.value
    )
    assert not platform_role_has_permission(
        PlatformAdminRole.SUPPORT_ADMIN.value, PlatformPermission.DR_MANAGE.value
    )


def test_log_and_payload_secret_redaction() -> None:
    raw = "Authorization: Bearer super_secret_token_12345 postgres://user:pass@localhost:5432/db"
    redacted = redact_sensitive_text(raw)
    assert "super_secret_token_12345" not in redacted
    assert "pass@" not in redacted
    assert "[REDACTED]" in redacted

    payload = redact_sensitive_dict(
        {"api_key": "sk_live_1234567890abcdef", "password": "secret", "safe": "ok"}
    )
    assert payload["api_key"] == "[REDACTED]"
    assert payload["password"] == "[REDACTED]"
    assert payload["safe"] == "ok"


@pytest.mark.asyncio
async def test_session_revocation_blocks_existing_jwt() -> None:
    user = User(
        id=uuid.uuid4(),
        email="sec@socionai.example.com",
        password_hash="$argon2id$dummy",
        full_name="Sec Target",
        is_active=True,
        is_verified=True,
        token_version=1,
    )
    access_token, _, _ = build_token_pair(user)
    user.token_version = 2

    db = create_mock_db_session()
    db.execute.return_value = create_mock_result(scalar=user)
    req = SimpleNamespace(headers={"Authorization": f"Bearer {access_token}"}, cookies={})

    with pytest.raises(BasePlatformException) as exc:
        await get_current_user(req, db)
    assert exc.value.code == "SESSION_REVOKED"
    assert exc.value.status_code == 401


@pytest.mark.asyncio
async def test_account_lockout_blocks_login_when_locked() -> None:
    user = User(
        id=uuid.uuid4(),
        email="locked@socionai.example.com",
        password_hash="$argon2id$dummy",
        full_name="Locked User",
        is_active=True,
        is_verified=True,
        locked_until=datetime.now(timezone.utc) + timedelta(minutes=10),
    )
    db = create_mock_db_session()
    db.execute.return_value = create_mock_result(scalar=user)

    with pytest.raises(BasePlatformException) as exc:
        await authenticate_user(
            db, UserLoginDTO(email="locked@socionai.example.com", password="pw")
        )
    assert exc.value.code == "ACCOUNT_LOCKED"
    assert exc.value.status_code == 423


@pytest.mark.asyncio
async def test_service_discovery_and_infra_honesty() -> None:
    db = create_mock_db_session()
    db.execute.side_effect = [
        create_mock_result(scalar=None),  # interval config
        create_mock_result(scalar=None),
    ]
    with (
        patch.object(
            monitoring_service, "check_database_health", new=AsyncMock(return_value=(True, "ok"))
        ),
        patch.object(
            monitoring_service, "check_redis_health", new=AsyncMock(return_value=(False, "down"))
        ),
        patch.object(
            monitoring_service, "check_storage_health", new=AsyncMock(return_value=(False, "down"))
        ),
    ):
        res = await monitoring_service.discover_and_check_services(
            db, force_refresh=True, persist_history=False
        )
    by_key = {s["service_key"]: s for s in res["services"]}
    assert by_key["backend-api"]["status"] == "HEALTHY"
    assert by_key["postgresql"]["status"] == "HEALTHY"
    assert by_key["redis"]["status"] == "UNHEALTHY"
    assert by_key["nginx"]["status"] == "UNAVAILABLE"
    assert by_key["nginx"]["available"] is False

    infra = await monitoring_service.get_infrastructure_metrics(db)
    assert infra["cpu"]["available"] is False
    assert infra["memory"]["available"] is False


@pytest.mark.asyncio
async def test_apm_and_centralized_log_filtering_and_export() -> None:
    record_apm_sample(
        environment_key="DEV",
        application="backend",
        service_key="backend-api",
        endpoint="/api/v1/platform/status?token=secret",
        http_method="GET",
        status_code=200,
        duration_ms=42.5,
    )
    record_log_entry(
        environment_key="DEV",
        log_category="API",
        severity="ERROR",
        service_key="backend-api",
        correlation_id="corr-p38-1",
        message="Failure with token=my_secret_value",
    )
    db = create_mock_db_session()
    db.execute.return_value = create_mock_result(all_items=[])

    apm = await monitoring_service.query_apm_metrics(db, endpoint="/api/v1/platform/status")
    assert apm["request_volume"] >= 1
    assert all("?" not in s["endpoint"] for s in apm["recent_samples"])

    logs = await monitoring_service.query_operational_logs(db, correlation_id="corr-p38-1")
    assert len(logs["items"]) >= 1
    assert "my_secret_value" not in logs["items"][0]["message"]
    assert len(logs["error_groups"]) >= 1

    csv_text = monitoring_service.export_operational_logs_csv(
        [
            {
                "recorded_at": "2026-12-03",
                "environment_key": "DEV",
                "log_category": "API",
                "severity": "ERROR",
                "service_key": "api",
                "correlation_id": "1",
                "message": "=CMD()",
            }
        ]
    )
    assert "'=CMD()" in csv_text


@pytest.mark.asyncio
async def test_incident_lifecycle_and_deduplication() -> None:
    actor = create_mock_user(email="ops@socionai.example.com")
    actor.is_platform_admin = True
    actor.platform_role = PlatformAdminRole.OPS_ADMIN.value

    existing = PlatformIncident(
        id=uuid.uuid4(),
        incident_number="INC-AAA111",
        environment_key="DEV",
        title="DB Latency Spike",
        category=IncidentCategory.DATABASE_ISSUE.value,
        severity=IncidentSeverity.SEV2_HIGH.value,
        priority="HIGH",
        status=IncidentStatus.DETECTED.value,
        affected_services_json=["postgresql"],
        dedup_key="db-latency-dev",
        summary="High query latency",
        is_customer_visible=False,
        detected_at=datetime.now(timezone.utc),
    )

    db = create_mock_db_session()
    db.execute.return_value = create_mock_result(scalar=existing)
    inc, deduplicated = await incidents_service.create_incident(
        db,
        dto_data={
            "environment_key": "DEV",
            "title": "DB Latency Spike",
            "category": IncidentCategory.DATABASE_ISSUE.value,
            "severity": IncidentSeverity.SEV2_HIGH.value,
            "dedup_key": "db-latency-dev",
            "summary": "High query latency",
        },
        actor=actor,
    )
    assert deduplicated is True
    assert inc.id == existing.id

    # Invalid transition DETECTED -> CLOSED should fail
    db.execute.side_effect = [
        create_mock_result(scalar=existing),
        create_mock_result(all_items=[]),
    ]
    with pytest.raises(ValidationException):
        await incidents_service.update_incident(
            db,
            incident_id=existing.id,
            dto_data={"status": IncidentStatus.CLOSED.value},
            actor=actor,
        )

    # Valid transition DETECTED -> ACKNOWLEDGED
    db.execute.side_effect = [
        create_mock_result(scalar=existing),
        create_mock_result(all_items=[]),
    ]
    updated, updates = await incidents_service.update_incident(
        db,
        incident_id=existing.id,
        dto_data={"status": IncidentStatus.ACKNOWLEDGED.value, "comment": "Investigating"},
        actor=actor,
    )
    assert updated.status == IncidentStatus.ACKNOWLEDGED.value
    assert updated.acknowledged_at is not None
    assert len(updates) == 1


@pytest.mark.asyncio
async def test_alert_deduplication_prevents_notification_storm() -> None:
    existing_alert = PlatformMonitoringAlert(
        id=uuid.uuid4(),
        environment_key="DEV",
        category="QUEUE",
        severity="WARNING",
        title="Publishing queue backlog",
        details_json={"dedup_key": "queue-backlog"},
        status=AlertStatus.OPEN.value,
    )
    db = create_mock_db_session()
    db.execute.return_value = create_mock_result(scalar=existing_alert)
    alert, suppressed = await incidents_service.trigger_deduplicated_alert(
        db,
        environment_key="DEV",
        category="QUEUE",
        severity="WARNING",
        title="Publishing queue backlog",
        dedup_key="queue-backlog",
    )
    assert suppressed is True
    assert alert.id == existing_alert.id


@pytest.mark.asyncio
async def test_background_job_allowlist_retry_and_cancel() -> None:
    actor = create_mock_user(email="ops@socionai.example.com")
    actor.is_platform_admin = True
    record_job_event(
        task_id="task-unsafe-1",
        task_name="app.modules.arbitrary.dangerous_task",
        queue_name="default",
        status="FAILED",
    )
    db = create_mock_db_session()
    db.execute.return_value = create_mock_result(scalar=None)

    with pytest.raises(ValidationException):
        await monitoring_service.retry_or_cancel_job(
            db, task_id="task-unsafe-1", action="retry", reason="test", actor=actor
        )

    with patch.object(monitoring_service.celery_app.control, "revoke") as mock_revoke:
        res = await monitoring_service.retry_or_cancel_job(
            db, task_id="task-unsafe-1", action="cancel", reason="cancel stuck", actor=actor
        )
    assert res["action"] == "cancelled"
    mock_revoke.assert_called_once_with("task-unsafe-1", terminate=False)


@pytest.mark.asyncio
async def test_support_internal_note_isolation_and_sla_honesty() -> None:

    org = create_mock_organization()
    user = create_mock_user()
    tc = TenantContext(user=user, organization=org, role="OWNER")
    assert tc.has_permission(Permission.SUPPORT_MANAGE.value)

    ticket = PlatformSupportTicket(
        id=uuid.uuid4(),
        organization_id=org.id,
        ticket_number="TKT-112233",
        environment_key="DEV",
        subject="Webhook failure",
        category="TECHNICAL",
        priority="HIGH",
        status=SupportTicketStatus.OPEN.value,
        description="Cannot receive events",
        created_by_user_id=user.id,
        created_at=datetime.now(timezone.utc) - timedelta(hours=3),
    )

    db = create_mock_db_session()
    db.execute.side_effect = [
        create_mock_result(scalar=None),
        create_mock_result(scalar=ticket),
    ]
    # Non-admin customer cannot create internal note
    with pytest.raises(BasePlatformException) as exc:
        await support_service.add_ticket_comment(
            db,
            organization_id=org.id,
            ticket_id=ticket.id,
            author=user,
            author_role="OWNER",
            body="Secret admin note",
            is_internal=True,
            is_admin_actor=False,
        )
    assert exc.value.status_code == 403

    # Business hours SLA calculation returns None when timezone invalid (honest missing data)
    now = datetime.now(timezone.utc)
    assert (
        support_service.compute_business_elapsed_minutes(
            now - timedelta(hours=2),
            now,
            business_hours_only=True,
            start_hour=9,
            end_hour=18,
            tz_name="Invalid/Zone",
            holidays=[],
        )
        is None
    )
    # Valid non-business-hours SLA returns exact minutes
    assert (
        support_service.compute_business_elapsed_minutes(
            now - timedelta(minutes=45),
            now,
            business_hours_only=False,
            start_hour=9,
            end_hour=18,
            tz_name="UTC",
            holidays=[],
        )
        == 45.0
    )


@pytest.mark.asyncio
async def test_backup_validation_and_restore_safeguards() -> None:
    actor = create_mock_user(email="ops@socionai.example.com")
    actor.is_platform_admin = True

    bad_backup = PlatformBackupRecord(
        id=uuid.uuid4(),
        environment_key="PROD",
        backup_label="prod-snap",
        backup_type="MANUAL",
        storage_location="s3://prod-backups/snap.sql",
        file_size_bytes=0,
        checksum_sha256="not-a-sha256",
        status=BackupStatus.CREATED.value,
    )
    db = create_mock_db_session()
    db.execute.return_value = create_mock_result(scalar=bad_backup)
    val_res = await ops_config_service.validate_backup_record(
        db, backup_id=bad_backup.id, actor=actor
    )
    assert val_res["valid"] is False
    assert bad_backup.status == BackupStatus.CREATED.value

    # PROD restore without exact phrase fails
    with pytest.raises(ValidationException):
        await ops_config_service.request_restore_operation(
            db,
            dto_data={
                "environment_key": "PROD",
                "backup_id": bad_backup.id,
                "confirmation_phrase": "WRONG",
                "verification_notes": "Emergency test",
            },
            actor=actor,
        )

    # Verified PROD backup with phrase still records BLOCKED (never overwrites PROD automatically)
    good_backup = PlatformBackupRecord(
        id=uuid.uuid4(),
        environment_key="PROD",
        backup_label="prod-verified",
        backup_type="PRE_DEPLOY",
        storage_location="s3://prod-backups/good.sql",
        file_size_bytes=4096,
        checksum_sha256="a" * 64,
        status=BackupStatus.VERIFIED.value,
    )
    db.execute.return_value = create_mock_result(scalar=good_backup)
    restore_rec = await ops_config_service.request_restore_operation(
        db,
        dto_data={
            "environment_key": "PROD",
            "backup_id": good_backup.id,
            "confirmation_phrase": "RESTORE-PROD",
            "verification_notes": "Authorized DR drill request",
        },
        actor=actor,
    )
    assert restore_rec.status == RestoreStatus.BLOCKED.value
    assert restore_rec.confirmation_phrase_verified is True


@pytest.mark.asyncio
async def test_operational_config_rejects_secrets_and_status_page_sanitized() -> None:
    actor = create_mock_user(email="ops@socionai.example.com")
    actor.is_platform_admin = True
    db = create_mock_db_session()

    with pytest.raises(ValidationException):
        await ops_config_service.upsert_operational_config(
            db,
            dto_data={
                "config_key": "stripe_api_secret",
                "environment_key": "DEV",
                "category": "MONITORING",
                "value_json": {"key": "raw"},
            },
            actor=actor,
        )

    # Public status page excludes private security incidents
    pub_inc = PlatformIncident(
        id=uuid.uuid4(),
        incident_number="INC-PUB1",
        environment_key="DEV",
        title="API Slowdown",
        category=IncidentCategory.PERFORMANCE_DEGRADATION.value,
        severity=IncidentSeverity.SEV3_MEDIUM.value,
        priority="NORMAL",
        status=IncidentStatus.MITIGATING.value,
        affected_services_json=["backend-api"],
        summary="Internal details with DB IP 10.0.0.5",
        is_customer_visible=True,
        customer_summary="API latency elevated; mitigation underway.",
        detected_at=datetime.now(timezone.utc),
    )
    db.execute.side_effect = [
        # 4 customer-facing core services x (latest, total_cnt, healthy_cnt) = 12 queries
        *[
            create_mock_result(scalar=None),
            create_mock_result(scalar=0),
            create_mock_result(scalar=0),
        ]
        * 4,
        create_mock_result(scalars=[pub_inc]),  # public incidents
        create_mock_result(scalars=[]),  # maintenance
    ]
    status_page = await incidents_service.get_public_status_page(db)
    assert status_page["overall_status"] == "DEGRADED_PERFORMANCE"
    assert len(status_page["active_incidents"]) == 1
    assert "10.0.0.5" not in status_page["active_incidents"][0]["summary"]


@pytest.mark.asyncio
async def test_support_tickets_search_endpoint_pagination_and_sorting() -> None:
    from httpx import ASGITransport, AsyncClient

    from app.main import app
    from app.modules.tenancy.models import MemberRole
    from tests.tenancy_helpers import fastapi_dependency_overrides

    org = create_mock_organization()
    user = create_mock_user()
    db = create_mock_db_session()
    db.execute = AsyncMock(
        side_effect=[
            create_mock_result(scalar=0),  # total count
            create_mock_result(scalars=[]),  # rows
        ]
    )

    with fastapi_dependency_overrides(
        app, user=user, org=org, role=MemberRole.OWNER.value, mock_db=db
    ):
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            resp = await client.get(
                "/api/v1/support/tickets/search?page=2&page_size=10&sort_by=updated_at&sort_order=asc"
            )
            assert resp.status_code == 200, resp.text
            payload = resp.json()
            assert payload["data"] == []
            assert payload["meta"]["page"] == 2
            assert payload["meta"]["page_size"] == 10
            assert payload["meta"]["sort_by"] == "updated_at"
            assert payload["meta"]["sort_order"] == "asc"
