"""
Authoritative Backend Pricing, 15-Day Trial Eligibility & 80% First-Month Promo Engine.

Enforces:
- Exact Decimal arithmetic with ROUND_HALF_UP (never trusts frontend calculations).
- 15-day trial embedded INSIDE Month 1 (Days 0-30), starting ONLY upon confirmed backend activation.
- 80% introductory discount applies to Month 1 ONLY; Month 2+ charges full normal subscription price.
- Privacy-preserving HMAC-SHA256 identity fingerprints prevent repeat trial/promo abuse.
- Trial blocked if: unverified account, duration < 1 month, prior trial/promo fingerprint, or checkout failure.
"""

from __future__ import annotations

import hashlib
import hmac
import uuid
from datetime import datetime, timedelta, timezone
from decimal import ROUND_HALF_UP, Decimal
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.modules.billing.extended_models import (
    BillingPolicyConfig,
    PromotionRedemption,
    TrialEligibilityLedger,
)
from app.modules.billing.gateways.factory import resolve_payment_gateway
from app.modules.billing.models import BillingCycle, SubscriptionPlan
from app.modules.identity.models import User


def compute_identity_fingerprint(raw_value: str, namespace: str) -> str:
    """Computes a privacy-safe salted HMAC-SHA256 fingerprint for anti-abuse uniqueness."""
    secret = get_settings().IDENTITY_FINGERPRINT_SECRET.get_secret_value().encode("utf-8")
    normalized = f"{namespace}:{raw_value.strip().lower()}".encode("utf-8")
    return hmac.new(secret, normalized, hashlib.sha256).hexdigest()


def collect_user_fingerprints(
    user: User | None, organization_id: uuid.UUID
) -> list[tuple[str, str]]:
    fps: list[tuple[str, str]] = [
        ("ORG", compute_identity_fingerprint(str(organization_id), "org"))
    ]
    if user is not None:
        if user.email:
            fps.append(("EMAIL", compute_identity_fingerprint(user.email, "email")))
        phone = getattr(user, "phone_e164", None)
        if phone:
            fps.append(("PHONE", compute_identity_fingerprint(phone, "phone")))
    return fps


async def get_effective_billing_policy(db: AsyncSession) -> dict[str, Any]:
    """Loads admin-managed billing policy config with safe defaults."""
    settings = get_settings()
    row = (
        await db.execute(
            select(BillingPolicyConfig).where(BillingPolicyConfig.policy_key == "default")
        )
    ).scalar_one_or_none()
    if row is not None:
        return {
            "trial_duration_days": int(row.trial_duration_days),
            "min_trial_subscription_months": int(row.min_trial_subscription_months),
            "intro_promo_enabled": bool(row.intro_promo_enabled),
            "intro_promo_code": str(row.intro_promo_code),
            "intro_discount_percent": Decimal(str(row.intro_discount_percent)),
            "intro_promo_valid_from": row.intro_promo_valid_from,
            "intro_promo_valid_until": row.intro_promo_valid_until,
            "tax_rates_by_country": dict(row.tax_rates_by_country or {}),
            "renewal_reminder_days": list(row.renewal_reminder_days or [7, 3, 1]),
            "dunning_retry_schedule_hours": list(
                row.dunning_retry_schedule_hours or [24, 72, 120]
            ),
            "grace_period_days": int(row.grace_period_days),
            "enabled_payment_methods": list(row.enabled_payment_methods or []),
            "emi_enabled": bool(row.emi_enabled),
            "provider_flags": dict(row.provider_flags or {}),
        }

    return {
        "trial_duration_days": int(getattr(settings, "DEFAULT_TRIAL_DAYS", 15)),
        "min_trial_subscription_months": 1,
        "intro_promo_enabled": True,
        "intro_promo_code": str(getattr(settings, "DEFAULT_INTRO_PROMO_CODE", "FIRST_MONTH_80")),
        "intro_discount_percent": Decimal(
            str(getattr(settings, "DEFAULT_INTRO_DISCOUNT_PERCENT", 80))
        ),
        "intro_promo_valid_from": None,
        "intro_promo_valid_until": None,
        "tax_rates_by_country": {"IN": 18.0, "US": 0.0, "GB": 20.0},
        "renewal_reminder_days": [7, 3, 1],
        "dunning_retry_schedule_hours": [24, 72, 120],
        "grace_period_days": 7,
        "enabled_payment_methods": [
            "CARD",
            "UPI",
            "UPI_AUTOPAY",
            "EMANDATE",
            "NETBANKING",
            "EMI",
        ],
        "emi_enabled": True,
        "provider_flags": {"mock": True, "razorpay": True, "stripe": True},
    }


def resolve_tax_rate_percent(policy: dict[str, Any], country_code: str | None, currency: str) -> Decimal:
    rates = policy.get("tax_rates_by_country") or {}
    key = (country_code or ("IN" if currency.upper() == "INR" else "US")).upper()
    raw = rates.get(key, 0.0)
    return Decimal(str(raw)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


async def evaluate_trial_and_promo_eligibility(
    db: AsyncSession,
    *,
    user: User | None,
    organization_id: uuid.UUID,
    plan: SubscriptionPlan,
    billing_cycle: str,
    duration_months: int = 1,
    require_mobile_verified: bool = True,
) -> dict[str, Any]:
    """
    Evaluates backend-authoritative eligibility for the 15-day trial and 80% first-month offer.
    Never trusts frontend flags.
    """
    policy = await get_effective_billing_policy(db)
    now = datetime.now(timezone.utc)
    reasons_trial_blocked: list[str] = []
    reasons_promo_blocked: list[str] = []

    min_months = int(policy["min_trial_subscription_months"])
    effective_months = max(0, int(duration_months))
    if billing_cycle.upper() == BillingCycle.YEARLY.value:
        effective_months = max(effective_months, 12)
    elif billing_cycle.upper() == BillingCycle.QUARTERLY.value:
        effective_months = max(effective_months, 3)

    if effective_months < min_months:
        reasons_trial_blocked.append(
            f"Subscription duration must be at least {min_months} month(s) to activate a trial."
        )

    if user is None:
        reasons_trial_blocked.append("Authenticated user is required.")
        reasons_promo_blocked.append("Authenticated user is required.")
    else:
        email_ok = bool(user.is_verified or getattr(user, "email_verified_at", None))
        mobile_ok = bool(getattr(user, "phone_verified_at", None))
        if not email_ok:
            reasons_trial_blocked.append("Email OTP verification is required before trial activation.")
        if require_mobile_verified and not mobile_ok:
            reasons_trial_blocked.append("Mobile OTP verification is required before trial activation.")
        acct_status = str(getattr(user, "account_status", None) or "ACTIVE").upper()
        if acct_status in {"APPROVAL_PENDING", "REJECTED", "SUSPENDED", "DEACTIVATED"}:
            reasons_trial_blocked.append(f"Account status ({acct_status}) is not eligible for trial.")
            reasons_promo_blocked.append(f"Account status ({acct_status}) is not eligible for promo.")

    if not plan.is_active:
        reasons_trial_blocked.append("Selected plan is not active.")
        reasons_promo_blocked.append("Selected plan is not active.")

    fps = collect_user_fingerprints(user, organization_id)
    fp_values = [fp for _, fp in fps]

    # Check prior trial claim across org / email / phone fingerprints.
    prior_trial = (
        await db.execute(
            select(TrialEligibilityLedger).where(
                TrialEligibilityLedger.identity_fingerprint.in_(fp_values)
            ).limit(1)
        )
    ).scalar_one_or_none()
    if prior_trial is not None:
        reasons_trial_blocked.append("Trial has already been claimed for this customer or account.")

    # Check intro promo validity window & single-use redemption.
    if not policy["intro_promo_enabled"]:
        reasons_promo_blocked.append("Introductory promotion is currently disabled.")
    valid_from = policy.get("intro_promo_valid_from")
    valid_until = policy.get("intro_promo_valid_until")
    if valid_from is not None:
        vf = valid_from if valid_from.tzinfo else valid_from.replace(tzinfo=timezone.utc)
        if now < vf:
            reasons_promo_blocked.append("Introductory promotion has not started yet.")
    if valid_until is not None:
        vu = valid_until if valid_until.tzinfo else valid_until.replace(tzinfo=timezone.utc)
        if now > vu:
            reasons_promo_blocked.append("Introductory promotion has expired.")

    promo_code = str(policy["intro_promo_code"])
    prior_promo = (
        await db.execute(
            select(PromotionRedemption).where(
                PromotionRedemption.promo_code == promo_code,
                (PromotionRedemption.organization_id == organization_id)
                | (PromotionRedemption.identity_fingerprint.in_(fp_values)),
            ).limit(1)
        )
    ).scalar_one_or_none()
    if prior_promo is not None:
        reasons_promo_blocked.append(
            "First-time subscriber 80% introductory offer has already been redeemed."
        )

    return {
        "trial_eligible": len(reasons_trial_blocked) == 0,
        "trial_duration_days": int(policy["trial_duration_days"]),
        "trial_block_reasons": reasons_trial_blocked,
        "promo_eligible": len(reasons_promo_blocked) == 0,
        "promo_code": promo_code if len(reasons_promo_blocked) == 0 else None,
        "promo_discount_percent": (
            Decimal(str(policy["intro_discount_percent"]))
            if len(reasons_promo_blocked) == 0
            else Decimal("0.00")
        ),
        "promo_block_reasons": reasons_promo_blocked,
        "primary_fingerprint": fps[1][1] if len(fps) > 1 else fps[0][1],
        "fingerprints": fps,
        "policy": policy,
    }


def calculate_first_and_recurring_totals(
    *,
    normal_monthly_price: Decimal,
    discount_percent: Decimal,
    tax_rate_percent: Decimal,
) -> dict[str, Decimal]:
    """
    Exact Decimal calculation:
    Example: normal=1000.00, discount=80.00%, tax=18.00%
    -> discount_amount=800.00, first_month_taxable=200.00, first_month_tax=36.00, first_month_total=236.00
    -> recurring_taxable=1000.00, recurring_tax=180.00, recurring_total=1180.00
    """
    base = Decimal(str(normal_monthly_price)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    disc_pct = max(Decimal("0.00"), min(Decimal("100.00"), Decimal(str(discount_percent))))
    tax_pct = max(Decimal("0.00"), Decimal(str(tax_rate_percent)))

    discount_amount = (base * disc_pct / Decimal("100.00")).quantize(
        Decimal("0.01"), rounding=ROUND_HALF_UP
    )
    first_taxable = max(Decimal("0.00"), base - discount_amount)
    first_tax = (first_taxable * tax_pct / Decimal("100.00")).quantize(
        Decimal("0.01"), rounding=ROUND_HALF_UP
    )
    first_total = (first_taxable + first_tax).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)

    recurring_tax = (base * tax_pct / Decimal("100.00")).quantize(
        Decimal("0.01"), rounding=ROUND_HALF_UP
    )
    recurring_total = (base + recurring_tax).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)

    return {
        "normal_monthly_price": base,
        "discount_percent": disc_pct,
        "discount_amount": discount_amount,
        "first_month_subtotal_after_discount": first_taxable,
        "tax_rate_percent": tax_pct,
        "first_month_tax_amount": first_tax,
        "first_month_payable_amount": first_total,
        "recurring_subtotal": base,
        "recurring_tax_amount": recurring_tax,
        "recurring_payable_amount": recurring_total,
    }


async def build_checkout_preview(
    db: AsyncSession,
    *,
    user: User,
    organization_id: uuid.UUID,
    plan: SubscriptionPlan,
    billing_cycle: str = "MONTHLY",
    duration_months: int = 1,
    payment_provider: str = "mock",
    country_code: str | None = None,
) -> dict[str, Any]:
    """Builds complete, transparent checkout preview before user confirms payment."""
    eligibility = await evaluate_trial_and_promo_eligibility(
        db,
        user=user,
        organization_id=organization_id,
        plan=plan,
        billing_cycle=billing_cycle,
        duration_months=duration_months,
    )
    policy = eligibility["policy"]
    tax_rate = resolve_tax_rate_percent(policy, country_code, plan.currency)
    totals = calculate_first_and_recurring_totals(
        normal_monthly_price=plan.price,
        discount_percent=eligibility["promo_discount_percent"],
        tax_rate_percent=tax_rate,
    )

    now = datetime.now(timezone.utc)
    cycle_days = 30 if billing_cycle.upper() == BillingCycle.MONTHLY.value else (
        90 if billing_cycle.upper() == BillingCycle.QUARTERLY.value else 365
    )
    projected_trial_days = eligibility["trial_duration_days"] if eligibility["trial_eligible"] else 0
    projected_trial_end = now + timedelta(days=projected_trial_days) if projected_trial_days else None
    projected_next_billing = now + timedelta(days=cycle_days)

    gateway = await resolve_payment_gateway(db, payment_provider)
    methods = await gateway.list_supported_payment_methods(
        plan.currency, totals["first_month_payable_amount"], recurring=True
    )
    enabled_set = {m.upper() for m in policy["enabled_payment_methods"]}
    methods_payload = [
        {
            "method_code": m.method_code,
            "label": m.label,
            "available": bool(m.available and (not enabled_set or m.method_code in enabled_set)),
            "supports_recurring": m.supports_recurring,
            "is_sandbox": m.is_sandbox,
            "reason": m.reason,
        }
        for m in methods
    ]

    emi_payload: list[dict[str, Any]] = []
    if policy["emi_enabled"]:
        emi_opts = await gateway.list_emi_options(
            totals["first_month_payable_amount"], plan.currency, plan.code
        )
        emi_payload = [
            {
                "plan_ref": opt.plan_ref,
                "issuer_name": opt.issuer_name,
                "tenure_months": opt.tenure_months,
                "monthly_installment_amount": str(opt.monthly_installment_amount),
                "interest_rate_percent": str(opt.interest_rate_percent),
                "total_interest_amount": str(opt.total_interest_amount),
                "processing_fee": str(opt.processing_fee),
                "tax_amount": str(opt.tax_amount),
                "total_payable_amount": str(opt.total_payable_amount),
                "currency": opt.currency,
                "is_no_cost_emi": opt.is_no_cost_emi,
                "supports_recurring": opt.supports_recurring,
                "is_sandbox": opt.is_sandbox,
            }
            for opt in emi_opts
        ]

    return {
        "plan_code": plan.code,
        "plan_name": plan.name,
        "currency": plan.currency,
        "billing_cycle": billing_cycle.upper(),
        "duration_months": duration_months,
        "original_price": str(totals["normal_monthly_price"]),
        "promo_eligible": eligibility["promo_eligible"],
        "promo_code": eligibility["promo_code"],
        "promo_discount_percent": str(totals["discount_percent"]),
        "discount_amount": str(totals["discount_amount"]),
        "promo_block_reasons": eligibility["promo_block_reasons"],
        "first_month_subtotal": str(totals["first_month_subtotal_after_discount"]),
        "tax_rate_percent": str(totals["tax_rate_percent"]),
        "tax_amount": str(totals["first_month_tax_amount"]),
        "first_month_payable_amount": str(totals["first_month_payable_amount"]),
        "subsequent_monthly_price": str(totals["recurring_subtotal"]),
        "subsequent_tax_amount": str(totals["recurring_tax_amount"]),
        "recurring_payment_amount": str(totals["recurring_payable_amount"]),
        "trial_eligible": eligibility["trial_eligible"],
        "trial_duration_days": projected_trial_days,
        "trial_block_reasons": eligibility["trial_block_reasons"],
        "trial_rule_summary": (
            f"The {projected_trial_days}-day trial is part of the first subscribed billing period "
            "(Days 0–15 inside Month 1) and activates only after confirmed payment/mandate authorization."
            if projected_trial_days
            else "No trial applies to this checkout."
        ),
        "projected_trial_start_at": now.isoformat() if projected_trial_days else None,
        "projected_trial_end_at": projected_trial_end.isoformat() if projected_trial_end else None,
        "next_billing_date": projected_next_billing.isoformat(),
        "renewal_terms": (
            f"First month payable: {plan.currency} {totals['first_month_payable_amount']} "
            f"({totals['discount_percent']}% intro discount applies to Month 1 only). "
            f"From Month 2 onward: {plan.currency} {totals['recurring_payable_amount']} per cycle "
            "via your authorized mandate or manual renewal invoice. Cancel anytime before renewal."
        ),
        "payment_methods": methods_payload,
        "emi_options": emi_payload,
    }
