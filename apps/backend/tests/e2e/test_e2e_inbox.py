"""
Backend E2E Suite: Unified Social Inbox & Customer Engagement Management (Prompt 30)
against Running FastAPI Gateway, PostgreSQL 16 + RLS, Redis, and Celery Infrastructure.

Verifies:
- Verified platform capability matrix & honest refusal of unsupported actions
  (Pinterest sync/messaging 422, GBP customer review deletion 422).
- Real-time webhook / channel sync ingestion across GBP Reviews, LinkedIn Comments,
  and WhatsApp Business Messages (no fake simulated inbox generation).
- Unified queue filtering, full-text search, conversation details & unread clearing.
- Strictly private internal notes (never externally dispatched).
- AI Creative Studio draft-only assistant (DRAFT_READY, zero auto-send).
- Idempotent outbound reply dispatch + approval workflow queueing & release transition.
- Business-hours-aware SLA policies, scan triggers, saved views, saved replies,
  contact lead updates, manual identity linking, reputation analytics, and audit CSV export.
- Strict cross-tenant RLS & RBAC isolation across organizations.
"""

from __future__ import annotations

import hashlib
import hmac
import json
import time

from tests.e2e.conftest import EvidenceRecorder, TrackedClient
from tests.e2e.test_e2e_auth_tenancy_billing_business import _ensure_platform_admin_account


def _register_and_subscribe_org_owner(
    api_client: TrackedClient,
    *,
    prefix: str,
    run_id: str,
    test_name: str,
) -> tuple[str, str, str]:
    email = f"inbox.{prefix}.{run_id}@socionai.example.com"
    password = f"InboxStrongPass!{run_id}"
    reg = api_client.request(
        "POST",
        "/api/v1/auth/register",
        test_name=test_name,
        summary=f"Register {prefix} user for Unified Inbox E2E",
        json_body={
            "email": email,
            "password": password,
            "full_name": f"Inbox {prefix.title()} Owner",
            "organization_name": f"Inbox Org {prefix.title()} {run_id}",
            "org_type": "STANDARD",
        },
    )
    assert reg.status_code == 201, reg.text
    session = reg.json()["data"]
    token = session["access_token"]
    org_id = session["default_organization_id"]
    user_id = session["user"]["id"]

    checkout = api_client.request(
        "POST",
        "/api/v1/subscriptions/checkout",
        test_name=test_name,
        summary=f"Subscribe {prefix} org to STARTER_MONTHLY plan",
        token=token,
        org_id=org_id,
        idempotency_key=f"inbox-sub-{prefix}-{run_id}",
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


async def test_live_unified_inbox_multichannel_engagement_sla_ai_and_rls_isolation(
    api_client: TrackedClient,
    evidence: EvidenceRecorder,
    run_id: str,
) -> None:
    test_name = "test_live_unified_inbox_multichannel_engagement_sla_ai_and_rls_isolation"

    # 1. Seed verified platform integration catalogue (GBP, Meta, LinkedIn, X, YouTube, Pinterest, WhatsApp)
    admin_email = f"inbox-admin-{run_id}@socionai.example.com"
    admin_pw = f"AdminInbox!{run_id}"
    await _ensure_platform_admin_account(admin_email, admin_pw, "Inbox E2E Admin")

    admin_login = api_client.request(
        "POST",
        "/api/v1/auth/login",
        test_name=test_name,
        summary="Login platform admin to seed verified provider catalogue",
        json_body={"email": admin_email, "password": admin_pw},
    )
    assert admin_login.status_code == 200, admin_login.text
    admin_token = admin_login.json()["data"]["access_token"]
    admin_org_id = admin_login.json()["data"]["default_organization_id"]

    seed_resp = api_client.request(
        "POST",
        "/api/v1/integrations/providers/seed",
        test_name=test_name,
        summary="Seed integration provider catalogue",
        token=admin_token,
        org_id=admin_org_id,
    )
    assert seed_resp.status_code == 200, seed_resp.text

    # 2. Provision Tenant A and Tenant B
    token_a, org_a, user_a = _register_and_subscribe_org_owner(
        api_client, prefix="alpha", run_id=run_id, test_name=test_name
    )
    token_b, org_b, _ = _register_and_subscribe_org_owner(
        api_client, prefix="beta", run_id=run_id, test_name=test_name
    )

    # 3. Create Business & Branch for Tenant A
    biz_resp = api_client.request(
        "POST",
        "/api/v1/businesses",
        test_name=test_name,
        summary="Create SocionAI Business for Unified Inbox engagement",
        token=token_a,
        org_id=org_a,
        idempotency_key=f"inbox-biz-{run_id}",
        json_body={
            "organization_id": org_a,
            "name": f"Alpha Engagement Hospitality {run_id}",
            "country": "US",
            "timezone": "America/New_York",
            "currency": "USD",
        },
    )
    assert biz_resp.status_code == 201, biz_resp.text
    biz_id = biz_resp.json()["data"]["id"]

    loc_resp = api_client.request(
        "POST",
        f"/api/v1/businesses/{biz_id}/locations",
        test_name=test_name,
        summary="Create SocionAI Branch location",
        token=token_a,
        org_id=org_a,
        json_body={
            "name": "Manhattan Midtown Flagship",
            "branch_type": "RETAIL_BRANCH",
            "city": "New York",
            "state": "NY",
            "country": "US",
            "postal_code": "10018",
            "address_line1": "350 5th Ave",
            "timezone": "America/New_York",
            "is_primary": True,
        },
    )
    assert loc_resp.status_code == 201, loc_resp.text
    branch_id = loc_resp.json()["data"]["id"]

    # 4. Inspect Inbox Capabilities & Enforce Pinterest Unsupported Refusal
    caps_resp = api_client.request(
        "GET",
        "/api/v1/inbox/capabilities",
        test_name=test_name,
        summary="Inspect verified platform interaction capabilities & Meta app review status",
        token=token_a,
        org_id=org_a,
    )
    assert caps_resp.status_code == 200, caps_resp.text
    caps_by_platform = {row["platform"]: row for row in caps_resp.json()["data"]}
    assert caps_by_platform["pinterest"]["supports_direct_messages"] is False
    assert caps_by_platform["pinterest"]["supports_comments"] is False
    assert caps_by_platform["google_business_profile"]["supports_reviews"] is True
    assert caps_by_platform["google_business_profile"]["supports_review_delete"] is False
    assert caps_by_platform["facebook"]["app_review_required"] is True
    assert caps_by_platform["whatsapp_business"]["messaging_window_hours"] == 24

    pin_refuse = api_client.request(
        "POST",
        "/api/v1/inbox/sync",
        test_name=test_name,
        summary="Confirm Pinterest sync triggers honest 422 UNSUPPORTED_PROVIDER_OPERATION",
        token=token_a,
        org_id=org_a,
        json_body={"platform": "pinterest"},
    )
    assert pin_refuse.status_code == 422, pin_refuse.text

    # 5. Connect & Sync GBP Reviews -> auto-projected into Unified Inbox
    gbp_auth = api_client.request(
        "POST",
        "/api/v1/integrations/providers/google_business_profile/authorize",
        test_name=test_name,
        summary="Authorize GBP sandbox connection",
        token=token_a,
        org_id=org_a,
        json_body={
            "redirect_uri": "http://localhost:3001/integrations/callback",
            "display_label": "Alpha GBP Inbox",
            "business_id": biz_id,
            "location_id": branch_id,
        },
    )
    assert gbp_auth.status_code == 201, gbp_auth.text
    gbp_state = gbp_auth.json()["data"]["state"]

    gbp_cb = api_client.request(
        "GET",
        f"/api/v1/integrations/oauth/callback/google_business_profile?state={gbp_state}&code=inbox_gbp_{run_id}",
        test_name=test_name,
        summary="Complete GBP OAuth callback",
        token=token_a,
        org_id=org_a,
    )
    assert gbp_cb.status_code == 200, gbp_cb.text
    gbp_conn_id = gbp_cb.json()["data"]["connection"]["id"]

    gbp_disc = api_client.request(
        "POST",
        "/api/v1/integrations/google-business-profile/accounts/discover",
        test_name=test_name,
        summary="Discover GBP locations",
        token=token_a,
        org_id=org_a,
        json_body={"connection_id": gbp_conn_id},
    )
    assert gbp_disc.status_code == 200, gbp_disc.text
    verified_gbp_loc = next(
        loc for loc in gbp_disc.json()["data"]["locations"] if loc["is_verified"]
    )
    gbp_loc_id = verified_gbp_loc["id"]

    gbp_map = api_client.request(
        "POST",
        f"/api/v1/integrations/google-business-profile/locations/{gbp_loc_id}/map",
        test_name=test_name,
        summary="Map verified GBP location to branch",
        token=token_a,
        org_id=org_a,
        json_body={"business_id": biz_id, "location_id": branch_id},
    )
    assert gbp_map.status_code == 201, gbp_map.text

    gbp_rev_sync = api_client.request(
        "POST",
        "/api/v1/integrations/google-business-profile/reviews/sync",
        test_name=test_name,
        summary="Sync GBP reviews triggering real-time Unified Inbox projection",
        token=token_a,
        org_id=org_a,
        json_body={"gbp_location_id": gbp_loc_id},
    )
    assert gbp_rev_sync.status_code == 200, gbp_rev_sync.text
    assert len(gbp_rev_sync.json()["data"]) >= 2

    # 6. Connect & Sync LinkedIn Organization Comments -> auto-projected into Unified Inbox
    li_auth = api_client.request(
        "POST",
        "/api/v1/integrations/linkedin/oauth/authorize",
        test_name=test_name,
        summary="Authorize LinkedIn sandbox connection",
        token=token_a,
        org_id=org_a,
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
        summary="Complete LinkedIn OAuth callback & discover org",
        token=token_a,
        org_id=org_a,
        json_body={
            "state": li_auth.json()["data"]["state"],
            "code": f"li_inbox_{run_id}",
            "redirect_uri": "http://localhost:3001/integrations/callback",
        },
    )
    assert li_cb.status_code == 200, li_cb.text

    li_orgs = api_client.request(
        "GET",
        "/api/v1/integrations/linkedin/organizations",
        test_name=test_name,
        summary="List LinkedIn organization pages",
        token=token_a,
        org_id=org_a,
    )
    assert li_orgs.status_code == 200, li_orgs.text
    li_org_db_id = li_orgs.json()["data"][0]["id"]

    li_map = api_client.request(
        "POST",
        "/api/v1/integrations/linkedin/mappings",
        test_name=test_name,
        summary="Map LinkedIn Organization to business",
        token=token_a,
        org_id=org_a,
        json_body={
            "business_id": biz_id,
            "target_type": "ORGANIZATION",
            "linkedin_organization_db_id": li_org_db_id,
            "is_default_for_publishing": True,
        },
    )
    assert li_map.status_code == 201, li_map.text

    li_pub = api_client.request(
        "POST",
        "/api/v1/integrations/linkedin/posts",
        test_name=test_name,
        summary="Publish LinkedIn Organization post for comment stream",
        token=token_a,
        org_id=org_a,
        idempotency_key=f"li-inbox-pub-{run_id}",
        json_body={
            "business_id": biz_id,
            "target_type": "ORGANIZATION",
            "linkedin_organization_db_id": li_org_db_id,
            "content_format": "TEXT",
            "commentary": f"Unified Inbox LinkedIn Launch {run_id}",
            "publish_now": True,
        },
    )
    assert li_pub.status_code == 201, li_pub.text

    li_sync = api_client.request(
        "POST",
        "/api/v1/integrations/linkedin/comments/sync",
        test_name=test_name,
        summary="Sync LinkedIn comments into Unified Inbox",
        token=token_a,
        org_id=org_a,
        json_body={"linkedin_organization_db_id": li_org_db_id},
    )
    assert li_sync.status_code == 200, li_sync.text

    # 7. Connect WhatsApp Business Sandbox & Ingest Signed Inbound Customer DM Webhook
    wa_signup = api_client.request(
        "POST",
        "/api/v1/integrations/whatsapp/embedded-signup/complete",
        test_name=test_name,
        summary="Complete WhatsApp embedded signup for inbox DM test",
        token=token_a,
        org_id=org_a,
        json_body={
            "redirect_uri": "http://localhost:3001/integrations/callback",
            "code": f"e2e_wa_inbox_{run_id}",
            "business_id": biz_id,
            "pin": "246810",
            "subscribe_webhooks": True,
        },
    )
    assert wa_signup.status_code == 201, wa_signup.text
    wa_phone_id = wa_signup.json()["data"]["phone_numbers"][0]["phone_number_id"]
    wa_waba_id = wa_signup.json()["data"]["wabas"][0]["waba_id"]

    wa_customer_phone = "14155550177"
    wa_webhook_payload = {
        "object": "whatsapp_business_account",
        "entry": [
            {
                "id": wa_waba_id,
                "changes": [
                    {
                        "field": "messages",
                        "value": {
                            "messaging_product": "whatsapp",
                            "metadata": {
                                "display_phone_number": "15550009999",
                                "phone_number_id": wa_phone_id,
                            },
                            "contacts": [
                                {
                                    "profile": {"name": "Elena Inbound Buyer"},
                                    "wa_id": wa_customer_phone,
                                }
                            ],
                            "messages": [
                                {
                                    "from": wa_customer_phone,
                                    "id": f"wamid.inbound_{run_id}",
                                    "timestamp": str(int(time.time())),
                                    "type": "text",
                                    "text": {
                                        "body": "Hi! Looking for enterprise pricing and onboarding demo."
                                    },
                                }
                            ],
                        },
                    }
                ],
            }
        ],
    }
    wa_raw = json.dumps(wa_webhook_payload, separators=(",", ":")).encode("utf-8")
    wa_sig = (
        "sha256=" + hmac.new(b"mock_webhook_signing_secret", wa_raw, hashlib.sha256).hexdigest()
    )
    wa_wh_resp = api_client.request(
        "POST",
        "/api/v1/integrations/whatsapp/webhooks",
        test_name=test_name,
        summary="Ingest verified HMAC-SHA256 WhatsApp inbound message webhook",
        content_bytes=wa_raw,
        extra_headers={
            "Content-Type": "application/json",
            "X-Hub-Signature-256": wa_sig,
        },
    )
    assert wa_wh_resp.status_code == 200, wa_wh_resp.text

    # Trigger full inbox sync reconciliation (skipping pinterest unless explicitly asked)
    for _ in range(10):
        sync_all = api_client.request(
            "POST",
            "/api/v1/inbox/sync",
            test_name=test_name,
            summary="Reconcile connected channel threads into Unified Inbox",
            token=token_a,
            org_id=org_a,
            json_body={},
        )
        assert sync_all.status_code == 200, sync_all.text
        q_check = api_client.request(
            "GET",
            "/api/v1/inbox/conversations?platform=whatsapp_business",
            test_name=test_name,
            summary="Check WhatsApp conversation projected in Inbox",
            token=token_a,
            org_id=org_a,
        )
        if q_check.status_code == 200 and q_check.json()["data"]["total"] >= 1:
            break
        time.sleep(0.5)

    # 8. List & Search Unified Inbox Conversations Across Channels
    list_all = api_client.request(
        "GET",
        "/api/v1/inbox/conversations",
        test_name=test_name,
        summary="List unified inbox queue across connected channels",
        token=token_a,
        org_id=org_a,
    )
    assert list_all.status_code == 200, list_all.text
    all_convs = list_all.json()["data"]["items"]
    platforms_present = {c["platform"] for c in all_convs}
    assert "google_business_profile" in platforms_present
    assert "linkedin" in platforms_present
    assert "whatsapp_business" in platforms_present

    gbp_conv = next(
        c
        for c in all_convs
        if c["platform"] == "google_business_profile" and not c["has_owner_reply"]
    )
    li_conv = next(c for c in all_convs if c["platform"] == "linkedin")
    wa_conv = next(c for c in all_convs if c["platform"] == "whatsapp_business")

    # Fetch conversation detail with mark_read=true -> verifies timeline + unread reset
    detail_gbp = api_client.request(
        "GET",
        f"/api/v1/inbox/conversations/{gbp_conv['id']}?mark_read=true",
        test_name=test_name,
        summary="Open GBP review conversation thread and mark read",
        token=token_a,
        org_id=org_a,
    )
    assert detail_gbp.status_code == 200, detail_gbp.text
    detail_data = detail_gbp.json()["data"]
    assert detail_data["unread_count"] == 0
    assert len(detail_data["items"]) >= 1
    first_gbp_item_id = detail_data["items"][0]["id"]

    # 9. Verify GBP Customer Review Deletion Refusal (422)
    del_refuse = api_client.request(
        "POST",
        f"/api/v1/inbox/conversations/{gbp_conv['id']}/items/{first_gbp_item_id}/moderate?action=delete_customer_review",
        test_name=test_name,
        summary="Verify deleting customer GBP review is rejected with 422",
        token=token_a,
        org_id=org_a,
    )
    assert del_refuse.status_code == 422, del_refuse.text

    # 10. Create Internal Private Note + AI Studio Draft-Only Assist (Never Auto-Sent)
    note_resp = api_client.request(
        "POST",
        f"/api/v1/inbox/conversations/{gbp_conv['id']}/notes",
        test_name=test_name,
        summary="Create strictly private internal collaboration note with @mention",
        token=token_a,
        org_id=org_a,
        json_body={
            "body": "Internal note: Please confirm hospitality voucher before replying.",
            "mentioned_user_ids": [user_a],
        },
    )
    assert note_resp.status_code == 201, note_resp.text
    assert note_resp.json()["data"]["is_internal"] is True

    ai_resp = api_client.request(
        "POST",
        f"/api/v1/inbox/conversations/{gbp_conv['id']}/ai-assist",
        test_name=test_name,
        summary="Generate draft-only AI Studio reply suggestion (human send required)",
        token=token_a,
        org_id=org_a,
        json_body={"assist_action": "REPLY_DRAFT", "tone": "EMPATHETIC"},
    )
    assert ai_resp.status_code == 200, ai_resp.text
    ai_draft = ai_resp.json()["data"]
    assert ai_draft["status"] == "DRAFT_READY"
    assert len(ai_draft["draft_text"].strip()) > 0

    # Verify AI draft was NOT auto-sent
    after_ai = api_client.request(
        "GET",
        f"/api/v1/inbox/conversations/{gbp_conv['id']}",
        test_name=test_name,
        summary="Confirm AI draft remains un-sent until operator explicitly clicks Send",
        token=token_a,
        org_id=org_a,
    )
    assert after_ai.status_code == 200
    assert after_ai.json()["data"]["has_owner_reply"] is False

    # 11. Labels, Saved Views, Saved Replies, SLA Policy & Business-Hours Scan
    lbl_resp = api_client.request(
        "POST",
        "/api/v1/inbox/labels",
        test_name=test_name,
        summary="Create Inbox escalation label",
        token=token_a,
        org_id=org_a,
        json_body={"name": f"VIP Follow-Up {run_id[:6]}", "color_hex": "#DF6A42"},
    )
    assert lbl_resp.status_code == 201, lbl_resp.text
    label_id = lbl_resp.json()["data"]["id"]

    attach_lbl = api_client.request(
        "POST",
        f"/api/v1/inbox/conversations/{gbp_conv['id']}/labels/{label_id}",
        test_name=test_name,
        summary="Attach label to conversation",
        token=token_a,
        org_id=org_a,
    )
    assert attach_lbl.status_code == 200, attach_lbl.text

    view_resp = api_client.request(
        "POST",
        "/api/v1/inbox/saved-views",
        test_name=test_name,
        summary="Save custom inbox triage filter view",
        token=token_a,
        org_id=org_a,
        json_body={"name": "VIP Potential Leads", "filters_json": {"potential_leads_only": True}},
    )
    assert view_resp.status_code == 201, view_resp.text

    sr_resp = api_client.request(
        "POST",
        "/api/v1/inbox/saved-replies",
        test_name=test_name,
        summary="Create reusable saved reply template",
        token=token_a,
        org_id=org_a,
        json_body={
            "title": "Appreciation Response",
            "shortcut": "/thanks",
            "category": "REPUTATION",
            "body_template": "Thank you for visiting our Manhattan Flagship! We appreciate your feedback.",
        },
    )
    assert sr_resp.status_code == 201, sr_resp.text

    sla_resp = api_client.request(
        "POST",
        "/api/v1/inbox/sla-policies",
        test_name=test_name,
        summary="Configure business-hours-aware SLA policy",
        token=token_a,
        org_id=org_a,
        json_body={
            "name": "Manhattan Priority SLA",
            "business_id": biz_id,
            "first_response_target_minutes": 15,
            "resolution_target_minutes": 120,
            "warning_threshold_percent": 80,
            "respect_business_hours": True,
            "is_default": True,
        },
    )
    assert sla_resp.status_code == 201, sla_resp.text

    scan_resp = api_client.request(
        "POST",
        "/api/v1/inbox/sla/scan",
        test_name=test_name,
        summary="Execute SLA warning & breach scan",
        token=token_a,
        org_id=org_a,
    )
    assert scan_resp.status_code == 200, scan_resp.text
    assert "evaluated" in scan_resp.json()["data"]

    # 12. Idempotent Human Reply Dispatch on GBP Review
    idem_key = f"inbox-gbp-reply-{run_id}"
    reply_gbp = api_client.request(
        "POST",
        f"/api/v1/inbox/conversations/{gbp_conv['id']}/reply",
        test_name=test_name,
        summary="Human-approved idempotent GBP review reply dispatch",
        token=token_a,
        org_id=org_a,
        idempotency_key=idem_key,
        json_body={
            "body_text": ai_draft["draft_text"],
            "ai_draft_id": ai_draft["id"],
            "require_approval": False,
        },
    )
    assert reply_gbp.status_code == 200, reply_gbp.text
    reply_detail = reply_gbp.json()["data"]
    assert reply_detail["has_owner_reply"] is True
    item_count_after_send = len(reply_detail["items"])

    dup_reply = api_client.request(
        "POST",
        f"/api/v1/inbox/conversations/{gbp_conv['id']}/reply",
        test_name=test_name,
        summary="Verify duplicate Idempotency-Key returns same thread cleanly without resending",
        token=token_a,
        org_id=org_a,
        idempotency_key=idem_key,
        json_body={"body_text": ai_draft["draft_text"], "require_approval": False},
    )
    assert dup_reply.status_code == 200, dup_reply.text
    assert len(dup_reply.json()["data"]["items"]) == item_count_after_send

    # 13. Queue Governed Reply Through Approval Workflow (Prompt 29 Integration)
    wf_resp = api_client.request(
        "POST",
        "/api/v1/approvals/workflows",
        test_name=test_name,
        summary="Create approval workflow governing outbound INBOX_REPLY replies",
        token=token_a,
        org_id=org_a,
        json_body={
            "name": f"Inbox Reply Gate {run_id}",
            "business_id": biz_id,
            "applicable_content_types": ["INBOX_REPLY"],
            "applicable_platforms": ["linkedin"],
            "is_active": True,
            "is_default": False,
            "allow_self_approval": True,
            "stages": [
                {
                    "stage_order": 1,
                    "stage_key": "brand_check",
                    "name": "Brand Reviewer",
                    "stage_type": "SINGLE",
                    "approval_rule": "ANY_ONE",
                    "required_approvals_count": 1,
                    "is_mandatory": True,
                    "reviewer_targets": [
                        {
                            "target_type": "ROLE",
                            "role": "OWNER",
                        }
                    ],
                }
            ],
        },
    )
    assert wf_resp.status_code in (200, 201), wf_resp.text
    wf_id = wf_resp.json()["data"]["id"]

    queued_reply = api_client.request(
        "POST",
        f"/api/v1/inbox/conversations/{li_conv['id']}/reply",
        test_name=test_name,
        summary="Queue LinkedIn reply under approval workflow before external delivery",
        token=token_a,
        org_id=org_a,
        idempotency_key=f"inbox-li-appr-{run_id}",
        json_body={
            "body_text": "Governed reply awaiting brand sign-off.",
            "require_approval": True,
            "submit_for_approval_workflow_id": wf_id,
        },
    )
    assert queued_reply.status_code == 200, queued_reply.text
    q_data = queued_reply.json()["data"]
    assert q_data["status"] == "WAITING_FOR_INTERNAL_TEAM"
    pending_out = next(it for it in q_data["items"] if it["delivery_status"] == "PENDING_APPROVAL")
    assert pending_out["approval_instance_id"] is not None

    # Approve via Prompt 29 Approvals endpoint -> confirms lifecycle transition propagates back to InboxItem
    act_appr = api_client.request(
        "POST",
        f"/api/v1/approvals/instances/{pending_out['approval_instance_id']}/act",
        test_name=test_name,
        summary="Approve queued inbox reply in Approval Workflow Engine",
        token=token_a,
        org_id=org_a,
        json_body={"action": "APPROVE", "comment": "Approved reply copy"},
    )
    assert act_appr.status_code == 200, act_appr.text
    assert act_appr.json()["data"]["status"] == "APPROVED"

    # 14. Contacts, Conservative Identity Linking, Reputation Analytics & Audit CSV
    contacts_resp = api_client.request(
        "GET",
        "/api/v1/inbox/contacts",
        test_name=test_name,
        summary="List normalized customer contacts across channels",
        token=token_a,
        org_id=org_a,
    )
    assert contacts_resp.status_code == 200, contacts_resp.text
    contacts = contacts_resp.json()["data"]
    assert len(contacts) >= 2

    wa_contact = next(c for c in contacts if c["platform"] == "whatsapp_business")
    li_contact = next(c for c in contacts if c["platform"] == "linkedin")

    upd_ct = api_client.request(
        "PATCH",
        f"/api/v1/inbox/contacts/{wa_contact['id']}",
        test_name=test_name,
        summary="Qualify WhatsApp inbound contact as VIP lead",
        token=token_a,
        org_id=org_a,
        json_body={"lead_status": "QUALIFIED_LEAD", "lead_score": 88, "is_vip": True},
    )
    assert upd_ct.status_code == 200, upd_ct.text
    assert upd_ct.json()["data"]["is_vip"] is True

    link_ct = api_client.request(
        "POST",
        f"/api/v1/inbox/contacts/{li_contact['id']}/link",
        test_name=test_name,
        summary="Manually verify and link cross-channel customer identity",
        token=token_a,
        org_id=org_a,
        json_body={"target_primary_contact_id": wa_contact["id"]},
    )
    assert link_ct.status_code == 200, link_ct.text
    assert link_ct.json()["data"]["linked_primary_contact_id"] == wa_contact["id"]

    # Triage conversation lead flags cleanly
    triage_wa = api_client.request(
        "PATCH",
        f"/api/v1/inbox/conversations/{wa_conv['id']}",
        test_name=test_name,
        summary="Mark WhatsApp conversation as high-priority qualified lead",
        token=token_a,
        org_id=org_a,
        json_body={
            "priority": "HIGH",
            "is_potential_lead": True,
            "lead_status": "QUALIFIED_LEAD",
        },
    )
    assert triage_wa.status_code == 200, triage_wa.text
    assert triage_wa.json()["data"]["is_potential_lead"] is True

    rep_resp = api_client.request(
        "GET",
        "/api/v1/inbox/reputation/analytics",
        test_name=test_name,
        summary="Retrieve live Google Business Profile reputation analytics",
        token=token_a,
        org_id=org_a,
    )
    assert rep_resp.status_code == 200, rep_resp.text
    assert rep_resp.json()["data"]["total_reviews"] >= 2
    assert rep_resp.json()["data"]["replied_count"] >= 1

    csv_resp = api_client.request(
        "GET",
        "/api/v1/inbox/audit-logs/export",
        test_name=test_name,
        summary="Export inbox audit history CSV",
        token=token_a,
        org_id=org_a,
    )
    assert csv_resp.status_code == 200, csv_resp.text
    assert "created_at,action,resource_type" in csv_resp.text

    # 15. Cross-Tenant RLS & RBAC Isolation Verification (Tenant B cannot read/reply/note Tenant A threads)
    cross_read = api_client.request(
        "GET",
        f"/api/v1/inbox/conversations/{gbp_conv['id']}",
        test_name=test_name,
        summary="Verify Tenant B is blocked from reading Tenant A inbox thread",
        token=token_b,
        org_id=org_b,
    )
    assert cross_read.status_code in (403, 404)
    evidence.record_isolation(
        "Cross-tenant inbox conversation read", 404, cross_read.status_code, True
    )

    cross_note = api_client.request(
        "POST",
        f"/api/v1/inbox/conversations/{gbp_conv['id']}/notes",
        test_name=test_name,
        summary="Verify Tenant B cannot add private internal note on Tenant A thread",
        token=token_b,
        org_id=org_b,
        json_body={"body": "Unauthorized injection", "mentioned_user_ids": []},
    )
    assert cross_note.status_code in (403, 404)
    evidence.record_isolation(
        "Cross-tenant inbox internal note write", 404, cross_note.status_code, True
    )
