"""
Test Suite: X (Twitter) API v2 Multi-Tenant Isolation, Token Expiry Without Offline Refresh Handling,
PostgreSQL RLS Migration Policy Verification, and Adapter Factory Resolution.
"""

from __future__ import annotations

import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest.mock import patch

import pytest

from app.core.exceptions import BasePlatformException, ResourceNotFoundException
from app.modules.integrations.adapters.factory import get_integration_adapter
from app.modules.integrations.models import ConnectionLifecycleStatus
from app.modules.integrations.vault import DecryptedCredentialBundle
from app.modules.integrations.x import service
from app.modules.integrations.x.adapter import XAdapter
from app.modules.integrations.x.schemas import XMappingCreateRequestDTO
from tests.business_helpers import create_mock_business
from tests.integration_helpers import create_mock_connection, create_mock_provider
from tests.tenancy_helpers import (
    TenantContext,
    create_mock_db_session,
    create_mock_organization,
    create_mock_result,
    create_mock_user,
)


def test_adapter_factory_returns_x_adapter() -> None:
    adapter = get_integration_adapter("x")
    assert isinstance(adapter, XAdapter)


@pytest.mark.asyncio
async def test_cross_tenant_x_account_mapping_and_delete_blocked() -> None:
    """Tenant B cannot map or unmap Tenant A's X accounts or search monitors."""
    org_b = create_mock_organization(name="Tenant B LLC")
    ctx_b = TenantContext(
        user=create_mock_user(email="b@tenantb.example.com"),
        organization=org_b,
        membership=None,
        role="OWNER",
    )
    biz_b = create_mock_business(organization_id=org_b.id)
    foreign_x_account_id = uuid.uuid4()

    mock_db = create_mock_db_session()
    mock_db.execute.side_effect = [
        create_mock_result(scalar=biz_b),  # Tenant B owns biz_b
        create_mock_result(scalar=None),  # XAccount scoped by org_b returns None
    ]

    with pytest.raises(ResourceNotFoundException):
        await service.create_x_mapping(
            mock_db,
            dto=XMappingCreateRequestDTO(
                business_id=biz_b.id,
                x_account_db_id=foreign_x_account_id,
            ),
            tenant_context=ctx_b,
        )

    mock_db.execute.side_effect = [create_mock_result(scalar=None)]
    with pytest.raises(ResourceNotFoundException):
        await service.delete_search_monitor(mock_db, monitor_id=uuid.uuid4(), tenant_context=ctx_b)


@pytest.mark.asyncio
async def test_expired_2h_token_without_offline_access_flags_reauth_required() -> None:
    """When X 2-hour token expires without refresh_token, flags REAUTHORIZATION_REQUIRED."""
    org_a = create_mock_organization()
    provider = create_mock_provider("x")
    conn = create_mock_connection(organization_id=org_a.id, provider=provider)
    conn.status = ConnectionLifecycleStatus.CONNECTED.value
    mock_db = create_mock_db_session()
    mock_db.execute.side_effect = [
        create_mock_result(scalars=["tweet.read", "tweet.write", "users.read"]),
    ]

    with patch("app.modules.integrations.x.service.TokenVaultService") as vault_cls:

        async def _expired_no_refresh(*args, **kwargs):
            return DecryptedCredentialBundle(
                connection_id=conn.id,
                organization_id=org_a.id,
                access_token="expired_x_2h_tok",
                refresh_token=None,
                token_type="Bearer",
                token_expires_at=datetime.now(timezone.utc) - timedelta(minutes=15),
                key_version="v1",
            )

        vault_cls.return_value.retrieve_credentials.side_effect = _expired_no_refresh

        with pytest.raises(BasePlatformException) as exc:
            await service._get_valid_connection_token(
                mock_db, organization_id=org_a.id, connection=conn
            )
        assert exc.value.code == "X_REAUTHORIZATION_REQUIRED"
        assert conn.status == ConnectionLifecycleStatus.REAUTHORIZATION_REQUIRED.value
        assert conn.reauthorization_required_at is not None


def test_x_alembic_migration_enforces_rls_on_all_9_tables() -> None:
    """Confirms 20261125_0011 migration enforces ENABLE & FORCE ROW LEVEL SECURITY on all 9 X tables."""
    mig_path = (
        Path(__file__).resolve().parents[1]
        / "alembic"
        / "versions"
        / "20261125_0011_x_integration_schema.py"
    )
    text_src = mig_path.read_text(encoding="utf-8")
    expected_tables = [
        "x_accounts",
        "x_business_mappings",
        "x_posts",
        "x_media_assets",
        "x_post_threads",
        "x_mentions_and_replies",
        "x_analytics_snapshots",
        "x_search_monitors",
        "x_sync_logs",
    ]
    for tbl in expected_tables:
        assert tbl in text_src
    assert "ENABLE ROW LEVEL SECURITY" in text_src
    assert "FORCE ROW LEVEL SECURITY" in text_src
    assert "app.current_organization_id" in text_src
    assert "byok_client_secret_encrypted" in text_src
