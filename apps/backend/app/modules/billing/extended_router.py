"""
Extended Billing Endpoints:
- Transparent Checkout Preview (80% off Month 1, tax, Month 2+ full price, trial, EMI)
- Payment Methods & EMI Eligibility
- Mandate Listing, Staging & Revocation
- Billing Cycles & Full Subscription Checkout
- Admin Billing Policy, Mandates, Subscriptions & Promo Redemptions Audit (zero secret exposure)
"""

from __future__ import annotations

import uuid
from datetime import datetime
from decimal import Decimal
from typing import Annotated, Any

from fastapi import APIRouter, Depends, Query, Request
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import desc, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.common.schemas import StandardResponseEnvelope
from app.core.authorization import Permission, PlatformPermission
from app.core.database import get_db_session
from app.core.exceptions import ResourceNotFoundException
from app.core.tenancy import (
    TenantContext,
    get_current_user,
    require_permission,
    require_platform_permission,
)
from app.modules.billing import mandate_service
from app.modules.billing.extended_models import (
    PaymentMandate,
    PromotionRedemption,
    SubscriptionBillingCycle,
)
from app.modules.billing.gateways.factory import resolve_payment_gateway
from app.modules.billing.models import (
    BillingProfile,
    CustomerSubscription,
    Invoice,
    InvoiceLineItem,
    InvoiceStatus,
    PaymentStatus,
    PaymentTransaction,
    SubscriptionHistory,
    SubscriptionPlan,
    SubscriptionStatus,
)
from app.modules.billing.pricing_engine import (
    build_checkout_preview,
    get_effective_billing_policy,
)
from app.modules.identity.models import User

router = APIRouter(tags=["Billing Extended: Trials, Promos, Mandates & EMI"])


class CheckoutPreviewRequestDTO(BaseModel):
    model_config = ConfigDict(extra="forbid")

    plan_code: str = Field(min_length=2, max_length=100)
    billing_cycle: str = Field(default="MONTHLY", max_length=32)
    duration_months: int = Field(default=1, ge=0, le=36)
    payment_provider: str = Field(default="mock", max_length=32)
    country_code: str | None = Field(default=None, min_length=2, max_length=2)


class CompliantCheckoutRequestDTO(CheckoutPreviewRequestDTO):
    renewal_mode: str = Field(default="MANUAL", max_length=24)
    mandate_method_type: str | None = Field(default=None, max_length=24)
    mandate_consent_accepted: bool = False
    emi_plan_ref: str | None = Field(default=None, max_length=128)
    success_url: str = Field(
        default="http://localhost:3000/billing?checkout=success", max_length=500
    )
    cancel_url: str = Field(
        default="http://localhost:3000/billing?checkout=cancel", max_length=500
    )


class MandateRevokeDTO(BaseModel):
    model_config = ConfigDict(extra="forbid")

    reason: str | None = Field(default=None, max_length=255)


class BillingPolicyUpdateDTO(BaseModel):
    model_config = ConfigDict(extra="forbid")

    trial_duration_days: int | None = Field(default=None, ge=0, le=90)
    min_trial_subscription_months: int | None = Field(default=None, ge=1, le=24)
    intro_promo_enabled: bool | None = None
    intro_promo_code: str | None = Field(default=None, min_length=3, max_length=64)
    intro_discount_percent: Decimal | None = Field(default=None, ge=Decimal("0"), le=Decimal("100"))
    intro_promo_valid_from: datetime | None = None
    intro_promo_valid_until: datetime | None = None
    tax_rates_by_country: dict[str, float] | None = None
    renewal_reminder_days: list[int] | None = None
    dunning_retry_schedule_hours: list[int] | None = None
    grace_period_days: int | None = Field(default=None, ge=0, le=30)
    enabled_payment_methods: list[str] | None = None
    emi_enabled: bool | None = None
    provider_flags: dict[str, bool] | None = None


@router.post(
    "/billing/checkout/preview",
    response_model=StandardResponseEnvelope[dict[str, Any]],
    summary="Transparent Checkout Preview (80% Off Month 1, Tax, Full Month 2+, Trial, EMI)",
)
async def checkout_preview_endpoint(
    dto: CheckoutPreviewRequestDTO,
    tenant_context: Annotated[
        TenantContext, Depends(require_permission(Permission.BILLING_VIEW.value))
    ],
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[dict[str, Any]]:
    plan = (
        await db.execute(
            select(SubscriptionPlan).where(
                SubscriptionPlan.code == dto.plan_code, SubscriptionPlan.is_deleted.is_(False)
            )
        )
    ).scalar_one_or_none()
    if plan is None:
        raise ResourceNotFoundException("SubscriptionPlan", dto.plan_code)

    preview = await build_checkout_preview(
        db,
        user=current_user,
        organization_id=tenant_context.organization.id,
        plan=plan,
        billing_cycle=dto.billing_cycle,
        duration_months=dto.duration_months,
        payment_provider=dto.payment_provider,
        country_code=dto.country_code,
    )
    return StandardResponseEnvelope(data=preview)


@router.post(
    "/billing/checkout/start",
    response_model=StandardResponseEnvelope[dict[str, Any]],
    summary="Stage Compliant Subscription Checkout (Never Activates Trial Before Verified Webhook)",
)
async def start_compliant_checkout_endpoint(
    dto: CompliantCheckoutRequestDTO,
    request: Request,
    tenant_context: Annotated[
        TenantContext, Depends(require_permission(Permission.SUBSCRIPTIONS_MANAGE.value))
    ],
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[dict[str, Any]]:
    result = await mandate_service.initiate_compliant_checkout(
        db,
        user=current_user,
        organization_id=tenant_context.organization.id,
        plan_code=dto.plan_code,
        billing_cycle=dto.billing_cycle,
        duration_months=dto.duration_months,
        payment_provider=dto.payment_provider,
        renewal_mode=dto.renewal_mode,
        mandate_method_type=dto.mandate_method_type,
        mandate_consent_accepted=dto.mandate_consent_accepted,
        emi_plan_ref=dto.emi_plan_ref,
        country_code=dto.country_code,
        success_url=dto.success_url,
        cancel_url=dto.cancel_url,
        client_ip=request.client.host if request.client else None,
        user_agent=request.headers.get("user-agent"),
    )
    return StandardResponseEnvelope(data=result)


@router.get(
    "/billing/payment-methods",
    response_model=StandardResponseEnvelope[list[dict[str, Any]]],
    summary="List Genuine Provider-Supported Payment Methods",
)
async def list_payment_methods_endpoint(
    db: Annotated[AsyncSession, Depends(get_db_session)],
    provider: str = Query(default="mock"),
    currency: str = Query(default="INR"),
    amount: Decimal = Query(default=Decimal("200.00")),
) -> StandardResponseEnvelope[list[dict[str, Any]]]:
    gateway = await resolve_payment_gateway(db, provider)
    methods = await gateway.list_supported_payment_methods(currency, amount, recurring=True)
    return StandardResponseEnvelope(
        data=[
            {
                "method_code": m.method_code,
                "label": m.label,
                "available": m.available,
                "supports_recurring": m.supports_recurring,
                "is_sandbox": m.is_sandbox,
                "reason": m.reason,
            }
            for m in methods
        ]
    )


@router.get(
    "/billing/emi-options",
    response_model=StandardResponseEnvelope[list[dict[str, Any]]],
    summary="List Provider-Confirmed EMI / Installment Options",
)
async def list_emi_options_endpoint(
    db: Annotated[AsyncSession, Depends(get_db_session)],
    provider: str = Query(default="mock"),
    currency: str = Query(default="INR"),
    amount: Decimal = Query(default=Decimal("1000.00")),
    plan_code: str = Query(default="PRO"),
) -> StandardResponseEnvelope[list[dict[str, Any]]]:
    policy = await get_effective_billing_policy(db)
    if not policy["emi_enabled"]:
        return StandardResponseEnvelope(data=[])
    gateway = await resolve_payment_gateway(db, provider)
    opts = await gateway.list_emi_options(amount, currency, plan_code)
    return StandardResponseEnvelope(
        data=[
            {
                "plan_ref": o.plan_ref,
                "issuer_name": o.issuer_name,
                "tenure_months": o.tenure_months,
                "monthly_installment_amount": str(o.monthly_installment_amount),
                "interest_rate_percent": str(o.interest_rate_percent),
                "total_interest_amount": str(o.total_interest_amount),
                "processing_fee": str(o.processing_fee),
                "tax_amount": str(o.tax_amount),
                "total_payable_amount": str(o.total_payable_amount),
                "currency": o.currency,
                "is_no_cost_emi": o.is_no_cost_emi,
                "supports_recurring": o.supports_recurring,
                "is_sandbox": o.is_sandbox,
            }
            for o in opts
        ]
    )


@router.get(
    "/billing/mandates",
    response_model=StandardResponseEnvelope[list[dict[str, Any]]],
    summary="List Organization Recurring Payment Mandates",
)
async def list_mandates_endpoint(
    tenant_context: Annotated[
        TenantContext, Depends(require_permission(Permission.BILLING_VIEW.value))
    ],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[list[dict[str, Any]]]:
    rows = (
        await db.execute(
            select(PaymentMandate)
            .where(PaymentMandate.organization_id == tenant_context.organization.id)
            .order_by(desc(PaymentMandate.created_at))
        )
    ).scalars().all()
    return StandardResponseEnvelope(
        data=[
            {
                "id": str(m.id),
                "subscription_id": str(m.subscription_id) if m.subscription_id else None,
                "payment_provider": m.payment_provider,
                "method_type": m.method_type,
                "provider_mandate_ref": m.provider_mandate_ref,
                "masked_instrument": m.masked_instrument,
                "authorized_max_amount": str(m.authorized_max_amount),
                "currency": m.currency,
                "frequency": m.frequency,
                "status": m.status,
                "next_debit_date": m.next_debit_date.isoformat() if m.next_debit_date else None,
                "activated_at": m.activated_at.isoformat() if m.activated_at else None,
                "revoked_at": m.revoked_at.isoformat() if m.revoked_at else None,
                "failure_reason": m.failure_reason,
            }
            for m in rows
        ]
    )


@router.post(
    "/billing/mandates/{mandate_id}/revoke",
    response_model=StandardResponseEnvelope[dict[str, Any]],
    summary="Revoke Recurring Payment Mandate",
)
async def revoke_mandate_endpoint(
    mandate_id: uuid.UUID,
    dto: MandateRevokeDTO,
    tenant_context: Annotated[
        TenantContext, Depends(require_permission(Permission.BILLING_MANAGE.value))
    ],
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[dict[str, Any]]:
    mandate = await mandate_service.revoke_customer_mandate(
        db,
        organization_id=tenant_context.organization.id,
        mandate_id=mandate_id,
        actor_user_id=current_user.id,
        reason=dto.reason,
    )
    return StandardResponseEnvelope(
        data={"id": str(mandate.id), "status": mandate.status, "revoked_at": mandate.revoked_at.isoformat() if mandate.revoked_at else None}
    )


@router.get(
    "/billing/cycles",
    response_model=StandardResponseEnvelope[list[dict[str, Any]]],
    summary="List Organization Subscription Billing Cycles",
)
async def list_billing_cycles_endpoint(
    tenant_context: Annotated[
        TenantContext, Depends(require_permission(Permission.BILLING_VIEW.value))
    ],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[list[dict[str, Any]]]:
    rows = (
        await db.execute(
            select(SubscriptionBillingCycle)
            .where(SubscriptionBillingCycle.organization_id == tenant_context.organization.id)
            .order_by(desc(SubscriptionBillingCycle.created_at))
        )
    ).scalars().all()
    return StandardResponseEnvelope(
        data=[
            {
                "id": str(c.id),
                "subscription_id": str(c.subscription_id),
                "cycle_number": c.cycle_number,
                "period_start": c.period_start.isoformat(),
                "period_end": c.period_end.isoformat(),
                "trial_window_start": c.trial_window_start.isoformat() if c.trial_window_start else None,
                "trial_window_end": c.trial_window_end.isoformat() if c.trial_window_end else None,
                "base_amount": str(c.base_amount),
                "discount_percent": str(c.discount_percent),
                "discount_amount": str(c.discount_amount),
                "tax_amount": str(c.tax_amount),
                "total_amount": str(c.total_amount),
                "currency": c.currency,
                "is_intro_discounted": c.is_intro_discounted,
                "payment_mode": c.payment_mode,
                "status": c.status,
                "paid_at": c.paid_at.isoformat() if c.paid_at else None,
            }
            for c in rows
        ]
    )


# ── Admin Billing Policy & Audit Endpoints (Zero Secret Exposure) ──────────────
@router.get(
    "/admin/billing/policy",
    response_model=StandardResponseEnvelope[dict[str, Any]],
    summary="Get Billing, Trial, Promo & Payment Policy (Admin)",
)
async def get_admin_billing_policy_endpoint(
    actor: Annotated[User, Depends(require_platform_permission(PlatformPermission.BILLING_ADMIN_READ.value))],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[dict[str, Any]]:
    policy = await get_effective_billing_policy(db)
    policy["intro_discount_percent"] = str(policy["intro_discount_percent"])
    if policy.get("intro_promo_valid_from"):
        policy["intro_promo_valid_from"] = policy["intro_promo_valid_from"].isoformat()
    if policy.get("intro_promo_valid_until"):
        policy["intro_promo_valid_until"] = policy["intro_promo_valid_until"].isoformat()
    return StandardResponseEnvelope(data=policy)


@router.put(
    "/admin/billing/policy",
    response_model=StandardResponseEnvelope[dict[str, Any]],
    summary="Update Billing, Trial, Promo & Payment Policy (Admin)",
)
async def update_admin_billing_policy_endpoint(
    dto: BillingPolicyUpdateDTO,
    actor: Annotated[User, Depends(require_platform_permission(PlatformPermission.BILLING_ADMIN_MANAGE.value))],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[dict[str, Any]]:
    row = await mandate_service.update_billing_policy_config(
        db, payload=dto.model_dump(exclude_none=True), actor_user_id=actor.id
    )
    return StandardResponseEnvelope(
        data={
            "trial_duration_days": row.trial_duration_days,
            "min_trial_subscription_months": row.min_trial_subscription_months,
            "intro_promo_enabled": row.intro_promo_enabled,
            "intro_promo_code": row.intro_promo_code,
            "intro_discount_percent": str(row.intro_discount_percent),
            "tax_rates_by_country": row.tax_rates_by_country,
            "renewal_reminder_days": row.renewal_reminder_days,
            "dunning_retry_schedule_hours": row.dunning_retry_schedule_hours,
            "grace_period_days": row.grace_period_days,
            "enabled_payment_methods": row.enabled_payment_methods,
            "emi_enabled": row.emi_enabled,
            "provider_flags": row.provider_flags,
        }
    )


@router.get(
    "/admin/billing/subscriptions",
    response_model=StandardResponseEnvelope[list[dict[str, Any]]],
    summary="List Subscriptions with Trial/Promo/Mandate Status (Admin)",
)
async def list_admin_subscriptions_endpoint(
    actor: Annotated[User, Depends(require_platform_permission(PlatformPermission.BILLING_ADMIN_READ.value))],
    db: Annotated[AsyncSession, Depends(get_db_session)],
    status_filter: str | None = Query(default=None, alias="status"),
    limit: int = Query(default=50, ge=1, le=200),
) -> StandardResponseEnvelope[list[dict[str, Any]]]:
    stmt = select(CustomerSubscription).where(CustomerSubscription.is_deleted.is_(False))
    if status_filter:
        stmt = stmt.where(CustomerSubscription.status == status_filter.upper())
    rows = (await db.execute(stmt.order_by(desc(CustomerSubscription.created_at)).limit(limit))).scalars().all()
    return StandardResponseEnvelope(
        data=[
            {
                "id": str(s.id),
                "organization_id": str(s.organization_id),
                "status": s.status,
                "billing_cycle": s.billing_cycle,
                "currency": s.currency,
                "unit_price": str(s.unit_price),
                "trial_eligible": s.trial_eligible,
                "trial_activation_status": s.trial_activation_status,
                "trial_start_at": s.trial_start_at.isoformat() if s.trial_start_at else None,
                "trial_end_at": s.trial_end_at.isoformat() if s.trial_end_at else None,
                "promo_code_applied": s.promo_code_applied,
                "first_month_discount_percent": str(s.first_month_discount_percent),
                "recurring_amount": str(s.recurring_amount),
                "renewal_mode": s.renewal_mode,
                "payment_authorization_status": s.payment_authorization_status,
                "payment_provider": s.payment_provider,
                "next_billing_at": s.next_billing_at.isoformat() if s.next_billing_at else None,
            }
            for s in rows
        ]
    )


@router.get(
    "/admin/billing/mandates",
    response_model=StandardResponseEnvelope[list[dict[str, Any]]],
    summary="List Payment Mandates Audit View (Admin, Masked)",
)
async def list_admin_mandates_endpoint(
    actor: Annotated[User, Depends(require_platform_permission(PlatformPermission.BILLING_ADMIN_READ.value))],
    db: Annotated[AsyncSession, Depends(get_db_session)],
    limit: int = Query(default=50, ge=1, le=200),
) -> StandardResponseEnvelope[list[dict[str, Any]]]:
    rows = (
        await db.execute(select(PaymentMandate).order_by(desc(PaymentMandate.created_at)).limit(limit))
    ).scalars().all()
    return StandardResponseEnvelope(
        data=[
            {
                "id": str(m.id),
                "organization_id": str(m.organization_id),
                "payment_provider": m.payment_provider,
                "method_type": m.method_type,
                "masked_instrument": m.masked_instrument,
                "authorized_max_amount": str(m.authorized_max_amount),
                "currency": m.currency,
                "frequency": m.frequency,
                "status": m.status,
                "activated_at": m.activated_at.isoformat() if m.activated_at else None,
                "revoked_at": m.revoked_at.isoformat() if m.revoked_at else None,
            }
            for m in rows
        ]
    )


@router.get(
    "/admin/billing/promo-redemptions",
    response_model=StandardResponseEnvelope[list[dict[str, Any]]],
    summary="List Promotional Discount Redemptions (Admin)",
)
async def list_admin_promo_redemptions_endpoint(
    actor: Annotated[User, Depends(require_platform_permission(PlatformPermission.BILLING_ADMIN_READ.value))],
    db: Annotated[AsyncSession, Depends(get_db_session)],
    limit: int = Query(default=50, ge=1, le=200),
) -> StandardResponseEnvelope[list[dict[str, Any]]]:
    rows = (
        await db.execute(
            select(PromotionRedemption).order_by(desc(PromotionRedemption.redeemed_at)).limit(limit)
        )
    ).scalars().all()
    return StandardResponseEnvelope(
        data=[
            {
                "id": str(r.id),
                "organization_id": str(r.organization_id),
                "promo_code": r.promo_code,
                "discount_percent": str(r.discount_percent),
                "discount_amount": str(r.discount_amount),
                "currency": r.currency,
                "redeemed_at": r.redeemed_at.isoformat(),
            }
            for r in rows
        ]
    )


class ChangePlanDTO(BaseModel):
    model_config = ConfigDict(extra="forbid")

    target_plan_code: str = Field(min_length=2, max_length=100)
    reason: str | None = Field(default=None, max_length=255)


@router.post(
    "/billing/subscriptions/change-plan",
    response_model=StandardResponseEnvelope[dict[str, Any]],
    summary="Upgrade or Downgrade Active Subscription with Exact Decimal Proration",
)
async def change_subscription_plan_endpoint(
    dto: ChangePlanDTO,
    tenant_context: Annotated[
        TenantContext, Depends(require_permission(Permission.SUBSCRIPTIONS_MANAGE.value))
    ],
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[dict[str, Any]]:
    from datetime import timedelta, timezone
    from decimal import ROUND_HALF_UP

    from app.core.exceptions import ValidationException

    sub = (
        await db.execute(
            select(CustomerSubscription)
            .where(
                CustomerSubscription.organization_id == tenant_context.organization.id,
                CustomerSubscription.is_deleted.is_(False),
            )
            .order_by(desc(CustomerSubscription.created_at))
            .limit(1)
        )
    ).scalar_one_or_none()
    if sub is None or sub.status not in {
        SubscriptionStatus.ACTIVE.value,
        SubscriptionStatus.TRIALING.value,
    }:
        raise ValidationException("An active or trialing subscription is required to change plans.")

    new_plan = (
        await db.execute(
            select(SubscriptionPlan).where(
                SubscriptionPlan.code == dto.target_plan_code,
                SubscriptionPlan.is_deleted.is_(False),
                SubscriptionPlan.is_active.is_(True),
            )
        )
    ).scalar_one_or_none()
    if new_plan is None:
        raise ResourceNotFoundException("SubscriptionPlan", dto.target_plan_code)
    if new_plan.id == sub.plan_id:
        raise ValidationException("You are already subscribed to this plan.")

    old_plan = (
        await db.execute(select(SubscriptionPlan).where(SubscriptionPlan.id == sub.plan_id))
    ).scalar_one()

    now = datetime.now(timezone.utc)
    period_start = sub.current_period_start
    period_end = sub.current_period_end
    if period_start.tzinfo is None:
        period_start = period_start.replace(tzinfo=timezone.utc)
    if period_end.tzinfo is None:
        period_end = period_end.replace(tzinfo=timezone.utc)
    total_secs = max(1, int((period_end - period_start).total_seconds()))
    rem_secs = max(0, int((period_end - now).total_seconds()))
    fraction = (Decimal(rem_secs) / Decimal(total_secs)).quantize(
        Decimal("0.0001"), rounding=ROUND_HALF_UP
    )
    price_diff = (new_plan.price - old_plan.price).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    proration_amount = (price_diff * fraction).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    is_upgrade = price_diff > Decimal("0.00")

    prev_plan_id = sub.plan_id
    sub.plan_id = new_plan.id
    sub.unit_price = new_plan.price
    sub.recurring_amount = new_plan.price
    sub.currency = new_plan.currency

    proration_invoice_id: str | None = None
    if is_upgrade and proration_amount > Decimal("0.00"):
        profile = (
            await db.execute(
                select(BillingProfile).where(
                    BillingProfile.organization_id == tenant_context.organization.id
                )
            )
        ).scalar_one_or_none()
        if profile is not None:
            inv_id = uuid.uuid4()
            inv = Invoice(
                id=inv_id,
                organization_id=tenant_context.organization.id,
                billing_profile_id=profile.id,
                subscription_id=sub.id,
                invoice_number=f"INV-PRO-{now.year}-{uuid.uuid4().hex[:10].upper()}",
                status=InvoiceStatus.OPEN.value,
                currency=new_plan.currency,
                subtotal_amount=proration_amount,
                discount_amount=Decimal("0.00"),
                tax_rate_percent=Decimal("0.00"),
                tax_amount=Decimal("0.00"),
                total_amount=proration_amount,
                due_date=now + timedelta(days=7),
                period_start=now,
                period_end=period_end,
                line_items=[
                    InvoiceLineItem(
                        id=uuid.uuid4(),
                        invoice_id=inv_id,
                        description=f"Prorated upgrade: {old_plan.name} → {new_plan.name}",
                        quantity=1,
                        unit_price=proration_amount,
                        total_price=proration_amount,
                        item_type="PRORATION",
                    )
                ],
            )
            db.add(inv)
            proration_invoice_id = str(inv.id)

    db.add(
        SubscriptionHistory(
            subscription_id=sub.id,
            previous_status=sub.status,
            new_status=sub.status,
            previous_plan_id=prev_plan_id,
            new_plan_id=new_plan.id,
            changed_by=current_user.id,
            reason=dto.reason or f"Plan {'upgrade' if is_upgrade else 'downgrade'}: {old_plan.code} → {new_plan.code}",
            payload={
                "proration_fraction": str(fraction),
                "proration_amount": str(proration_amount),
                "is_upgrade": is_upgrade,
            },
        )
    )
    await db.commit()
    return StandardResponseEnvelope(
        data={
            "subscription_id": str(sub.id),
            "previous_plan_code": old_plan.code,
            "new_plan_code": new_plan.code,
            "change_type": "UPGRADE" if is_upgrade else "DOWNGRADE",
            "proration_fraction": str(fraction),
            "proration_amount": str(proration_amount),
            "currency": new_plan.currency,
            "next_cycle_amount": str(new_plan.price),
            "proration_invoice_id": proration_invoice_id,
        }
    )


class InvoiceRefundDTO(BaseModel):
    model_config = ConfigDict(extra="forbid")

    amount: Decimal | None = Field(default=None, gt=Decimal("0"))
    reason: str = Field(default="requested_by_customer", min_length=3, max_length=255)


@router.post(
    "/billing/invoices/{invoice_id}/pay",
    response_model=StandardResponseEnvelope[dict[str, Any]],
    summary="Initiate Manual Payment Session for Open Renewal Invoice",
)
async def pay_open_invoice_endpoint(
    invoice_id: uuid.UUID,
    tenant_context: Annotated[
        TenantContext, Depends(require_permission(Permission.BILLING_MANAGE.value))
    ],
    db: Annotated[AsyncSession, Depends(get_db_session)],
    provider: str = Query(default="mock"),
) -> StandardResponseEnvelope[dict[str, Any]]:
    inv = (
        await db.execute(
            select(Invoice).where(
                Invoice.id == invoice_id,
                Invoice.organization_id == tenant_context.organization.id,
            )
        )
    ).scalar_one_or_none()
    if inv is None:
        raise ResourceNotFoundException("Invoice", str(invoice_id))
    if inv.status == InvoiceStatus.PAID.value:
        return StandardResponseEnvelope(data={"invoice_id": str(inv.id), "status": "ALREADY_PAID"})
    gateway = await resolve_payment_gateway(db, provider)
    session = await gateway.create_checkout_session(
        customer_id=str(tenant_context.organization.id),
        plan_code=inv.invoice_number,
        amount=inv.total_amount,
        currency=inv.currency,
        success_url="http://localhost:3000/billing?invoice=paid",
        cancel_url="http://localhost:3000/billing?invoice=cancelled",
        metadata={"invoice_id": str(inv.id), "subscription_id": str(inv.subscription_id or "")},
    )
    return StandardResponseEnvelope(
        data={
            "invoice_id": str(inv.id),
            "amount_due": str(inv.total_amount),
            "currency": inv.currency,
            "session_id": session.session_id,
            "checkout_url": session.checkout_url,
            "payment_state": "awaiting_provider_confirmation",
        }
    )


@router.post(
    "/admin/billing/invoices/{invoice_id}/refund",
    response_model=StandardResponseEnvelope[dict[str, Any]],
    summary="Initiate Full or Partial Refund on Paid Invoice (Admin)",
)
async def refund_invoice_endpoint(
    invoice_id: uuid.UUID,
    dto: InvoiceRefundDTO,
    actor: Annotated[
        User, Depends(require_platform_permission(PlatformPermission.BILLING_ADMIN_MANAGE.value))
    ],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[dict[str, Any]]:
    inv = (await db.execute(select(Invoice).where(Invoice.id == invoice_id))).scalar_one_or_none()
    if inv is None:
        raise ResourceNotFoundException("Invoice", str(invoice_id))
    tx = (
        await db.execute(
            select(PaymentTransaction)
            .where(
                PaymentTransaction.invoice_id == inv.id,
                PaymentTransaction.status == PaymentStatus.SUCCESS.value,
            )
            .order_by(desc(PaymentTransaction.created_at))
            .limit(1)
        )
    ).scalar_one_or_none()
    if tx is None or not tx.gateway_transaction_id:
        raise ResourceNotFoundException("PaymentTransaction", str(invoice_id))
    refund_amount = dto.amount if dto.amount is not None else tx.amount
    if refund_amount > tx.amount:
        from app.core.exceptions import ValidationException

        raise ValidationException("Refund amount cannot exceed captured transaction amount.")
    gateway = await resolve_payment_gateway(db, tx.payment_provider)
    refund_res = await gateway.initiate_refund(tx.gateway_transaction_id, refund_amount, dto.reason)
    tx.status = PaymentStatus.REFUNDED.value
    tx.metadata_payload = {
        **(tx.metadata_payload or {}),
        "refund_id": refund_res.refund_id,
        "refund_amount": str(refund_amount),
        "refund_reason": dto.reason,
        "refunded_by": str(actor.id),
    }
    inv.status = InvoiceStatus.VOID.value
    await db.commit()
    return StandardResponseEnvelope(
        data={
            "invoice_id": str(inv.id),
            "refund_id": refund_res.refund_id,
            "amount_refunded": str(refund_res.amount_refunded),
            "currency": refund_res.currency,
            "status": refund_res.status,
        }
    )


@router.get(
    "/admin/billing/payment-history",
    response_model=StandardResponseEnvelope[list[dict[str, Any]]],
    summary="List Billing Invoices History (Admin)",
)
async def list_admin_payment_history_endpoint(
    actor: Annotated[User, Depends(require_platform_permission(PlatformPermission.BILLING_ADMIN_READ.value))],
    db: Annotated[AsyncSession, Depends(get_db_session)],
    limit: int = Query(default=50, ge=1, le=200),
) -> StandardResponseEnvelope[list[dict[str, Any]]]:
    rows = (
        await db.execute(select(Invoice).order_by(desc(Invoice.created_at)).limit(limit))
    ).scalars().all()
    return StandardResponseEnvelope(
        data=[
            {
                "id": str(inv.id),
                "organization_id": str(inv.organization_id),
                "invoice_number": inv.invoice_number,
                "status": inv.status,
                "currency": inv.currency,
                "subtotal_amount": str(inv.subtotal_amount),
                "discount_amount": str(inv.discount_amount),
                "tax_amount": str(inv.tax_amount),
                "total_amount": str(inv.total_amount),
                "paid_at": inv.paid_at.isoformat() if inv.paid_at else None,
            }
            for inv in rows
        ]
    )
