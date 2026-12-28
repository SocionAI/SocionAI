"""End-to-end FastAPI HTTP tests for Lead Generation Agent (n8n #7423 parity)."""

from __future__ import annotations

from types import SimpleNamespace
from unittest.mock import AsyncMock
from uuid import uuid4

import pytest
from httpx import AsyncClient

from app.core.database import get_db_session
from app.main import app
from app.modules.automation import lead_gen_agent, service
from app.modules.business import services as business_services
from tests.tenancy_helpers import (
    create_mock_db_session,
    create_mock_organization,
    create_mock_user,
    fastapi_dependency_overrides,
)


async def test_lead_gen_http_e2e_flow(
    async_client: AsyncClient,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    org = create_mock_organization(name="SocionAI Demo Org")
    user = create_mock_user(email="owner@socionai.example.com")
    biz_id = uuid4()
    db = create_mock_db_session()
    db.get = AsyncMock(return_value=None)
    db.flush = AsyncMock()
    db.commit = AsyncMock()
    db.execute = AsyncMock(
        return_value=SimpleNamespace(
            scalar=lambda: 0,
            scalar_one_or_none=lambda: None,
            scalars=lambda: SimpleNamespace(all=lambda: []),
        )
    )
    settings_row = SimpleNamespace(organization_id=org.id, settings_data={})

    monkeypatch.setattr(
        lead_gen_agent, "_get_or_create_org_settings", AsyncMock(return_value=settings_row)
    )
    monkeypatch.setattr(business_services, "get_business", AsyncMock())
    monkeypatch.setattr(business_services, "authorize_business_access", AsyncMock())

    async def _override_db():
        yield db

    with fastapi_dependency_overrides(app, user=user, org=org, role="OWNER"):
        app.dependency_overrides[get_db_session] = _override_db
        # 1. Check Apify status (defaults to sandbox_mock)
        status_res = await async_client.get("/api/v1/automations/lead-gen/apify-status")
        assert status_res.status_code == 200
        assert status_res.json()["data"]["source"] == "sandbox_mock"

        # 2. Save BYOK Apify token (encrypted with AES-256-GCM)
        put_res = await async_client.put(
            "/api/v1/automations/lead-gen/apify-token",
            json={"apify_api_token": "apify_api_e2e_secret_99999"},
        )
        assert put_res.status_code == 200
        assert put_res.json()["data"]["configured"] is True

        # 3. Run Lead Generation Agent end-to-end via HTTP POST
        comm_id_1, comm_id_2 = uuid4(), uuid4()
        lead_id_1, lead_id_2 = uuid4(), uuid4()
        monkeypatch.setattr(
            lead_gen_agent,
            "upsert_crm_leads",
            AsyncMock(
                return_value={
                    "crm_leads_upserted_count": 2,
                    "crm_leads": [
                        {
                            "lead_id": str(lead_id_1),
                            "company_id": str(uuid4()),
                            "company_name": "Apex Dental",
                            "contact_name": "Apex Dental Team",
                            "email": "hello@apexdental.example.com",
                            "phone": "+15125551000",
                            "website": "https://apexdental.example.com",
                            "address": "100 Main St, Austin, TX",
                        },
                        {
                            "lead_id": str(lead_id_2),
                            "company_id": str(uuid4()),
                            "company_name": "Summit Dental",
                            "contact_name": "Summit Dental Team",
                            "email": "contact@summitdental.example.com",
                            "phone": "+15125551001",
                            "website": "https://summitdental.example.com",
                            "address": "112 Main St, Austin, TX",
                        },
                    ],
                }
            ),
        )
        monkeypatch.setattr(
            lead_gen_agent,
            "dispatch_or_queue_outreach",
            AsyncMock(
                return_value={
                    "sent_count": 0,
                    "pending_approval_count": 2,
                    "results": [
                        {
                            "lead_id": str(lead_id_1),
                            "company_name": "Apex Dental",
                            "email": "hello@apexdental.example.com",
                            "outreach_status": "PENDING_APPROVAL",
                            "communication_log_id": str(comm_id_1),
                        },
                        {
                            "lead_id": str(lead_id_2),
                            "company_name": "Summit Dental",
                            "email": "contact@summitdental.example.com",
                            "outreach_status": "PENDING_APPROVAL",
                            "communication_log_id": str(comm_id_2),
                        },
                    ],
                }
            ),
        )

        run_res = await async_client.post(
            "/api/v1/automations/lead-gen/run",
            json={
                "business_id": str(biz_id),
                "industry": "Dental Clinics",
                "location": "Austin, TX",
                "max_leads": 2,
                "email_tone": "professional",
                "auto_send": False,
            },
        )
        assert run_res.status_code == 201
        run_data = run_res.json()["data"]
        assert run_data["discovered_count"] == 2
        assert run_data["emails_extracted_count"] == 2
        assert run_data["crm_leads_upserted_count"] == 2
        assert run_data["drafted_count"] == 2
        assert run_data["pending_approval_count"] == 2

        # 4. Approve and send queued outreach emails via HTTP POST
        monkeypatch.setattr(
            lead_gen_agent,
            "approve_and_send_lead_outreach",
            AsyncMock(return_value={"sent_count": 2, "failed_count": 0}),
        )
        approve_res = await async_client.post(
            "/api/v1/automations/lead-gen/approve-send",
            json={"communication_log_ids": [str(comm_id_1), str(comm_id_2)]},
        )
        assert approve_res.status_code == 200
        assert approve_res.json()["data"] == {"sent_count": 2, "failed_count": 0}

        # 5. Save as reusable scheduled workflow preset via HTTP POST
        wf_id = uuid4()
        monkeypatch.setattr(
            service,
            "create_lead_generation_agent_preset",
            AsyncMock(
                return_value={
                    "id": str(wf_id),
                    "name": "Lead Gen: Dental Clinics",
                    "status": "ACTIVE",
                }
            ),
        )
        preset_res = await async_client.post(
            "/api/v1/automations/presets/lead-generation-agent",
            headers={"Idempotency-Key": str(uuid4())},
            json={
                "business_id": str(biz_id),
                "name": "Lead Gen: Dental Clinics",
                "industry": "Dental Clinics",
                "location": "Austin, TX",
                "max_leads": 5,
                "email_tone": "friendly",
                "auto_send": False,
                "cadence": "once",
                "activate_immediately": True,
            },
        )
        assert preset_res.status_code == 201
        assert preset_res.json()["data"]["status"] == "ACTIVE"
