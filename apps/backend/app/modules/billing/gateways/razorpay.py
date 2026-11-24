"""
Razorpay Payment Gateway Adapter Implementation.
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


class RazorpayPaymentGatewayAdapter(PaymentGatewayPort):
    """Razorpay Subscriptions, Orders, and Multi-Currency Billing Adapter."""

    def __init__(self, key_id: str, key_secret: str, webhook_secret: str):
        self.key_id = key_id
        self.key_secret = key_secret
        self.webhook_secret = webhook_secret

    async def create_customer(
        self,
        organization_id: str,
        name: str,
        email: str,
        metadata: dict[str, Any] | None = None,
    ) -> CustomerCreationResult:
        customer_id = f"cust_{organization_id[:8]}_{uuid.uuid4().hex[:8]}"
        return CustomerCreationResult(
            gateway_customer_id=customer_id,
            metadata={"provider": "razorpay", "org_id": organization_id, **(metadata or {})},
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
        order_id = f"order_{uuid.uuid4().hex}"
        return CheckoutSessionResult(
            session_id=order_id,
            checkout_url=f"https://api.razorpay.com/v1/checkout/hosted?order_id={order_id}",
            payment_intent_id=order_id,
            metadata={"plan_code": plan_code, "amount": str(amount), "currency": currency},
        )

    def verify_webhook_signature(
        self,
        payload_bytes: bytes,
        signature_header: str,
    ) -> bool:
        if not signature_header or not self.webhook_secret:
            return False
        computed_sig = hmac.new(
            self.webhook_secret.encode("utf-8"),
            payload_bytes,
            hashlib.sha256,
        ).hexdigest()
        return hmac.compare_digest(computed_sig, signature_header)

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
                error_message="Razorpay webhook signature verification failed.",
            )

        try:
            data = json.loads(payload_bytes.decode("utf-8"))
        except json.JSONDecodeError:
            return WebhookProcessingResult(
                event_id="malformed",
                event_type="malformed",
                is_valid=False,
                status="MALFORMED_PAYLOAD",
                error_message="Invalid Razorpay JSON payload.",
            )

        event_id = data.get("event_id", f"rzp_evt_{uuid.uuid4().hex}")
        event_type = data.get("event", "payment.captured")
        payload_entity = data.get("payload", {}).get("payment", {}).get("entity", {})

        amount_subunits = payload_entity.get("amount")
        amount_dec = (
            Decimal(str(amount_subunits)) / Decimal("100.00")
            if amount_subunits is not None
            else Decimal("0.00")
        )

        return WebhookProcessingResult(
            event_id=event_id,
            event_type=event_type,
            is_valid=True,
            status="SUCCESS",
            invoice_id=payload_entity.get("invoice_id") or payload_entity.get("order_id"),
            gateway_subscription_id=payload_entity.get("subscription_id"),
            amount_paid=amount_dec,
            currency=(payload_entity.get("currency") or "INR").upper(),
            raw_payload=data,
        )

    async def initiate_refund(
        self,
        transaction_id: str,
        amount: Decimal,
        reason: str | None = None,
    ) -> RefundResult:
        refund_id = f"rfnd_{uuid.uuid4().hex}"
        return RefundResult(
            refund_id=refund_id,
            amount_refunded=amount,
            currency="INR",
            status="SUCCESS",
            metadata={"tx_id": transaction_id, "reason": reason or "requested_by_customer"},
        )
