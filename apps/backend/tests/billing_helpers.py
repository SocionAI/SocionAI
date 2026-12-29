"""
Test Helpers & Factory Functions for SaaS Subscriptions, Billing, Invoices & Entitlements.
"""

import uuid
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from typing import Any

from app.modules.billing.models import (
    BillingAddress,
    BillingCycle,
    BillingProfile,
    Coupon,
    CouponDiscountType,
    CustomerSubscription,
    Invoice,
    InvoiceLineItem,
    InvoiceStatus,
    PlanFeature,
    PlanType,
    SubscriptionPlan,
    SubscriptionStatus,
)


def create_mock_plan(
    plan_id: uuid.UUID | None = None,
    code: str = "PRO_MONTHLY",
    name: str = "Professional Plan",
    price: Decimal = Decimal("99.00"),
    currency: str = "USD",
    billing_cycle: str = BillingCycle.MONTHLY.value,
    plan_type: str = PlanType.STANDARD.value,
    tier_level: int = 2,
    trial_days: int = 0,
    is_active: bool = True,
    is_public: bool = True,
    features: list[dict[str, Any]] | None = None,
) -> SubscriptionPlan:
    """Creates a mock SubscriptionPlan instance with optional PlanFeatures."""
    pid = plan_id or uuid.uuid4()
    plan = SubscriptionPlan(
        id=pid,
        code=code,
        name=name,
        description=f"{name} description",
        plan_type=plan_type,
        billing_cycle=billing_cycle,
        price=price,
        currency=currency,
        trial_days=trial_days,
        tier_level=tier_level,
        is_active=is_active,
        is_public=is_public,
        features_payload=features or [],
        limits_payload={},
        metadata_payload={},
    )
    plan.created_at = datetime.now(timezone.utc)
    plan.updated_at = datetime.now(timezone.utc)
    plan.is_deleted = False

    plan_features = []
    if features:
        for f in features:
            pf = PlanFeature(
                id=uuid.uuid4(),
                plan_id=pid,
                feature_key=f["feature_key"],
                is_enabled=f.get("is_enabled", True),
                allowance=f.get("allowance", 0),
                period=f.get("period", "MONTHLY"),
                is_unlimited=f.get("is_unlimited", False),
            )
            pf.created_at = datetime.now(timezone.utc)
            pf.updated_at = datetime.now(timezone.utc)
            plan_features.append(pf)
    plan.plan_features = plan_features
    return plan


def create_mock_subscription(
    organization_id: uuid.UUID,
    plan: SubscriptionPlan,
    subscription_id: uuid.UUID | None = None,
    status: str = SubscriptionStatus.ACTIVE.value,
    billing_cycle: str = BillingCycle.MONTHLY.value,
    unit_price: Decimal | None = None,
    current_period_start: datetime | None = None,
    current_period_end: datetime | None = None,
    cancel_at_period_end: bool = False,
    grace_period_end_at: datetime | None = None,
) -> CustomerSubscription:
    """Creates a mock CustomerSubscription instance."""
    now = datetime.now(timezone.utc)
    sub = CustomerSubscription(
        id=subscription_id or uuid.uuid4(),
        organization_id=organization_id,
        plan_id=plan.id,
        status=status,
        billing_cycle=billing_cycle,
        currency=plan.currency,
        unit_price=unit_price if unit_price is not None else plan.price,
        trial_start_at=now if status == SubscriptionStatus.TRIALING.value else None,
        trial_end_at=(now + timedelta(days=plan.trial_days))
        if status == SubscriptionStatus.TRIALING.value
        else None,
        current_period_start=current_period_start or now,
        current_period_end=current_period_end or (now + timedelta(days=30)),
        cancel_at_period_end=cancel_at_period_end,
        grace_period_end_at=grace_period_end_at,
        payment_provider="mock",
        gateway_subscription_id="sub_mock_12345",
        metadata_payload={},
    )
    sub.created_at = now
    sub.updated_at = now
    sub.is_deleted = False
    sub.plan = plan
    sub.history_entries = []
    sub.overrides = []
    sub.invoices = []
    return sub


def create_mock_billing_profile(
    organization_id: uuid.UUID,
    profile_id: uuid.UUID | None = None,
    legal_name: str = "SocionAI Customer Corp",
    billing_email: str = "billing@customer.local",
    currency: str = "USD",
) -> BillingProfile:
    """Creates a mock BillingProfile with primary address."""
    bpid = profile_id or uuid.uuid4()
    bp = BillingProfile(
        id=bpid,
        organization_id=organization_id,
        legal_name=legal_name,
        billing_email=billing_email,
        tax_id="US-EIN-123456789",
        currency=currency,
        default_payment_provider="mock",
        gateway_customer_id="cus_mock_98765",
        metadata_payload={},
    )
    bp.created_at = datetime.now(timezone.utc)
    bp.updated_at = datetime.now(timezone.utc)
    bp.is_deleted = False

    addr = BillingAddress(
        id=uuid.uuid4(),
        billing_profile_id=bpid,
        address_line1="100 Enterprise Way",
        address_line2="Suite 400",
        city="San Francisco",
        state_or_province="CA",
        postal_code="94105",
        country="US",
        is_primary=True,
    )
    addr.created_at = datetime.now(timezone.utc)
    addr.updated_at = datetime.now(timezone.utc)
    bp.addresses = [addr]
    bp.invoices = []
    return bp


def create_mock_invoice(
    organization_id: uuid.UUID,
    billing_profile_id: uuid.UUID,
    invoice_id: uuid.UUID | None = None,
    subscription_id: uuid.UUID | None = None,
    invoice_number: str = "INV-2026-000001",
    subtotal: Decimal = Decimal("100.00"),
    tax_rate_percent: Decimal = Decimal("10.00"),
    discount: Decimal = Decimal("0.00"),
    currency: str = "USD",
    status: str = InvoiceStatus.OPEN.value,
) -> Invoice:
    """Creates a mock Invoice with line items."""
    invid = invoice_id or uuid.uuid4()
    now = datetime.now(timezone.utc)
    tax_amount = ((subtotal - discount) * (tax_rate_percent / Decimal("100.00"))).quantize(
        Decimal("0.01")
    )
    total_amount = (subtotal - discount) + tax_amount

    inv = Invoice(
        id=invid,
        organization_id=organization_id,
        billing_profile_id=billing_profile_id,
        subscription_id=subscription_id,
        invoice_number=invoice_number,
        status=status,
        currency=currency,
        subtotal_amount=subtotal,
        discount_amount=discount,
        tax_rate_percent=tax_rate_percent,
        tax_amount=tax_amount,
        total_amount=total_amount,
        due_date=now + timedelta(days=14),
        period_start=now,
        period_end=now + timedelta(days=30),
    )
    inv.created_at = now
    inv.updated_at = now

    item = InvoiceLineItem(
        id=uuid.uuid4(),
        invoice_id=invid,
        description="Professional SaaS Plan (Monthly)",
        quantity=1,
        unit_price=subtotal,
        total_price=subtotal,
        item_type="SUBSCRIPTION",
    )
    item.created_at = now
    item.updated_at = now
    inv.line_items = [item]
    inv.transactions = []
    return inv


def create_mock_coupon(
    code: str = "DISCOUNT20",
    discount_type: str = CouponDiscountType.PERCENTAGE.value,
    discount_value: Decimal = Decimal("20.00"),
    currency: str = "USD",
    max_redemptions: int = 100,
    times_redeemed: int = 0,
    is_active: bool = True,
    eligible_plan_ids: list[str] | None = None,
) -> Coupon:
    """Creates a mock Coupon instance."""
    now = datetime.now(timezone.utc)
    c = Coupon(
        id=uuid.uuid4(),
        code=code,
        discount_type=discount_type,
        discount_value=discount_value,
        currency=currency,
        max_redemptions=max_redemptions,
        times_redeemed=times_redeemed,
        valid_from=now - timedelta(days=1),
        valid_until=now + timedelta(days=30),
        is_active=is_active,
        eligible_plan_ids=eligible_plan_ids or [],
    )
    c.created_at = now
    c.updated_at = now
    c.is_deleted = False
    return c
