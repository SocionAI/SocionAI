"""
Backend E2E Suite (Prompt 29): Content Approval Workflows, Revision Loops,
Publishing Gate Bypass Prevention, Version Diff, Comments/Timeline, and Cross-Tenant Isolation.
"""

from __future__ import annotations

import uuid
from datetime import datetime, timedelta, timezone

from tests.e2e.conftest import EvidenceRecorder, TrackedClient
from tests.e2e.test_e2e_auth_tenancy_billing_business import _ensure_platform_admin_account


def _register_and_subscribe(
    api_client: TrackedClient,
    *,
    email: str,
    password: str,
    full_name: str,
    org_name: str,
    test_name: str,
) -> tuple[str, str, str]:
    resp = api_client.request(
        "POST",
        "/api/v1/auth/register",
        test_name=test_name,
        summary=f"Register E2E user {email}",
        json_body={
            "email": email,
            "password": password,
            "full_name": full_name,
            "organization_name": org_name,
            "org_type": "STANDARD",
        },
    )
    assert resp.status_code == 201, resp.text
    payload = resp.json()["data"]
    token = payload["access_token"]
    org_id = payload["default_organization_id"]
    user_id = payload["user"]["id"]

    checkout = api_client.request(
        "POST",
        "/api/v1/subscriptions/checkout",
        test_name=test_name,
        summary=f"Subscribe {org_name} to STARTER_MONTHLY plan via mock gateway",
        token=token,
        org_id=org_id,
        idempotency_key=str(uuid.uuid4()),
        json_body={
            "plan_code": "STARTER_MONTHLY",
            "billing_cycle": "MONTHLY",
            "payment_provider": "mock",
            "success_url": "http://localhost:3001/?ok=1",
            "cancel_url": "http://localhost:3001/?cancel=1",
        },
    )
    assert checkout.status_code == 200, checkout.text
    return token, org_id, user_id


async def test_end_to_end_approval_lifecycle_and_publish_gate_enforcement(
    api_client: TrackedClient,
    evidence: EvidenceRecorder,
    run_id: str,
) -> None:
    test_name = "test_end_to_end_approval_lifecycle_and_publish_gate_enforcement"

    admin_email = f"appr-admin-{run_id}@socionai.example.com"
    admin_pw = f"AdminAppr!{run_id}"
    await _ensure_platform_admin_account(admin_email, admin_pw, "Approvals Platform Admin")
    admin_login = api_client.request(
        "POST",
        "/api/v1/auth/login",
        test_name=test_name,
        summary="Authenticate Platform Admin to seed providers",
        json_body={"email": admin_email, "password": admin_pw},
    )
    assert admin_login.status_code == 200
    admin_token = admin_login.json()["data"]["access_token"]
    seed_resp = api_client.request(
        "POST",
        "/api/v1/integrations/providers/seed",
        test_name=test_name,
        summary="Seed integration providers for LinkedIn sandbox channel",
        token=admin_token,
    )
    assert seed_resp.status_code == 200

    token, org_id, owner_id = _register_and_subscribe(
        api_client,
        email=f"appr_owner_{run_id}@socionai-e2e.example.com",
        password="SocionAIStrongPassword#2026!",
        full_name="Approval Owner",
        org_name=f"Approval E2E Studio {run_id}",
        test_name=test_name,
    )
    other_token, other_org_id, _ = _register_and_subscribe(
        api_client,
        email=f"appr_outsider_{run_id}@socionai-e2e.example.com",
        password="SocionAIStrongPassword#2026!",
        full_name="Cross Tenant Outsider",
        org_name=f"Outsider Org {run_id}",
        test_name=test_name,
    )

    # 1. Create Business
    biz_resp = api_client.request(
        "POST",
        "/api/v1/businesses",
        test_name=test_name,
        summary="Create E2E business for approval governance",
        token=token,
        org_id=org_id,
        idempotency_key=str(uuid.uuid4()),
        json_body={
            "organization_id": org_id,
            "name": f"Approved Brand {run_id}",
            "country": "US",
            "timezone": "UTC",
        },
    )
    assert biz_resp.status_code in (200, 201), biz_resp.text
    biz_id = biz_resp.json()["data"]["id"]

    # 2. Connect Sandbox LinkedIn destination so publishing scheduler has an eligible channel target
    li_auth = api_client.request(
        "POST",
        "/api/v1/integrations/linkedin/oauth/authorize",
        test_name=test_name,
        summary="Authorize Sandbox LinkedIn connection for approval workflow E2E",
        token=token,
        org_id=org_id,
        json_body={
            "auth_profile": "COMMUNITY_MANAGEMENT",
            "business_id": biz_id,
            "redirect_uri": "http://localhost:3001/integrations/callback",
        },
    )
    assert li_auth.status_code == 200, li_auth.text
    li_cb = api_client.request(
        "POST",
        "/api/v1/integrations/linkedin/oauth/callback",
        test_name=test_name,
        summary="Complete Sandbox LinkedIn callback",
        token=token,
        org_id=org_id,
        json_body={
            "state": li_auth.json()["data"]["state"],
            "code": f"appr_li_{run_id}",
            "redirect_uri": "http://localhost:3001/integrations/callback",
        },
    )
    assert li_cb.status_code == 200, li_cb.text
    li_org_id = api_client.request(
        "GET",
        "/api/v1/integrations/linkedin/organizations",
        test_name=test_name,
        summary="List LinkedIn organization pages",
        token=token,
        org_id=org_id,
    ).json()["data"][0]["id"]
    li_map = api_client.request(
        "POST",
        "/api/v1/integrations/linkedin/mappings",
        test_name=test_name,
        summary="Map LinkedIn Organization Page to Business",
        token=token,
        org_id=org_id,
        json_body={
            "business_id": biz_id,
            "target_type": "ORGANIZATION",
            "linkedin_organization_db_id": li_org_id,
        },
    )
    assert li_map.status_code == 201, li_map.text

    dest_resp = api_client.request(
        "GET",
        f"/api/v1/publishing/destinations?business_id={biz_id}",
        test_name=test_name,
        summary="Fetch eligible publishing destinations",
        token=token,
        org_id=org_id,
    )
    assert dest_resp.status_code == 200
    dests = dest_resp.json()["data"]
    assert len(dests) >= 1
    dest = dests[0]

    # 3. Create Configurable Mandatory Final Approval Workflow
    wf_resp = api_client.request(
        "POST",
        "/api/v1/approvals/workflows",
        test_name=test_name,
        summary="Create configurable approval workflow",
        token=token,
        org_id=org_id,
        json_body={
            "name": f"Mandatory Governance {run_id}",
            "business_id": biz_id,
            "applicable_content_types": ["*"],
            "applicable_platforms": ["*"],
            "is_active": True,
            "is_default": True,
            "allow_self_approval": True,
            "allow_bulk_approval": True,
            "stages": [
                {
                    "stage_order": 1,
                    "stage_key": "brand_check",
                    "name": "Brand Lead Final Gate",
                    "stage_type": "SEQUENTIAL",
                    "is_mandatory": True,
                    "approval_rule": "MANDATORY_FINAL",
                    "mandatory_final_approver_user_id": owner_id,
                    "reviewer_targets": [
                        {
                            "target_type": "USER",
                            "target_id": owner_id,
                            "is_mandatory_final": True,
                        }
                    ],
                    "sla_hours": 24,
                    "reminder_hours_before_due": 4,
                }
            ],
        },
    )
    assert wf_resp.status_code == 201, wf_resp.text
    wf_id = wf_resp.json()["data"]["id"]

    # Cross-tenant workflow visibility isolation
    iso = api_client.request(
        "GET",
        "/api/v1/approvals/workflows",
        test_name=test_name,
        summary="Verify cross-tenant approval workflows isolated",
        token=other_token,
        org_id=other_org_id,
    )
    assert iso.status_code == 200
    assert all(w["id"] != wf_id for w in iso.json()["data"])
    evidence.record_isolation("Cross-org approval workflow visibility", 200, iso.status_code, True)

    future_iso = (datetime.now(timezone.utc) + timedelta(hours=3)).isoformat()

    # 4. Attempt direct publish bypass without approval -> MUST block with HTTP 409!
    bypass_resp = api_client.request(
        "POST",
        "/api/v1/publishing/schedules",
        test_name=test_name,
        summary="Verify direct immediate publish blocked when approval workflow active",
        token=token,
        org_id=org_id,
        idempotency_key=f"e2e-bypass-{run_id}",
        json_body={
            "business_id": biz_id,
            "title": "Unapproved Direct Bypass",
            "base_body": "Must not publish",
            "publish_now": True,
            "targets": [
                {
                    "provider_key": dest["provider_key"],
                    "external_account_ref_id": dest["external_account_ref_id"],
                }
            ],
        },
    )
    assert bypass_resp.status_code == 409, bypass_resp.text

    # 5. Create schedule reserving publishing slot & auto-submitting to approval
    sub_sched = api_client.request(
        "POST",
        "/api/v1/publishing/schedules",
        test_name=test_name,
        summary="Submit content schedule reserving slot for approval",
        token=token,
        org_id=org_id,
        idempotency_key=f"e2e-reserve-{run_id}",
        json_body={
            "business_id": biz_id,
            "title": "Governed Release v1",
            "base_body": "Initial release text.",
            "scheduled_at": future_iso,
            "timezone": "UTC",
            "submit_for_approval": True,
            "targets": [
                {
                    "provider_key": dest["provider_key"],
                    "external_account_ref_id": dest["external_account_ref_id"],
                }
            ],
        },
    )
    assert sub_sched.status_code in (200, 201), sub_sched.text
    sched_data = sub_sched.json()["data"]
    assert sched_data["aggregate_status"] == "PENDING_APPROVAL"
    inst_id = sched_data["active_approval_instance_id"]
    assert inst_id is not None

    # 6. Collaboration Comment + Request Revisions -> Edit (v2) -> Version Diff -> Resubmit -> Approve v2
    cmt_resp = api_client.request(
        "POST",
        "/api/v1/approvals/comments",
        test_name=test_name,
        summary="Reviewer leaves collaboration comment on v1",
        token=token,
        org_id=org_id,
        json_body={
            "instance_id": inst_id,
            "body": "Please refine the headline before launch.",
            "comment_type": "REVIEW",
        },
    )
    assert cmt_resp.status_code == 201, cmt_resp.text

    rev_resp = api_client.request(
        "POST",
        f"/api/v1/approvals/instances/{inst_id}/act",
        test_name=test_name,
        summary="Reviewer requests revisions",
        token=token,
        org_id=org_id,
        json_body={"action": "REQUEST_REVISION", "comment": "Clarify launch headline"},
    )
    assert rev_resp.status_code == 200, rev_resp.text
    assert rev_resp.json()["data"]["status"] == "REVISION_REQUESTED"

    edit_resp = api_client.request(
        "PATCH",
        f"/api/v1/publishing/schedules/{sched_data['id']}",
        test_name=test_name,
        summary="Creator updates copy creating v2",
        token=token,
        org_id=org_id,
        json_body={"title": "Governed Release v2", "base_body": "Updated clarified release text."},
    )
    assert edit_resp.status_code == 200, edit_resp.text
    assert edit_resp.json()["data"]["current_version_number"] == 2

    diff_resp = api_client.request(
        "GET",
        f"/api/v1/approvals/instances/{inst_id}/versions/compare?from_version=1&to_version=2",
        test_name=test_name,
        summary="Verify version diff between v1 and v2",
        token=token,
        org_id=org_id,
    )
    assert diff_resp.status_code == 200, diff_resp.text
    assert diff_resp.json()["data"]["has_changes"] is True
    assert len(diff_resp.json()["data"]["fields"]) >= 1

    resub_resp = api_client.request(
        "POST",
        f"/api/v1/approvals/instances/{inst_id}/resubmit",
        test_name=test_name,
        summary="Creator resubmits v2",
        token=token,
        org_id=org_id,
        json_body={"submission_notes": "Updated headline & body"},
    )
    assert resub_resp.status_code == 200, resub_resp.text
    assert resub_resp.json()["data"]["submitted_version_number"] == 2

    approve_resp = api_client.request(
        "POST",
        f"/api/v1/approvals/instances/{inst_id}/act",
        test_name=test_name,
        summary="Mandatory final approver grants sign-off on v2",
        token=token,
        org_id=org_id,
        json_body={"action": "APPROVE", "comment": "Approved v2 for release"},
    )
    assert approve_resp.status_code == 200, approve_resp.text
    assert approve_resp.json()["data"]["status"] == "APPROVED"
    assert approve_resp.json()["data"]["publish_gate_allowed"] is True

    # Cross-tenant isolation check on instance detail & schedule
    cross_inst = api_client.request(
        "GET",
        f"/api/v1/approvals/instances/{inst_id}",
        test_name=test_name,
        summary="Cross-tenant actor blocked from accessing approval instance",
        token=other_token,
        org_id=other_org_id,
    )
    assert cross_inst.status_code in (403, 404)
    evidence.record_isolation(
        "Cross-org approval instance access", 404, cross_inst.status_code, True
    )
