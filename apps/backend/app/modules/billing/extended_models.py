"""
Billing Extended Models: Policies, Trial Eligibility Ledger, Promo Redemptions,
Payment Mandates, Mandate Events, Billing Cycles, Retry Attempts & EMI/Installment Plans.

Security & Integrity Guarantees:
- Zero raw card numbers, CVVs, or full bank account numbers stored (masked instrument only).
- Unique (subscription_id, cycle_number) prevents double-charging any billing cycle.
- Salted HMAC-SHA256 identity fingerprints prevent repeat trial/promo abuse while preserving privacy.
- PostgreSQL FORCE ROW LEVEL SECURITY enforced on all tenant-scoped tables via app.current_organization_id.
"""

from __future__ import annotations

import enum
import uuid
from datetime import datetime, timezone
from decimal import Decimal
from typing import Any

from sqlalchemy import (
    Boolean,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    String,
    Text,
    UniqueConstraint,
    Uuid,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.common.models import Base, TimestampMixin, UUIDPrimaryKeyMixin


class TrialActivationStatus(str, enum.Enum):
    NOT_STARTED = "NOT_STARTED"
    BLOCKED = "BLOCKED"
    ACTIVE = "ACTIVE"
    EXPIRED = "EXPIRED"
    INELIGIBLE = "INELIGIBLE"


class RenewalMode(str, enum.Enum):
    AUTO_MANDATE = "AUTO_MANDATE"
    MANUAL = "MANUAL"


class MandateMethodType(str, enum.Enum):
    CARD = "CARD"
    UPI_AUTOPAY = "UPI_AUTOPAY"
    EMANDATE = "EMANDATE"
    MANUAL = "MANUAL"


class MandateStatus(str, enum.Enum):
    PENDING = "PENDING"
    ACTIVE = "ACTIVE"
    FAILED = "FAILED"
    EXPIRED = "EXPIRED"
    CANCELLED = "CANCELLED"
    REVOKED = "REVOKED"


class BillingCycleStatus(str, enum.Enum):
    SCHEDULED = "SCHEDULED"
    INVOICED = "INVOICED"
    PAID = "PAID"
    PAST_DUE = "PAST_DUE"
    FAILED = "FAILED"
    SKIPPED = "SKIPPED"
    REFUNDED = "REFUNDED"


class InstallmentPlanStatus(str, enum.Enum):
    PENDING = "PENDING"
    APPROVED = "APPROVED"
    REJECTED = "REJECTED"
    CANCELLED = "CANCELLED"
    FAILED = "FAILED"
    COMPLETED = "COMPLETED"


class BillingPolicyConfig(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """Admin-managed commercial trial, introductory promotion, tax, renewal & payment config (zero secrets)."""

    __tablename__ = "billing_policy_configs"
    __table_args__ = (UniqueConstraint("policy_key", name="uq_billing_policy_key"),)

    policy_key: Mapped[str] = mapped_column(String(48), default="default", nullable=False)
    trial_duration_days: Mapped[int] = mapped_column(Integer, default=15, nullable=False)
    min_trial_subscription_months: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    intro_promo_enabled: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    intro_promo_code: Mapped[str] = mapped_column(
        String(64), default="FIRST_MONTH_80", nullable=False
    )
    intro_discount_percent: Mapped[Decimal] = mapped_column(
        Numeric(5, 2), default=Decimal("80.00"), nullable=False
    )
    intro_promo_valid_from: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    intro_promo_valid_until: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    tax_rates_by_country: Mapped[dict[str, Any]] = mapped_column(
        JSONB, default=lambda: {"IN": 18.0, "US": 0.0, "GB": 20.0}, nullable=False
    )
    renewal_reminder_days: Mapped[list[int]] = mapped_column(
        JSONB, default=lambda: [7, 3, 1], nullable=False
    )
    dunning_retry_schedule_hours: Mapped[list[int]] = mapped_column(
        JSONB, default=lambda: [24, 72, 120], nullable=False
    )
    grace_period_days: Mapped[int] = mapped_column(Integer, default=7, nullable=False)
    enabled_payment_methods: Mapped[list[str]] = mapped_column(
        JSONB,
        default=lambda: ["CARD", "UPI", "UPI_AUTOPAY", "EMANDATE", "NETBANKING", "EMI"],
        nullable=False,
    )
    emi_enabled: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    provider_flags: Mapped[dict[str, Any]] = mapped_column(
        JSONB,
        default=lambda: {"mock": True, "razorpay": True, "stripe": True},
        nullable=False,
    )
    updated_by: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )


class PaymentMandate(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """Authorized recurring payment mandate (Card, UPI AutoPay, Bank e-Mandate)."""

    __tablename__ = "payment_mandates"
    __table_args__ = (
        Index("ix_payment_mandates_org_created", "organization_id", "created_at"),
        Index("ix_payment_mandates_sub_status", "subscription_id", "status"),
    )

    organization_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True
    )
    subscription_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("customer_subscriptions.id", ondelete="SET NULL"), nullable=True, index=True
    )
    billing_profile_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("billing_profiles.id", ondelete="SET NULL"), nullable=True
    )
    user_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    payment_provider: Mapped[str] = mapped_column(String(32), nullable=False)
    method_type: Mapped[str] = mapped_column(String(32), nullable=False)
    provider_mandate_ref: Mapped[str | None] = mapped_column(
        String(255), nullable=True, index=True
    )
    provider_customer_ref: Mapped[str | None] = mapped_column(String(255), nullable=True)
    provider_token_ref: Mapped[str | None] = mapped_column(String(255), nullable=True)
    masked_instrument: Mapped[str | None] = mapped_column(String(128), nullable=True)
    authorized_max_amount: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    currency: Mapped[str] = mapped_column(String(3), default="INR", nullable=False)
    frequency: Mapped[str] = mapped_column(String(24), default="MONTHLY", nullable=False)
    start_date: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False
    )
    end_date: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    next_debit_date: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    consent_accepted_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False
    )
    consent_version: Mapped[str] = mapped_column(
        String(32), default="2026-12-01", nullable=False
    )
    consent_ip: Mapped[str | None] = mapped_column(String(64), nullable=True)
    consent_text_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    status: Mapped[str] = mapped_column(
        String(24), default=MandateStatus.PENDING.value, nullable=False, index=True
    )
    activated_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    revocation_reason: Mapped[str | None] = mapped_column(String(255), nullable=True)
    last_event_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    failure_reason: Mapped[str | None] = mapped_column(String(255), nullable=True)
    metadata_payload: Mapped[dict[str, Any]] = mapped_column(JSONB, default=dict, nullable=False)


class PaymentMandateEvent(Base, UUIDPrimaryKeyMixin):
    """Immutable audit ledger for mandate authorization, activation, modification, debit, and revocation."""

    __tablename__ = "payment_mandate_events"
    __table_args__ = (
        Index("ix_mandate_events_mandate_occurred", "mandate_id", "occurred_at"),
        Index("ix_mandate_events_org_occurred", "organization_id", "occurred_at"),
    )

    mandate_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("payment_mandates.id", ondelete="CASCADE"), nullable=False, index=True
    )
    organization_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True
    )
    event_type: Mapped[str] = mapped_column(String(64), nullable=False)
    previous_status: Mapped[str | None] = mapped_column(String(24), nullable=True)
    new_status: Mapped[str] = mapped_column(String(24), nullable=False)
    provider_event_id: Mapped[str | None] = mapped_column(String(255), nullable=True, index=True)
    actor_user_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    payload_sanitized: Mapped[dict[str, Any]] = mapped_column(JSONB, default=dict, nullable=False)
    occurred_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False
    )


class PromotionRedemption(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """Tracks first-time introductory promo usage per organization and privacy-safe identity fingerprint."""

    __tablename__ = "promotion_redemptions"
    __table_args__ = (
        UniqueConstraint("promo_code", "organization_id", name="uq_promo_org_redemption"),
        UniqueConstraint("promo_code", "identity_fingerprint", name="uq_promo_identity_fp"),
        Index("ix_promo_redemptions_org_created", "organization_id", "created_at"),
    )

    organization_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True
    )
    user_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    promo_code: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    subscription_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("customer_subscriptions.id", ondelete="SET NULL"), nullable=True
    )
    invoice_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("invoices.id", ondelete="SET NULL"), nullable=True
    )
    identity_fingerprint: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    discount_percent: Mapped[Decimal] = mapped_column(Numeric(5, 2), nullable=False)
    discount_amount: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    currency: Mapped[str] = mapped_column(String(3), default="INR", nullable=False)
    redeemed_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False
    )


class TrialEligibilityLedger(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """Privacy-preserving anti-abuse ledger preventing repeat 15-day trial claims."""

    __tablename__ = "trial_eligibility_ledger"
    __table_args__ = (
        UniqueConstraint("identity_fingerprint", "fingerprint_type", name="uq_trial_fp_type"),
        Index("ix_trial_ledger_org_created", "organization_id", "created_at"),
    )

    organization_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True
    )
    user_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    subscription_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("customer_subscriptions.id", ondelete="SET NULL"), nullable=True
    )
    identity_fingerprint: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    fingerprint_type: Mapped[str] = mapped_column(
        String(32), nullable=False
    )  # EMAIL | PHONE | ORG | PAYMENT_METHOD
    trial_started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    trial_ended_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    status: Mapped[str] = mapped_column(String(24), default="CONSUMED", nullable=False)


class SubscriptionBillingCycle(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """Per-period billing schedule row guaranteeing zero duplicate charges for a billing cycle."""

    __tablename__ = "subscription_billing_cycles"
    __table_args__ = (
        UniqueConstraint("subscription_id", "cycle_number", name="uq_sub_billing_cycle_num"),
        Index("ix_sub_billing_cycles_org_created", "organization_id", "created_at"),
    )

    organization_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True
    )
    subscription_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("customer_subscriptions.id", ondelete="CASCADE"), nullable=False, index=True
    )
    cycle_number: Mapped[int] = mapped_column(Integer, nullable=False)
    period_start: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    period_end: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    trial_window_start: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    trial_window_end: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    base_amount: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    discount_percent: Mapped[Decimal] = mapped_column(
        Numeric(5, 2), default=Decimal("0.00"), nullable=False
    )
    discount_amount: Mapped[Decimal] = mapped_column(
        Numeric(12, 2), default=Decimal("0.00"), nullable=False
    )
    tax_rate_percent: Mapped[Decimal] = mapped_column(
        Numeric(5, 2), default=Decimal("0.00"), nullable=False
    )
    tax_amount: Mapped[Decimal] = mapped_column(
        Numeric(12, 2), default=Decimal("0.00"), nullable=False
    )
    total_amount: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    currency: Mapped[str] = mapped_column(String(3), default="INR", nullable=False)
    is_intro_discounted: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    payment_mode: Mapped[str] = mapped_column(String(24), default="MANUAL", nullable=False)
    status: Mapped[str] = mapped_column(
        String(24), default=BillingCycleStatus.SCHEDULED.value, nullable=False, index=True
    )
    invoice_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("invoices.id", ondelete="SET NULL"), nullable=True
    )
    mandate_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("payment_mandates.id", ondelete="SET NULL"), nullable=True
    )
    payment_transaction_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("payment_transactions.id", ondelete="SET NULL"), nullable=True
    )
    paid_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    reminder_sent_days: Mapped[list[int]] = mapped_column(JSONB, default=list, nullable=False)
    idempotency_key: Mapped[str | None] = mapped_column(String(128), unique=True, nullable=True)


class PaymentRetryAttempt(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """Dunning retry schedule & outcome audit for failed subscription renewals."""

    __tablename__ = "payment_retry_attempts"
    __table_args__ = (
        Index("ix_payment_retry_org_created", "organization_id", "created_at"),
        Index("ix_payment_retry_due", "status", "scheduled_at"),
    )

    organization_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True
    )
    subscription_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("customer_subscriptions.id", ondelete="CASCADE"), nullable=False, index=True
    )
    cycle_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("subscription_billing_cycles.id", ondelete="SET NULL"), nullable=True
    )
    attempt_number: Mapped[int] = mapped_column(Integer, nullable=False)
    scheduled_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    attempted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    status: Mapped[str] = mapped_column(String(24), default="SCHEDULED", nullable=False)
    sanitized_error: Mapped[str | None] = mapped_column(String(255), nullable=True)


class PaymentInstallmentPlan(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """Provider-confirmed EMI / installment arrangement bound to an invoice or transaction."""

    __tablename__ = "payment_installment_plans"
    __table_args__ = (Index("ix_installment_plans_org_created", "organization_id", "created_at"),)

    organization_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True
    )
    invoice_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("invoices.id", ondelete="SET NULL"), nullable=True, index=True
    )
    payment_transaction_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("payment_transactions.id", ondelete="SET NULL"), nullable=True
    )
    provider: Mapped[str] = mapped_column(String(32), nullable=False)
    plan_ref: Mapped[str] = mapped_column(String(128), nullable=False)
    issuer_name: Mapped[str | None] = mapped_column(String(128), nullable=True)
    tenure_months: Mapped[int] = mapped_column(Integer, nullable=False)
    monthly_installment_amount: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    interest_rate_percent: Mapped[Decimal] = mapped_column(
        Numeric(5, 2), default=Decimal("0.00"), nullable=False
    )
    total_interest_amount: Mapped[Decimal] = mapped_column(
        Numeric(12, 2), default=Decimal("0.00"), nullable=False
    )
    processing_fee: Mapped[Decimal] = mapped_column(
        Numeric(12, 2), default=Decimal("0.00"), nullable=False
    )
    tax_amount: Mapped[Decimal] = mapped_column(
        Numeric(12, 2), default=Decimal("0.00"), nullable=False
    )
    total_payable_amount: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    currency: Mapped[str] = mapped_column(String(3), default="INR", nullable=False)
    is_no_cost_emi: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    supports_recurring: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    status: Mapped[str] = mapped_column(
        String(24), default=InstallmentPlanStatus.PENDING.value, nullable=False, index=True
    )
    provider_metadata: Mapped[dict[str, Any]] = mapped_column(JSONB, default=dict, nullable=False)
