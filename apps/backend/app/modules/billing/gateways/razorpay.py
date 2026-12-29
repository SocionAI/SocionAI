"""
Razorpay Payment Gateway Adapter Implementation.
"""

import hashlib
import hmac
import json
import uuid
from decimal import Decimal
from typing import Any

import httpx
from fastapi import status

from app.core.exceptions import BasePlatformException
from app.modules.billing.gateways.base import (
    CheckoutSessionResult,
    CustomerCreationResult,
    PaymentGatewayPort,
    RefundResult,
    WebhookProcessingResult,
)

RAZORPAY_API_BASE = "https://api.razorpay.com/v1"


class RazorpayPaymentGatewayAdapter(PaymentGatewayPort):
    """Razorpay Subscriptions, Orders, and Multi-Currency Billing Adapter."""

    def __init__(
        self,
        key_id: str,
        key_secret: str,
        webhook_secret: str,
        *,
        transport: httpx.AsyncBaseTransport | None = None,
        timeout_seconds: float = 15.0,
    ):
        self.key_id = key_id
        self.key_secret = key_secret
        self.webhook_secret = webhook_secret
        self._transport = transport
        self._timeout = timeout_seconds

    async def _post_json(self, path: str, body: dict[str, Any]) -> dict[str, Any]:
        try:
            async with httpx.AsyncClient(
                base_url=RAZORPAY_API_BASE,
                auth=(self.key_id, self.key_secret),
                timeout=self._timeout,
                transport=self._transport,
            ) as client:
                response = await client.post(path, json=body)
        except httpx.HTTPError as exc:
            raise BasePlatformException(
                message="Razorpay payment gateway request failed.",
                code="PAYMENT_GATEWAY_ERROR",
                status_code=status.HTTP_502_BAD_GATEWAY,
            ) from exc

        if response.status_code >= 400:
            raise BasePlatformException(
                message=f"Razorpay payment gateway rejected request (HTTP {response.status_code}).",
                code="PAYMENT_GATEWAY_ERROR",
                status_code=status.HTTP_502_BAD_GATEWAY,
            )
        return dict(response.json())

    async def create_customer(
        self,
        organization_id: str,
        name: str,
        email: str,
        metadata: dict[str, Any] | None = None,
    ) -> CustomerCreationResult:
        payload = await self._post_json(
            "/customers",
            {
                "name": name,
                "email": email,
                "fail_existing": 0,
                "notes": {"organization_id": organization_id, **(metadata or {})},
            },
        )
        return CustomerCreationResult(
            gateway_customer_id=str(payload["id"]),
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
        amount_subunits = int((amount * Decimal("100")).quantize(Decimal("1")))
        payload = await self._post_json(
            "/orders",
            {
                "amount": amount_subunits,
                "currency": currency.upper(),
                "receipt": f"rcpt_{plan_code[:24]}",
                "notes": {
                    "customer_id": customer_id,
                    "plan_code": plan_code,
                    "success_url": success_url,
                    "cancel_url": cancel_url,
                    **(metadata or {}),
                },
            },
        )
        order_id = str(payload["id"])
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
        timestamp_header: str | None = None,
        max_replay_skew_seconds: int = 300,
    ) -> bool:
        if not signature_header or not self.webhook_secret:
            return False
        if timestamp_header is not None and timestamp_header.strip():
            import time

            try:
                event_ts = int(timestamp_header.strip())
            except ValueError:
                return False
            if abs(time.time() - event_ts) > max_replay_skew_seconds:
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
        amount_subunits = int((amount * Decimal("100")).quantize(Decimal("1")))
        payload = await self._post_json(
            f"/payments/{transaction_id}/refund",
            {
                "amount": amount_subunits,
                "notes": {"reason": reason or "requested_by_customer"},
            },
        )
        return RefundResult(
            refund_id=str(payload["id"]),
            amount_refunded=amount,
            currency=str(payload.get("currency") or "INR").upper(),
            status=str(payload.get("status") or "processed").upper(),
            metadata={"tx_id": transaction_id, "reason": reason or "requested_by_customer"},
        )
