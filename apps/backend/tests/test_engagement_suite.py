"""
Test Suite: Phase 4 Engagement, Support, Directory, Partner, Availability & IVR (/api/v1/engagement/*).
"""

import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.modules.tenancy.models import OrgType
from tests.tenancy_helpers import (
    create_mock_organization,
    create_mock_result,
    create_mock_user,
    fastapi_dependency_overrides,
)


@pytest.fixture
def client() -> TestClient:
    return TestClient(app)


def test_create_support_ticket_and_kb_article(client: TestClient) -> None:
    user = create_mock_user(email="support@example.com")
    org = create_mock_organization(name="Support Org")

    with fastapi_dependency_overrides(app, user, org):
        t_res = client.post(
            "/api/v1/engagement/tickets",
            json={"subject": "Need OAuth help", "category": "INTEGRATIONS", "priority": "HIGH"},
        )
        assert t_res.status_code == 201
        assert t_res.json()["data"]["status"] == "OPEN"

        kb_res = client.post(
            "/api/v1/engagement/kb",
            json={
                "title": "Connecting Google Business Profile",
                "slug": "connecting-gbp",
                "category": "GBP",
                "content": "Follow official OAuth consent steps in Settings.",
            },
        )
        assert kb_res.status_code == 201
        assert kb_res.json()["data"]["slug"] == "connecting-gbp"


def test_health_score_loyalty_and_directory_sync(client: TestClient) -> None:
    user = create_mock_user(email="cs@example.com")
    org = create_mock_organization(name="CS Org")

    with fastapi_dependency_overrides(app, user, org) as (mock_db, _ctx):
        mock_db.execute.side_effect = [
            create_mock_result(scalar=None),  # health score lookup
            create_mock_result(scalar=None),  # directory lookup
        ]
        hs_res = client.put(
            "/api/v1/engagement/health-scores",
            json={
                "customer_email": "vip@client.com",
                "score": 92,
                "risk_tier": "LOW",
                "signals_json": {"logins_30d": 24},
            },
        )
        assert hs_res.status_code == 200
        assert hs_res.json()["data"]["score"] == 92

        loy_res = client.post(
            "/api/v1/engagement/loyalty",
            json={
                "customer_email": "vip@client.com",
                "points_delta": 150,
                "reason": "Annual renewal",
            },
        )
        assert loy_res.status_code == 201
        assert loy_res.json()["data"]["points_delta"] == 150

        dir_res = client.put(
            "/api/v1/engagement/directories",
            json={
                "directory_key": "apple_maps",
                "business_name": "SocionAI Bistro",
                "phone": "+1-555-0100",
            },
        )
        assert dir_res.status_code == 200
        assert dir_res.json()["data"]["sync_status"] == "QUEUED"


def test_partner_doc_availability_and_ivr_consent_guard(client: TestClient) -> None:
    user = create_mock_user(email="partner@example.com")
    org = create_mock_organization(name="Partner Org", org_type=OrgType.AGENCY.value)

    # A customer (non-agency) tenant must never reach partner KYC/payout APIs.
    customer_org = create_mock_organization(name="Customer Org")
    with fastapi_dependency_overrides(app, user, customer_org):
        denied = client.post(
            "/api/v1/engagement/partner/verification-docs",
            json={"doc_type": "BUSINESS_LICENSE", "document_url": "https://cdn.example.com/x.pdf"},
        )
        assert denied.status_code == 403
        assert denied.json()["error"]["code"] == "PARTNER_ACCESS_DENIED"
        assert client.get("/api/v1/engagement/partner/payouts").status_code == 403

    with fastapi_dependency_overrides(app, user, org):
        doc_res = client.post(
            "/api/v1/engagement/partner/verification-docs",
            json={
                "doc_type": "BUSINESS_LICENSE",
                "document_url": "https://cdn.example.com/lic.pdf",
            },
        )
        assert doc_res.status_code == 201
        assert doc_res.json()["data"]["verification_status"] == "PENDING"

        avail_res = client.post(
            "/api/v1/engagement/availability",
            json={
                "staff_name": "Chef Alex",
                "day_of_week": 1,
                "start_time_hhmm": "09:00",
                "end_time_hhmm": "17:00",
            },
        )
        assert avail_res.status_code == 201
        assert avail_res.json()["data"]["staff_name"] == "Chef Alex"

        # Voice AI without recording consent must be blocked (422 CONSENT_REQUIRED)
        blocked_ivr = client.post(
            "/api/v1/engagement/ivr-queues",
            json={
                "queue_name": "Reservations",
                "greeting_prompt": "Welcome to SocionAI Bistro.",
                "require_recording_consent": False,
                "voice_ai_enabled": True,
            },
        )
        assert blocked_ivr.status_code == 422
        assert blocked_ivr.json()["error"]["code"] == "CONSENT_REQUIRED"

        ok_ivr = client.post(
            "/api/v1/engagement/ivr-queues",
            json={
                "queue_name": "Reservations",
                "greeting_prompt": "This call may be recorded. How can I help?",
                "require_recording_consent": True,
                "voice_ai_enabled": True,
            },
        )
        assert ok_ivr.status_code == 201
        assert ok_ivr.json()["data"]["voice_ai_enabled"] is True
