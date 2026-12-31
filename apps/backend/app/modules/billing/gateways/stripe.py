"""
Stripe Payment Gateway Adapter Implementation.
"""

import hashlib
import hmac
import json
import time
import uuid
from decimal import Decimal
from typing import Any

import httpx
from fastapi import status

from app.core.exceptions import BasePlatformException
from datetime import datetime, timezone
from app.modules.billing.gateways.base import (
    CheckoutSessionResult,
    CustomerCreationResult,
    MandateCreationResult,
    PaymentGatewayPort,
    PaymentMethodCapability,
    RefundResult,
    WebhookProcessingResult,
)

STRIPE_API_BASE = "https://api.stripe.com/v1"


class StripePaymentGatewayAdapter(PaymentGatewayPort):
    """Production Stripe Checkout, Subscriptions & Invoicing integration."""

    def __init__(
        self,
        secret_key: str,
        webhook_secret: str,
        *,
        transport: httpx.AsyncBaseTransport | None = None,
        timeout_seconds: float = 15.0,
    ):
        self.secret_key = secret_key
        self.webhook_secret = webhook_secret
        self._transport = transport
        self._timeout = timeout_seconds

    async def _post_form(
        self,
        path: str,
        data: dict[str, str],
        *,
        idempotency_key: str | None = None,
    ) -> dict[str, Any]:
        headers = {"Authorization": f"Bearer {self.secret_key}"}
        if idempotency_key:
            headers["Idempotency-Key"] = idempotency_key
        try:
            async with httpx.AsyncClient(
                base_url=STRIPE_API_BASE,
                timeout=self._timeout,
                transport=self._transport,
            ) as client:
                response = await client.post(path, data=data, headers=headers)
        except httpx.HTTPError as exc:
            raise BasePlatformException(
                message="Stripe payment gateway request failed.",
                code="PAYMENT_GATEWAY_ERROR",
                status_code=status.HTTP_502_BAD_GATEWAY,
            ) from exc

        if response.status_code >= 400:
            raise BasePlatformException(
                message=f"Stripe payment gateway rejected request (HTTP {response.status_code}).",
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
        form_data: dict[str, str] = {
            "name": name,
            "email": email,
            "metadata[organization_id]": organization_id,
        }
        for key, value in (metadata or {}).items():
            form_data[f"metadata[{key}]"] = str(value)

        payload = await self._post_form(
            "/customers",
            form_data,
            idempotency_key=f"cus-{organization_id}",
        )
        return CustomerCreationResult(
            gateway_customer_id=str(payload["id"]),
            metadata={"provider": "stripe", "org_id": organization_id, **(metadata or {})},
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
        unit_amount = int((amount * Decimal("100")).quantize(Decimal("1")))
        form_data: dict[str, str] = {
            "mode": "payment",
            "customer": customer_id,
            "success_url": success_url,
            "cancel_url": cancel_url,
            "line_items[0][price_data][currency]": currency.lower(),
            "line_items[0][price_data][unit_amount]": str(unit_amount),
            "line_items[0][price_data][product_data][name]": plan_code,
            "line_items[0][quantity]": "1",
            "metadata[plan_code]": plan_code,
        }
        for key, value in (metadata or {}).items():
            form_data[f"metadata[{key}]"] = str(value)

        payload = await self._post_form("/checkout/sessions", form_data)
        return CheckoutSessionResult(
            session_id=str(payload["id"]),
            checkout_url=str(payload["url"]),
            payment_intent_id=payload.get("payment_intent"),
            metadata={"plan_code": plan_code, "amount": str(amount), "currency": currency},
        )

    def verify_webhook_signature(
        self,
        payload_bytes: bytes,
        signature_header: str,
    ) -> bool:
        """
        Validates Stripe-Signature header: t=timestamp,v1=signature
        Computes HMAC-SHA256 of timestamp + '.' + payload
        """
        if not signature_header or not self.webhook_secret:
            return False

        header_dict: dict[str, str] = {}
        for item in signature_header.split(","):
            parts = item.strip().split("=", 1)
            if len(parts) == 2:
                header_dict[parts[0]] = parts[1]

        timestamp = header_dict.get("t")
        expected_sig = header_dict.get("v1")
        if not timestamp or not expected_sig:
            return False

        try:
            ts_int = int(timestamp)
        except ValueError:
            return False

        from app.core.config import get_settings

        replay_window = get_settings().WEBHOOK_REPLAY_WINDOW_SECONDS
        if abs(time.time() - ts_int) > replay_window:
            return False

        signed_payload = f"{timestamp}.".encode("utf-8") + payload_bytes
        computed_sig = hmac.new(
            self.webhook_secret.encode("utf-8"),
            signed_payload,
            hashlib.sha256,
        ).hexdigest()

        return hmac.compare_digest(computed_sig, expected_sig)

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
                error_message="Stripe webhook signature validation failed.",
            )

        try:
            data = json.loads(payload_bytes.decode("utf-8"))
        except json.JSONDecodeError:
            return WebhookProcessingResult(
                event_id="malformed",
                event_type="malformed",
                is_valid=False,
                status="MALFORMED_PAYLOAD",
                error_message="Invalid Stripe JSON payload.",
            )

        event_id = data.get("id", f"evt_{uuid.uuid4().hex}")
        event_type = data.get("type", "invoice.paid")
        data_obj = data.get("data", {}).get("object", {})

        amount_cents = data_obj.get("amount_paid") or data_obj.get("amount")
        amount_dec = (
            Decimal(str(amount_cents)) / Decimal("100.00")
            if amount_cents is not None
            else Decimal("0.00")
        )

        return WebhookProcessingResult(
            event_id=event_id,
            event_type=event_type,
            is_valid=True,
            status="SUCCESS",
            invoice_id=data_obj.get("id"),
            gateway_subscription_id=data_obj.get("subscription") or data_obj.get("metadata", {}).get("subscription_id"),
            provider_mandate_ref=data_obj.get("id")
            if event_type.startswith("setup_intent.")
            else data_obj.get("payment_method"),
            mandate_status="ACTIVE"
            if event_type == "setup_intent.succeeded"
            else (
                "FAILED"
                if event_type == "setup_intent.setup_failed"
                else ("REVOKED" if event_type == "payment_method.detached" else None)
            ),
            amount_paid=amount_dec,
            currency=(data_obj.get("currency") or "usd").upper(),
            event_created_at=datetime.fromtimestamp(int(data["created"]), tz=timezone.utc)
            if data.get("created")
            else None,
            raw_payload=data,
        )

    async def list_supported_payment_methods(
        self,
        currency: str,
        amount: Decimal,
        recurring: bool = True,
    ) -> list[PaymentMethodCapability]:
        return [
            PaymentMethodCapability(
                method_code="CARD",
                label="Debit / Credit Card",
                available=True,
                supports_recurring=True,
            ),
            PaymentMethodCapability(
                method_code="UPI_AUTOPAY",
                label="UPI AutoPay",
                available=False,
                supports_recurring=False,
                reason="UPI AutoPay is not supported via Stripe; select Razorpay for INR UPI AutoPay.",
            ),
            PaymentMethodCapability(
                method_code="EMANDATE",
                label="Bank e-Mandate / NACH",
                available=False,
                supports_recurring=False,
                reason="Indian e-Mandate is supported via Razorpay only.",
            ),
            PaymentMethodCapability(
                method_code="EMI",
                label="EMI / Installments",
                available=False,
                supports_recurring=False,
                reason="No provider-confirmed EMI offers available on Stripe for this subscription.",
            ),
        ]

    async def create_mandate_session(
        self,
        customer_id: str,
        method_type: str,
        max_amount: Decimal,
        currency: str,
        frequency: str,
        success_url: str,
        cancel_url: str,
        metadata: dict[str, Any] | None = None,
    ) -> MandateCreationResult:
        form_data = {
            "mode": "setup",
            "customer": customer_id,
            "success_url": success_url,
            "cancel_url": cancel_url,
            "currency": currency.lower(),
            "payment_method_types[0]": "card",
        }
        for key, value in (metadata or {}).items():
            form_data[f"metadata[{key}]"] = str(value)
        payload = await self._post_form("/checkout/sessions", form_data)
        return MandateCreationResult(
            provider_mandate_ref=str(payload.get("setup_intent") or payload["id"]),
            auth_url=str(payload["url"]),
            status="PENDING",
            method_type="CARD",
            metadata={"session_id": str(payload["id"])},
        )

    async def cancel_subscription(
        self,
        gateway_subscription_id: str,
        immediate: bool = False,
    ) -> bool:
        await self._post_form(
            f"/subscriptions/{gateway_subscription_id}",
            {"cancel_at_period_end": "false" if immediate else "true"},
        )
        return True

    async def initiate_refund(
        self,
        transaction_id: str,
        amount: Decimal,
        reason: str | None = None,
    ) -> RefundResult:
        amount_cents = int((amount * Decimal("100")).quantize(Decimal("1")))
        form_data = {
            "payment_intent": transaction_id,
            "amount": str(amount_cents),
            "reason": reason or "requested_by_customer",
        }
        payload = await self._post_form(
            "/refunds",
            form_data,
            idempotency_key=f"refund-{transaction_id}-{amount_cents}",
        )
        raw_status = str(payload.get("status") or "succeeded").lower()
        return RefundResult(
            refund_id=str(payload["id"]),
            amount_refunded=amount,
            currency=str(payload.get("currency") or "USD").upper(),
            status="SUCCESS" if raw_status == "succeeded" else raw_status.upper(),
            metadata={"tx_id": transaction_id, "reason": reason or "requested_by_customer"},
        )
