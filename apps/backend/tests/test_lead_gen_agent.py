"""Unit tests for the Lead Generation Agent (n8n #7423 parity)."""

from types import SimpleNamespace
from unittest.mock import AsyncMock
from uuid import uuid4

import pytest

from app.core.authorization import PermissionDeniedException
from app.core.tenancy import TenantContext
from app.modules.automation import lead_gen_agent
from app.modules.automation.actions import validate_action
from app.modules.automation.lead_gen_agent import (
    LeadGenPresetRequestDTO,
    LeadGenRunRequestDTO,
    _build_sandbox_leads,
    _pick_best_regex_email,
    build_lead_generation_agent_graph,
)


def test_build_lead_generation_agent_graph_and_action_validation() -> None:
    biz_id = uuid4()
    dto = LeadGenPresetRequestDTO(
        business_id=biz_id,
        industry="Dental Clinics",
        location="Austin, TX",
        max_leads=5,
        email_tone="friendly",
        auto_send=False,
    )
    graph = build_lead_generation_agent_graph(dto)
    assert graph.trigger == "schedule"
    assert [n.id for n in graph.nodes] == ["trigger", "lead_gen", "complete"]

    validated = validate_action(
        "lead_gen_run",
        {
            "business_id": str(biz_id),
            "industry": "Dental Clinics",
            "location": "Austin, TX",
            "max_leads": 5,
            "email_tone": "friendly",
            "auto_send": False,
        },
    )
    assert isinstance(validated, LeadGenRunRequestDTO)
    assert validated.max_leads == 5


def test_sandbox_leads_and_regex_email_extraction() -> None:
    leads = _build_sandbox_leads("SaaS Agencies", "Seattle, WA", 3)
    assert len(leads) == 3
    for lead in leads:
        assert lead.website and lead.website.startswith("https://")
        assert lead.site_snippet
        extracted = _pick_best_regex_email(lead.site_snippet)
        assert extracted is not None and "@" in extracted

    assert _pick_best_regex_email("Contact noreply@foo.com or sales@acme.io") == "sales@acme.io"


async def test_save_apify_token_encrypts_with_aes_gcm(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    org_id, user_id = uuid4(), uuid4()
    ctx = TenantContext(
        user=SimpleNamespace(id=user_id),
        organization=SimpleNamespace(id=org_id),
        role="OWNER",
    )
    settings_row = SimpleNamespace(organization_id=org_id, settings_data={})
    db = AsyncMock()
    monkeypatch.setattr(
        lead_gen_agent, "_get_or_create_org_settings", AsyncMock(return_value=settings_row)
    )

    secret = "apify_api_super_secret_token_12345"
    res = await lead_gen_agent.save_apify_token(db, ctx, secret)
    assert res["configured"] is True
    stored = settings_row.settings_data["lead_gen_agent"]["apify_token_encrypted"]
    assert isinstance(stored, str) and secret not in stored
    db.commit.assert_awaited_once()


async def test_run_lead_generation_pipeline_enforces_permission() -> None:
    ctx = TenantContext(
        user=SimpleNamespace(id=uuid4()),
        organization=SimpleNamespace(id=uuid4()),
        role="VIEWER",
    )
    dto = LeadGenRunRequestDTO(
        business_id=uuid4(),
        industry="Plumbing",
        location="Denver, CO",
    )
    with pytest.raises(PermissionDeniedException):
        await lead_gen_agent.run_lead_generation_pipeline(AsyncMock(), tenant_context=ctx, dto=dto)


async def test_run_lead_generation_pipeline_sandbox_end_to_end(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    org_id, user_id, biz_id = uuid4(), uuid4(), uuid4()
    ctx = TenantContext(
        user=SimpleNamespace(id=user_id),
        organization=SimpleNamespace(id=org_id),
        role="OWNER",
    )
    dto = LeadGenRunRequestDTO(
        business_id=biz_id,
        industry="Dental Clinics",
        location="Austin, TX",
        max_leads=2,
        email_tone="professional",
        auto_send=False,
    )

    from app.modules.business import services as business_services

    monkeypatch.setattr(business_services, "get_business", AsyncMock())
    monkeypatch.setattr(business_services, "authorize_business_access", AsyncMock())
    monkeypatch.setattr(
        lead_gen_agent,
        "discover_businesses",
        AsyncMock(
            return_value={
                "source_mode": "sandbox_mock",
                "discovered_count": 2,
                "businesses": [
                    b.model_dump() for b in _build_sandbox_leads("Dental Clinics", "Austin, TX", 2)
                ],
            }
        ),
    )
    monkeypatch.setattr(
        lead_gen_agent,
        "extract_lead_contacts",
        AsyncMock(
            return_value={
                "emails_extracted_count": 2,
                "leads": [
                    {
                        "company_name": "Apex Dental",
                        "email": "hello@apexdental.example.com",
                        "website": "https://apexdental.example.com",
                        "phone": "+15125551000",
                        "address": "100 Main St, Austin, TX",
                        "contact_name": "Apex Dental Team",
                    },
                    {
                        "company_name": "Summit Dental",
                        "email": "contact@summitdental.example.com",
                        "website": "https://summitdental.example.com",
                        "phone": "+15125551001",
                        "address": "112 Main St, Austin, TX",
                        "contact_name": "Summit Dental Team",
                    },
                ],
            }
        ),
    )
    monkeypatch.setattr(
        lead_gen_agent,
        "upsert_crm_leads",
        AsyncMock(
            return_value={
                "crm_leads_upserted_count": 2,
                "crm_leads": [
                    {
                        "lead_id": str(uuid4()),
                        "company_id": str(uuid4()),
                        "company_name": "Apex Dental",
                        "contact_name": "Apex Dental Team",
                        "email": "hello@apexdental.example.com",
                        "phone": "+15125551000",
                        "website": "https://apexdental.example.com",
                        "address": "100 Main St, Austin, TX",
                    },
                    {
                        "lead_id": str(uuid4()),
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
        "draft_outreach_emails",
        AsyncMock(
            return_value={
                "drafted_count": 2,
                "drafts": [
                    {
                        "lead_id": str(uuid4()),
                        "company_name": "Apex Dental",
                        "email": "hello@apexdental.example.com",
                        "subject": "Quick idea for Apex Dental",
                        "body": "Hi Apex Dental Team...",
                        "draft_status": "DRAFTED",
                    },
                    {
                        "lead_id": str(uuid4()),
                        "company_name": "Summit Dental",
                        "email": "contact@summitdental.example.com",
                        "subject": "Quick idea for Summit Dental",
                        "body": "Hi Summit Dental Team...",
                        "draft_status": "DRAFTED",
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
                        "lead_id": str(uuid4()),
                        "company_name": "Apex Dental",
                        "outreach_status": "PENDING_APPROVAL",
                    },
                    {
                        "lead_id": str(uuid4()),
                        "company_name": "Summit Dental",
                        "outreach_status": "PENDING_APPROVAL",
                    },
                ],
            }
        ),
    )

    out = await lead_gen_agent.run_lead_generation_pipeline(
        AsyncMock(), tenant_context=ctx, dto=dto
    )
    assert out["source_mode"] == "sandbox_mock"
    assert out["discovered_count"] == 2
    assert out["emails_extracted_count"] == 2
    assert out["crm_leads_upserted_count"] == 2
    assert out["drafted_count"] == 2
    assert out["pending_approval_count"] == 2
    assert out["sent_count"] == 0
