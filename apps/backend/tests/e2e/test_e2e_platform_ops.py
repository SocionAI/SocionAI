"""
Backend E2E Suite: Prompt 31 — Enterprise Environment Management, Release Governance,
Admin AI Provider Vault, Centralized Connections Overview, Dashboards & Support RLS.
"""

from __future__ import annotations

import uuid

from tests.e2e.conftest import EvidenceRecorder, TrackedClient
from tests.e2e.test_e2e_auth_tenancy_billing_business import _ensure_platform_admin_account


async def test_live_platform_ops_governance_dashboards_ai_vault_and_support_isolation(
    api_client: TrackedClient,
    evidence: EvidenceRecorder,
    run_id: str,
) -> None:
    test_name = "test_live_platform_ops_governance_dashboards_ai_vault_and_support_isolation"

    # 1. Public environment banner descriptor
    env_resp = api_client.request(
        "GET",
        "/api/v1/platform/environment",
        test_name=test_name,
        summary="Fetch public environment banner descriptor",
    )
    assert env_resp.status_code == 200, env_resp.text
    env_data = env_resp.json()["data"]
    assert env_data["environment_tier"] in ("DEV", "QA", "PROD", "SANDBOX")
    assert "feature_flags" in env_data

    # 2. Authenticate Platform Admin
    admin_email = f"ops-admin-{run_id}@socionai.example.com"
    admin_pw = f"OpsAdminPass!{run_id}"
    await _ensure_platform_admin_account(admin_email, admin_pw, "Platform Ops Admin")

    login_admin = api_client.request(
        "POST",
        "/api/v1/auth/login",
        test_name=test_name,
        summary="Authenticate Platform Admin for Control Center E2E",
        json_body={"email": admin_email, "password": admin_pw},
    )
    assert login_admin.status_code == 200, login_admin.text
    admin_token = login_admin.json()["data"]["access_token"]

    # 3. Admin Overview, Users, Monitoring, Environments & Test Catalog
    overview = api_client.request(
        "GET",
        "/api/v1/platform/admin/overview",
        test_name=test_name,
        summary="Load Admin unified platform overview dashboard",
        token=admin_token,
    )
    assert overview.status_code == 200, overview.text
    ov = overview.json()["data"]
    assert len(ov["release_governance"]["environments"]) == 3

    # 4. Automated Change Impact Release Registration + QA Test Gate + Approval + Deployment
    rel_tag = f"v1.31.99-e2e-{run_id}"
    rel_resp = api_client.request(
        "POST",
        "/api/v1/platform/releases",
        test_name=test_name,
        summary="Register platform release & compute change impact matrix",
        token=admin_token,
        json_body={
            "release_tag": rel_tag,
            "version": "1.31.99",
            "commit_sha": f"e2e{run_id}",
            "branch_name": "dev",
            "source_env": "DEV",
            "target_env": "QA",
            "title": "Prompt 31 Live E2E Release",
            "changed_files": [
                "apps/backend/app/modules/platform_ops/router.py",
                "apps/web-customer/src/app/page.tsx",
                "apps/mobile/app/(tabs)/index.tsx",
            ],
        },
    )
    assert rel_resp.status_code == 201, rel_resp.text
    rel_data = rel_resp.json()["data"]
    release_id = rel_data["id"]
    assert "platform_ops" in rel_data["impacted_modules_json"]
    assert "mobile_unit" in rel_data["required_test_suites_json"]

    # Record passing test gate on DEV
    tr_resp = api_client.request(
        "POST",
        "/api/v1/platform/tests/runs",
        test_name=test_name,
        summary="Record passing test suite execution for DEV->QA promotion",
        token=admin_token,
        json_body={
            "environment_key": "DEV",
            "release_id": release_id,
            "suite_key": "backend_unit",
            "status": "PASSED",
            "total_tests": 460,
            "passed_tests": 460,
            "failed_tests": 0,
            "commit_sha": f"e2e{run_id}",
        },
    )
    assert tr_resp.status_code == 201, tr_resp.text

    # Record verified backup
    bk_resp = api_client.request(
        "POST",
        "/api/v1/platform/backups",
        test_name=test_name,
        summary="Record verified QA backup snapshot",
        token=admin_token,
        json_body={
            "environment_key": "QA",
            "backup_label": f"e2e-qa-bk-{run_id}",
            "backup_type": "PRE_DEPLOY",
            "storage_location": f"backups/e2e_qa_{run_id}.sql",
            "mark_verified": True,
        },
    )
    assert bk_resp.status_code == 201, bk_resp.text
    backup_id = bk_resp.json()["data"]["id"]

    # Request promotion -> attempt blocked deploy before approval -> approve -> deploy
    promo_resp = api_client.request(
        "POST",
        "/api/v1/platform/promotions",
        test_name=test_name,
        summary="Submit DEV -> QA promotion request",
        token=admin_token,
        json_body={"release_id": release_id, "from_env": "DEV", "to_env": "QA"},
    )
    assert promo_resp.status_code == 201, promo_resp.text
    promo_id = promo_resp.json()["data"]["id"]

    blocked_deploy = api_client.request(
        "POST",
        "/api/v1/platform/deployments",
        test_name=test_name,
        summary="Verify QA deploy is blocked before approval",
        token=admin_token,
        json_body={
            "environment_key": "QA",
            "release_id": release_id,
            "promotion_request_id": promo_id,
        },
    )
    assert blocked_deploy.status_code in (400, 422), blocked_deploy.text

    approve_resp = api_client.request(
        "POST",
        f"/api/v1/platform/promotions/{promo_id}/decision",
        test_name=test_name,
        summary="Approve DEV -> QA promotion",
        token=admin_token,
        json_body={"decision": "APPROVED", "comment": "E2E QA approval verified"},
    )
    assert approve_resp.status_code == 200, approve_resp.text
    assert approve_resp.json()["data"]["status"] == "APPROVED"

    qa_deploy = api_client.request(
        "POST",
        "/api/v1/platform/deployments",
        test_name=test_name,
        summary="Queue approved QA deployment without claiming remote execution",
        token=admin_token,
        json_body={
            "environment_key": "QA",
            "release_id": release_id,
            "promotion_request_id": promo_id,
            "pre_deploy_backup_id": backup_id,
        },
    )
    assert qa_deploy.status_code == 201, qa_deploy.text
    assert qa_deploy.json()["data"]["status"] == "QUEUED"
    assert qa_deploy.json()["data"]["completed_at"] is None

    # 5. Admin AI Provider Vault Configuration + Zero Plaintext Leakage
    secret_key = f"AIzaSyE2EAdminKey{run_id}SecretValue"
    ai_cfg = api_client.request(
        "PUT",
        "/api/v1/ai/admin/providers/gemini",
        test_name=test_name,
        summary="Save encrypted Gemini platform key in Admin vault",
        token=admin_token,
        json_body={
            "default_priority": 10,
            "default_timeout_seconds": 25.0,
            "platform_api_key": secret_key,
        },
    )
    assert ai_cfg.status_code == 200, ai_cfg.text
    assert secret_key not in ai_cfg.text

    ai_ov = api_client.request(
        "GET",
        "/api/v1/ai/admin/overview",
        test_name=test_name,
        summary="Verify Admin AI overview never returns plaintext secret",
        token=admin_token,
    )
    assert ai_ov.status_code == 200, ai_ov.text
    assert secret_key not in ai_ov.text

    clear_cfg = api_client.request(
        "PUT",
        "/api/v1/ai/admin/providers/gemini",
        test_name=test_name,
        summary="Clear E2E Gemini vault key cleanly",
        token=admin_token,
        json_body={"clear_platform_api_key": True},
    )
    assert clear_cfg.status_code == 200

    # 6. Customer & Agency Dashboards, Connections Overview & Support Ticket RLS Isolation
    reg_a = api_client.request(
        "POST",
        "/api/v1/auth/register",
        test_name=test_name,
        summary="Register Tenant A owner for dashboard, connections hub & support RLS test",
        json_body={
            "email": f"ops-cust-a-{run_id}@e2e.example.com",
            "password": f"OpsCustPass!{run_id}",
            "full_name": "Ops Customer A",
            "organization_name": f"Ops Tenant A {run_id}",
            "org_type": "AGENCY",
        },
    )
    assert reg_a.status_code == 201, reg_a.text
    tok_a = reg_a.json()["data"]["access_token"]
    org_a = reg_a.json()["data"]["default_organization_id"]

    reg_b = api_client.request(
        "POST",
        "/api/v1/auth/register",
        test_name=test_name,
        summary="Register Tenant B owner for cross-tenant support ticket isolation check",
        json_body={
            "email": f"ops-cust-b-{run_id}@e2e.example.com",
            "password": f"OpsCustPass!{run_id}",
            "full_name": "Ops Customer B",
            "organization_name": f"Ops Tenant B {run_id}",
            "org_type": "STANDARD",
        },
    )
    assert reg_b.status_code == 201, reg_b.text
    tok_b = reg_b.json()["data"]["access_token"]
    org_b = reg_b.json()["data"]["default_organization_id"]

    cust_dash = api_client.request(
        "GET",
        "/api/v1/platform/dashboard/customer",
        test_name=test_name,
        summary="Fetch Customer operational growth dashboard",
        token=tok_a,
        org_id=org_a,
    )
    assert cust_dash.status_code == 200, cust_dash.text

    ag_dash = api_client.request(
        "GET",
        "/api/v1/platform/dashboard/agency",
        test_name=test_name,
        summary="Fetch Agency portfolio dashboard",
        token=tok_a,
        org_id=org_a,
    )
    assert ag_dash.status_code == 200, ag_dash.text
    assert ag_dash.json()["data"]["is_agency_org"] is True

    conn_hub = api_client.request(
        "GET",
        "/api/v1/integrations/overview",
        test_name=test_name,
        summary="Fetch centralized social connections hub overview",
        token=tok_a,
        org_id=org_a,
    )
    assert conn_hub.status_code == 200, conn_hub.text
    assert len(conn_hub.json()["data"]["providers"]) >= 10

    t_create = api_client.request(
        "POST",
        "/api/v1/support/tickets",
        test_name=test_name,
        summary="Create Tenant A support diagnostic ticket",
        token=tok_a,
        org_id=org_a,
        idempotency_key=str(uuid.uuid4()),
        json_body={
            "subject": f"E2E Isolation Diagnostic Ticket {run_id}",
            "category": "TECHNICAL",
            "priority": "NORMAL",
            "description": "Tenant A confidential support diagnostic payload.",
        },
    )
    assert t_create.status_code == 201, t_create.text
    ticket_num = t_create.json()["data"]["ticket_number"]

    t_list_b = api_client.request(
        "GET",
        "/api/v1/support/tickets",
        test_name=test_name,
        summary="Verify Tenant B cannot list Tenant A support tickets via PostgreSQL FORCE RLS",
        token=tok_b,
        org_id=org_b,
    )
    assert t_list_b.status_code == 200, t_list_b.text
    nums_b = [item["ticket_number"] for item in t_list_b.json()["data"]]
    assert ticket_num not in nums_b
    evidence.record_isolation(
        "Tenant B GET /api/v1/support/tickets isolated from Tenant A ticket",
        200,
        t_list_b.status_code,
        ticket_num not in nums_b,
    )
