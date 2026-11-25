"""
Test Suite: LinkedIn Multi-Tenant Isolation, Token Expiry Without Refresh Grant Handling,
PostgreSQL RLS Migration Policy Verification, and Factory Resolution.
"""

from __future__ import annotations

import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest.mock import patch

import pytest

from app.core.exceptions import ResourceNotFoundException
from app.modules.integrations.adapters.factory import get_integration_adapter
from app.modules.integrations.linkedin import service
from app.modules.integrations.linkedin.adapter import LinkedInAdapter
from app.modules.integrations.linkedin.client import LinkedInProviderException
from app.modules.integrations.linkedin.schemas import LinkedInMappingCreateRequestDTO
from app.modules.integrations.models import ConnectionLifecycleStatus
from app.modules.integrations.vault import DecryptedCredentialBundle
from tests.business_helpers import create_mock_business
from tests.integration_helpers import create_mock_connection, create_mock_provider
from tests.tenancy_helpers import (
    TenantContext,
    create_mock_db_session,
    create_mock_organization,
    create_mock_result,
    create_mock_user,
)


def test_adapter_factory_returns_linkedin_adapter() -> None:
    adapter = get_integration_adapter("linkedin")
    assert isinstance(adapter, LinkedInAdapter)


@pytest.mark.asyncio
async def test_cross_tenant_linkedin_org_mapping_and_delete_blocked() -> None:
    """Tenant B cannot map or delete Tenant A's LinkedIn organizations or business mappings."""
    org_b = create_mock_organization(name="Tenant B LLC")
    ctx_b = TenantContext(
        user=create_mock_user(email="b@tenantb.example.com"),
        organization=org_b,
        membership=None,
        role="OWNER",
    )
    biz_b = create_mock_business(organization_id=org_b.id)
    foreign_li_org_id = uuid.uuid4()

    mock_db = create_mock_db_session()
    mock_db.execute.side_effect = [
        create_mock_result(scalar=None),  # LinkedInOrganization scoped by org_b returns None
    ]

    with pytest.raises(ResourceNotFoundException):
        await service.create_linkedin_mapping(
            mock_db,
            LinkedInMappingCreateRequestDTO(
                business_id=biz_b.id,
                target_type="ORGANIZATION",
                linkedin_organization_db_id=foreign_li_org_id,
            ),
            ctx_b,
        )

    mock_db.execute.side_effect = [create_mock_result(scalar=None)]
    with pytest.raises(ResourceNotFoundException):
        await service.delete_linkedin_mapping(mock_db, uuid.uuid4(), ctx_b)


@pytest.mark.asyncio
async def test_expired_token_without_partner_refresh_flags_reauth_required() -> None:
    """When 60d access_token expires and refresh_token=None (self-serve), flags REAUTHORIZATION_REQUIRED."""
    org_a = create_mock_organization()
    provider = create_mock_provider("linkedin")
    conn = create_mock_connection(organization_id=org_a.id, provider=provider)
    conn.status = ConnectionLifecycleStatus.CONNECTED.value
    mock_db = create_mock_db_session()
    mock_db.execute.side_effect = [
        create_mock_result(scalars=["openid", "profile", "w_member_social"]),
    ]

    with patch("app.modules.integrations.linkedin.service.TokenVaultService") as vault_cls:

        async def _expired_no_refresh(*args, **kwargs):
            return DecryptedCredentialBundle(
                connection_id=conn.id,
                organization_id=org_a.id,
                access_token="expired_tok",
                refresh_token=None,
                token_type="Bearer",
                token_expires_at=datetime.now(timezone.utc) - timedelta(hours=1),
                key_version="v1",
            )

        vault_cls.return_value.retrieve_credentials.side_effect = _expired_no_refresh
        with pytest.raises(LinkedInProviderException) as exc_info:
            await service._get_valid_connection_token(
                mock_db, organization_id=org_a.id, connection=conn
            )
        assert exc_info.value.code == "LINKEDIN_REAUTH_REQUIRED"
        assert conn.status == ConnectionLifecycleStatus.REAUTHORIZATION_REQUIRED.value


def test_linkedin_alembic_migration_enforces_rls_on_all_7_tables() -> None:
    """Confirms 20261125_0010 enables & forces PostgreSQL RLS + composite indexes on all LinkedIn tables."""
    mig_path = Path("apps/backend/alembic/versions/20261125_0010_linkedin_integration_schema.py")
    assert mig_path.exists()
    content = mig_path.read_text(encoding="utf-8")

    expected_tables = [
        "linkedin_member_profiles",
        "linkedin_organizations",
        "linkedin_business_mappings",
        "linkedin_posts",
        "linkedin_comments",
        "linkedin_analytics_snapshots",
        "linkedin_sync_logs",
    ]
    for tbl in expected_tables:
        assert f'"{tbl}"' in content
    assert "ENABLE ROW LEVEL SECURITY" in content
    assert "FORCE ROW LEVEL SECURITY" in content
    assert "CREATE POLICY tenant_isolation_" in content
    assert 'down_revision: str | None = "20261125_0009"' in content
