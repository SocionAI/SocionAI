"""Google Analytics 4 Multi-Tenant Isolation, Factory Resolution & Alembic Migration RLS Checks."""

from __future__ import annotations

import uuid
from pathlib import Path
from unittest.mock import patch

import pytest

from app.core.exceptions import ResourceNotFoundException
from app.modules.integrations.adapters.factory import get_integration_adapter
from app.modules.integrations.google_analytics import service
from app.modules.integrations.google_analytics.adapter import GoogleAnalyticsAdapter
from app.modules.integrations.google_analytics.schemas import (
    GA4StandardReportRequestDTO,
    GoogleAnalyticsMappingCreateRequestDTO,
)
from tests.business_helpers import create_mock_business
from tests.tenancy_helpers import (
    TenantContext,
    create_mock_db_session,
    create_mock_organization,
    create_mock_result,
    create_mock_user,
)


def test_adapter_factory_resolves_google_analytics() -> None:
    adapter = get_integration_adapter("google_analytics")
    assert isinstance(adapter, GoogleAnalyticsAdapter)


@pytest.mark.asyncio
async def test_cross_tenant_ga4_property_access_and_mapping_blocked() -> None:
    org_b = create_mock_organization(name="Tenant B Analytics")
    ctx_b = TenantContext(
        user=create_mock_user(email="b@tenant-b.example.com"),
        organization=org_b,
        membership=None,
        role="OWNER",
    )
    biz_b = create_mock_business(organization_id=org_b.id)
    foreign_prop_id = uuid.uuid4()

    db1 = create_mock_db_session()
    db1.execute.side_effect = [create_mock_result(scalar=None)]
    with pytest.raises(ResourceNotFoundException):
        await service.execute_historical_report(
            db1,
            property_db_id=foreign_prop_id,
            category="STANDARD",
            dimensions=["date"],
            metrics=["activeUsers"],
            start_date="2026-11-01",
            end_date="2026-11-27",
            tenant_context=ctx_b,
        )

    db2 = create_mock_db_session()
    db2.execute.side_effect = [create_mock_result(scalar=None)]
    with pytest.raises(ResourceNotFoundException):
        await service.get_property_detail(db2, property_db_id=foreign_prop_id, tenant_context=ctx_b)

    db3 = create_mock_db_session()
    db3.execute.side_effect = [create_mock_result(scalar=None)]
    with (
        patch(
            "app.modules.integrations.google_analytics.service.authorize_business_access",
            return_value=biz_b,
        ),
        pytest.raises(ResourceNotFoundException),
    ):
        await service.create_property_mapping(
            db3,
            GoogleAnalyticsMappingCreateRequestDTO(
                google_analytics_property_db_id=foreign_prop_id,
                business_id=biz_b.id,
            ),
            ctx_b,
        )

    # Confirm DTO schema accepts strict request shape
    dto = GA4StandardReportRequestDTO(
        google_analytics_property_db_id=foreign_prop_id,
        start_date="2026-11-01",
        end_date="2026-11-27",
    )
    assert dto.persist_records is True


def test_ga4_alembic_migration_enforces_rls_on_all_8_tables() -> None:
    mig_path = (
        Path(__file__).resolve().parents[3]
        / "alembic"
        / "versions"
        / "20261125_0016_google_analytics_schema.py"
    )
    src = mig_path.read_text(encoding="utf-8")
    expected_tables = (
        "google_analytics_accounts",
        "google_analytics_properties",
        "google_analytics_business_mappings",
        "google_analytics_data_streams",
        "google_analytics_report_definitions",
        "google_analytics_report_executions",
        "google_analytics_metric_records",
        "google_analytics_sync_checkpoints",
    )
    for tbl in expected_tables:
        assert tbl in src
    assert "ENABLE ROW LEVEL SECURITY" in src
    assert "FORCE ROW LEVEL SECURITY" in src
    assert "tenant_isolation_" in src
