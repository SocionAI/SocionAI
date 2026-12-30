"""
Test Suite: Phase 9 Full SocionAI Parity Models & Endpoints (/api/v1/ecosystem/*).
"""

import hashlib
import uuid

import pytest
from fastapi.testclient import TestClient

from app.main import app
from tests.tenancy_helpers import (
    create_mock_organization,
    create_mock_user,
    fastapi_dependency_overrides,
)


@pytest.fixture
def client() -> TestClient:
    return TestClient(app)


def test_full_socionai_parity_endpoints(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    import socket

    monkeypatch.setattr(
        socket,
        "getaddrinfo",
        lambda host, port, *args, **kwargs: [
            (socket.AF_INET, socket.SOCK_STREAM, 6, "", ("93.184.216.34", port))
        ],
    )
    user = create_mock_user(email="parity@example.com")
    org = create_mock_organization(name="Parity Org")

    with fastapi_dependency_overrides(app, user, org):
        assert (
            client.post(
                "/api/v1/ecosystem/marketplace/reviews",
                json={"plugin_id": str(uuid.uuid4()), "rating": 5, "comment": "Great"},
            ).status_code
            == 201
        )
        assert (
            client.post(
                "/api/v1/ecosystem/low-code/components",
                json={"name": "Lead Form", "component_type": "FORM"},
            ).status_code
            == 201
        )
        assert (
            client.post(
                "/api/v1/ecosystem/low-code/executions", json={"component_id": str(uuid.uuid4())}
            ).status_code
            == 201
        )
        assert (
            client.post(
                "/api/v1/ecosystem/developer/webhooks",
                json={"app_id": str(uuid.uuid4()), "target_url": "https://hooks.example.com/wh"},
            ).status_code
            == 201
        )
        assert (
            client.post(
                "/api/v1/ecosystem/document-intelligence",
                json={"document_name": "MSA.pdf", "doc_category": "CONTRACT"},
            ).status_code
            == 201
        )
        assert (
            client.post(
                "/api/v1/ecosystem/crm/scoring-rules",
                json={"name": "Demo Click", "signal_key": "demo_click", "points_delta": 20},
            ).status_code
            == 201
        )
        assert (
            client.post(
                "/api/v1/ecosystem/crm/capture-forms",
                json={"name": "Contact Us", "slug": "contact-us"},
            ).status_code
            == 201
        )
        assert (
            client.post(
                "/api/v1/ecosystem/crm/success-plans",
                json={"customer_email": "vip@example.com", "plan_title": "Q1 Onboarding"},
            ).status_code
            == 201
        )
        assert (
            client.post(
                "/api/v1/ecosystem/crm/renewals",
                json={
                    "customer_email": "vip@example.com",
                    "opportunity_type": "RENEWAL",
                    "estimated_arr_cents": 120000,
                },
            ).status_code
            == 201
        )
        assert (
            client.post(
                "/api/v1/ecosystem/crm/documents",
                json={"title": "Q1 Proposal", "file_url": "https://files.example.com/p.pdf"},
            ).status_code
            == 201
        )
        assert (
            client.post(
                "/api/v1/ecosystem/crm/invoices",
                json={
                    "invoice_number": "INV-1001",
                    "customer_email": "vip@example.com",
                    "amount_due_cents": 50000,
                },
            ).status_code
            == 201
        )
        assert (
            client.post(
                "/api/v1/ecosystem/bookings/calendar-sync",
                json={"provider": "GOOGLE_CALENDAR", "calendar_id": "primary"},
            ).status_code
            == 201
        )
        assert (
            client.post(
                "/api/v1/ecosystem/bookings/meetings",
                json={"provider": "ZOOM", "account_email": "meet@example.com"},
            ).status_code
            == 201
        )
        assert (
            client.post(
                "/api/v1/ecosystem/call-queues",
                json={"queue_name": "Sales Desk", "max_wait_seconds": 120},
            ).status_code
            == 201
        )
        assert (
            client.post(
                "/api/v1/ecosystem/inbox/providers",
                json={"provider": "IMAP_SMTP", "channel_address": "support@example.com"},
            ).status_code
            == 201
        )
        assert (
            client.post(
                "/api/v1/ecosystem/inbox/merges",
                json={"source_thread_id": "th-1", "target_thread_id": "th-2"},
            ).status_code
            == 201
        )
        assert (
            client.post("/api/v1/ecosystem/billing/licenses", json={"seat_limit": 50}).status_code
            == 201
        )
        assert (
            client.post(
                "/api/v1/ecosystem/billing/licenses/activate",
                json={"license_id": str(uuid.uuid4()), "activated_node": "node-1"},
            ).status_code
            == 201
        )
        assert (
            client.post(
                "/api/v1/ecosystem/billing/tax-rules",
                json={"name": "US Federal", "country_code": "US"},
            ).status_code
            == 201
        )
        assert (
            client.post(
                "/api/v1/ecosystem/billing/tax-exemptions",
                json={"certificate_ref": "EX-99", "region_code": "US-CA"},
            ).status_code
            == 201
        )
        assert (
            client.post(
                "/api/v1/ecosystem/billing/payment-methods",
                json={"brand": "VISA", "last4": "4242", "exp_month": 12, "exp_year": 2030},
            ).status_code
            == 201
        )
        assert (
            client.post(
                "/api/v1/ecosystem/billing/payment-gateways",
                json={"provider": "STRIPE", "mode": "SANDBOX"},
            ).status_code
            == 201
        )
        assert (
            client.post(
                "/api/v1/ecosystem/registration-config",
                json={
                    "allow_self_signup": True,
                    "require_email_otp": True,
                    "require_captcha": True,
                },
            ).status_code
            == 201
        )
        assert (
            client.post(
                "/api/v1/ecosystem/billing/upgrade-requests",
                json={"requested_tier": "ENTERPRISE", "notes": "Need SSO"},
            ).status_code
            == 201
        )
        assert (
            client.post(
                "/api/v1/ecosystem/billing/refunds",
                json={
                    "invoice_id": str(uuid.uuid4()),
                    "amount_cents": 1000,
                    "reason": "Duplicate charge",
                },
            ).status_code
            == 201
        )
        assert (
            client.post(
                "/api/v1/ecosystem/emerging/iot-telemetry",
                json={"device_id": "pos-01", "metric_name": "temp_c", "metric_value": "22.4"},
            ).status_code
            == 201
        )
        digest = hashlib.sha256(b"audit-payload").hexdigest()
        assert (
            client.post(
                "/api/v1/ecosystem/emerging/blockchain-audit",
                json={"entity_type": "INVOICE", "payload_sha256": digest},
            ).status_code
            == 201
        )
        assert (
            client.post(
                "/api/v1/ecosystem/emerging/digital-twin",
                json={"scenario_name": "Q4 Traffic Surge"},
            ).status_code
            == 201
        )
