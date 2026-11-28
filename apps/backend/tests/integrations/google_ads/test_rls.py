"""Google Ads Multi-Tenant Isolation, Factory Resolution & Alembic Migration RLS Checks."""

from __future__ import annotations

import uuid
from pathlib import Path
from unittest.mock import patch

import pytest

from app.core.exceptions import ResourceNotFoundException
from app.modules.integrations.adapters.factory import get_integration_adapter
from app.modules.integrations.google_ads import service
from app.modules.integrations.google_ads.adapter import GoogleAdsAdapter
from app.modules.integrations.google_ads.schemas import (
    GoogleAdsCampaignCreateRequestDTO,
    GoogleAdsMappingCreateRequestDTO,
    GoogleAdsSpendConfirmationDTO,
)
from tests.business_helpers import create_mock_business
from tests.tenancy_helpers import (
    TenantContext,
    create_mock_db_session,
    create_mock_organization,
    create_mock_result,
    create_mock_user,
)


def test_adapter_factory_resolves_google_ads() -> None:
    adapter = get_integration_adapter("google_ads")
    assert isinstance(adapter, GoogleAdsAdapter)


@pytest.mark.asyncio
async def test_cross_tenant_google_ads_resources_blocked() -> None:
    org_b = create_mock_organization(name="Tenant B Ads")
    ctx_b = TenantContext(
        user=create_mock_user(email="b@tenant-b.example.com"),
        organization=org_b,
        membership=None,
        role="OWNER",
    )
    biz_b = create_mock_business(organization_id=org_b.id)
    foreign_id = uuid.uuid4()

    db1 = create_mock_db_session()
    db1.execute.side_effect = [create_mock_result(scalar=None)]
    with pytest.raises(ResourceNotFoundException):
        await service.create_campaign(
            db1,
            GoogleAdsCampaignCreateRequestDTO(
                google_ads_account_db_id=foreign_id,
                name="Hijack Camp",
                daily_budget_micros=10_000_000,
            ),
            ctx_b,
        )

    db2 = create_mock_db_session()
    db2.execute.side_effect = [create_mock_result(scalar=None)]
    with pytest.raises(ResourceNotFoundException):
        await service.activate_campaign(
            db2,
            campaign_db_id=foreign_id,
            dto=GoogleAdsSpendConfirmationDTO(confirm_spend_action=True),
            tenant_context=ctx_b,
        )

    db3 = create_mock_db_session()
    db3.execute.side_effect = [create_mock_result(scalar=None)]
    with (
        patch(
            "app.modules.integrations.google_ads.service.authorize_business_access",
            return_value=biz_b,
        ),
        pytest.raises(ResourceNotFoundException),
    ):
        await service.create_mapping(
            db3,
            GoogleAdsMappingCreateRequestDTO(
                business_id=biz_b.id,
                google_ads_account_db_id=foreign_id,
            ),
            ctx_b,
        )


def test_google_ads_alembic_migration_enforces_rls_on_all_10_tables() -> None:
    mig_path = (
        Path(__file__).resolve().parents[3]
        / "alembic"
        / "versions"
        / "20261125_0015_google_ads_schema.py"
    )
    src = mig_path.read_text(encoding="utf-8")
    expected_tables = (
        "google_ads_accounts",
        "google_ads_business_mappings",
        "google_ads_budgets",
        "google_ads_campaigns",
        "google_ads_ad_groups",
        "google_ads_ads",
        "google_ads_keywords",
        "google_ads_conversion_actions",
        "google_ads_performance_records",
        "google_ads_sync_checkpoints",
    )
    for tbl in expected_tables:
        assert tbl in src
    assert "ENABLE ROW LEVEL SECURITY" in src
    assert "FORCE ROW LEVEL SECURITY" in src
    assert "tenant_isolation_" in src
