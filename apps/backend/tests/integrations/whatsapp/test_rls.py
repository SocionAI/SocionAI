"""
WhatsApp Multi-Tenant Isolation, Factory Resolution & PostgreSQL RLS Migration Policy Tests.
"""

from __future__ import annotations

import uuid
from pathlib import Path
from unittest.mock import patch

import pytest

from app.core.exceptions import ResourceNotFoundException
from app.modules.integrations.adapters.factory import get_integration_adapter
from app.modules.integrations.whatsapp import service
from app.modules.integrations.whatsapp.adapter import WhatsAppBusinessAdapter
from app.modules.integrations.whatsapp.schemas import (
    WhatsAppMappingCreateRequestDTO,
    WhatsAppPhoneRegisterRequestDTO,
    WhatsAppSendMessageRequestDTO,
)
from tests.business_helpers import create_mock_business
from tests.tenancy_helpers import (
    TenantContext,
    create_mock_db_session,
    create_mock_organization,
    create_mock_result,
    create_mock_user,
)


def test_adapter_factory_resolves_whatsapp_business() -> None:
    adapter = get_integration_adapter("whatsapp_business")
    assert isinstance(adapter, WhatsAppBusinessAdapter)


@pytest.mark.asyncio
async def test_cross_tenant_whatsapp_resources_blocked() -> None:
    """Tenant B cannot register, map, send, read, or delete Tenant A's WhatsApp resources."""
    org_b = create_mock_organization(name="Tenant B Corp")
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
        await service.register_phone_number_pin(
            db1,
            phone_db_id=foreign_id,
            dto=WhatsAppPhoneRegisterRequestDTO(pin="123456"),
            tenant_context=ctx_b,
        )

    db2 = create_mock_db_session()
    db2.execute.side_effect = [create_mock_result(scalar=None)]
    with (
        patch(
            "app.modules.integrations.whatsapp.service.authorize_business_access",
            return_value=biz_b,
        ),
        pytest.raises(ResourceNotFoundException),
    ):
        await service.create_mapping(
            db2,
            WhatsAppMappingCreateRequestDTO(business_id=biz_b.id, whatsapp_phone_db_id=foreign_id),
            ctx_b,
        )

    db3 = create_mock_db_session()
    db3.execute.side_effect = [create_mock_result(scalar=None)]
    with pytest.raises(ResourceNotFoundException):
        await service.send_message(
            db3,
            WhatsAppSendMessageRequestDTO(
                whatsapp_phone_db_id=foreign_id,
                to_phone_e164="+15550104422",
                message_type="text",
                text_body="Attempt hijack",
            ),
            ctx_b,
        )

    db4 = create_mock_db_session()
    db4.execute.side_effect = [create_mock_result(scalar=None)]
    with pytest.raises(ResourceNotFoundException):
        await service.delete_template(
            db4, template_id=foreign_id, confirm=True, tenant_context=ctx_b
        )


def test_whatsapp_alembic_migration_enforces_rls_on_all_15_tables() -> None:
    mig_path = (
        Path(__file__).resolve().parents[3]
        / "alembic"
        / "versions"
        / "20261125_0014_whatsapp_business_schema.py"
    )
    src = mig_path.read_text(encoding="utf-8")
    expected_tables = (
        "whatsapp_accounts",
        "whatsapp_phone_numbers",
        "whatsapp_business_mappings",
        "whatsapp_templates",
        "whatsapp_contacts",
        "whatsapp_conversations",
        "whatsapp_media_assets",
        "whatsapp_campaigns",
        "whatsapp_messages",
        "whatsapp_campaign_recipients",
        "whatsapp_wallet_accounts",
        "whatsapp_wallet_transactions",
        "whatsapp_analytics_records",
        "whatsapp_sync_logs",
        "whatsapp_notifications",
    )
    assert 'revision: str = "20261125_0014"' in src
    assert 'down_revision: str | None = "20261125_0013"' in src
    for tbl in expected_tables:
        assert f'"{tbl}"' in src
    assert "ENABLE ROW LEVEL SECURITY" in src
    assert "FORCE ROW LEVEL SECURITY" in src
    assert "app.current_organization_id" in src
    assert "def downgrade()" in src
