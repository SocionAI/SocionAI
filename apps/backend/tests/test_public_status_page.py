"""
Phase 6 regression tests for the Customer-Safe Public Status Page API.
"""

from datetime import datetime, timezone
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest

from app.modules.platform_ops import incidents_service, monitoring_service
from app.modules.platform_ops.models import (
    IncidentCategory,
    IncidentSeverity,
    IncidentStatus,
    MaintenanceStatus,
)
from tests.tenancy_helpers import create_mock_db_session, create_mock_result


def _make_health_row(status: str = "HEALTHY") -> SimpleNamespace:
    return SimpleNamespace(status=status, checked_at=datetime.now(timezone.utc))


@pytest.mark.asyncio
async def test_public_status_excludes_admin_and_partner_and_renames_customer_portal() -> None:
    db = create_mock_db_session()
    db.execute.side_effect = [
        *[
            create_mock_result(scalar=None),
            create_mock_result(scalar=0),
            create_mock_result(scalar=0),
        ]
        * 4,
        create_mock_result(scalars=[]),  # public incidents
        create_mock_result(scalars=[]),  # public maintenance
    ]

    result = await incidents_service.get_public_status_page(db)
    keys = [s["service_key"] for s in result["services"]]
    names = [s["display_name"] for s in result["services"]]

    assert "web-admin" not in keys
    assert "Admin Control Center" not in names
    assert "partner-portal" not in keys
    assert "Customer & Agency Portal" not in names
    assert "Customer Portal" in names
    assert keys == ["backend-api", "web-customer", "email-service", "celery-worker"]

    # When no services have ever been checked, overall status MUST be PENDING (never OPERATIONAL)
    assert result["overall_status"] == "PENDING"
    for svc in result["services"]:
        assert svc["status"] == "PENDING"
        assert svc["last_checked_at"] is None
        assert svc["historical_availability_pct"] is None


@pytest.mark.asyncio
async def test_public_status_operational_when_services_healthy() -> None:
    db = create_mock_db_session()
    db.execute.side_effect = [
        *[
            create_mock_result(scalar=_make_health_row("HEALTHY")),
            create_mock_result(scalar=10),
            create_mock_result(scalar=10),
        ]
        * 4,
        create_mock_result(scalars=[]),
        create_mock_result(scalars=[]),
    ]

    result = await incidents_service.get_public_status_page(db)
    assert result["overall_status"] == "OPERATIONAL"
    assert all(s["status"] == "HEALTHY" for s in result["services"])
    assert all(s["historical_availability_pct"] == 100.0 for s in result["services"])


@pytest.mark.asyncio
async def test_public_status_degraded_from_service_check() -> None:
    db = create_mock_db_session()
    db.execute.side_effect = [
        create_mock_result(scalar=_make_health_row("DEGRADED")),
        create_mock_result(scalar=10),
        create_mock_result(scalar=8),
        *[
            create_mock_result(scalar=_make_health_row("HEALTHY")),
            create_mock_result(scalar=10),
            create_mock_result(scalar=10),
        ]
        * 3,
        create_mock_result(scalars=[]),
        create_mock_result(scalars=[]),
    ]

    result = await incidents_service.get_public_status_page(db)
    assert result["overall_status"] == "DEGRADED_PERFORMANCE"
    assert result["services"][0]["historical_availability_pct"] == 80.0


@pytest.mark.asyncio
async def test_public_status_maintenance_window() -> None:
    maint = SimpleNamespace(
        id="00000000-0000-0000-0000-000000000001",
        title="Scheduled DB Maintenance",
        message="Routine index maintenance.",
        status=MaintenanceStatus.IN_PROGRESS.value,
        affected_services_json=["backend-api"],
        scheduled_start_at=datetime.now(timezone.utc),
        scheduled_end_at=datetime.now(timezone.utc),
    )
    db = create_mock_db_session()
    db.execute.side_effect = [
        *[
            create_mock_result(scalar=_make_health_row("HEALTHY")),
            create_mock_result(scalar=5),
            create_mock_result(scalar=5),
        ]
        * 4,
        create_mock_result(scalars=[]),
        create_mock_result(scalars=[maint]),
    ]

    result = await incidents_service.get_public_status_page(db)
    assert result["overall_status"] == "MAINTENANCE"
    assert len(result["scheduled_maintenance"]) == 1


@pytest.mark.asyncio
async def test_public_status_major_outage_from_sev1_incident() -> None:
    sev1_inc = SimpleNamespace(
        incident_number="INC-999",
        title="API Outage",
        category=IncidentCategory.PERFORMANCE_DEGRADATION.value,
        severity=IncidentSeverity.SEV1_CRITICAL.value,
        status=IncidentStatus.INVESTIGATING.value,
        affected_services_json=["backend-api"],
        summary="Internal root cause",
        customer_summary="API requests are currently failing.",
        detected_at=datetime.now(timezone.utc),
        resolved_at=None,
    )
    db = create_mock_db_session()
    db.execute.side_effect = [
        *[
            create_mock_result(scalar=_make_health_row("OUTAGE")),
            create_mock_result(scalar=5),
            create_mock_result(scalar=4),
        ]
        * 1,
        *[
            create_mock_result(scalar=_make_health_row("HEALTHY")),
            create_mock_result(scalar=5),
            create_mock_result(scalar=5),
        ]
        * 3,
        create_mock_result(scalars=[sev1_inc]),
        create_mock_result(scalars=[]),
    ]

    result = await incidents_service.get_public_status_page(db)
    assert result["overall_status"] == "MAJOR_OUTAGE"
    assert result["active_incidents"][0]["summary"] == "API requests are currently failing."


@pytest.mark.asyncio
async def test_public_status_filters_internal_incidents_and_preserves_internal_monitoring() -> None:
    db = create_mock_db_session()
    executed_sql: list[str] = []

    async def capture_execute(stmt):
        executed_sql.append(str(stmt))
        return create_mock_result(scalar=0, scalars=[])

    db.execute = AsyncMock(side_effect=capture_execute)
    await incidents_service.get_public_status_page(db)

    combined_sql = "\n".join(executed_sql)
    assert "is_customer_visible" in combined_sql
    assert "is_public" in combined_sql
    # Internal admin monitoring function remains intact and separate
    assert callable(monitoring_service.get_enterprise_control_center_overview)
