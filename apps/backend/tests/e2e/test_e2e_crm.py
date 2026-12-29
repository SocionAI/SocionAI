"""Backend E2E Suite: Prompt 35 Enterprise CRM, Leads, Pipelines, Segmentation, Comms & RLS Isolation."""

from __future__ import annotations

import uuid

import pytest

from tests.e2e.conftest import EvidenceRecorder, TrackedClient
from tests.e2e.test_e2e_auth_tenancy_billing_business import _ensure_platform_admin_account


def _register_and_subscribe_org(
    api_client: TrackedClient,
    *,
    prefix: str,
    run_id: str,
    test_name: str,
) -> tuple[str, str]:
    reg = api_client.request(
        "POST",
        "/api/v1/auth/register",
        test_name=test_name,
        summary=f"Register {prefix} user for CRM E2E",
        json_body={
            "email": f"crm.{prefix}.{run_id}@socionai.example.com",
            "password": f"CrmStrongPass!{run_id}",
            "full_name": f"CRM {prefix.title()} Owner",
            "organization_name": f"CRM Org {prefix.title()} {run_id}",
            "org_type": "STANDARD",
        },
    )
    assert reg.status_code == 201, reg.text
    session = reg.json()["data"]
    token = session["access_token"]
    org_id = session["default_organization_id"]

    checkout = api_client.request(
        "POST",
        "/api/v1/subscriptions/checkout",
        test_name=test_name,
        summary=f"Subscribe {prefix} org to STARTER_MONTHLY",
        token=token,
        org_id=org_id,
        idempotency_key=str(uuid.uuid4()),
        json_body={
            "plan_code": "STARTER_MONTHLY",
            "billing_cycle": "MONTHLY",
            "payment_provider": "mock",
            "success_url": "http://localhost:3001/?billing=ok",
            "cancel_url": "http://localhost:3001/?billing=cancel",
        },
    )
    assert checkout.status_code in (200, 201), checkout.text
    return token, org_id


@pytest.mark.asyncio
async def test_crm_lifecycle_pipeline_and_tenant_isolation_e2e(
    api_client: TrackedClient,
    evidence: EvidenceRecorder,
    run_id: str,
) -> None:
    test_name = "test_crm_lifecycle_pipeline_and_tenant_isolation_e2e"
    owner_tok, org_a_id = _register_and_subscribe_org(
        api_client, prefix="a", run_id=run_id, test_name=test_name
    )
    tok_b, org_b_id = _register_and_subscribe_org(
        api_client, prefix="b", run_id=run_id, test_name=test_name
    )

    comp_resp = api_client.request(
        "POST",
        "/api/v1/crm/companies",
        test_name=test_name,
        summary="Create CRM Company in Tenant A",
        token=owner_tok,
        org_id=org_a_id,
        json_body={"name": f"E2E CRM Co {run_id}", "country": "US"},
    )
    assert comp_resp.status_code in (200, 201), comp_resp.text
    company_id = comp_resp.json()["data"]["id"]

    contact_resp = api_client.request(
        "POST",
        "/api/v1/crm/contacts",
        test_name=test_name,
        summary="Create opted-in CRM Contact in Tenant A",
        token=owner_tok,
        org_id=org_a_id,
        json_body={
            "company_id": company_id,
            "full_name": f"Jordan E2E {run_id}",
            "email": f"jordan.{run_id}@example.com",
            "phone_e164": "+14155550199",
            "consent_status": "OPTED_IN",
            "tags_json": ["e2e"],
        },
    )
    assert contact_resp.status_code in (200, 201), contact_resp.text
    contact_id = contact_resp.json()["data"]["id"]

    lead_resp = api_client.request(
        "POST",
        "/api/v1/crm/leads",
        test_name=test_name,
        summary="Capture CRM Lead in Tenant A",
        token=owner_tok,
        org_id=org_a_id,
        idempotency_key=str(uuid.uuid4()),
        json_body={
            "contact_id": contact_id,
            "company_id": company_id,
            "full_name": f"Jordan E2E {run_id}",
            "email": f"jordan.{run_id}@example.com",
            "source_key": "WEBSITE_FORM",
            "consent_status": "OPTED_IN",
            "create_contact_if_missing": False,
        },
    )
    assert lead_resp.status_code in (200, 201), lead_resp.text
    lead_id = lead_resp.json()["data"]["id"]

    conv_resp = api_client.request(
        "POST",
        f"/api/v1/crm/leads/{lead_id}/convert",
        test_name=test_name,
        summary="Convert CRM Lead to Opportunity",
        token=owner_tok,
        org_id=org_a_id,
        idempotency_key=str(uuid.uuid4()),
        json_body={
            "opportunity_title": f"E2E Expansion {run_id}",
            "amount_cents": 120000,
        },
    )
    assert conv_resp.status_code in (200, 201), conv_resp.text
    assert conv_resp.json()["data"]["opportunity_id"]

    cross_ct = api_client.request(
        "GET",
        f"/api/v1/crm/contacts/{contact_id}/timeline",
        test_name=test_name,
        summary="Verify cross-tenant CRM contact isolation",
        token=tok_b,
        org_id=org_b_id,
    )
    assert cross_ct.status_code in (403, 404), cross_ct.text
    evidence.record_isolation(
        "CRM contact timeline cross-tenant isolation",
        404,
        cross_ct.status_code,
        cross_ct.status_code in (403, 404),
    )

    tl_resp = api_client.request(
        "GET",
        f"/api/v1/crm/contacts/{contact_id}/timeline",
        test_name=test_name,
        summary="Verify Customer 360 Timeline",
        token=owner_tok,
        org_id=org_a_id,
    )
    assert tl_resp.status_code == 200, tl_resp.text

    analytics_resp = api_client.request(
        "GET",
        "/api/v1/crm/analytics",
        test_name=test_name,
        summary="Verify CRM Analytics endpoint",
        token=owner_tok,
        org_id=org_a_id,
    )
    assert analytics_resp.status_code == 200, analytics_resp.text
    assert analytics_resp.json()["data"]["total_contacts"] >= 1

    admin_email = f"crm-admin-{run_id}@socionai.example.com"
    admin_pw = f"CrmAdminPass!{run_id}"
    await _ensure_platform_admin_account(admin_email, admin_pw, "CRM Platform Admin")
    login_admin = api_client.request(
        "POST",
        "/api/v1/auth/login",
        test_name=test_name,
        summary="Authenticate Platform Admin for CRM governance E2E",
        json_body={"email": admin_email, "password": admin_pw},
    )
    assert login_admin.status_code == 200, login_admin.text
    admin_tok = login_admin.json()["data"]["access_token"]
    admin_crm = api_client.request(
        "GET",
        "/api/v1/crm/admin/overview",
        test_name=test_name,
        summary="Verify Platform Admin non-PII CRM governance overview",
        token=admin_tok,
    )
    assert admin_crm.status_code == 200, admin_crm.text
    assert admin_crm.json()["data"]["total_contacts"] >= 1
