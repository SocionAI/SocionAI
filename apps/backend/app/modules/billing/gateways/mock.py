"""
Deterministic Sandbox & Testing Mock Payment Gateway Adapter.
Clearly labels all sandbox capabilities and EMI plans with is_sandbox=True.
Never calls external payment networks.
"""

from __future__ import annotations

import hashlib
import hmac
import json
import uuid
from datetime import datetime, timezone
from decimal import ROUND_HALF_UP, Decimal
from typing import Any

from app.modules.billing.gateways.base import (
    CheckoutSessionResult,
    CustomerCreationResult,
    EmiOptionDTO,
    MandateChargeResult,
    MandateCreationResult,
    PaymentGatewayPort,
    PaymentMethodCapability,
    RefundResult,
    WebhookProcessingResult,
)


class SandboxMockPaymentGatewayAdapter(PaymentGatewayPort):
    """Deterministic Sandbox Adapter for DEV, CI, and provider-free verification."""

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
        sep = "&" if "?" in success_url else "?"
        checkout_url = f"{success_url}{sep}session_id={session_id}&plan={plan_code}&sandbox=true"
        return CheckoutSessionResult(
            session_id=session_id,
            checkout_url=checkout_url,
            payment_intent_id=f"mock_pi_{uuid.uuid4().hex}",
            metadata={"plan_code": plan_code, "amount": str(amount), "currency": currency},
        )

    async def list_supported_payment_methods(
        self,
        currency: str,
        amount: Decimal,
        recurring: bool = True,
    ) -> list[PaymentMethodCapability]:
        cur = currency.upper()
        is_inr = cur == "INR"
        return [
            PaymentMethodCapability(
                method_code="CARD",
                label="Debit / Credit Card (Sandbox)",
                available=True,
                supports_recurring=True,
                is_sandbox=True,
            ),
            PaymentMethodCapability(
                method_code="UPI",
                label="UPI One-Time (Sandbox)",
                available=is_inr,
                supports_recurring=False,
                is_sandbox=True,
                reason=None if is_inr else "UPI is available for INR billing only.",
            ),
            PaymentMethodCapability(
                method_code="UPI_AUTOPAY",
                label="UPI AutoPay Mandate (Sandbox)",
                available=is_inr and recurring,
                supports_recurring=True,
                is_sandbox=True,
                reason=None if is_inr else "UPI AutoPay is available for INR billing only.",
            ),
            PaymentMethodCapability(
                method_code="EMANDATE",
                label="Bank e-Mandate / NACH (Sandbox)",
                available=is_inr and recurring,
                supports_recurring=True,
                is_sandbox=True,
                reason=None if is_inr else "Bank e-Mandate is available for INR billing only.",
            ),
            PaymentMethodCapability(
                method_code="NETBANKING",
                label="Net Banking (Sandbox)",
                available=is_inr,
                supports_recurring=False,
                is_sandbox=True,
                reason=None if is_inr else "Net banking is available for INR billing only.",
            ),
            PaymentMethodCapability(
                method_code="EMI",
                label="Credit/Debit Card EMI (Sandbox)",
                available=amount >= Decimal("200.00"),
                supports_recurring=False,
                is_sandbox=True,
                reason=None
                if amount >= Decimal("200.00")
                else "Minimum amount not met for EMI plans.",
            ),
        ]

    async def list_emi_options(
        self,
        amount: Decimal,
        currency: str,
        plan_code: str,
    ) -> list[EmiOptionDTO]:
        if amount < Decimal("200.00"):
            return []
        cur = currency.upper()
        # Deterministic sandbox EMI plans; clearly tagged is_sandbox=True.
        # Regular 14% p.a. interest-bearing option + 3-month no-cost demo option.
        three_mo_install = (amount / Decimal("3")).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
        six_mo_interest = (amount * Decimal("0.041")).quantize(
            Decimal("0.01"), rounding=ROUND_HALF_UP
        )
        six_mo_fee = Decimal("99.00") if cur == "INR" else Decimal("2.00")
        six_mo_tax = (six_mo_fee * Decimal("0.18")).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
        six_mo_total = amount + six_mo_interest + six_mo_fee + six_mo_tax
        six_mo_install = (six_mo_total / Decimal("6")).quantize(
            Decimal("0.01"), rounding=ROUND_HALF_UP
        )
        return [
            EmiOptionDTO(
                plan_ref=f"sbx_emi_3m_nc_{plan_code}",
                issuer_name="Sandbox Demo Bank (No-Cost Test)",
                tenure_months=3,
                monthly_installment_amount=three_mo_install,
                interest_rate_percent=Decimal("0.00"),
                total_interest_amount=Decimal("0.00"),
                processing_fee=Decimal("0.00"),
                tax_amount=Decimal("0.00"),
                total_payable_amount=amount,
                currency=cur,
                is_no_cost_emi=True,
                supports_recurring=False,
                is_sandbox=True,
            ),
            EmiOptionDTO(
                plan_ref=f"sbx_emi_6m_std_{plan_code}",
                issuer_name="Sandbox Demo Bank (14% p.a.)",
                tenure_months=6,
                monthly_installment_amount=six_mo_install,
                interest_rate_percent=Decimal("14.00"),
                total_interest_amount=six_mo_interest,
                processing_fee=six_mo_fee,
                tax_amount=six_mo_tax,
                total_payable_amount=six_mo_total,
                currency=cur,
                is_no_cost_emi=False,
                supports_recurring=False,
                is_sandbox=True,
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
        ref = f"mock_mnd_{uuid.uuid4().hex[:16]}"
        sep = "&" if "?" in success_url else "?"
        return MandateCreationResult(
            provider_mandate_ref=ref,
            auth_url=f"{success_url}{sep}mandate_ref={ref}&method={method_type}&sandbox=true",
            status="PENDING",
            method_type=method_type.upper(),
            metadata={
                "customer_id": customer_id,
                "max_amount": str(max_amount),
                "currency": currency.upper(),
                "frequency": frequency.upper(),
                **(metadata or {}),
            },
        )

    async def revoke_mandate(self, provider_mandate_ref: str) -> bool:
        return bool(provider_mandate_ref)

    async def charge_recurring_mandate(
        self,
        provider_mandate_ref: str,
        amount: Decimal,
        currency: str,
        idempotency_key: str,
        description: str,
    ) -> MandateChargeResult:
        if not provider_mandate_ref or "fail" in provider_mandate_ref.lower():
            return MandateChargeResult(
                transaction_id=f"mock_tx_{uuid.uuid4().hex[:12]}",
                status="FAILED",
                amount=amount,
                currency=currency.upper(),
                failure_reason="Simulated sandbox mandate debit failure.",
            )
        return MandateChargeResult(
            transaction_id=f"mock_tx_{uuid.uuid4().hex[:12]}",
            status="SUCCESS",
            amount=amount,
            currency=currency.upper(),
            metadata={"idempotency_key": idempotency_key, "description": description},
        )

    async def cancel_subscription(
        self,
        gateway_subscription_id: str,
        immediate: bool = False,
    ) -> bool:
        return True

    def verify_webhook_signature(
        self,
        payload_bytes: bytes,
        signature_header: str,
    ) -> bool:
        if not signature_header:
            return False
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

        created_at: datetime | None = None
        if payload_data.get("created_at"):
            try:
                created_at = datetime.fromisoformat(str(payload_data["created_at"]).replace("Z", "+00:00"))
            except ValueError:
                created_at = datetime.now(timezone.utc)

        return WebhookProcessingResult(
            event_id=event_id,
            event_type=event_type,
            is_valid=True,
            status="SUCCESS",
            invoice_id=payload_data.get("invoice_id"),
            gateway_subscription_id=payload_data.get("subscription_id"),
            provider_mandate_ref=payload_data.get("mandate_ref"),
            mandate_status=payload_data.get("mandate_status"),
            emi_status=payload_data.get("emi_status"),
            amount_paid=amount_dec,
            currency=payload_data.get("currency", "INR"),
            event_created_at=created_at,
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
            currency="INR",
            status="SUCCESS",
            metadata={"tx_id": transaction_id, "reason": reason or "requested_by_customer"},
        )
