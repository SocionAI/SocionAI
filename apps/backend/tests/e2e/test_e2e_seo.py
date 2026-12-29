"""Backend E2E Suite: Prompt 36 Enterprise SEO & SMO Lifecycle, Sandbox Integrations, Celery & RLS Isolation."""

from __future__ import annotations

import asyncio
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
        summary=f"Register {prefix} owner for SEO E2E",
        json_body={
            "email": f"seo.{prefix}.{run_id}@socionai.example.com",
            "password": f"SeoStrongPass!{run_id}",
            "full_name": f"SEO {prefix.title()} Owner",
            "organization_name": f"SEO Org {prefix.title()} {run_id}",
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
async def test_seo_full_sandbox_lifecycle_celery_and_rls_isolation_e2e(
    api_client: TrackedClient,
    evidence: EvidenceRecorder,
    run_id: str,
) -> None:
    test_name = "test_seo_full_sandbox_lifecycle_celery_and_rls_isolation_e2e"

    admin_email = f"seo-admin-{run_id}@socionai.example.com"
    admin_pw = f"SeoAdminPass!{run_id}"
    await _ensure_platform_admin_account(admin_email, admin_pw, "SEO Platform Admin")
    admin_login = api_client.request(
        "POST",
        "/api/v1/auth/login",
        test_name=test_name,
        summary="Authenticate Platform Admin for SEO & catalogue seeding",
        json_body={"email": admin_email, "password": admin_pw},
    )
    assert admin_login.status_code == 200, admin_login.text
    admin_tok = admin_login.json()["data"]["access_token"]
    admin_org = admin_login.json()["data"]["default_organization_id"]

    seed_resp = api_client.request(
        "POST",
        "/api/v1/integrations/providers/seed",
        test_name=test_name,
        summary="Seed integration catalogue including google_search_console",
        token=admin_tok,
        org_id=admin_org,
    )
    assert seed_resp.status_code == 200, seed_resp.text

    tok_a, org_a = _register_and_subscribe_org(
        api_client, prefix="a", run_id=run_id, test_name=test_name
    )
    tok_b, org_b = _register_and_subscribe_org(
        api_client, prefix="b", run_id=run_id, test_name=test_name
    )

    biz_resp = api_client.request(
        "POST",
        "/api/v1/businesses",
        test_name=test_name,
        summary="Create SocionAI business for SEO & SMO E2E",
        token=tok_a,
        org_id=org_a,
        idempotency_key=str(uuid.uuid4()),
        json_body={"organization_id": org_a, "name": f"SocionAI Search Brand {run_id}"},
    )
    assert biz_resp.status_code == 201, biz_resp.text
    biz_id = biz_resp.json()["data"]["id"]

    # 1. SSRF metadata IP blocked on website creation
    ssrf_resp = api_client.request(
        "POST",
        "/api/v1/seo/websites",
        test_name=test_name,
        summary="Verify SSRF defense rejects cloud metadata endpoint on website create",
        token=tok_a,
        org_id=org_a,
        idempotency_key=str(uuid.uuid4()),
        json_body={
            "business_id": biz_id,
            "name": "Blocked Metadata Target",
            "website_url": "http://169.254.169.254/latest/meta-data/",
        },
    )
    assert ssrf_resp.status_code in (400, 422), ssrf_resp.text

    # 2. Connect Sandbox Google Search Console via generic OAuth flow
    gsc_auth = api_client.request(
        "POST",
        "/api/v1/integrations/providers/google_search_console/authorize",
        test_name=test_name,
        summary="Initiate sandbox Google Search Console OAuth PKCE authorization",
        token=tok_a,
        org_id=org_a,
        json_body={
            "redirect_uri": "http://localhost:3001/integrations/callback",
            "business_id": biz_id,
        },
    )
    assert gsc_auth.status_code in (200, 201), gsc_auth.text
    gsc_state = gsc_auth.json()["data"]["state"]
    assert "webmasters.readonly" in gsc_auth.json()["data"]["authorization_url"]

    gsc_cb = api_client.request(
        "POST",
        "/api/v1/integrations/oauth/callback/google_search_console",
        test_name=test_name,
        summary="Complete sandbox Google Search Console OAuth callback",
        token=tok_a,
        org_id=org_a,
        json_body={
            "state": gsc_state,
            "code": f"mock_gsc_{run_id}",
            "redirect_uri": "http://localhost:3001/integrations/callback",
        },
    )
    assert gsc_cb.status_code == 200, gsc_cb.text
    gsc_conn_id = gsc_cb.json()["data"]["connection"]["id"]

    # 3. Register Website & Domain Ownership Challenge + Sandbox Verification
    site_resp = api_client.request(
        "POST",
        "/api/v1/seo/websites",
        test_name=test_name,
        summary="Register customer website bound to sandbox GSC connection",
        token=tok_a,
        org_id=org_a,
        idempotency_key=str(uuid.uuid4()),
        json_body={
            "business_id": biz_id,
            "name": f"SocionAI Growth {run_id}",
            "website_url": "https://socionaigrowth.example.com",
            "preferred_domain_mode": "HTTPS_WWW",
            "gsc_connection_id": gsc_conn_id,
            "gsc_site_url": "sc-domain:socionaigrowth.example.com",
        },
    )
    assert site_resp.status_code == 201, site_resp.text
    site_id = site_resp.json()["data"]["id"]
    assert site_resp.json()["data"]["verification_status"] == "PENDING"

    domains_resp = api_client.request(
        "GET",
        f"/api/v1/seo/domains?website_id={site_id}",
        test_name=test_name,
        summary="Fetch auto-registered primary SEO domain",
        token=tok_a,
        org_id=org_a,
    )
    assert domains_resp.status_code == 200, domains_resp.text
    domain_id = domains_resp.json()["data"][0]["id"]

    chal_resp = api_client.request(
        "POST",
        f"/api/v1/seo/domains/{domain_id}/challenge",
        test_name=test_name,
        summary="Generate DNS_TXT ownership verification challenge",
        token=tok_a,
        org_id=org_a,
        json_body={"method": "DNS_TXT"},
    )
    assert chal_resp.status_code == 201, chal_resp.text

    verify_resp = api_client.request(
        "POST",
        f"/api/v1/seo/domains/{domain_id}/verify",
        test_name=test_name,
        summary="Verify domain ownership in sandbox test mode",
        token=tok_a,
        org_id=org_a,
        json_body={"simulate_verified": True},
    )
    assert verify_resp.status_code == 200, verify_resp.text
    assert verify_resp.json()["data"]["status"] == "VERIFIED"

    # 4. Run Synchronous Sandbox Website Audit + Async Celery Audit
    sync_audit = api_client.request(
        "POST",
        "/api/v1/seo/audits/run",
        test_name=test_name,
        summary="Run synchronous sandbox website SEO audit",
        token=tok_a,
        org_id=org_a,
        idempotency_key=str(uuid.uuid4()),
        json_body={"website_id": site_id, "max_pages": 5, "max_depth": 1, "run_async": False},
    )
    assert sync_audit.status_code == 201, sync_audit.text
    audit_job_id = sync_audit.json()["data"]["id"]
    assert sync_audit.json()["data"]["status"] == "COMPLETED"
    assert sync_audit.json()["data"]["pages_crawled"] >= 1

    audit_detail = api_client.request(
        "GET",
        f"/api/v1/seo/audits/{audit_job_id}",
        test_name=test_name,
        summary="Fetch website audit heuristic breakdown and recommendations",
        token=tok_a,
        org_id=org_a,
    )
    assert audit_detail.status_code == 200, audit_detail.text
    assert audit_detail.json()["data"]["result"]["overall_score"] > 0

    async_audit = api_client.request(
        "POST",
        "/api/v1/seo/audits/run",
        test_name=test_name,
        summary="Enqueue asynchronous website audit on Celery sync queue",
        token=tok_a,
        org_id=org_a,
        idempotency_key=str(uuid.uuid4()),
        json_body={"website_id": site_id, "max_pages": 3, "max_depth": 1, "run_async": True},
    )
    assert async_audit.status_code == 201, async_audit.text
    async_job_id = async_audit.json()["data"]["id"]

    final_async_status = async_audit.json()["data"]["status"]
    for _ in range(25):
        if final_async_status in ("COMPLETED", "FAILED"):
            break
        await asyncio.sleep(0.5)
        poll_resp = api_client.request(
            "GET",
            f"/api/v1/seo/audits/{async_job_id}",
            test_name=test_name,
            summary="Poll queued Celery SEO audit completion",
            token=tok_a,
            org_id=org_a,
        )
        assert poll_resp.status_code == 200, poll_resp.text
        final_async_status = poll_resp.json()["data"]["job"]["status"]
    assert final_async_status == "COMPLETED"

    # 5. Keywords, Provenance, Sandbox GSC Analytics & URL Inspection
    grp_resp = api_client.request(
        "POST",
        "/api/v1/seo/keyword-groups",
        test_name=test_name,
        summary="Create local SEO keyword group",
        token=tok_a,
        org_id=org_a,
        json_body={"website_id": site_id, "name": "Local Core", "intent_category": "LOCAL"},
    )
    assert grp_resp.status_code == 201, grp_resp.text
    group_id = grp_resp.json()["data"]["id"]

    kw_resp = api_client.request(
        "POST",
        "/api/v1/seo/keywords",
        test_name=test_name,
        summary="Create tracked keyword preserving UNAVAILABLE volume honesty",
        token=tok_a,
        org_id=org_a,
        json_body={
            "website_id": site_id,
            "keyword_group_id": group_id,
            "keyword_text": "enterprise seo platform",
            "intent_category": "COMMERCIAL",
        },
    )
    assert kw_resp.status_code == 201, kw_resp.text
    assert kw_resp.json()["data"]["volume_provenance"] == "UNAVAILABLE"

    gsc_perf = api_client.request(
        "GET",
        f"/api/v1/seo/websites/{site_id}/search-console?dimension=query&days=30",
        test_name=test_name,
        summary="Fetch sandbox GSC Search Analytics query metrics",
        token=tok_a,
        org_id=org_a,
    )
    assert gsc_perf.status_code == 200, gsc_perf.text
    assert gsc_perf.json()["data"]["available"] is True
    assert gsc_perf.json()["data"]["data_source"] == "GSC_SEARCH_ANALYTICS_SANDBOX"

    inspect_resp = api_client.request(
        "POST",
        f"/api/v1/seo/websites/{site_id}/url-inspect?inspection_url=https://socionaigrowth.example.com/",
        test_name=test_name,
        summary="Inspect URL via sandbox Search Console URL Inspection API",
        token=tok_a,
        org_id=org_a,
    )
    assert inspect_resp.status_code == 200, inspect_resp.text
    assert inspect_resp.json()["data"]["data_source"] == "GSC_URL_INSPECTION_SANDBOX"

    # 6. Local SEO, Competitor Snapshot, Honest/Sandbox Backlinks, SMO & AI Brief
    local_resp = api_client.request(
        "GET",
        f"/api/v1/seo/local-seo?business_id={biz_id}",
        test_name=test_name,
        summary="Analyze Local SEO NAP consistency",
        token=tok_a,
        org_id=org_a,
    )
    assert local_resp.status_code == 200, local_resp.text

    comp_resp = api_client.request(
        "POST",
        "/api/v1/seo/competitors",
        test_name=test_name,
        summary="Add competitor domain for public HTTP metadata comparison",
        token=tok_a,
        org_id=org_a,
        json_body={
            "website_id": site_id,
            "business_id": biz_id,
            "competitor_name": "Example Rival",
            "competitor_url": "https://socionai.example.com",
        },
    )
    assert comp_resp.status_code == 201, comp_resp.text
    comp_id = comp_resp.json()["data"]["id"]

    comp_snap = api_client.request(
        "POST",
        f"/api/v1/seo/competitors/{comp_id}/analyze",
        test_name=test_name,
        summary="Capture competitor public HTML metadata snapshot",
        token=tok_a,
        org_id=org_a,
    )
    assert comp_snap.status_code == 200, comp_snap.text
    assert comp_snap.json()["data"]["data_source"] == "PUBLIC_HTTP_METADATA"

    bl_unconf = api_client.request(
        "GET",
        f"/api/v1/seo/websites/{site_id}/backlinks",
        test_name=test_name,
        summary="Verify backlinks honestly report unavailable when unconfigured",
        token=tok_a,
        org_id=org_a,
    )
    assert bl_unconf.status_code == 200, bl_unconf.text
    assert bl_unconf.json()["data"]["available"] is False

    bl_cfg = api_client.request(
        "PUT",
        "/api/v1/seo/backlink-providers",
        test_name=test_name,
        summary="Configure encrypted sandbox_backlinks provider with masked secret",
        token=tok_a,
        org_id=org_a,
        json_body={
            "provider_key": "sandbox_backlinks",
            "display_name": "Sandbox Backlink Provider",
            "api_key": "sandbox-backlink-secret-key-9999",
            "is_enabled": True,
        },
    )
    assert bl_cfg.status_code == 200, bl_cfg.text
    assert bl_cfg.json()["data"]["has_api_key"] is True
    assert "9999" in (bl_cfg.json()["data"]["api_key_masked"] or "")
    assert "secret-key" not in (bl_cfg.json()["data"]["api_key_masked"] or "")

    bl_sync = api_client.request(
        "GET",
        f"/api/v1/seo/websites/{site_id}/backlinks?sync_now=true",
        test_name=test_name,
        summary="Synchronize sandbox backlink observations",
        token=tok_a,
        org_id=org_a,
    )
    assert bl_sync.status_code == 200, bl_sync.text
    assert bl_sync.json()["data"]["available"] is True
    assert bl_sync.json()["data"]["summary"]["referring_domains"] == 2

    smo_resp = api_client.request(
        "POST",
        "/api/v1/seo/smo/analyze",
        test_name=test_name,
        summary="Run 6-network SMO discoverability and bio completeness audit",
        token=tok_a,
        org_id=org_a,
        json_body={
            "business_id": biz_id,
            "platforms": ["facebook", "instagram", "linkedin", "x", "youtube", "pinterest"],
            "sample_caption": "Growing local visibility cleanly.",
        },
    )
    assert smo_resp.status_code == 200, smo_resp.text
    assert len(smo_resp.json()["data"]) == 6

    ai_resp = api_client.request(
        "POST",
        "/api/v1/seo/ai/optimize",
        test_name=test_name,
        summary="Generate FinOps-tracked editable AI SEO brief draft",
        token=tok_a,
        org_id=org_a,
        json_body={
            "website_id": site_id,
            "business_id": biz_id,
            "content_type": "SEO_BRIEF",
            "keywords": ["enterprise seo platform"],
        },
    )
    assert ai_resp.status_code == 200, ai_resp.text
    assert ai_resp.json()["data"]["requires_human_approval"] is True

    # 7. Dashboard, Export & Cross-Tenant Isolation + Admin Overview
    dash_resp = api_client.request(
        "GET",
        f"/api/v1/seo/dashboard?preset=last_30d&website_id={site_id}",
        test_name=test_name,
        summary="Fetch centralized SEO & SMO dashboard KPIs",
        token=tok_a,
        org_id=org_a,
    )
    assert dash_resp.status_code == 200, dash_resp.text
    assert dash_resp.json()["data"]["kpis"]["websites_monitored"] >= 1

    csv_resp = api_client.request(
        "POST",
        f"/api/v1/seo/reports/export?export_format=CSV&website_id={site_id}",
        test_name=test_name,
        summary="Export formula-safe SEO CSV report via Prompt 34 exporter",
        token=tok_a,
        org_id=org_a,
    )
    assert csv_resp.status_code == 200, csv_resp.text
    assert "Websites Monitored" in csv_resp.text

    cross_audit = api_client.request(
        "GET",
        f"/api/v1/seo/audits/{audit_job_id}",
        test_name=test_name,
        summary="Verify cross-tenant isolation blocks Tenant B from Tenant A SEO audit",
        token=tok_b,
        org_id=org_b,
    )
    assert cross_audit.status_code in (403, 404), cross_audit.text
    evidence.record_isolation(
        "SEO audit cross-tenant RLS/API isolation",
        404,
        cross_audit.status_code,
        cross_audit.status_code in (403, 404),
    )

    admin_seo = api_client.request(
        "GET",
        "/api/v1/platform/admin/seo/overview",
        test_name=test_name,
        summary="Verify Platform Admin SEO crawler governance overview without leaking raw keys",
        token=admin_tok,
    )
    assert admin_seo.status_code == 200, admin_seo.text
    assert admin_seo.json()["data"]["backlink_providers_configured"] >= 1
    assert "sandbox-backlink-secret-key-9999" not in admin_seo.text
