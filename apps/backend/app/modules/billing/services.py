"""
SaaS Subscription, Billing, Invoicing, Entitlement, Usage & Coupon Business Services.
"""

import json
import logging
import uuid
from datetime import datetime, timedelta, timezone
from decimal import ROUND_HALF_UP, Decimal
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.exceptions import (
    BasePlatformException,
    ConflictException,
    ResourceNotFoundException,
    ValidationException,
)
from app.modules.billing.gateways.factory import resolve_payment_gateway
from app.modules.billing.gateways.mock import SandboxMockPaymentGatewayAdapter
from app.modules.billing.models import (
    BillingAddress,
    BillingCycle,
    BillingProfile,
    Coupon,
    CouponDiscountType,
    CouponRedemption,
    CustomerSubscription,
    FeatureCatalogue,
    Invoice,
    InvoiceLineItem,
    InvoiceStatus,
    OverrideType,
    PaymentWebhookEvent,
    PlanFeature,
    SubscriptionEntitlementOverride,
    SubscriptionHistory,
    SubscriptionPlan,
    SubscriptionStatus,
    UsageAggregate,
    UsageRecord,
)
from app.modules.billing.schemas import (
    BillingProfileUpdateDTO,
    CouponCreateDTO,
    FeatureCatalogueCreateDTO,
    SubscriptionCancelDTO,
    SubscriptionCheckoutDTO,
    SubscriptionEntitlementOverrideCreateDTO,
    SubscriptionPlanCreateDTO,
    SubscriptionPlanUpdateDTO,
    UsageRecordCreateDTO,
)

logger = logging.getLogger("socionai.billing.services")


# ── Plan & Feature Catalogue Services ──────────────────────────────────────────
async def create_feature_catalogue_entry(
    db: AsyncSession,
    dto: FeatureCatalogueCreateDTO,
) -> FeatureCatalogue:
    """Registers a new feature flag or metered capability in the global catalogue."""
    stmt = select(FeatureCatalogue).where(FeatureCatalogue.feature_key == dto.feature_key)
    existing = (await db.execute(stmt)).scalar_one_or_none()
    if existing:
        raise ConflictException(f"Feature '{dto.feature_key}' already exists in catalogue.")

    feature = FeatureCatalogue(
        id=uuid.uuid4(),
        feature_key=dto.feature_key,
        name=dto.name,
        description=dto.description,
        category=dto.category,
        default_unit=dto.default_unit,
        is_active=True,
    )
    db.add(feature)
    await db.commit()
    await db.refresh(feature)
    return feature


async def list_feature_catalogue(db: AsyncSession) -> list[FeatureCatalogue]:
    """Lists all active feature flags and capabilities in the catalogue."""
    stmt = (
        select(FeatureCatalogue)
        .where(FeatureCatalogue.is_active.is_(True))
        .order_by(FeatureCatalogue.category, FeatureCatalogue.name)
    )
    res = await db.execute(stmt)
    return list(res.scalars().all())


async def create_subscription_plan(
    db: AsyncSession,
    dto: SubscriptionPlanCreateDTO,
    actor_user_id: uuid.UUID | None = None,
) -> SubscriptionPlan:
    """Creates a new administrative subscription plan with configured feature allowances."""
    stmt = select(SubscriptionPlan).where(
        SubscriptionPlan.code == dto.code, SubscriptionPlan.is_deleted.is_(False)
    )
    existing = (await db.execute(stmt)).scalar_one_or_none()
    if existing:
        raise ConflictException(f"Subscription plan with code '{dto.code}' already exists.")

    plan = SubscriptionPlan(
        code=dto.code,
        name=dto.name,
        description=dto.description,
        plan_type=dto.plan_type,
        billing_cycle=dto.billing_cycle,
        price=dto.price,
        currency=dto.currency.upper(),
        trial_days=dto.trial_days,
        tier_level=dto.tier_level,
        is_active=True,
        is_public=dto.is_public,
        features_payload=[f.model_dump() for f in dto.features],
        limits_payload=dto.limits,
        metadata_payload=dto.metadata,
    )
    db.add(plan)
    await db.flush()

    # Create associated PlanFeature entries
    for feat in dto.features:
        plan_feat = PlanFeature(
            plan_id=plan.id,
            feature_key=feat.feature_key,
            is_enabled=feat.is_enabled,
            allowance=feat.allowance,
            period=feat.period,
            is_unlimited=feat.is_unlimited,
        )
        db.add(plan_feat)

    await db.commit()
    await db.refresh(plan)

    # Re-query with eager loading
    stmt_load = (
        select(SubscriptionPlan)
        .options(selectinload(SubscriptionPlan.plan_features))
        .where(SubscriptionPlan.id == plan.id)
    )
    refreshed = (await db.execute(stmt_load)).scalar_one()
    return refreshed


async def list_subscription_plans(
    db: AsyncSession,
    is_public_only: bool = True,
    include_inactive: bool = False,
) -> list[SubscriptionPlan]:
    """Lists available subscription plans with feature mappings."""
    stmt = (
        select(SubscriptionPlan)
        .options(selectinload(SubscriptionPlan.plan_features))
        .where(SubscriptionPlan.is_deleted.is_(False))
    )
    if is_public_only:
        stmt = stmt.where(
            SubscriptionPlan.is_public.is_(True),
            ~SubscriptionPlan.code.ilike("E2E_%"),
            ~SubscriptionPlan.name.ilike("E2E %"),
        )
    if not include_inactive:
        stmt = stmt.where(SubscriptionPlan.is_active.is_(True))
    stmt = stmt.order_by(SubscriptionPlan.tier_level.asc(), SubscriptionPlan.price.asc())
    res = await db.execute(stmt)
    return list(res.scalars().all())


async def get_subscription_plan_by_code(db: AsyncSession, code: str) -> SubscriptionPlan:
    """Retrieves an active plan by its unique code."""
    stmt = (
        select(SubscriptionPlan)
        .options(selectinload(SubscriptionPlan.plan_features))
        .where(SubscriptionPlan.code == code, SubscriptionPlan.is_deleted.is_(False))
    )
    plan = (await db.execute(stmt)).scalar_one_or_none()
    if not plan:
        raise ResourceNotFoundException("SubscriptionPlan", code)
    return plan


async def get_subscription_plan_by_id(db: AsyncSession, plan_id: uuid.UUID) -> SubscriptionPlan:
    """Retrieves a subscription plan by primary key."""
    stmt = (
        select(SubscriptionPlan)
        .options(selectinload(SubscriptionPlan.plan_features))
        .where(SubscriptionPlan.id == plan_id, SubscriptionPlan.is_deleted.is_(False))
    )
    plan = (await db.execute(stmt)).scalar_one_or_none()
    if not plan:
        raise ResourceNotFoundException("SubscriptionPlan", str(plan_id))
    return plan


async def update_subscription_plan(
    db: AsyncSession,
    plan_id: uuid.UUID,
    dto: SubscriptionPlanUpdateDTO,
    actor_user_id: uuid.UUID | None = None,
) -> SubscriptionPlan:
    """Updates an existing subscription plan and reconciles plan features."""
    plan = await get_subscription_plan_by_id(db, plan_id)

    if dto.name is not None:
        plan.name = dto.name
    if dto.description is not None:
        plan.description = dto.description
    if dto.price is not None:
        plan.price = dto.price
    if dto.is_active is not None:
        plan.is_active = dto.is_active
    if dto.is_public is not None:
        plan.is_public = dto.is_public
    if dto.trial_days is not None:
        plan.trial_days = dto.trial_days
    if dto.tier_level is not None:
        plan.tier_level = dto.tier_level
    if dto.limits is not None:
        plan.limits_payload = dto.limits
    if dto.metadata is not None:
        plan.metadata_payload = dto.metadata

    if dto.features is not None:
        plan.features_payload = [f.model_dump() for f in dto.features]
        # Reconcile PlanFeature records: delete old, insert new
        existing_feats_stmt = select(PlanFeature).where(PlanFeature.plan_id == plan.id)
        existing_feats = (await db.execute(existing_feats_stmt)).scalars().all()
        for ef in existing_feats:
            await db.delete(ef)

        for feat in dto.features:
            new_pf = PlanFeature(
                plan_id=plan.id,
                feature_key=feat.feature_key,
                is_enabled=feat.is_enabled,
                allowance=feat.allowance,
                period=feat.period,
                is_unlimited=feat.is_unlimited,
            )
            db.add(new_pf)

    await db.commit()
    await db.refresh(plan)
    stmt_load = (
        select(SubscriptionPlan)
        .options(selectinload(SubscriptionPlan.plan_features))
        .where(SubscriptionPlan.id == plan.id)
    )
    return (await db.execute(stmt_load)).scalar_one()


# ── Subscription Lifecycle Services ───────────────────────────────────────────
async def get_tenant_subscription(
    db: AsyncSession,
    organization_id: uuid.UUID,
) -> CustomerSubscription | None:
    """Fetches the current active or latest commercial subscription for a tenant organization."""
    stmt = (
        select(CustomerSubscription)
        .options(selectinload(CustomerSubscription.plan))
        .where(
            CustomerSubscription.organization_id == organization_id,
            CustomerSubscription.is_deleted.is_(False),
        )
        .order_by(CustomerSubscription.created_at.desc())
        .limit(1)
    )
    res = await db.execute(stmt)
    return res.scalar_one_or_none()


async def get_or_create_billing_profile(
    db: AsyncSession,
    organization_id: uuid.UUID,
    legal_name: str,
    billing_email: str,
) -> BillingProfile:
    """Resolves existing tenant billing profile or initializes a new one."""
    stmt = select(BillingProfile).where(
        BillingProfile.organization_id == organization_id,
        BillingProfile.is_deleted.is_(False),
    )
    profile = (await db.execute(stmt)).scalar_one_or_none()
    if profile:
        return profile

    profile = BillingProfile(
        organization_id=organization_id,
        legal_name=legal_name,
        billing_email=billing_email,
        currency="USD",
        default_payment_provider="mock",
    )
    db.add(profile)
    await db.flush()
    return profile


async def update_billing_profile(
    db: AsyncSession,
    organization_id: uuid.UUID,
    dto: BillingProfileUpdateDTO,
) -> BillingProfile:
    """Updates legal name, email, tax id, and primary address for a tenant's billing profile."""
    stmt = (
        select(BillingProfile)
        .options(selectinload(BillingProfile.addresses))
        .where(
            BillingProfile.organization_id == organization_id,
            BillingProfile.is_deleted.is_(False),
        )
    )
    profile = (await db.execute(stmt)).scalar_one_or_none()
    if not profile:
        profile = BillingProfile(
            organization_id=organization_id,
            legal_name=dto.legal_name or "Organization Customer",
            billing_email=str(dto.billing_email)
            if dto.billing_email
            else "billing@tenant.example.com",
            currency=dto.currency.upper() if dto.currency else "USD",
        )
        db.add(profile)
        await db.flush()

    if dto.legal_name is not None:
        profile.legal_name = dto.legal_name
    if dto.billing_email is not None:
        profile.billing_email = str(dto.billing_email)
    if dto.tax_id is not None:
        profile.tax_id = dto.tax_id
    if dto.currency is not None:
        profile.currency = dto.currency.upper()

    if dto.address is not None:
        # Update or create primary address
        primary_addr = next((a for a in profile.addresses if a.is_primary), None)
        if primary_addr:
            primary_addr.address_line1 = dto.address.address_line1
            primary_addr.address_line2 = dto.address.address_line2
            primary_addr.city = dto.address.city
            primary_addr.state_or_province = dto.address.state_or_province
            primary_addr.postal_code = dto.address.postal_code
            primary_addr.country = dto.address.country.upper()
        else:
            new_addr = BillingAddress(
                billing_profile_id=profile.id,
                address_line1=dto.address.address_line1,
                address_line2=dto.address.address_line2,
                city=dto.address.city,
                state_or_province=dto.address.state_or_province,
                postal_code=dto.address.postal_code,
                country=dto.address.country.upper(),
                is_primary=True,
            )
            db.add(new_addr)

    await db.commit()
    await db.refresh(profile)
    return profile


async def create_checkout_session(
    db: AsyncSession,
    organization_id: uuid.UUID,
    dto: SubscriptionCheckoutDTO,
    actor_user_id: uuid.UUID | None = None,
    org_legal_name: str = "Tenant Organization",
    org_billing_email: str = "billing@tenant.example.com",
) -> dict[str, Any]:
    """
    Initializes a checkout session for subscribing an organization to a commercial plan.
    Handles discount coupons, trials, gateway tokenization, and initial subscription staging.
    """
    plan = await get_subscription_plan_by_code(db, dto.plan_code)
    if not plan.is_active:
        raise ValidationException("The selected subscription plan is currently unavailable.")
    if dto.billing_cycle != plan.billing_cycle:
        raise ValidationException("Select a plan with the requested billing interval.")
    gateway = await resolve_payment_gateway(db, dto.payment_provider)
    is_sandbox = isinstance(gateway, SandboxMockPaymentGatewayAdapter)
    payment_provider = "mock" if is_sandbox else dto.payment_provider.lower()

    # Validate coupon if provided
    discount_amount = Decimal("0.00")
    coupon_obj: Coupon | None = None
    if dto.coupon_code:
        coupon_obj = await validate_coupon(db, dto.coupon_code, plan.code, organization_id)
        if coupon_obj.discount_type == CouponDiscountType.PERCENTAGE.value:
            discount_amount = (
                plan.price * (coupon_obj.discount_value / Decimal("100.00"))
            ).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
        else:
            discount_amount = min(plan.price, coupon_obj.discount_value)

    final_unit_price = max(Decimal("0.00"), plan.price - discount_amount)

    # Ensure tenant billing profile exists
    profile = await get_or_create_billing_profile(
        db, organization_id, org_legal_name, org_billing_email
    )
    if not is_sandbox and (
        not profile.gateway_customer_id or profile.default_payment_provider != payment_provider
    ):
        customer = await gateway.create_customer(
            str(organization_id), org_legal_name, org_billing_email
        )
        profile.gateway_customer_id = customer.gateway_customer_id
        profile.default_payment_provider = payment_provider

    now = datetime.now(timezone.utc)
    # Business rule: NEVER start a trial merely from checkout initiation (even in sandbox).
    # Trials activate strictly after verified payment/mandate webhook confirmation.
    is_trial = False
    trial_start = None
    trial_end = None

    period_end = now + timedelta(days=30 if dto.billing_cycle == BillingCycle.MONTHLY.value else 365)

    initial_status = SubscriptionStatus.PENDING_ACTIVATION.value

    # Check for existing subscription to update or supersede
    existing_sub = await get_tenant_subscription(db, organization_id)
    if existing_sub and existing_sub.status in [
        SubscriptionStatus.ACTIVE.value,
        SubscriptionStatus.TRIALING.value,
    ]:
        # Record upgrade/change in history
        prev_status = existing_sub.status
        prev_plan = existing_sub.plan_id
        if is_sandbox:
            existing_sub.plan_id = plan.id
            existing_sub.billing_cycle = dto.billing_cycle
            existing_sub.unit_price = final_unit_price
            existing_sub.currency = plan.currency
        sub = existing_sub

        hist = SubscriptionHistory(
            subscription_id=sub.id,
            previous_status=prev_status,
            new_status=sub.status,
            previous_plan_id=prev_plan,
            new_plan_id=sub.plan_id,
            changed_by=actor_user_id,
            reason="Sandbox subscription plan change" if is_sandbox else "Paid checkout staged",
        )
        db.add(hist)
    else:
        sub = CustomerSubscription(
            organization_id=organization_id,
            plan_id=plan.id,
            status=initial_status,
            billing_cycle=dto.billing_cycle,
            currency=plan.currency,
            unit_price=final_unit_price,
            trial_start_at=trial_start,
            trial_end_at=trial_end,
            current_period_start=now,
            current_period_end=period_end,
            payment_provider=payment_provider,
            metadata_payload={"coupon_code": dto.coupon_code} if dto.coupon_code else {},
        )
        db.add(sub)
        await db.flush()

        hist = SubscriptionHistory(
            subscription_id=sub.id,
            previous_status="NONE",
            new_status=initial_status,
            new_plan_id=plan.id,
            changed_by=actor_user_id,
            reason="Initial subscription checkout initiated",
        )
        db.add(hist)

    # If coupon used, record redemption
    if coupon_obj and sub and is_sandbox:
        redemption = CouponRedemption(
            coupon_id=coupon_obj.id,
            organization_id=organization_id,
            subscription_id=sub.id,
            redeemed_by=actor_user_id,
            discount_applied=discount_amount,
        )
        db.add(redemption)
        coupon_obj.times_redeemed += 1

    # Call payment gateway adapter
    checkout_res = await gateway.create_checkout_session(
        customer_id=profile.gateway_customer_id or str(profile.id),
        plan_code=plan.code,
        amount=final_unit_price,
        currency=plan.currency,
        success_url=dto.success_url,
        cancel_url=dto.cancel_url,
        metadata={"subscription_id": str(sub.id), "organization_id": str(organization_id)},
    )

    if is_sandbox:
        sub.gateway_subscription_id = checkout_res.session_id
    else:
        sub.metadata_payload = {
            **(sub.metadata_payload or {}),
            "pending_checkout": {
                "session_id": checkout_res.session_id,
                "provider": payment_provider,
                "plan_id": str(plan.id),
                "billing_cycle": dto.billing_cycle,
                "amount_due": str(final_unit_price),
                "currency": plan.currency,
                "actor_user_id": str(actor_user_id) if actor_user_id else None,
                "coupon_id": str(coupon_obj.id) if coupon_obj else None,
                "discount_amount": str(discount_amount),
            },
        }
    plan_name = plan.name
    plan_price = plan.price
    plan_currency = plan.currency
    sub_id = sub.id
    sub_period_start = sub.current_period_start
    sub_period_end = sub.current_period_end

    invoice: Invoice | None = None
    if is_sandbox:
        invoice = await generate_invoice(
            db=db,
            organization_id=organization_id,
            billing_profile_id=profile.id,
            line_items_data=[
                {
                    "description": f"{plan_name} ({dto.billing_cycle})"
                    + (" - Trial Initiation" if is_trial else ""),
                    "quantity": 1,
                    "unit_price": str(plan_price),
                    "item_type": "SUBSCRIPTION",
                }
            ],
            subscription_id=sub_id,
            discount_amount=discount_amount,
            tax_rate_percent=Decimal("0.00"),
            currency=plan_currency,
            period_start=sub_period_start,
            period_end=sub_period_end,
        )
        if not is_trial:
            invoice.status = InvoiceStatus.PAID.value
            invoice.paid_at = now
            sub.status = SubscriptionStatus.ACTIVE.value
            await db.commit()
    else:
        await db.commit()

    await db.refresh(sub)

    response_payload: dict[str, Any] = {
        "subscription_id": str(sub.id),
        "status": sub.status,
        "checkout_url": checkout_res.checkout_url,
        "session_id": checkout_res.session_id,
        "amount_due": str(final_unit_price),
        "currency": plan_currency,
        "discount_applied": str(discount_amount),
        "payment_provider": payment_provider,
        "payment_state": "sandbox_confirmed" if is_sandbox else "awaiting_payment",
    }
    if invoice is not None:
        response_payload["invoice_id"] = str(invoice.id)
        response_payload["invoice_number"] = invoice.invoice_number
    return response_payload


async def cancel_subscription(
    db: AsyncSession,
    organization_id: uuid.UUID,
    dto: SubscriptionCancelDTO,
    actor_user_id: uuid.UUID | None = None,
) -> CustomerSubscription:
    """Cancels a tenant's subscription either immediately or at the end of the current billing period."""
    sub = await get_tenant_subscription(db, organization_id)
    if not sub:
        raise ResourceNotFoundException("CustomerSubscription", str(organization_id))

    if sub.status in [SubscriptionStatus.CANCELLED.value, SubscriptionStatus.EXPIRED.value]:
        raise ValidationException("Subscription is already cancelled or expired.")
    if sub.payment_provider != "mock":
        raise BasePlatformException(
            message="Provider cancellation is not available here yet. Contact billing support to cancel your subscription.",
            code="BILLING_CANCELLATION_UNAVAILABLE",
            status_code=503,
        )

    prev_status = sub.status
    now = datetime.now(timezone.utc)

    if dto.immediate:
        sub.status = SubscriptionStatus.CANCELLED.value
        sub.cancelled_at = now
        sub.cancel_at_period_end = False
    else:
        sub.cancel_at_period_end = True

    hist = SubscriptionHistory(
        subscription_id=sub.id,
        previous_status=prev_status,
        new_status=sub.status,
        previous_plan_id=sub.plan_id,
        new_plan_id=sub.plan_id,
        changed_by=actor_user_id,
        reason=f"Cancellation: {dto.reason or 'User requested'}",
    )
    db.add(hist)
    await db.commit()
    await db.refresh(sub)
    return sub


async def transition_subscription_status(
    db: AsyncSession,
    subscription_id: uuid.UUID,
    new_status: SubscriptionStatus,
    reason: str | None = None,
    changed_by: uuid.UUID | None = None,
    payload: dict[str, Any] | None = None,
    *,
    auto_commit: bool = True,
) -> CustomerSubscription:
    """
    Transitions subscription state and enforces lifecycle policies (e.g., dunning grace periods).
    """
    stmt = select(CustomerSubscription).where(CustomerSubscription.id == subscription_id)
    sub = (await db.execute(stmt)).scalar_one_or_none()
    if not sub:
        raise ResourceNotFoundException("CustomerSubscription", str(subscription_id))

    prev_status = sub.status
    sub.status = new_status.value
    now = datetime.now(timezone.utc)

    # Lifecycle policies
    if new_status == SubscriptionStatus.PAST_DUE:
        # Enforce 7-day read-only grace period
        sub.grace_period_end_at = now + timedelta(days=7)
    elif new_status == SubscriptionStatus.ACTIVE:
        sub.grace_period_end_at = None
        sub.cancelled_at = None
    elif new_status == SubscriptionStatus.CANCELLED:
        sub.cancelled_at = now

    hist = SubscriptionHistory(
        subscription_id=sub.id,
        previous_status=prev_status,
        new_status=new_status.value,
        previous_plan_id=sub.plan_id,
        new_plan_id=sub.plan_id,
        changed_by=changed_by,
        reason=reason or f"Transitioned to {new_status.value}",
        payload=payload,
    )
    db.add(hist)
    if auto_commit:
        await db.commit()
        await db.refresh(sub)
    else:
        await db.flush()
    return sub


def _extend_billing_period(
    sub: CustomerSubscription, *, extend_from: datetime | None = None
) -> None:
    """Moves a subscription into a fresh ACTIVE billing period."""
    now = datetime.now(timezone.utc)
    duration_days = 365 if sub.billing_cycle == BillingCycle.YEARLY.value else 30
    period_start = extend_from if extend_from is not None and extend_from > now else now
    sub.current_period_start = period_start
    sub.current_period_end = period_start + timedelta(days=duration_days)
    sub.status = SubscriptionStatus.ACTIVE.value
    sub.grace_period_end_at = None


async def renew_subscription(
    db: AsyncSession,
    subscription_id: uuid.UUID,
    *,
    payment_verified: bool = False,
    extend_from: datetime | None = None,
) -> CustomerSubscription:
    """
    Extends the billing period for a subscription and resets period boundaries.

    Only a verified payment may call this; the customer-facing command is refused so
    renewal always follows confirmed payment. ``extend_from`` lets an early renewal
    (paid before the current period elapsed) stack the new period on top of the
    remaining one instead of discarding it.
    """
    if not payment_verified:
        raise BasePlatformException(
            message="Subscription renewal requires verified payment.",
            code="PAYMENT_CONFIRMATION_REQUIRED",
            status_code=409,
        )
    stmt = (
        select(CustomerSubscription)
        .options(selectinload(CustomerSubscription.plan))
        .where(CustomerSubscription.id == subscription_id)
    )
    sub = (await db.execute(stmt)).scalar_one_or_none()
    if not sub:
        raise ResourceNotFoundException("CustomerSubscription", str(subscription_id))

    previous_status = sub.status
    _extend_billing_period(sub, extend_from=extend_from)

    hist = SubscriptionHistory(
        subscription_id=sub.id,
        previous_status=previous_status,
        new_status=SubscriptionStatus.ACTIVE.value,
        previous_plan_id=sub.plan_id,
        new_plan_id=sub.plan_id,
        reason="Subscription renewed for new billing period",
    )
    db.add(hist)
    await db.commit()
    await db.refresh(sub)
    return sub


# ── Invoicing Services ────────────────────────────────────────────────────────
async def generate_invoice_number(db: AsyncSession) -> str:
    """Generates a tenant-independent invoice identifier without a visible-row counter."""
    year = datetime.now(timezone.utc).year
    return f"INV-{year}-{uuid.uuid4().hex}"


async def generate_invoice(
    db: AsyncSession,
    organization_id: uuid.UUID,
    billing_profile_id: uuid.UUID,
    line_items_data: list[dict[str, Any]],
    subscription_id: uuid.UUID | None = None,
    discount_amount: Decimal = Decimal("0.00"),
    tax_rate_percent: Decimal = Decimal("0.00"),
    currency: str = "USD",
    period_start: datetime | None = None,
    period_end: datetime | None = None,
) -> Invoice:
    """
    Generates a uniquely identified invoice with exact decimal arithmetic and line items.
    """
    subtotal = Decimal("0.00")
    for item in line_items_data:
        qty = item.get("quantity", 1)
        u_price = Decimal(str(item.get("unit_price", "0.00")))
        tot = (u_price * qty).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
        subtotal += tot

    taxable_subtotal = max(Decimal("0.00"), subtotal - discount_amount)
    tax_amount = (taxable_subtotal * (tax_rate_percent / Decimal("100.00"))).quantize(
        Decimal("0.01"), rounding=ROUND_HALF_UP
    )
    total_amount = taxable_subtotal + tax_amount

    now = datetime.now(timezone.utc)
    inv_num = await generate_invoice_number(db)
    inv_id = uuid.uuid4()

    items_list: list[InvoiceLineItem] = []
    for item in line_items_data:
        qty = item.get("quantity", 1)
        u_price = Decimal(str(item.get("unit_price", "0.00")))
        tot = (u_price * qty).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
        items_list.append(
            InvoiceLineItem(
                id=uuid.uuid4(),
                invoice_id=inv_id,
                description=item.get("description", "Subscription service"),
                quantity=qty,
                unit_price=u_price,
                total_price=tot,
                item_type=item.get("item_type", "SUBSCRIPTION"),
            )
        )

    invoice = Invoice(
        id=inv_id,
        organization_id=organization_id,
        billing_profile_id=billing_profile_id,
        subscription_id=subscription_id,
        invoice_number=inv_num,
        status=InvoiceStatus.OPEN.value,
        currency=currency.upper(),
        subtotal_amount=subtotal,
        discount_amount=discount_amount,
        tax_rate_percent=tax_rate_percent,
        tax_amount=tax_amount,
        total_amount=total_amount,
        due_date=now + timedelta(days=14),
        period_start=period_start or now,
        period_end=period_end or (now + timedelta(days=30)),
        line_items=items_list,
    )
    db.add(invoice)
    await db.flush()
    await db.commit()
    return invoice


async def list_organization_invoices(
    db: AsyncSession,
    organization_id: uuid.UUID,
) -> list[Invoice]:
    """Retrieves all invoices for a tenant organization, ordered chronologically descending."""
    stmt = (
        select(Invoice)
        .options(selectinload(Invoice.line_items))
        .where(Invoice.organization_id == organization_id)
        .order_by(Invoice.created_at.desc())
    )
    res = await db.execute(stmt)
    return list(res.scalars().all())


async def get_organization_invoice_by_id(
    db: AsyncSession,
    organization_id: uuid.UUID,
    invoice_id: uuid.UUID,
) -> Invoice:
    """Enforces tenant isolation: user can only inspect invoices belonging to their active organization."""
    stmt = (
        select(Invoice)
        .options(selectinload(Invoice.line_items))
        .where(Invoice.id == invoice_id, Invoice.organization_id == organization_id)
    )
    invoice = (await db.execute(stmt)).scalar_one_or_none()
    if not invoice:
        raise ResourceNotFoundException("Invoice", str(invoice_id))
    return invoice


# ── Entitlement Overrides ─────────────────────────────────────────────────────
async def create_entitlement_override(
    db: AsyncSession,
    subscription_id: uuid.UUID,
    dto: SubscriptionEntitlementOverrideCreateDTO,
    actor_user_id: uuid.UUID | None = None,
    *,
    organization_id: uuid.UUID,
) -> SubscriptionEntitlementOverride:
    """Creates an administrative feature or quota override for custom enterprise contracts."""
    subscription = (
        await db.execute(
            select(CustomerSubscription).where(
                CustomerSubscription.id == subscription_id,
                CustomerSubscription.organization_id == organization_id,
                CustomerSubscription.is_deleted.is_(False),
            )
        )
    ).scalar_one_or_none()
    if subscription is None:
        raise ResourceNotFoundException("CustomerSubscription", str(subscription_id))
    override = SubscriptionEntitlementOverride(
        subscription_id=subscription_id,
        feature_key=dto.feature_key,
        override_type=dto.override_type,
        allowance_override=dto.allowance_override,
        valid_until=dto.valid_until,
        granted_by=actor_user_id,
        reason=dto.reason,
    )
    db.add(override)
    await db.commit()
    await db.refresh(override)
    return override


# ── Usage Metering & Summary Services ──────────────────────────────────────────
async def record_usage_event(
    db: AsyncSession,
    organization_id: uuid.UUID,
    dto: UsageRecordCreateDTO,
    actor_user_id: uuid.UUID | None = None,
    *,
    auto_commit: bool = True,
) -> UsageRecord:
    """
    Records an atomic consumption event in the immutable usage ledger.
    Applies idempotency check and updates the billing period aggregate.
    """
    # 1. Idempotency Check
    if dto.idempotency_key:
        stmt_idem = select(UsageRecord).where(
            UsageRecord.organization_id == organization_id,
            UsageRecord.idempotency_key == dto.idempotency_key,
        )
        existing = (await db.execute(stmt_idem)).scalar_one_or_none()
        if existing:
            return existing

    sub = await get_tenant_subscription(db, organization_id)
    if not sub:
        raise ValidationException("Organization lacks an active subscription for usage tracking.")

    record = UsageRecord(
        organization_id=organization_id,
        subscription_id=sub.id,
        feature_key=dto.feature_key,
        units_consumed=dto.units_consumed,
        actor_user_id=actor_user_id,
        idempotency_key=dto.idempotency_key,
        metadata_payload=dto.metadata,
    )
    db.add(record)

    # 2. Update UsageAggregate
    now = datetime.now(timezone.utc)
    agg_stmt = select(UsageAggregate).where(
        UsageAggregate.subscription_id == sub.id,
        UsageAggregate.feature_key == dto.feature_key,
        UsageAggregate.billing_period_start <= now,
        UsageAggregate.billing_period_end >= now,
    )
    agg = (await db.execute(agg_stmt)).scalar_one_or_none()
    if not agg:
        agg = UsageAggregate(
            organization_id=organization_id,
            subscription_id=sub.id,
            feature_key=dto.feature_key,
            billing_period_start=sub.current_period_start,
            billing_period_end=sub.current_period_end,
            units_consumed=dto.units_consumed,
            units_reserved=0,
        )
        db.add(agg)
    else:
        agg.units_consumed += dto.units_consumed

    if auto_commit:
        await db.commit()
    else:
        await db.flush()
    await db.refresh(record)
    return record


async def get_usage_summary(
    db: AsyncSession,
    organization_id: uuid.UUID,
) -> dict[str, Any]:
    """
    Computes a comprehensive usage summary across all plan capabilities,
    aggregates, allowances, and warning thresholds (80%+ consumed).
    """
    sub = await get_tenant_subscription(db, organization_id)
    if not sub:
        raise ResourceNotFoundException("CustomerSubscription", str(organization_id))

    # Eager load plan features
    stmt_plan = (
        select(SubscriptionPlan)
        .options(selectinload(SubscriptionPlan.plan_features))
        .where(SubscriptionPlan.id == sub.plan_id)
    )
    plan = (await db.execute(stmt_plan)).scalar_one()

    now = datetime.now(timezone.utc)
    agg_stmt = select(UsageAggregate).where(
        UsageAggregate.subscription_id == sub.id,
        UsageAggregate.billing_period_start <= now,
        UsageAggregate.billing_period_end >= now,
    )
    aggregates = (await db.execute(agg_stmt)).scalars().all()
    agg_map = {a.feature_key: a for a in aggregates}

    # Overrides
    overrides_stmt = select(SubscriptionEntitlementOverride).where(
        SubscriptionEntitlementOverride.subscription_id == sub.id,
        SubscriptionEntitlementOverride.valid_from <= now,
    )
    overrides = (await db.execute(overrides_stmt)).scalars().all()
    override_map = {
        o.feature_key: o for o in overrides if o.valid_until is None or o.valid_until >= now
    }

    items = []
    for pf in plan.plan_features:
        agg = agg_map.get(pf.feature_key)
        consumed = agg.units_consumed if agg else 0
        reserved = agg.units_reserved if agg else 0
        total_in_use = consumed + reserved

        ov = override_map.get(pf.feature_key)
        allowance = (
            ov.allowance_override
            if (ov and ov.allowance_override is not None)
            else (None if getattr(pf, "is_unlimited", False) else pf.allowance)
        )
        pf_unlimited = getattr(pf, "is_unlimited", False) or False
        ov_unlimited = bool(
            ov and ov.override_type == OverrideType.ALLOW.value and ov.allowance_override is None
        )
        is_unlimited = bool(pf_unlimited or ov_unlimited)

        remaining = None if is_unlimited else max(0, (allowance or 0) - total_in_use)
        threshold_exceeded = False
        if not is_unlimited and allowance and allowance > 0:
            threshold_exceeded = (total_in_use / allowance) >= 0.80

        items.append(
            {
                "feature_key": pf.feature_key,
                "allowance": allowance,
                "is_unlimited": is_unlimited,
                "consumed": consumed,
                "reserved": reserved,
                "remaining": remaining,
                "warning_threshold_exceeded": threshold_exceeded,
            }
        )

    return {
        "organization_id": str(organization_id),
        "subscription_id": str(sub.id),
        "period_start": sub.current_period_start.isoformat(),
        "period_end": sub.current_period_end.isoformat(),
        "items": items,
    }


# ── Coupon Management ──────────────────────────────────────────────────────────
async def create_coupon(
    db: AsyncSession,
    dto: CouponCreateDTO,
    actor_user_id: uuid.UUID | None = None,
) -> Coupon:
    """Registers an administrative promotional voucher code."""
    stmt = select(Coupon).where(Coupon.code == dto.code.upper(), Coupon.is_deleted.is_(False))
    existing = (await db.execute(stmt)).scalar_one_or_none()
    if existing:
        raise ConflictException(f"Coupon '{dto.code}' already exists.")

    coupon = Coupon(
        code=dto.code.upper(),
        discount_type=dto.discount_type,
        discount_value=dto.discount_value,
        currency=dto.currency.upper(),
        max_redemptions=dto.max_redemptions,
        valid_until=dto.valid_until,
        eligible_plan_ids=dto.eligible_plan_ids,
        is_active=True,
    )
    db.add(coupon)
    await db.commit()
    await db.refresh(coupon)
    return coupon


async def validate_coupon(
    db: AsyncSession,
    code: str,
    plan_code: str,
    organization_id: uuid.UUID,
) -> Coupon:
    """
    Validates a voucher code against expiry, max redemption limits, plan eligibility,
    and previous tenant redemption.
    """
    stmt = select(Coupon).where(Coupon.code == code.upper(), Coupon.is_deleted.is_(False))
    coupon = (await db.execute(stmt)).scalar_one_or_none()
    if not coupon or not coupon.is_active:
        raise ValidationException(f"Coupon code '{code}' is invalid or deactivated.")

    now = datetime.now(timezone.utc)
    if coupon.valid_until and coupon.valid_until < now:
        raise ValidationException("This coupon has expired.")

    if coupon.max_redemptions > 0 and coupon.times_redeemed >= coupon.max_redemptions:
        raise ValidationException("This coupon has reached its maximum redemption limit.")

    # Check plan eligibility if restricted
    if coupon.eligible_plan_ids and plan_code not in coupon.eligible_plan_ids:
        raise ValidationException(f"Coupon is not valid for plan '{plan_code}'.")

    # Check previous redemption by this tenant
    redemption_stmt = select(CouponRedemption).where(
        CouponRedemption.coupon_id == coupon.id,
        CouponRedemption.organization_id == organization_id,
    )
    existing_redemption = (await db.execute(redemption_stmt)).scalar_one_or_none()
    if existing_redemption:
        raise ValidationException("This coupon has already been redeemed by your organization.")

    return coupon


# ── Payment Webhooks & Idempotency ─────────────────────────────────────────────
async def handle_payment_webhook(
    db: AsyncSession,
    provider: str,
    payload_bytes: bytes,
    signature_header: str,
) -> dict[str, Any]:
    """
    Verifies webhook authenticity, enforces idempotency, and executes state transitions.
    """
    gateway = await resolve_payment_gateway(db, provider)
    is_valid = gateway.verify_webhook_signature(payload_bytes, signature_header)
    if not is_valid:
        raise BasePlatformException(
            message="Invalid webhook cryptographic signature.",
            code="INVALID_SIGNATURE",
            status_code=400,
        )

    result = await gateway.process_webhook_event(payload_bytes, signature_header)
    if not result.is_valid:
        raise ValidationException(result.error_message or "Invalid webhook payload.")

    try:
        payload = json.loads(payload_bytes.decode("utf-8"))
    except Exception as exc:
        raise ValidationException(f"Malformed webhook JSON payload: {exc}") from exc

    # Check idempotency table
    stmt = select(PaymentWebhookEvent).where(PaymentWebhookEvent.event_id == result.event_id)
    existing_event = (await db.execute(stmt)).scalar_one_or_none()
    if existing_event and existing_event.is_processed:
        logger.info(f"Webhook event {result.event_id} already processed. Skipping.")
        return {"status": "already_processed", "event_id": result.event_id}

    if not existing_event:
        webhook_event = PaymentWebhookEvent(
            event_id=result.event_id,
            provider=provider,
            event_type=result.event_type,
            payload=payload,
            is_processed=False,
        )
        db.add(webhook_event)
        await db.flush()
    else:
        webhook_event = existing_event

    now = datetime.now(timezone.utc)

    # State transition based on webhook event type
    transition_errors: list[str] = []
    try:
        from app.modules.billing.mandate_service import (
            activate_subscription_from_verified_payment,
            apply_mandate_webhook_event,
        )

        # 1. Handle mandate lifecycle webhooks first (with out-of-order & terminal guards).
        if result.provider_mandate_ref and result.mandate_status:
            await apply_mandate_webhook_event(
                db,
                provider=provider,
                provider_mandate_ref=result.provider_mandate_ref,
                new_status=result.mandate_status,
                provider_event_id=result.event_id,
                event_created_at=result.event_created_at,
                raw_payload=result.raw_payload,
            )

        # 2. Resolve subscription by UUID OR provider gateway_subscription_id string.
        sub_id_str = result.gateway_subscription_id or result.raw_payload.get("data", {}).get(
            "subscription_id"
        )
        resolved_sub: CustomerSubscription | None = None
        if sub_id_str:
            try:
                sub_uuid = uuid.UUID(str(sub_id_str))
                resolved_sub = (
                    await db.execute(
                        select(CustomerSubscription).where(CustomerSubscription.id == sub_uuid)
                    )
                ).scalar_one_or_none()
            except ValueError:
                resolved_sub = None
            if resolved_sub is None:
                resolved_sub = (
                    await db.execute(
                        select(CustomerSubscription).where(
                            CustomerSubscription.gateway_subscription_id == str(sub_id_str)
                        )
                    )
                ).scalar_one_or_none()

        if result.event_type in [
            "invoice.paid",
            "payment.succeeded",
            "payment.captured",
            "order.paid",
            "subscription.activated",
        ]:
            if resolved_sub is not None:
                try:
                    if resolved_sub.status == SubscriptionStatus.PENDING_ACTIVATION.value:
                        await activate_subscription_from_verified_payment(
                            db,
                            subscription=resolved_sub,
                            confirmed_at=result.event_created_at or now,
                            invoice_ref=result.invoice_id,
                            amount_paid=result.amount_paid,
                        )
                    else:
                        await settle_renewal_payment(
                            db, resolved_sub.id, reason=f"Webhook {result.event_type} received"
                        )
                except Exception as ex:
                    logger.warning(f"Could not process paid event for {sub_id_str}: {ex}")
                    transition_errors.append(str(ex))
            elif sub_id_str:
                transition_errors.append(f"Subscription not found: {sub_id_str}")

        elif result.event_type in ["invoice.payment_failed", "payment.failed"]:
            if resolved_sub is not None:
                try:
                    if resolved_sub.status == SubscriptionStatus.PENDING_ACTIVATION.value:
                        # Failed initial checkout NEVER activates the 15-day trial.
                        resolved_sub.trial_activation_status = "BLOCKED"
                        resolved_sub.payment_authorization_status = "FAILED"
                        await db.flush()
                    else:
                        await transition_subscription_status(
                            db,
                            resolved_sub.id,
                            SubscriptionStatus.PAST_DUE,
                            reason="Payment failure reported by gateway (7-day grace period initiated)",
                            payload=result.raw_payload,
                        )
                except Exception as ex:
                    logger.warning(f"Could not transition subscription {sub_id_str}: {ex}")
                    transition_errors.append(str(ex))

        elif result.event_type in ["customer.subscription.deleted", "subscription.cancelled"]:
            if resolved_sub is not None:
                try:
                    await transition_subscription_status(
                        db,
                        resolved_sub.id,
                        SubscriptionStatus.CANCELLED,
                        reason="Subscription cancelled externally in gateway",
                        payload=result.raw_payload,
                    )
                except Exception as ex:
                    logger.warning(f"Could not transition subscription {sub_id_str}: {ex}")
                    transition_errors.append(str(ex))

        if transition_errors:
            webhook_event.is_processed = False
            webhook_event.processing_error = "; ".join(transition_errors)
            await db.commit()
            return {
                "status": "transition_failed",
                "event_id": result.event_id,
                "event_type": result.event_type,
                "error": webhook_event.processing_error,
            }

        webhook_event.is_processed = True
        webhook_event.processing_error = None
        webhook_event.processed_at = now
        await db.commit()
    except Exception as exc:
        webhook_event.processing_error = str(exc)
        await db.commit()
        raise

    return {
        "status": "success",
        "event_id": result.event_id,
        "event_type": result.event_type,
    }


async def settle_renewal_payment(
    db: AsyncSession, subscription_id: uuid.UUID, *, reason: str
) -> CustomerSubscription:
    """
    Applies a verified payment to a subscription's billing period.

    A live subscription paid before its period elapsed stacks the new cycle on the
    remaining time; an activation, an expired period or a past-due recovery restarts
    the period from now. Callers must have verified the payment already.
    """
    stmt = select(CustomerSubscription).where(CustomerSubscription.id == subscription_id)
    sub = (await db.execute(stmt)).scalar_one_or_none()
    if not sub:
        raise ResourceNotFoundException("CustomerSubscription", str(subscription_id))

    now = datetime.now(timezone.utc)
    extend_from: datetime | None = None
    if (
        sub.status == SubscriptionStatus.ACTIVE.value
        and sub.current_period_end is not None
        and sub.current_period_end > now
    ):
        extend_from = sub.current_period_end

    previous_status = sub.status
    _extend_billing_period(sub, extend_from=extend_from)
    db.add(
        SubscriptionHistory(
            subscription_id=sub.id,
            previous_status=previous_status,
            new_status=SubscriptionStatus.ACTIVE.value,
            previous_plan_id=sub.plan_id,
            new_plan_id=sub.plan_id,
            reason=reason,
        )
    )
    await db.commit()
    await db.refresh(sub)
    return sub


async def list_coupons(db: AsyncSession) -> list[Coupon]:
    """Lists all promotional discount coupons for platform administration."""
    stmt = select(Coupon).where(Coupon.is_deleted.is_(False)).order_by(Coupon.created_at.desc())
    res = await db.execute(stmt)
    return list(res.scalars().all())


async def get_admin_billing_summary(db: AsyncSession) -> dict[str, Any]:
    """Aggregated SaaS billing & subscription summary for Platform Control Center."""
    plan_count = int(
        (
            await db.execute(
                select(func.count(SubscriptionPlan.id)).where(
                    SubscriptionPlan.is_deleted.is_(False), SubscriptionPlan.is_active.is_(True)
                )
            )
        ).scalar()
        or 0
    )
    sub_rows = (
        await db.execute(
            select(CustomerSubscription.status, func.count(CustomerSubscription.id))
            .where(CustomerSubscription.is_deleted.is_(False))
            .group_by(CustomerSubscription.status)
        )
    ).all()
    by_status = {str(st): int(cnt) for st, cnt in sub_rows}

    paid_rows = (
        await db.execute(
            select(
                Invoice.currency,
                func.coalesce(func.sum(Invoice.total_amount), 0),
                func.count(Invoice.id),
            )
            .where(Invoice.status == InvoiceStatus.PAID.value)
            .group_by(Invoice.currency)
        )
    ).all()
    revenue_by_currency = {
        str(cur): {"total_amount": str(amt), "paid_invoices": int(cnt)}
        for cur, amt, cnt in paid_rows
    }

    return {
        "active_plans": plan_count,
        "subscriptions_total": sum(by_status.values()),
        "subscriptions_active": by_status.get(SubscriptionStatus.ACTIVE.value, 0),
        "subscriptions_trialing": by_status.get(SubscriptionStatus.TRIALING.value, 0),
        "subscriptions_past_due": by_status.get(SubscriptionStatus.PAST_DUE.value, 0),
        "subscriptions_cancelled": by_status.get(SubscriptionStatus.CANCELLED.value, 0),
        "subscriptions_by_status": by_status,
        "revenue_by_currency": revenue_by_currency,
    }
