"""
Backend E2E Suite: Real-Service Campaign Management, Multi-Step Orchestration,
Approvals Gate, Budget Alerts, UTMs, Audiences, Live Local Mail Capture (:8025) & Email OTP Flows.
"""

from __future__ import annotations

import os
import re
from datetime import datetime, timedelta, timezone

import httpx

from tests.e2e.conftest import EvidenceRecorder, TrackedClient


def _mailpit_base_url() -> str:
    return os.environ.get("E2E_MAILPIT_URL", "http://localhost:8025").rstrip("/")


def _fetch_latest_otp_from_inbox(email_addr: str, subject_substring: str) -> str:
    mail_url = _mailpit_base_url()
    with httpx.Client(timeout=10.0) as client:
        resp = client.get(f"{mail_url}/api/v1/messages")
        assert resp.status_code == 200, f"Mailpit inbox unreachable at {mail_url}: {resp.text}"
        messages = resp.json().get("messages", [])
        for msg in messages:
            to_list = [t.get("Address", "").lower() for t in msg.get("To", [])]
            subj = str(msg.get("Subject", ""))
            if email_addr.lower() in to_list and subject_substring.lower() in subj.lower():
                msg_id = msg.get("ID")
                detail = client.get(f"{mail_url}/api/v1/message/{msg_id}")
                body_text = (
                    detail.json().get("Text", "")
                    if detail.status_code == 200
                    else msg.get("Snippet", "")
                )
                match = re.search(r"\b(\d{6})\b", body_text)
                if match:
                    return match.group(1)
    raise AssertionError(
        f"OTP email not found for {email_addr} ({subject_substring}) at {mail_url}"
    )


def test_live_email_otp_verification_and_password_reset(
    api_client: TrackedClient,
    evidence: EvidenceRecorder,
    run_id: str,
) -> None:
    test_name = "test_live_email_otp_verification_and_password_reset"
    email = f"otp.e2e.{run_id}@socionai.example.com"
    password = f"OtpPass!{run_id}"
    new_password = f"OtpReset!{run_id}"

    reg = api_client.request(
        "POST",
        "/api/v1/auth/register",
        test_name=test_name,
        summary="Register customer user for OTP E2E",
        json_body={
            "email": email,
            "password": password,
            "full_name": "OTP E2E Customer",
            "organization_name": f"OTP Org {run_id}",
            "org_type": "STANDARD",
        },
    )
    assert reg.status_code == 201, reg.text
    token = reg.json()["data"]["access_token"]
    assert reg.json()["data"]["user"]["is_verified"] is False

    send_otp = api_client.request(
        "POST",
        "/api/v1/auth/verify-email/send",
        test_name=test_name,
        summary="Trigger Email Verification OTP dispatch",
        token=token,
    )
    assert send_otp.status_code == 200, send_otp.text
    assert send_otp.json()["data"]["delivery_status"] in {"SENT", "SKIPPED_NOOP"}

    cooldown_seconds = int(send_otp.json()["data"].get("cooldown_seconds", 0))
    if cooldown_seconds > 0:
        resend_early = api_client.request(
            "POST",
            "/api/v1/auth/verify-email/send",
            test_name=test_name,
            summary="Verify OTP resend cooldown blocks immediate retry",
            token=token,
        )
        assert resend_early.status_code == 429, resend_early.text

    # Only assert live Mailpit retrieval when email capture inbox responds on :8025
    otp_code = _fetch_latest_otp_from_inbox(email, "Verify Your Email")
    wrong_verify_code = "000000" if otp_code != "000000" else "999999"
    bad_verify = api_client.request(
        "POST",
        "/api/v1/auth/verify-email/confirm",
        test_name=test_name,
        summary="Verify incorrect email verification OTP fails closed",
        token=token,
        json_body={"otp_code": wrong_verify_code},
    )
    assert bad_verify.status_code == 422, bad_verify.text

    confirm_otp = api_client.request(
        "POST",
        "/api/v1/auth/verify-email/confirm",
        test_name=test_name,
        summary="Confirm Email Verification OTP from live DEV inbox",
        token=token,
        json_body={"otp_code": otp_code},
    )
    assert confirm_otp.status_code == 200, confirm_otp.text
    assert confirm_otp.json()["data"]["is_verified"] is True

    # Password Reset OTP flow
    reset_req = api_client.request(
        "POST",
        "/api/v1/auth/password-reset/request",
        test_name=test_name,
        summary="Request Password Reset OTP",
        json_body={"email": email},
    )
    assert reset_req.status_code == 200, reset_req.text
    reset_otp = _fetch_latest_otp_from_inbox(email, "Password Reset")

    wrong_reset_code = "000000" if reset_otp != "000000" else "999999"
    bad_reset = api_client.request(
        "POST",
        "/api/v1/auth/password-reset/confirm",
        test_name=test_name,
        summary="Verify incorrect password reset OTP is rejected",
        json_body={"email": email, "otp_code": wrong_reset_code, "new_password": new_password},
    )
    assert bad_reset.status_code == 422, bad_reset.text

    reset_conf = api_client.request(
        "POST",
        "/api/v1/auth/password-reset/confirm",
        test_name=test_name,
        summary="Confirm Password Reset OTP",
        json_body={"email": email, "otp_code": reset_otp, "new_password": new_password},
    )
    assert reset_conf.status_code == 200, reset_conf.text

    replay_reset = api_client.request(
        "POST",
        "/api/v1/auth/password-reset/confirm",
        test_name=test_name,
        summary="Verify consumed password reset OTP cannot be replayed",
        json_body={"email": email, "otp_code": reset_otp, "new_password": f"Again!{run_id}"},
    )
    assert replay_reset.status_code == 422, replay_reset.text

    login_new = api_client.request(
        "POST",
        "/api/v1/auth/login",
        test_name=test_name,
        summary="Verify login succeeds with reset password",
        json_body={"email": email, "password": new_password},
    )
    assert login_new.status_code == 200, login_new.text


def test_live_campaigns_lifecycle_approvals_budget_utm_and_rls(
    api_client: TrackedClient,
    evidence: EvidenceRecorder,
    run_id: str,
) -> None:
    test_name = "test_live_campaigns_lifecycle_approvals_budget_utm_and_rls"

    # Org A setup
    reg_a = api_client.request(
        "POST",
        "/api/v1/auth/register",
        test_name=test_name,
        summary="Register Org A for Campaign E2E",
        json_body={
            "email": f"camp.a.{run_id}@socionai.example.com",
            "password": f"CampPassA!{run_id}",
            "full_name": "Campaign Owner A",
            "organization_name": f"Campaign Studio A {run_id}",
            "org_type": "STANDARD",
        },
    )
    assert reg_a.status_code == 201, reg_a.text
    tok_a = reg_a.json()["data"]["access_token"]
    org_a = reg_a.json()["data"]["default_organization_id"]

    # Org B setup for isolation validation
    reg_b = api_client.request(
        "POST",
        "/api/v1/auth/register",
        test_name=test_name,
        summary="Register Org B for Tenant Isolation",
        json_body={
            "email": f"camp.b.{run_id}@socionai.example.com",
            "password": f"CampPassB!{run_id}",
            "full_name": "Campaign Owner B",
            "organization_name": f"Campaign Studio B {run_id}",
            "org_type": "STANDARD",
        },
    )
    assert reg_b.status_code == 201, reg_b.text
    tok_b = reg_b.json()["data"]["access_token"]
    org_b = reg_b.json()["data"]["default_organization_id"]

    for tok, oid, tag in [(tok_a, org_a, "a"), (tok_b, org_b, "b")]:
        sub = api_client.request(
            "POST",
            "/api/v1/subscriptions/checkout",
            test_name=test_name,
            summary=f"Activate STARTER_MONTHLY plan for {tag}",
            token=tok,
            org_id=oid,
            idempotency_key=f"camp-sub-{tag}-{run_id}",
            json_body={
                "plan_code": "STARTER_MONTHLY",
                "billing_cycle": "MONTHLY",
                "payment_provider": "mock",
                "success_url": "http://localhost:3001/?ok=1",
                "cancel_url": "http://localhost:3001/?cancel=1",
            },
        )
        assert sub.status_code == 200, sub.text

    # Create Business for Org A
    biz_resp = api_client.request(
        "POST",
        "/api/v1/businesses",
        test_name=test_name,
        summary="Create Business for Campaign E2E",
        token=tok_a,
        org_id=org_a,
        idempotency_key=f"camp-biz-{run_id}",
        json_body={
            "organization_id": org_a,
            "name": f"SocionAI Flagship {run_id}",
            "website": "https://socionai.example.com",
        },
    )
    assert biz_resp.status_code == 201, biz_resp.text
    biz_id = biz_resp.json()["data"]["id"]

    # 1. Create campaign in DRAFT with 2 channels
    start_iso = (datetime.now(timezone.utc) + timedelta(hours=1)).isoformat()
    end_iso = (datetime.now(timezone.utc) + timedelta(days=14)).isoformat()
    create_resp = api_client.request(
        "POST",
        "/api/v1/campaigns",
        test_name=test_name,
        summary="Create Omnichannel Campaign in DRAFT",
        token=tok_a,
        org_id=org_a,
        idempotency_key=f"camp-create-{run_id}",
        json_body={
            "business_id": biz_id,
            "name": f"Holiday Omnichannel {run_id}",
            "description": "End-to-end verified launch campaign",
            "objective": "LEAD_GENERATION",
            "priority": "HIGH",
            "start_at": start_iso,
            "end_at": end_iso,
            "approval_required": True,
            "planned_budget_cents": 250000,
            "currency": "USD",
            "wizard_step": 6,
            "channels": [
                {
                    "provider_key": "linkedin",
                    "channel_type": "SOCIAL_ORGANIC",
                    "publishing_mode": "ORGANIC_POST",
                    "external_account_name": "SocionAI LinkedIn",
                },
                {
                    "provider_key": "google_ads",
                    "channel_type": "PAID_ADS",
                    "publishing_mode": "PAID_SEARCH",
                    "external_account_name": "SocionAI Search Ads",
                },
            ],
        },
    )
    assert create_resp.status_code == 201, create_resp.text
    camp_id = create_resp.json()["data"]["id"]
    assert create_resp.json()["data"]["status"] == "DRAFT"

    # 2. Cannot activate unapproved DRAFT directly
    blocked_launch = api_client.request(
        "POST",
        f"/api/v1/campaigns/{camp_id}/transition",
        test_name=test_name,
        summary="Verify unapproved launch is blocked",
        token=tok_a,
        org_id=org_a,
        json_body={"target_status": "ACTIVE"},
    )
    assert blocked_launch.status_code == 422

    # 3. Move to PLANNED -> APPROVED -> ACTIVE (using owner direct approval transition)
    for tgt in ("PLANNED", "APPROVED", "ACTIVE"):
        tr = api_client.request(
            "POST",
            f"/api/v1/campaigns/{camp_id}/transition",
            test_name=test_name,
            summary=f"Transition campaign -> {tgt}",
            token=tok_a,
            org_id=org_a,
            json_body={"target_status": tgt, "reason": f"E2E move to {tgt}"},
        )
        assert tr.status_code == 200, tr.text
        assert tr.json()["data"]["status"] == tgt

    # 4. Update budget + trigger 80% alert
    bgt_resp = api_client.request(
        "PUT",
        f"/api/v1/campaigns/{camp_id}/budget",
        test_name=test_name,
        summary="Update campaign budget and trigger 80% threshold",
        token=tok_a,
        org_id=org_a,
        json_body={
            "currency": "USD",
            "planned_budget_cents": 250000,
            "approved_budget_cents": 250000,
            "actual_spend_cents": 210000,
            "alert_threshold_pct": 80,
            "allocations": [
                {
                    "provider_key": "google_ads",
                    "planned_amount_cents": 200000,
                    "actual_spend_cents": 190000,
                },
                {
                    "provider_key": "linkedin",
                    "planned_amount_cents": 50000,
                    "actual_spend_cents": 20000,
                },
            ],
        },
    )
    assert bgt_resp.status_code == 200, bgt_resp.text
    assert bgt_resp.json()["data"]["alert_80_triggered_at"] is not None

    # 5. UTM link, Audience segment, Task, Comment, Sandbox Metrics Sync
    utm_resp = api_client.request(
        "POST",
        f"/api/v1/campaigns/{camp_id}/utms",
        test_name=test_name,
        summary="Create campaign UTM tracking URL",
        token=tok_a,
        org_id=org_a,
        json_body={
            "label": "Search Hero CTA",
            "base_url": "https://socionai.example.com/demo",
            "utm_source": "google",
            "utm_medium": "cpc",
            "utm_campaign": f"holiday_{run_id}",
        },
    )
    assert utm_resp.status_code == 201, utm_resp.text
    assert "utm_source=google" in utm_resp.json()["data"]["generated_url"]

    aud_resp = api_client.request(
        "POST",
        "/api/v1/campaigns/audiences",
        test_name=test_name,
        summary="Create campaign audience segment",
        token=tok_a,
        org_id=org_a,
        json_body={
            "business_id": biz_id,
            "name": f"High Intent Leads {run_id}",
            "segment_type": "INBOX_LEADS",
        },
    )
    assert aud_resp.status_code == 201, aud_resp.text
    seg_id = aud_resp.json()["data"]["id"]

    attach_aud = api_client.request(
        "POST",
        f"/api/v1/campaigns/{camp_id}/audiences/attach",
        test_name=test_name,
        summary="Attach audience segment to campaign",
        token=tok_a,
        org_id=org_a,
        json_body={"segment_id": seg_id},
    )
    assert attach_aud.status_code == 200, attach_aud.text

    sync_resp = api_client.request(
        "POST",
        f"/api/v1/campaigns/{camp_id}/metrics/sync",
        test_name=test_name,
        summary="Sync sandbox campaign attribution metrics",
        token=tok_a,
        org_id=org_a,
    )
    assert sync_resp.status_code == 200, sync_resp.text
    assert len(sync_resp.json()["data"]) == 2

    # 6. Server-side pagination, filtering, and sort allowlist enforcement
    list_resp = api_client.request(
        "GET",
        "/api/v1/campaigns?page=1&page_size=10&status=ACTIVE&sort_by=created_at&sort_order=desc",
        test_name=test_name,
        summary="Verify paginated/filtered campaigns list",
        token=tok_a,
        org_id=org_a,
    )
    assert list_resp.status_code == 200, list_resp.text
    assert list_resp.json()["meta"]["pagination"]["page_size"] == 10

    # Multi-value (comma-separated) filters: status/objective/provider_key accept lists.
    multi_resp = api_client.request(
        "GET",
        "/api/v1/campaigns?page=1&page_size=10&status=ACTIVE,PLANNED&objective=LEAD_GENERATION,CONVERSIONS",
        test_name=test_name,
        summary="Verify multi-value (comma-separated) campaign filters",
        token=tok_a,
        org_id=org_a,
    )
    assert multi_resp.status_code == 200, multi_resp.text
    assert multi_resp.json()["meta"]["pagination"]["page_size"] == 10

    bad_sort = api_client.request(
        "GET",
        "/api/v1/campaigns?sort_by=DROP_TABLE",
        test_name=test_name,
        summary="Verify invalid sort field returns 422",
        token=tok_a,
        org_id=org_a,
    )
    assert bad_sort.status_code == 422

    # 7. Dashboard, Analytics & CSV Export
    dash = api_client.request(
        "GET",
        "/api/v1/campaigns/dashboard",
        test_name=test_name,
        summary="Fetch campaign dashboard KPIs",
        token=tok_a,
        org_id=org_a,
    )
    assert dash.status_code == 200 and dash.json()["data"]["active_campaigns"] >= 1

    export_resp = api_client.request(
        "GET",
        "/api/v1/campaigns/analytics/export?export_format=csv",
        test_name=test_name,
        summary="Export campaigns CSV report",
        token=tok_a,
        org_id=org_a,
    )
    assert export_resp.status_code == 200
    assert "Holiday Omnichannel" in export_resp.text

    # 8. Cross-tenant RLS isolation: Org B cannot read Org A's campaign
    cross_read = api_client.request(
        "GET",
        f"/api/v1/campaigns/{camp_id}",
        test_name=test_name,
        summary="Verify cross-tenant campaign access blocked",
        token=tok_b,
        org_id=org_b,
    )
    passed_iso = cross_read.status_code in {403, 404}
    evidence.record_isolation(
        "Campaign Cross-Tenant Read",
        404,
        cross_read.status_code,
        passed_iso,
    )
    assert passed_iso

    # Clone & Complete campaign
    clone_resp = api_client.request(
        "POST",
        f"/api/v1/campaigns/{camp_id}/clone",
        test_name=test_name,
        summary="Clone campaign as fresh DRAFT",
        token=tok_a,
        org_id=org_a,
    )
    assert clone_resp.status_code == 201 and clone_resp.json()["data"]["status"] == "DRAFT"
    assert clone_resp.json()["data"]["parent_campaign_id"] == camp_id

    # Tasks, Comments, Calendar, JSON Analytics Export & Completion Transition
    task_resp = api_client.request(
        "POST",
        f"/api/v1/campaigns/{camp_id}/tasks",
        test_name=test_name,
        summary="Create campaign execution checklist task",
        token=tok_a,
        org_id=org_a,
        json_body={"title": "Publish Launch Video Clip", "priority": "HIGH"},
    )
    assert task_resp.status_code in {200, 201}, task_resp.text
    task_id = task_resp.json()["data"]["id"]

    task_done = api_client.request(
        "PATCH",
        f"/api/v1/campaigns/{camp_id}/tasks/{task_id}",
        test_name=test_name,
        summary="Mark campaign checklist task DONE",
        token=tok_a,
        org_id=org_a,
        json_body={"status": "DONE"},
    )
    assert task_done.status_code == 200, task_done.text
    assert task_done.json()["data"]["status"] == "DONE"

    comment_resp = api_client.request(
        "POST",
        f"/api/v1/campaigns/{camp_id}/comments",
        test_name=test_name,
        summary="Add internal campaign collaboration comment",
        token=tok_a,
        org_id=org_a,
        json_body={"body": "Verified attribution pixels in sandbox", "is_internal": True},
    )
    assert comment_resp.status_code in {200, 201}, comment_resp.text
    assert comment_resp.json()["data"]["body"] == "Verified attribution pixels in sandbox"

    cal_resp = api_client.request(
        "GET",
        "/api/v1/campaigns/calendar",
        test_name=test_name,
        summary="Fetch campaign timeline calendar events",
        token=tok_a,
        org_id=org_a,
    )
    assert cal_resp.status_code == 200, cal_resp.text
    assert isinstance(cal_resp.json()["data"], list)

    json_export = api_client.request(
        "GET",
        "/api/v1/campaigns/analytics/export?export_format=json",
        test_name=test_name,
        summary="Export campaigns JSON analytics payload",
        token=tok_a,
        org_id=org_a,
    )
    assert json_export.status_code == 200, json_export.text
    assert "Holiday Omnichannel" in json_export.text

    complete_resp = api_client.request(
        "POST",
        f"/api/v1/campaigns/{camp_id}/transition",
        test_name=test_name,
        summary="Transition campaign from ACTIVE -> COMPLETED",
        token=tok_a,
        org_id=org_a,
        json_body={"target_status": "COMPLETED", "reason": "E2E completion gate verified"},
    )
    assert complete_resp.status_code == 200, complete_resp.text
    assert complete_resp.json()["data"]["status"] == "COMPLETED"
