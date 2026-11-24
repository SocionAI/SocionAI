"""
Deterministic Sandbox & Testing Mock Payment Gateway Adapter.
"""

import hashlib
import hmac
import json
import uuid
from decimal import Decimal
from typing import Any

from app.modules.billing.gateways.base import (
    CheckoutSessionResult,
    CustomerCreationResult,
    PaymentGatewayPort,
    RefundResult,
    WebhookProcessingResult,
)


class SandboxMockPaymentGatewayAdapter(PaymentGatewayPort):
    """
    Deterministic Sandbox Adapter:
    Allows full local and automated test execution with zero external network costs.
    """

    MOCK_WEBHOOK_SECRET = "mock_webhook_secret_key_12345"

    def __init__(self, secret: str | None = None) -> None:
        self.secret = secret or self.MOCK_WEBHOOK_SECRET

    async def create_customer(
        self,
        organization_id: str,
        name: str,
        email: str,
        metadata: dict[str, Any] | None = None,
    ) -> CustomerCreationResult:
        customer_id = f"mock_cus_{organization_id[:8]}_{uuid.uuid4().hex[:8]}"
        return CustomerCreationResult(
            gateway_customer_id=customer_id,
            metadata={"provider": "mock", "org_id": organization_id, **(metadata or {})},
        )

    async def create_checkout_session(
        self,
        customer_id: str,
        plan_code: str,
        amount: Decimal,
        currency: str,
        success_url: str,
        cancel_url: str,
        metadata: dict[str, Any] | None = None,
    ) -> CheckoutSessionResult:
        session_id = f"mock_cs_{uuid.uuid4().hex}"
        checkout_url = f"{success_url}?session_id={session_id}&plan={plan_code}"
        return CheckoutSessionResult(
            session_id=session_id,
            checkout_url=checkout_url,
            payment_intent_id=f"mock_pi_{uuid.uuid4().hex}",
            metadata={"plan_code": plan_code, "amount": str(amount), "currency": currency},
        )

    def verify_webhook_signature(
        self,
        payload_bytes: bytes,
        signature_header: str,
    ) -> bool:
        if not signature_header:
            return False
        # Calculate expected HMAC-SHA256
        expected_sig = hmac.new(
            self.secret.encode("utf-8"),
            payload_bytes,
            hashlib.sha256,
        ).hexdigest()
        return hmac.compare_digest(expected_sig, signature_header)

    async def process_webhook_event(
        self,
        payload_bytes: bytes,
        signature_header: str,
    ) -> WebhookProcessingResult:
        is_valid = self.verify_webhook_signature(payload_bytes, signature_header)
        if not is_valid:
            return WebhookProcessingResult(
                event_id="unknown",
                event_type="unknown",
                is_valid=False,
                status="INVALID_SIGNATURE",
                error_message="Cryptographic signature verification failed.",
            )

        try:
            data = json.loads(payload_bytes.decode("utf-8"))
        except json.JSONDecodeError:
            return WebhookProcessingResult(
                event_id="malformed",
                event_type="malformed",
                is_valid=False,
                status="MALFORMED_PAYLOAD",
                error_message="Invalid JSON payload.",
            )

        event_id = data.get("id", f"mock_evt_{uuid.uuid4().hex}")
        event_type = data.get("type", "invoice.paid")
        payload_data = data.get("data", {})

        amount_val = payload_data.get("amount")
        amount_dec = Decimal(str(amount_val)) if amount_val is not None else Decimal("0.00")

        return WebhookProcessingResult(
            event_id=event_id,
            event_type=event_type,
            is_valid=True,
            status="SUCCESS",
            invoice_id=payload_data.get("invoice_id"),
            gateway_subscription_id=payload_data.get("subscription_id"),
            amount_paid=amount_dec,
            currency=payload_data.get("currency", "USD"),
            raw_payload=data,
        )

    async def initiate_refund(
        self,
        transaction_id: str,
        amount: Decimal,
        reason: str | None = None,
    ) -> RefundResult:
        refund_id = f"mock_re_{uuid.uuid4().hex}"
        return RefundResult(
            refund_id=refund_id,
            amount_refunded=amount,
            currency="USD",
            status="SUCCESS",
            metadata={"tx_id": transaction_id, "reason": reason or "requested_by_customer"},
        )
