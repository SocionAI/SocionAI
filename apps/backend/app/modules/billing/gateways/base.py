"""
Abstract Payment Gateway Port & Data Contracts.
"""

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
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
class WebhookProcessingResult:
    event_id: str
    event_type: str
    is_valid: bool
    status: str
    invoice_id: str | None = None
    gateway_subscription_id: str | None = None
    amount_paid: Decimal | None = None
    currency: str | None = None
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
