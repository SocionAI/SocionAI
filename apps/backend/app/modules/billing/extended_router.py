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
from app.modules.billing.models import CustomerSubscription, Invoice, SubscriptionPlan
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
