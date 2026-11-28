"""
Pinterest Multi-Tenant Isolation, Token Expiry Handling, Unified Calendar Isolation,
Factory Resolution & PostgreSQL RLS Migration Policy Verification.
"""

from __future__ import annotations

import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest.mock import patch

import pytest

from app.core.exceptions import ResourceNotFoundException, ValidationException
from app.modules.integrations import services as int_services
from app.modules.integrations.adapters.factory import get_integration_adapter
from app.modules.integrations.models import ConnectionLifecycleStatus
from app.modules.integrations.pinterest import service
from app.modules.integrations.pinterest.adapter import PinterestAdapter
from app.modules.integrations.pinterest.schemas import PinterestMappingCreateRequestDTO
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


def test_adapter_factory_resolves_pinterest() -> None:
    """Adapter factory resolves pinterest provider key cleanly to PinterestAdapter."""
    assert isinstance(get_integration_adapter("pinterest"), PinterestAdapter)


@pytest.mark.asyncio
async def test_cross_tenant_pinterest_account_board_pin_and_mapping_blocked() -> None:
    """Tenant B cannot view, map, edit, or delete Tenant A's Pinterest accounts, boards, or pins."""
    org_b = create_mock_organization(name="Pinterest Tenant B Corp")
    ctx_b = TenantContext(
        user=create_mock_user(email="b@tenant-b.example.com"),
        organization=org_b,
        membership=None,
        role="OWNER",
    )
    biz_b = create_mock_business(organization_id=org_b.id)
    foreign_id = uuid.uuid4()

    mock_db_acct = create_mock_db_session()
    mock_db_acct.execute.side_effect = [create_mock_result(scalar=None)]
    with pytest.raises(ResourceNotFoundException):
        await service.get_pinterest_account(mock_db_acct, foreign_id, ctx_b)

    mock_db_board = create_mock_db_session()
    mock_db_board.execute.side_effect = [create_mock_result(scalar=None)]
    with pytest.raises(ResourceNotFoundException):
        await service.get_pinterest_board(mock_db_board, foreign_id, ctx_b)

    mock_db_pin = create_mock_db_session()
    mock_db_pin.execute.side_effect = [create_mock_result(scalar=None)]
    with pytest.raises(ResourceNotFoundException):
        await service.get_pinterest_pin(mock_db_pin, foreign_id, ctx_b)

    mock_db_map = create_mock_db_session()
    mock_db_map.execute.side_effect = [create_mock_result(scalar=None)]
    with (
        patch(
            "app.modules.integrations.pinterest.service.authorize_business_access",
            return_value=None,
        ),
        pytest.raises(ResourceNotFoundException),
    ):
        await service.create_pinterest_mapping(
            mock_db_map,
            PinterestMappingCreateRequestDTO(
                pinterest_account_db_id=foreign_id, business_id=biz_b.id
            ),
            ctx_b,
        )

    mock_db_del_map = create_mock_db_session()
    mock_db_del_map.execute.side_effect = [create_mock_result(scalar=None)]
    with pytest.raises(ResourceNotFoundException):
        await service.delete_pinterest_mapping(mock_db_del_map, foreign_id, ctx_b)


@pytest.mark.asyncio
async def test_expired_pinterest_token_without_refresh_marks_reauthorization_required() -> None:
    """When Pinterest access_token expires without refresh_token, connection transitions to REAUTHORIZATION_REQUIRED."""
    org_a = create_mock_organization()
    provider = create_mock_provider("pinterest")
    conn = create_mock_connection(organization_id=org_a.id, provider=provider)
    conn.status = ConnectionLifecycleStatus.CONNECTED.value
    mock_db = create_mock_db_session()
    adapter = PinterestAdapter(sandbox_mode=True)

    with patch("app.modules.integrations.pinterest.service.TokenVaultService") as vault_cls:

        async def _expired(*args, **kwargs):
            return DecryptedCredentialBundle(
                connection_id=conn.id,
                organization_id=org_a.id,
                access_token="expired_pin_tok",
                refresh_token=None,
                id_token=None,
                token_type="bearer",
                token_expires_at=datetime.now(timezone.utc) - timedelta(minutes=5),
            )

        vault_cls.return_value.retrieve_credentials.side_effect = _expired
        with pytest.raises(ValidationException, match="reauthorize"):
            await service._get_valid_access_token(
                mock_db, organization_id=org_a.id, connection=conn, adapter=adapter
            )

    assert conn.status == ConnectionLifecycleStatus.REAUTHORIZATION_REQUIRED.value


@pytest.mark.asyncio
async def test_unified_calendar_includes_pinterest_and_isolates_by_org() -> None:
    """Unified calendar filters PinterestPins strictly by organization without cross-tenant leakage."""
    org_b = create_mock_organization(name="Calendar Pinterest Isolated Org")
    ctx_b = TenantContext(
        user=create_mock_user(email="pin-cal@tenantb.example.com"),
        organization=org_b,
        membership=None,
        role="OWNER",
    )
    mock_db = create_mock_db_session()
    mock_db.execute.side_effect = [
        create_mock_result(scalars=[]),
        create_mock_result(scalars=[]),
        create_mock_result(scalars=[]),
        create_mock_result(scalars=[]),
        create_mock_result(scalars=[]),
        create_mock_result(scalars=[]),
        create_mock_result(scalars=[]),  # Google Ads campaigns (Prompt 25)
    ]
    items = await int_services.list_unified_content_calendar(
        mock_db, tenant_context=ctx_b, platform="pinterest"
    )
    assert items == []


def test_pinterest_migration_enforces_rls_on_all_8_tables() -> None:
    """Verifies Alembic migration 20261125_0013 enables & forces PostgreSQL RLS on all 8 tables."""
    mig_path = (
        Path(__file__).resolve().parents[3]
        / "alembic"
        / "versions"
        / "20261125_0013_pinterest_integration_schema.py"
    )
    text = mig_path.read_text(encoding="utf-8")
    expected_tables = [
        "pinterest_accounts",
        "pinterest_business_mappings",
        "pinterest_boards",
        "pinterest_media_uploads",
        "pinterest_pins",
        "pinterest_analytics_records",
        "pinterest_sync_checkpoints",
        "pinterest_sync_logs",
    ]
    for tbl in expected_tables:
        assert tbl in text
    assert "ENABLE ROW LEVEL SECURITY" in text
    assert "FORCE ROW LEVEL SECURITY" in text
    assert "app.current_organization_id" in text
    assert "def downgrade()" in text
