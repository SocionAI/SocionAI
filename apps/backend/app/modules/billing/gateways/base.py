"""
Abstract Payment Gateway Port & Data Contracts.
"""

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from datetime import datetime
from decimal import Decimal
from typing import Any


@dataclass
class CustomerCreationResult:
    gateway_customer_id: str
    metadata: dict[str, Any] = field(default_factory=dict)


@dataclass
class CheckoutSessionResult:
    session_id: str
    checkout_url: str
    payment_intent_id: str | None = None
    metadata: dict[str, Any] = field(default_factory=dict)


@dataclass
class PaymentMethodCapability:
    method_code: str  # CARD | UPI | UPI_AUTOPAY | EMANDATE | NETBANKING | EMI | INSTALLMENT
    label: str
    available: bool
    supports_recurring: bool
    is_sandbox: bool = False
    reason: str | None = None


@dataclass
class EmiOptionDTO:
    plan_ref: str
    issuer_name: str
    tenure_months: int
    monthly_installment_amount: Decimal
    interest_rate_percent: Decimal
    total_interest_amount: Decimal
    processing_fee: Decimal
    tax_amount: Decimal
    total_payable_amount: Decimal
    currency: str
    is_no_cost_emi: bool = False
    supports_recurring: bool = False
    is_sandbox: bool = False


@dataclass
class MandateCreationResult:
    provider_mandate_ref: str
    auth_url: str
    status: str  # PENDING | ACTIVE | FAILED
    method_type: str
    metadata: dict[str, Any] = field(default_factory=dict)


@dataclass
class MandateChargeResult:
    transaction_id: str
    status: str  # SUCCESS | FAILED | PENDING
    amount: Decimal
    currency: str
    failure_reason: str | None = None
    metadata: dict[str, Any] = field(default_factory=dict)


@dataclass
class WebhookProcessingResult:
    event_id: str
    event_type: str
    is_valid: bool
    status: str
    invoice_id: str | None = None
    gateway_subscription_id: str | None = None
    provider_mandate_ref: str | None = None
    mandate_status: str | None = None
    emi_status: str | None = None
    amount_paid: Decimal | None = None
    currency: str | None = None
    event_created_at: datetime | None = None
    error_message: str | None = None
    raw_payload: dict[str, Any] = field(default_factory=dict)


@dataclass
class RefundResult:
    refund_id: str
    amount_refunded: Decimal
    currency: str
    status: str
    metadata: dict[str, Any] = field(default_factory=dict)


class PaymentGatewayPort(ABC):
    """Abstract interface defining required provider capabilities."""

    @abstractmethod
    async def create_customer(
        self,
        organization_id: str,
        name: str,
        email: str,
        metadata: dict[str, Any] | None = None,
    ) -> CustomerCreationResult:
        """Provisions or syncs a customer entity with the gateway."""
        pass

    @abstractmethod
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
        """Initializes a hosted checkout session."""
        pass

    @abstractmethod
    def verify_webhook_signature(
        self,
        payload_bytes: bytes,
        signature_header: str,
    ) -> bool:
        """Verifies cryptographic authenticity of inbound provider webhook."""
        pass

    @abstractmethod
    async def process_webhook_event(
        self,
        payload_bytes: bytes,
        signature_header: str,
    ) -> WebhookProcessingResult:
        """Parses and standardizes provider webhook payload."""
        pass

    @abstractmethod
    async def initiate_refund(
        self,
        transaction_id: str,
        amount: Decimal,
        reason: str | None = None,
    ) -> RefundResult:
        """Executes full or partial refund."""
        pass

    async def list_supported_payment_methods(
        self,
        currency: str,
        amount: Decimal,
        recurring: bool = True,
    ) -> list[PaymentMethodCapability]:
        """Returns genuine provider-supported payment methods for the currency/amount."""
        return [
            PaymentMethodCapability(
                method_code="CARD",
                label="Debit / Credit Card",
                available=True,
                supports_recurring=True,
            )
        ]

    async def list_emi_options(
        self,
        amount: Decimal,
        currency: str,
        plan_code: str,
    ) -> list[EmiOptionDTO]:
        """Returns ONLY provider-confirmed EMI/installment offers (empty when unsupported)."""
        return []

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
        """Creates a provider mandate authorization session (always starts PENDING)."""
        raise NotImplementedError("Mandate authorization is not implemented for this provider.")

    async def revoke_mandate(self, provider_mandate_ref: str) -> bool:
        """Revokes an existing recurring payment mandate at the provider."""
        raise NotImplementedError("Mandate revocation is not implemented for this provider.")

    async def charge_recurring_mandate(
        self,
        provider_mandate_ref: str,
        amount: Decimal,
        currency: str,
        idempotency_key: str,
        description: str,
    ) -> MandateChargeResult:
        """Charges an authorized active mandate without exceeding authorized limits."""
        raise NotImplementedError("Recurring mandate charging is not implemented for this provider.")

    async def cancel_subscription(
        self,
        gateway_subscription_id: str,
        immediate: bool = False,
    ) -> bool:
        """Cancels a recurring subscription on the provider."""
        raise NotImplementedError("Subscription cancellation is not implemented for this provider.")
