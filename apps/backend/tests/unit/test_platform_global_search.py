"""Unit tests for platform_ops global tenant search modular monolith delegation."""

from __future__ import annotations

import uuid
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest

from app.modules.business import services as business_service
from app.modules.campaigns import service as campaigns_service
from app.modules.crm import service as crm_service
from app.modules.platform_ops.router import global_tenant_search_endpoint


@pytest.mark.asyncio
async def test_global_tenant_search_delegates_to_public_module_services(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    org_id = uuid.uuid4()
    biz_id = str(uuid.uuid4())
    camp_id = str(uuid.uuid4())
    lead_id = str(uuid.uuid4())

    biz_mock = AsyncMock(
        return_value=[
            {
                "id": biz_id,
                "type": "business",
                "title": "Acme Roasters",
                "subtitle": "Acme",
                "target_tab": "businesses",
            }
        ]
    )
    camp_mock = AsyncMock(
        return_value=[
            {
                "id": camp_id,
                "type": "campaign",
                "title": "Acme Launch",
                "subtitle": "Campaign • ACTIVE",
                "target_tab": "campaigns",
            }
        ]
    )
    lead_mock = AsyncMock(
        return_value=[
            {
                "id": lead_id,
                "type": "lead",
                "title": "Acme Buyer",
                "subtitle": "buyer@acme.example",
                "target_tab": "crm",
            }
        ]
    )

    monkeypatch.setattr(business_service, "search_businesses_summary", biz_mock)
    monkeypatch.setattr(campaigns_service, "search_campaigns_summary", camp_mock)
    monkeypatch.setattr(crm_service, "search_leads_summary", lead_mock)

    tenant_context = SimpleNamespace(organization=SimpleNamespace(id=org_id))
    fake_db = object()

    envelope = await global_tenant_search_endpoint(
        tenant_context=tenant_context,  # type: ignore[arg-type]
        db=fake_db,  # type: ignore[arg-type]
        q="  Acme  ",
        limit=5,
    )

    assert envelope.data["query"] == "Acme"
    assert envelope.data["total"] == 3
    assert [item["type"] for item in envelope.data["results"]] == [
        "business",
        "campaign",
        "lead",
    ]
    biz_mock.assert_awaited_once_with(fake_db, organization_id=org_id, q="Acme", limit=5)
    camp_mock.assert_awaited_once_with(fake_db, organization_id=org_id, q="Acme", limit=5)
    lead_mock.assert_awaited_once_with(fake_db, organization_id=org_id, q="Acme", limit=5)
