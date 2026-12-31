"""
SQLAlchemy 2.0 Declarative Models for SaaS Subscriptions, Plans, Entitlements, Invoices & Usage.
"""

import enum
import uuid
from datetime import datetime, timezone
from decimal import Decimal
from typing import TYPE_CHECKING, Any

from sqlalchemy import (
    BigInteger,
    Boolean,
    DateTime,
    ForeignKey,
    Integer,
    Numeric,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.common.models import Base, SoftDeleteMixin, TimestampMixin, UUIDPrimaryKeyMixin

if TYPE_CHECKING:
    pass


# ── Enumerations ───────────────────────────────────────────────────────────────
class PlanType(str, enum.Enum):
    STANDARD = "STANDARD"
    AGENCY = "AGENCY"
    ENTERPRISE = "ENTERPRISE"
    CUSTOM = "CUSTOM"


class BillingCycle(str, enum.Enum):
    MONTHLY = "MONTHLY"
    YEARLY = "YEARLY"
    QUARTERLY = "QUARTERLY"
    LIFETIME = "LIFETIME"


class SubscriptionStatus(str, enum.Enum):
    PENDING_ACTIVATION = "PENDING_ACTIVATION"
    TRIALING = "TRIALING"
    ACTIVE = "ACTIVE"
    PAST_DUE = "PAST_DUE"
    SUSPENDED = "SUSPENDED"
    CANCELLED = "CANCELLED"
    EXPIRED = "EXPIRED"


class OverrideType(str, enum.Enum):
    ALLOW = "ALLOW"
    DENY = "DENY"
    LIMIT = "LIMIT"


class InvoiceStatus(str, enum.Enum):
    DRAFT = "DRAFT"
    OPEN = "OPEN"
    PAID = "PAID"
    VOID = "VOID"
    UNCOLLECTIBLE = "UNCOLLECTIBLE"


class PaymentStatus(str, enum.Enum):
    PENDING = "PENDING"
    SUCCESS = "SUCCESS"
    FAILED = "FAILED"
    REFUNDED = "REFUNDED"


class CouponDiscountType(str, enum.Enum):
    PERCENTAGE = "PERCENTAGE"
    FIXED_AMOUNT = "FIXED_AMOUNT"


class ReservationStatus(str, enum.Enum):
    PENDING = "PENDING"
    CONFIRMED = "CONFIRMED"
    RELEASED = "RELEASED"
    EXPIRED = "EXPIRED"


# ── Feature Catalogue & Plans ──────────────────────────────────────────────────
class FeatureCatalogue(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """Global catalogue of all feature flags and metered capabilities."""

    __tablename__ = "feature_catalogue"

    feature_key: Mapped[str] = mapped_column(String(100), unique=True, index=True, nullable=False)
    name: Mapped[str] = mapped_column(String(150), nullable=False)
    description: Mapped[str | None] = mapped_column(String(500), nullable=True)
    category: Mapped[str] = mapped_column(String(50), default="GENERAL", nullable=False)
    default_unit: Mapped[str] = mapped_column(String(50), default="FEATURE_FLAG", nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    plan_features: Mapped[list["PlanFeature"]] = relationship(
        "PlanFeature", back_populates="feature", cascade="all, delete-orphan"
    )


class SubscriptionPlan(Base, UUIDPrimaryKeyMixin, TimestampMixin, SoftDeleteMixin):
    """Dynamic, administrative commercial SaaS subscription plans."""

    __tablename__ = "subscription_plans"

    code: Mapped[str] = mapped_column(String(100), unique=True, index=True, nullable=False)
    name: Mapped[str] = mapped_column(String(150), nullable=False)
    description: Mapped[str | None] = mapped_column(String(500), nullable=True)
    plan_type: Mapped[str] = mapped_column(
        String(50), default=PlanType.STANDARD.value, nullable=False
    )
    billing_cycle: Mapped[str] = mapped_column(
        String(50), default=BillingCycle.MONTHLY.value, nullable=False
    )
    price: Mapped[Decimal] = mapped_column(Numeric(12, 2), default=Decimal("0.00"), nullable=False)
    currency: Mapped[str] = mapped_column(String(3), default="USD", nullable=False)
    trial_days: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    tier_level: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    is_public: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    features_payload: Mapped[list[Any]] = mapped_column(JSONB, default=list, nullable=False)
    limits_payload: Mapped[dict[str, Any]] = mapped_column(JSONB, default=dict, nullable=False)
    metadata_payload: Mapped[dict[str, Any]] = mapped_column(JSONB, default=dict, nullable=False)

    plan_features: Mapped[list["PlanFeature"]] = relationship(
        "PlanFeature", back_populates="plan", cascade="all, delete-orphan"
    )
    subscriptions: Mapped[list["CustomerSubscription"]] = relationship(
        "CustomerSubscription", back_populates="plan"
    )


class PlanFeature(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """Mapping of plan capabilities with allowances and reset intervals."""

    __tablename__ = "plan_features"
    __table_args__ = (UniqueConstraint("plan_id", "feature_key", name="uq_plan_feature"),)

    plan_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("subscription_plans.id", ondelete="CASCADE"), index=True, nullable=False
    )
    feature_key: Mapped[str] = mapped_column(
        String(100),
        ForeignKey("feature_catalogue.feature_key", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    is_enabled: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    allowance: Mapped[int] = mapped_column(BigInteger, default=0, nullable=False)
    period: Mapped[str] = mapped_column(String(50), default="MONTHLY", nullable=False)
    is_unlimited: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)

    plan: Mapped["SubscriptionPlan"] = relationship(
        "SubscriptionPlan", back_populates="plan_features"
    )
    feature: Mapped["FeatureCatalogue"] = relationship(
        "FeatureCatalogue", back_populates="plan_features"
    )


# ── Customer Subscriptions & History ───────────────────────────────────────────
class CustomerSubscription(Base, UUIDPrimaryKeyMixin, TimestampMixin, SoftDeleteMixin):
    """Active tenant commercial subscription bound to an Organization."""

    __tablename__ = "customer_subscriptions"

    organization_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("organizations.id", ondelete="CASCADE"), index=True, nullable=False
    )
    plan_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("subscription_plans.id", ondelete="RESTRICT"), index=True, nullable=False
    )
    status: Mapped[str] = mapped_column(
        String(50), default=SubscriptionStatus.PENDING_ACTIVATION.value, index=True, nullable=False
    )
    billing_cycle: Mapped[str] = mapped_column(
        String(50), default=BillingCycle.MONTHLY.value, nullable=False
    )
    currency: Mapped[str] = mapped_column(String(3), default="USD", nullable=False)
    unit_price: Mapped[Decimal] = mapped_column(
        Numeric(12, 2), default=Decimal("0.00"), nullable=False
    )

    trial_start_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    trial_end_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    duration_months: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    trial_eligible: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    trial_activation_status: Mapped[str] = mapped_column(
        String(40), default="NOT_STARTED", nullable=False
    )
    promo_eligible: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    promo_code_applied: Mapped[str | None] = mapped_column(String(64), nullable=True)
    first_month_discount_percent: Mapped[Decimal] = mapped_column(
        Numeric(5, 2), default=Decimal("0.00"), nullable=False
    )
    first_month_discount_amount: Mapped[Decimal] = mapped_column(
        Numeric(12, 2), default=Decimal("0.00"), nullable=False
    )
    recurring_amount: Mapped[Decimal] = mapped_column(
        Numeric(12, 2), default=Decimal("0.00"), nullable=False
    )
    next_billing_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    renewal_mode: Mapped[str] = mapped_column(String(24), default="MANUAL", nullable=False)
    active_mandate_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("payment_mandates.id", ondelete="SET NULL"), nullable=True
    )
    payment_authorization_status: Mapped[str] = mapped_column(
        String(40), default="NONE", nullable=False
    )
    activated_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    current_period_start: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False
    )
    current_period_end: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)

    cancel_at_period_end: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    cancelled_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    grace_period_end_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )

    payment_provider: Mapped[str] = mapped_column(String(50), default="mock", nullable=False)
    gateway_subscription_id: Mapped[str | None] = mapped_column(
        String(255), index=True, nullable=True
    )
    metadata_payload: Mapped[dict[str, Any]] = mapped_column(JSONB, default=dict, nullable=False)

    plan: Mapped["SubscriptionPlan"] = relationship(
        "SubscriptionPlan", back_populates="subscriptions"
    )
    history_entries: Mapped[list["SubscriptionHistory"]] = relationship(
        "SubscriptionHistory", back_populates="subscription", cascade="all, delete-orphan"
    )
    overrides: Mapped[list["SubscriptionEntitlementOverride"]] = relationship(
        "SubscriptionEntitlementOverride",
        back_populates="subscription",
        cascade="all, delete-orphan",
    )
    invoices: Mapped[list["Invoice"]] = relationship("Invoice", back_populates="subscription")


class SubscriptionHistory(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """Immutable audit trail for subscription lifecycle transitions."""

    __tablename__ = "subscription_history"

    subscription_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("customer_subscriptions.id", ondelete="CASCADE"), index=True, nullable=False
    )
    previous_status: Mapped[str] = mapped_column(String(50), nullable=False)
    new_status: Mapped[str] = mapped_column(String(50), nullable=False)
    previous_plan_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("subscription_plans.id"), nullable=True
    )
    new_plan_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("subscription_plans.id"), nullable=True
    )
    changed_by: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id"), nullable=True)
    reason: Mapped[str | None] = mapped_column(String(255), nullable=True)
    payload: Mapped[dict[str, Any] | None] = mapped_column(JSONB, nullable=True)

    subscription: Mapped["CustomerSubscription"] = relationship(
        "CustomerSubscription", back_populates="history_entries"
    )


class SubscriptionEntitlementOverride(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """Administrative custom overrides granting or restricting features for enterprise contracts."""

    __tablename__ = "subscription_entitlement_overrides"

    subscription_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("customer_subscriptions.id", ondelete="CASCADE"), index=True, nullable=False
    )
    feature_key: Mapped[str] = mapped_column(String(100), index=True, nullable=False)
    override_type: Mapped[str] = mapped_column(
        String(50), default=OverrideType.ALLOW.value, nullable=False
    )
    allowance_override: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    valid_from: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False
    )
    valid_until: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    granted_by: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id"), nullable=True)
    reason: Mapped[str | None] = mapped_column(String(255), nullable=True)

    subscription: Mapped["CustomerSubscription"] = relationship(
        "CustomerSubscription", back_populates="overrides"
    )


# ── Billing Profiles & Invoices ────────────────────────────────────────────────
class BillingProfile(Base, UUIDPrimaryKeyMixin, TimestampMixin, SoftDeleteMixin):
    """Customer financial identity, tax identifier, and payment gateway references."""

    __tablename__ = "billing_profiles"

    organization_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("organizations.id", ondelete="CASCADE"), unique=True, index=True, nullable=False
    )
    legal_name: Mapped[str] = mapped_column(String(255), nullable=False)
    billing_email: Mapped[str] = mapped_column(String(255), nullable=False)
    tax_id: Mapped[str | None] = mapped_column(String(100), nullable=True)
    currency: Mapped[str] = mapped_column(String(3), default="USD", nullable=False)
    default_payment_provider: Mapped[str] = mapped_column(
        String(50), default="mock", nullable=False
    )
    gateway_customer_id: Mapped[str | None] = mapped_column(String(255), index=True, nullable=True)
    metadata_payload: Mapped[dict[str, Any]] = mapped_column(JSONB, default=dict, nullable=False)

    addresses: Mapped[list["BillingAddress"]] = relationship(
        "BillingAddress", back_populates="profile", cascade="all, delete-orphan"
    )
    invoices: Mapped[list["Invoice"]] = relationship("Invoice", back_populates="billing_profile")


class BillingAddress(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """Physical address associated with billing profiles for tax computation."""

    __tablename__ = "billing_addresses"

    billing_profile_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("billing_profiles.id", ondelete="CASCADE"), index=True, nullable=False
    )
    address_line1: Mapped[str] = mapped_column(String(255), nullable=False)
    address_line2: Mapped[str | None] = mapped_column(String(255), nullable=True)
    city: Mapped[str] = mapped_column(String(100), nullable=False)
    state_or_province: Mapped[str | None] = mapped_column(String(100), nullable=True)
    postal_code: Mapped[str] = mapped_column(String(50), nullable=False)
    country: Mapped[str] = mapped_column(String(2), default="US", nullable=False)
    is_primary: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    profile: Mapped["BillingProfile"] = relationship("BillingProfile", back_populates="addresses")


class Invoice(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """Invoices with unique references, line items and exact decimal amounts."""

    __tablename__ = "invoices"

    organization_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("organizations.id", ondelete="CASCADE"), index=True, nullable=False
    )
    billing_profile_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("billing_profiles.id", ondelete="RESTRICT"), index=True, nullable=False
    )
    subscription_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("customer_subscriptions.id", ondelete="SET NULL"), index=True, nullable=True
    )
    invoice_number: Mapped[str] = mapped_column(String(50), unique=True, index=True, nullable=False)
    status: Mapped[str] = mapped_column(
        String(50), default=InvoiceStatus.DRAFT.value, index=True, nullable=False
    )
    currency: Mapped[str] = mapped_column(String(3), default="USD", nullable=False)

    subtotal_amount: Mapped[Decimal] = mapped_column(
        Numeric(12, 2), default=Decimal("0.00"), nullable=False
    )
    tax_amount: Mapped[Decimal] = mapped_column(
        Numeric(12, 2), default=Decimal("0.00"), nullable=False
    )
    tax_rate_percent: Mapped[Decimal] = mapped_column(
        Numeric(5, 2), default=Decimal("0.00"), nullable=False
    )
    discount_amount: Mapped[Decimal] = mapped_column(
        Numeric(12, 2), default=Decimal("0.00"), nullable=False
    )
    total_amount: Mapped[Decimal] = mapped_column(
        Numeric(12, 2), default=Decimal("0.00"), nullable=False
    )

    due_date: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    paid_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    period_start: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    period_end: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    pdf_url: Mapped[str | None] = mapped_column(String(500), nullable=True)

    billing_profile: Mapped["BillingProfile"] = relationship(
        "BillingProfile", back_populates="invoices"
    )
    subscription: Mapped["CustomerSubscription | None"] = relationship(
        "CustomerSubscription", back_populates="invoices"
    )
    line_items: Mapped[list["InvoiceLineItem"]] = relationship(
        "InvoiceLineItem", back_populates="invoice", cascade="all, delete-orphan"
    )
    transactions: Mapped[list["PaymentTransaction"]] = relationship(
        "PaymentTransaction", back_populates="invoice"
    )


class InvoiceLineItem(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """Detailed itemized rows within an invoice."""

    __tablename__ = "invoice_line_items"

    invoice_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("invoices.id", ondelete="CASCADE"), index=True, nullable=False
    )
    description: Mapped[str] = mapped_column(String(255), nullable=False)
    quantity: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    unit_price: Mapped[Decimal] = mapped_column(
        Numeric(12, 2), default=Decimal("0.00"), nullable=False
    )
    total_price: Mapped[Decimal] = mapped_column(
        Numeric(12, 2), default=Decimal("0.00"), nullable=False
    )
    item_type: Mapped[str] = mapped_column(String(50), default="SUBSCRIPTION", nullable=False)

    invoice: Mapped["Invoice"] = relationship("Invoice", back_populates="line_items")


class PaymentTransaction(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """Immutable ledger of payment attempts and gateway transactions."""

    __tablename__ = "payment_transactions"

    invoice_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("invoices.id", ondelete="CASCADE"), index=True, nullable=False
    )
    organization_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("organizations.id", ondelete="CASCADE"), index=True, nullable=False
    )
    payment_provider: Mapped[str] = mapped_column(String(50), default="mock", nullable=False)
    gateway_transaction_id: Mapped[str | None] = mapped_column(
        String(255), index=True, nullable=True
    )
    amount: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    currency: Mapped[str] = mapped_column(String(3), default="USD", nullable=False)
    status: Mapped[str] = mapped_column(
        String(50), default=PaymentStatus.PENDING.value, index=True, nullable=False
    )
    failure_reason: Mapped[str | None] = mapped_column(String(255), nullable=True)
    metadata_payload: Mapped[dict[str, Any]] = mapped_column(JSONB, default=dict, nullable=False)

    invoice: Mapped["Invoice"] = relationship("Invoice", back_populates="transactions")


class PaymentWebhookEvent(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """Idempotency store for external payment gateway webhooks."""

    __tablename__ = "payment_webhook_events"

    event_id: Mapped[str] = mapped_column(String(255), unique=True, index=True, nullable=False)
    provider: Mapped[str] = mapped_column(String(50), nullable=False)
    event_type: Mapped[str] = mapped_column(String(100), nullable=False)
    payload: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False)
    is_processed: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    processed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    processing_error: Mapped[str | None] = mapped_column(Text, nullable=True)
    provider_event_created_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    signature_verified: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    http_status_code: Mapped[int | None] = mapped_column(Integer, nullable=True)
    retry_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)


# ── Coupons & Promotional Discounts ───────────────────────────────────────────
class Coupon(Base, UUIDPrimaryKeyMixin, TimestampMixin, SoftDeleteMixin):
    """Configurable promotional discounts and voucher codes."""

    __tablename__ = "coupons"

    code: Mapped[str] = mapped_column(String(50), unique=True, index=True, nullable=False)
    discount_type: Mapped[str] = mapped_column(
        String(50), default=CouponDiscountType.PERCENTAGE.value, nullable=False
    )
    discount_value: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    currency: Mapped[str] = mapped_column(String(3), default="USD", nullable=False)
    max_redemptions: Mapped[int] = mapped_column(
        Integer, default=0, nullable=False
    )  # 0 = unlimited
    times_redeemed: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    valid_from: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False
    )
    valid_until: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    eligible_plan_ids: Mapped[list[str]] = mapped_column(JSONB, default=list, nullable=False)

    redemptions: Mapped[list["CouponRedemption"]] = relationship(
        "CouponRedemption", back_populates="coupon", cascade="all, delete-orphan"
    )


class CouponRedemption(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """Tracks each tenant redemption to prevent coupon abuse."""

    __tablename__ = "coupon_redemptions"
    __table_args__ = (
        UniqueConstraint("coupon_id", "organization_id", name="uq_coupon_org_redemption"),
    )

    coupon_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("coupons.id", ondelete="CASCADE"), index=True, nullable=False
    )
    organization_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("organizations.id", ondelete="CASCADE"), index=True, nullable=False
    )
    subscription_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("customer_subscriptions.id", ondelete="CASCADE"), index=True, nullable=False
    )
    redeemed_by: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id"), nullable=True)
    discount_applied: Mapped[Decimal] = mapped_column(
        Numeric(12, 2), default=Decimal("0.00"), nullable=False
    )

    coupon: Mapped["Coupon"] = relationship("Coupon", back_populates="redemptions")


# ── Usage Metering & Two-Phase Reservations ────────────────────────────────────
class UsageRecord(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """Immutable audit ledger of atomic consumption events."""

    __tablename__ = "usage_records"

    organization_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("organizations.id", ondelete="CASCADE"), index=True, nullable=False
    )
    subscription_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("customer_subscriptions.id", ondelete="CASCADE"), index=True, nullable=False
    )
    feature_key: Mapped[str] = mapped_column(String(100), index=True, nullable=False)
    units_consumed: Mapped[int] = mapped_column(BigInteger, default=1, nullable=False)
    actor_user_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id"), nullable=True)
    idempotency_key: Mapped[str | None] = mapped_column(String(100), index=True, nullable=True)
    metadata_payload: Mapped[dict[str, Any]] = mapped_column(JSONB, default=dict, nullable=False)


class UsageAggregate(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """Period roll-ups for fast quota checks without scanning event logs."""

    __tablename__ = "usage_aggregates"
    __table_args__ = (
        UniqueConstraint(
            "subscription_id",
            "feature_key",
            "billing_period_start",
            name="uq_usage_aggregate_period",
        ),
    )

    organization_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("organizations.id", ondelete="CASCADE"), index=True, nullable=False
    )
    subscription_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("customer_subscriptions.id", ondelete="CASCADE"), index=True, nullable=False
    )
    feature_key: Mapped[str] = mapped_column(String(100), index=True, nullable=False)
    billing_period_start: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), index=True, nullable=False
    )
    billing_period_end: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    units_consumed: Mapped[int] = mapped_column(BigInteger, default=0, nullable=False)
    units_reserved: Mapped[int] = mapped_column(BigInteger, default=0, nullable=False)


class UsageReservation(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """Two-phase quota reservation for expensive asynchronous operations."""

    __tablename__ = "usage_reservations"

    organization_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("organizations.id", ondelete="CASCADE"), index=True, nullable=False
    )
    subscription_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("customer_subscriptions.id", ondelete="CASCADE"), index=True, nullable=False
    )
    feature_key: Mapped[str] = mapped_column(String(100), index=True, nullable=False)
    reserved_units: Mapped[int] = mapped_column(BigInteger, nullable=False)
    confirmed_units: Mapped[int] = mapped_column(BigInteger, default=0, nullable=False)
    status: Mapped[str] = mapped_column(
        String(50), default=ReservationStatus.PENDING.value, index=True, nullable=False
    )
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    metadata_payload: Mapped[dict[str, Any]] = mapped_column(JSONB, default=dict, nullable=False)


from app.modules.billing.extended_models import (  # noqa: E402, F401
    BillingCycleStatus,
    BillingPolicyConfig,
    InstallmentPlanStatus,
    MandateMethodType,
    MandateStatus,
    PaymentInstallmentPlan,
    PaymentMandate,
    PaymentMandateEvent,
    PaymentRetryAttempt,
    PromotionRedemption,
    RenewalMode,
    SubscriptionBillingCycle,
    TrialActivationStatus,
    TrialEligibilityLedger,
)
