"""
Test Suite: Payment Gateway Adapters, Webhook Signatures & Idempotency.
"""

import hashlib
import hmac
import json
import uuid
from decimal import Decimal

import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.modules.billing.gateways.factory import get_payment_gateway
from app.modules.billing.gateways.mock import SandboxMockPaymentGatewayAdapter
from app.modules.billing.gateways.razorpay import RazorpayPaymentGatewayAdapter
from app.modules.billing.gateways.stripe import StripePaymentGatewayAdapter
from app.modules.billing.models import (
    PaymentWebhookEvent,
    SubscriptionStatus,
)
from tests.billing_helpers import (
    create_mock_plan,
    create_mock_subscription,
)
from tests.tenancy_helpers import (
    create_mock_db_session,
    create_mock_organization,
    create_mock_result,
    create_mock_user,
    fastapi_dependency_overrides,
)


@pytest.fixture
def client() -> TestClient:
    return TestClient(app)


@pytest.mark.asyncio
async def test_sandbox_mock_payment_gateway() -> None:
    """Mock payment gateway generates deterministic checkout URLs and valid signatures."""
    adapter = SandboxMockPaymentGatewayAdapter(secret="test_sandbox_secret")
    org_id = uuid.uuid4()

    checkout_res = await adapter.create_checkout_session(
        customer_id=str(org_id),
        plan_code="PRO_MONTHLY",
        amount=Decimal("99.00"),
        currency="USD",
        success_url="https://app.damco.com/success",
        cancel_url="https://app.damco.com/cancel",
    )

    assert "session_id=" in checkout_res.checkout_url
    assert checkout_res.session_id.startswith("mock_cs_")

    # Verify signature verification logic
    payload = b'{"event":"test"}'
    valid_sig = hmac.new(b"test_sandbox_secret", payload, hashlib.sha256).hexdigest()
    assert adapter.verify_webhook_signature(payload, valid_sig) is True
    assert adapter.verify_webhook_signature(payload, "invalid_sig") is False


def test_payment_gateway_factory() -> None:
    """Factory correctly resolves appropriate gateway port adapter."""
    mock_gw = get_payment_gateway("mock")
    assert isinstance(mock_gw, SandboxMockPaymentGatewayAdapter)

    stripe_gw = get_payment_gateway("stripe")
    assert isinstance(stripe_gw, StripePaymentGatewayAdapter)

    razorpay_gw = get_payment_gateway("razorpay")
    assert isinstance(razorpay_gw, RazorpayPaymentGatewayAdapter)


def test_webhook_invalid_signature_rejected(client: TestClient) -> None:
    """Webhook with invalid signature is rejected with HTTP 400 Bad Request."""
    mock_db = create_mock_db_session()

    with fastapi_dependency_overrides(
        app,
        user=create_mock_user(),
        org=create_mock_organization(),
        mock_db=mock_db,
    ):
        res = client.post(
            "/api/v1/billing/webhooks/mock",
            content=b'{"id":"evt_1","type":"invoice.paid"}',
            headers={"X-Webhook-Signature": "invalid_signature"},
        )

    assert res.status_code == 400
    assert res.json()["success"] is False
    assert "Invalid webhook" in res.json()["error"]["message"]


def test_webhook_invoice_paid_activates_subscription(client: TestClient) -> None:
    """Valid invoice.paid webhook transitions staged subscription to ACTIVE."""
    org = create_mock_organization()
    plan = create_mock_plan(code="PRO_TIER")
    sub = create_mock_subscription(org.id, plan, status=SubscriptionStatus.PENDING_ACTIVATION.value)

    mock_db = create_mock_db_session()
    # 1. Check idempotency table (None -> new event)
    # 2. Lookup subscription to transition status
    mock_db.execute.side_effect = [
        create_mock_result(scalar=None),
        create_mock_result(scalar=sub),
    ]

    payload_dict = {
        "id": "evt_paid_12345",
        "type": "invoice.paid",
        "data": {"subscription_id": str(sub.id)},
    }
    payload_bytes = json.dumps(payload_dict).encode("utf-8")
    adapter = SandboxMockPaymentGatewayAdapter()
    sig = hmac.new(adapter.secret.encode("utf-8"), payload_bytes, hashlib.sha256).hexdigest()

    with fastapi_dependency_overrides(
        app,
        user=create_mock_user(),
        org=org,
        mock_db=mock_db,
    ):
        res = client.post(
            "/api/v1/billing/webhooks/mock",
            content=payload_bytes,
            headers={"X-Webhook-Signature": sig},
        )

    assert res.status_code == 200
    body = res.json()
    assert body["success"] is True
    assert body["data"]["event_id"] == "evt_paid_12345"
    assert sub.status == "ACTIVE"


def test_webhook_payment_failed_initiates_grace_period(client: TestClient) -> None:
    """Valid invoice.payment_failed transitions subscription to PAST_DUE with grace period."""
    org = create_mock_organization()
    plan = create_mock_plan(code="PRO_TIER")
    sub = create_mock_subscription(org.id, plan, status=SubscriptionStatus.ACTIVE.value)

    mock_db = create_mock_db_session()
    mock_db.execute.side_effect = [
        create_mock_result(scalar=None),
        create_mock_result(scalar=sub),
    ]

    payload_dict = {
        "id": "evt_fail_99999",
        "type": "invoice.payment_failed",
        "data": {"subscription_id": str(sub.id)},
    }
    payload_bytes = json.dumps(payload_dict).encode("utf-8")
    adapter = SandboxMockPaymentGatewayAdapter()
    sig = hmac.new(adapter.secret.encode("utf-8"), payload_bytes, hashlib.sha256).hexdigest()

    with fastapi_dependency_overrides(
        app,
        user=create_mock_user(),
        org=org,
        mock_db=mock_db,
    ):
        res = client.post(
            "/api/v1/billing/webhooks/mock",
            content=payload_bytes,
            headers={"X-Webhook-Signature": sig},
        )

    assert res.status_code == 200
    assert sub.status == "PAST_DUE"
    assert sub.grace_period_end_at is not None


def test_duplicate_webhook_processed_idempotently(client: TestClient) -> None:
    """Duplicate webhook event is acknowledged without executing state transitions again."""
    mock_event = PaymentWebhookEvent(
        id=uuid.uuid4(),
        event_id="evt_duplicate_001",
        provider="mock",
        event_type="invoice.paid",
        payload={},
        is_processed=True,
    )

    mock_db = create_mock_db_session()
    # Check idempotency table -> returns existing processed event
    mock_db.execute.return_value = create_mock_result(scalar=mock_event)

    payload_dict = {"id": "evt_duplicate_001", "type": "invoice.paid"}
    payload_bytes = json.dumps(payload_dict).encode("utf-8")
    adapter = SandboxMockPaymentGatewayAdapter()
    sig = hmac.new(adapter.secret.encode("utf-8"), payload_bytes, hashlib.sha256).hexdigest()

    with fastapi_dependency_overrides(
        app,
        user=create_mock_user(),
        org=create_mock_organization(),
        mock_db=mock_db,
    ):
        res = client.post(
            "/api/v1/billing/webhooks/mock",
            content=payload_bytes,
            headers={"X-Webhook-Signature": sig},
        )

    assert res.status_code == 200
    body = res.json()
    assert body["data"]["status"] == "already_processed"
    assert body["data"]["event_id"] == "evt_duplicate_001"
