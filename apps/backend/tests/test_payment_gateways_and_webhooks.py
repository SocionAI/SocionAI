"""
Test Suite: Payment Gateway Adapters, Webhook Signatures & Idempotency.
"""

import hashlib
import hmac
import json
import uuid
from decimal import Decimal
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient

from app.core.exceptions import BasePlatformException
from app.main import app
from app.modules.billing.gateways import factory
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
        success_url="https://app.socionai.com/success",
        cancel_url="https://app.socionai.com/cancel",
    )

    assert "session_id=" in checkout_res.checkout_url
    assert checkout_res.session_id.startswith("mock_cs_")

    # Verify signature verification logic
    payload = b'{"event":"test"}'
    valid_sig = hmac.new(b"test_sandbox_secret", payload, hashlib.sha256).hexdigest()
    assert adapter.verify_webhook_signature(payload, valid_sig) is True
    assert adapter.verify_webhook_signature(payload, "invalid_sig") is False


@pytest.mark.parametrize("provider", ["mock", "stripe", "razorpay"])
@pytest.mark.parametrize("environment", ["development", "testing", "sandbox"])
def test_payment_gateway_factory(
    provider: str, environment: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Every DEV/test provider selection is isolated from live billing adapters."""
    monkeypatch.setattr(
        factory, "settings", SimpleNamespace(ENVIRONMENT=environment, ENABLE_SANDBOX_MODE=False)
    )
    assert isinstance(get_payment_gateway(provider), SandboxMockPaymentGatewayAdapter)


@pytest.mark.parametrize("provider", ["mock", "stripe", "razorpay"])
def test_live_billing_never_fabricates_provider_success(
    provider: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(
        factory, "settings", SimpleNamespace(ENVIRONMENT="production", ENABLE_SANDBOX_MODE=False)
    )
    with pytest.raises(BasePlatformException) as error:
        get_payment_gateway(provider)
    assert error.value.status_code == 503


def test_explicit_sandbox_mode_remains_isolated(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(
        factory, "settings", SimpleNamespace(ENVIRONMENT="qa", ENABLE_SANDBOX_MODE=True)
    )
    assert isinstance(get_payment_gateway("stripe"), SandboxMockPaymentGatewayAdapter)


@pytest.mark.asyncio
async def test_live_stripe_and_razorpay_adapters_use_real_http_contracts(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    import httpx
    from pydantic import SecretStr

    monkeypatch.setattr(
        factory,
        "settings",
        SimpleNamespace(
            ENVIRONMENT="production",
            ENABLE_SANDBOX_MODE=False,
            STRIPE_SECRET_KEY=SecretStr("sk_live_test_123456"),
            STRIPE_WEBHOOK_SECRET=SecretStr("whsec_test_123456"),
            RAZORPAY_KEY_ID="rzp_live_123456",
            RAZORPAY_KEY_SECRET=SecretStr("rzp_secret_123456"),
            RAZORPAY_WEBHOOK_SECRET=SecretStr("rzp_whsec_123456"),
        ),
    )
    stripe_adapter = get_payment_gateway("stripe")
    razorpay_adapter = get_payment_gateway("razorpay")
    assert isinstance(stripe_adapter, StripePaymentGatewayAdapter)
    assert isinstance(razorpay_adapter, RazorpayPaymentGatewayAdapter)

    def stripe_handler(request: httpx.Request) -> httpx.Response:
        assert request.headers["Authorization"] == "Bearer sk_live_test_123456"
        if request.url.path == "/v1/customers":
            return httpx.Response(200, json={"id": "cus_real_123"})
        if request.url.path == "/v1/checkout/sessions":
            return httpx.Response(
                200,
                json={
                    "id": "cs_real_123",
                    "url": "https://checkout.stripe.com/pay/cs_real_123",
                    "payment_intent": "pi_real_123",
                },
            )
        if request.url.path == "/v1/refunds":
            return httpx.Response(
                200, json={"id": "re_real_123", "currency": "usd", "status": "succeeded"}
            )
        return httpx.Response(404, json={"error": "not_found"})

    stripe_live = StripePaymentGatewayAdapter(
        "sk_live_test_123456",
        "whsec_test_123456",
        transport=httpx.MockTransport(stripe_handler),
    )
    cus = await stripe_live.create_customer("org-1", "Acme", "billing@acme.test")
    assert cus.gateway_customer_id == "cus_real_123"
    cs = await stripe_live.create_checkout_session(
        cus.gateway_customer_id, "PRO", Decimal("49.00"), "USD", "https://ok", "https://cancel"
    )
    assert cs.session_id == "cs_real_123"
    ref = await stripe_live.initiate_refund("pi_real_123", Decimal("10.00"))
    assert ref.refund_id == "re_real_123"

    def razorpay_handler(request: httpx.Request) -> httpx.Response:
        assert request.headers["Authorization"].startswith("Basic ")
        if request.url.path == "/v1/orders":
            return httpx.Response(200, json={"id": "order_real_123"})
        return httpx.Response(404, json={"error": "not_found"})

    rzp_live = RazorpayPaymentGatewayAdapter(
        "rzp_live_123456",
        "rzp_secret_123456",
        "rzp_whsec_123456",
        transport=httpx.MockTransport(razorpay_handler),
    )
    order = await rzp_live.create_checkout_session(
        "cust_1", "PRO", Decimal("999.00"), "INR", "https://ok", "https://cancel"
    )
    assert order.session_id == "order_real_123"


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


@pytest.mark.asyncio
async def test_stripe_and_razorpay_adapters_signatures_webhooks_and_refunds() -> None:
    import httpx

    def mock_stripe(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/v1/customers":
            return httpx.Response(200, json={"id": "cus_test_1"})
        if request.url.path == "/v1/checkout/sessions":
            return httpx.Response(
                200,
                json={
                    "id": "cs_test_1",
                    "url": "https://checkout.stripe.com/c/pay/cs_test_1",
                    "payment_intent": "pi_test_1",
                },
            )
        if request.url.path == "/v1/refunds":
            return httpx.Response(
                200, json={"id": "re_test_1", "currency": "usd", "status": "succeeded"}
            )
        return httpx.Response(404)

    def mock_razorpay(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/v1/customers":
            return httpx.Response(200, json={"id": "cust_test_1"})
        if request.url.path == "/v1/orders":
            return httpx.Response(200, json={"id": "order_test_1"})
        if request.url.path.endswith("/refund"):
            return httpx.Response(
                200, json={"id": "rfnd_test_1", "currency": "INR", "status": "processed"}
            )
        return httpx.Response(404)

    stripe_gw = StripePaymentGatewayAdapter(
        secret_key="sk_test_123",
        webhook_secret="whsec_stripe",
        transport=httpx.MockTransport(mock_stripe),
    )
    cust_s = await stripe_gw.create_customer("org-12345678", "Acme", "billing@acme.com")
    assert cust_s.gateway_customer_id.startswith("cus_")

    sess_s = await stripe_gw.create_checkout_session(
        cust_s.gateway_customer_id,
        "PRO_MONTHLY",
        Decimal("99.00"),
        "USD",
        "https://app.example.com/ok",
        "https://app.example.com/cancel",
    )
    assert sess_s.checkout_url.startswith("https://checkout.stripe.com/")

    payload_s = json.dumps(
        {
            "id": "evt_stripe_1",
            "type": "invoice.paid",
            "data": {
                "object": {
                    "id": "in_1",
                    "subscription": "sub_1",
                    "amount_paid": 9900,
                    "currency": "usd",
                }
            },
        }
    ).encode("utf-8")
    import time

    ts_now = str(int(time.time()))
    sig_hex = hmac.new(
        b"whsec_stripe", f"{ts_now}.".encode("utf-8") + payload_s, hashlib.sha256
    ).hexdigest()
    good_hdr = f"t={ts_now},v1={sig_hex}"
    assert stripe_gw.verify_webhook_signature(payload_s, good_hdr) is True
    assert stripe_gw.verify_webhook_signature(payload_s, f"t={ts_now},v1=deadbeef") is False

    parsed_s = await stripe_gw.process_webhook_event(payload_s, good_hdr)
    assert parsed_s.is_valid is True
    assert parsed_s.amount_paid == Decimal("99.00")
    assert parsed_s.currency == "USD"

    bad_json_sig = hmac.new(
        b"whsec_stripe", f"{ts_now}.".encode("utf-8") + b"{bad", hashlib.sha256
    ).hexdigest()
    bad_json_res = await stripe_gw.process_webhook_event(
        b"{bad", f"t={ts_now},v1={bad_json_sig}"
    )
    assert bad_json_res.status == "MALFORMED_PAYLOAD"

    refund_s = await stripe_gw.initiate_refund("tx_1", Decimal("25.00"), reason="duplicate")
    assert refund_s.refund_id.startswith("re_")
    assert refund_s.status == "SUCCESS"

    rzp = RazorpayPaymentGatewayAdapter(
        key_id="rzp_test",
        key_secret="sec",
        webhook_secret="rzp_wh",
        transport=httpx.MockTransport(mock_razorpay),
    )
    cust_r = await rzp.create_customer("org-87654321", "Bistro", "bistro@example.in")
    assert cust_r.gateway_customer_id.startswith("cust_")
    sess_r = await rzp.create_checkout_session(
        cust_r.gateway_customer_id,
        "GROWTH_INR",
        Decimal("4999.00"),
        "INR",
        "https://app.example.in/ok",
        "https://app.example.in/cancel",
    )
    assert "razorpay.com" in sess_r.checkout_url

    payload_r = json.dumps(
        {
            "event_id": "evt_rzp_1",
            "event": "payment.captured",
            "payload": {
                "payment": {"entity": {"order_id": "order_1", "amount": 499900, "currency": "inr"}}
            },
        }
    ).encode("utf-8")
    sig_r = hmac.new(b"rzp_wh", payload_r, hashlib.sha256).hexdigest()
    parsed_r = await rzp.process_webhook_event(payload_r, sig_r)
    assert parsed_r.is_valid is True
    assert parsed_r.amount_paid == Decimal("4999.00")
    assert parsed_r.currency == "INR"
    assert (await rzp.process_webhook_event(payload_r, "wrong")).status == "INVALID_SIGNATURE"

    refund_r = await rzp.initiate_refund("pay_1", Decimal("500.00"))
    assert refund_r.refund_id.startswith("rfnd_")
    assert refund_r.currency == "INR"
