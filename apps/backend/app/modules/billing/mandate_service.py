"""
Compliant Payment Mandate, Checkout Staging, Verified Trial/Subscription Activation,
Full-Price Renewal, Dunning Retry & Admin Billing Policy Service.

Strict Security & Integrity Invariants:
- Checkout initiation NEVER activates a 15-day trial or marks a mandate ACTIVE.
- Only cryptographically verified provider webhooks may activate trials/mandates/cycles.
- Out-of-order webhook events cannot regress terminal or newer mandate states.
- Cycle #2+ renewals ALWAYS charge 100% full normal price + tax (0% introductory discount).
- Mandate debits NEVER exceed authorized_max_amount.
- Zero raw secrets or full card/bank numbers stored or returned.
"""

from __future__ import annotations

import hashlib
import uuid
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from typing import Any

from fastapi import status
from sqlalchemy import desc, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import (
    BasePlatformException,
    ResourceNotFoundException,
    ValidationException,
)
from app.modules.billing.extended_models import (
    BillingCycleStatus,
    BillingPolicyConfig,
    InstallmentPlanStatus,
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
from app.modules.billing.gateways.factory import resolve_payment_gateway
from app.modules.billing.gateways.mock import SandboxMockPaymentGatewayAdapter
from app.modules.billing.models import (
    BillingCycle,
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
    calculate_first_and_recurring_totals,
    evaluate_trial_and_promo_eligibility,
    get_effective_billing_policy,
    resolve_tax_rate_percent,
)
from app.modules.identity.models import User
from app.modules.identity.verification_models import UserConsent


def _as_utc(dt: datetime | None) -> datetime | None:
    if dt is None:
        return None
    return dt if dt.tzinfo is not None else dt.replace(tzinfo=timezone.utc)


def _hash_consent_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def _cycle_days(billing_cycle: str) -> int:
    bc = billing_cycle.upper()
    if bc == BillingCycle.YEARLY.value:
        return 365
    if bc == BillingCycle.QUARTERLY.value:
        return 90
    return 30


_MANDATE_TERMINAL = {MandateStatus.REVOKED.value, MandateStatus.CANCELLED.value, MandateStatus.EXPIRED.value}


async def initiate_compliant_checkout(
    db: AsyncSession,
    *,
    user: User,
    organization_id: uuid.UUID,
    plan_code: str,
    billing_cycle: str = "MONTHLY",
    duration_months: int = 1,
    payment_provider: str = "mock",
    renewal_mode: str = "MANUAL",
    mandate_method_type: str | None = None,
    mandate_consent_accepted: bool = False,
    emi_plan_ref: str | None = None,
    country_code: str | None = None,
    success_url: str = "https://app.socionai.example.com/billing?checkout=success",
    cancel_url: str = "https://app.socionai.example.com/billing?checkout=cancel",
    client_ip: str | None = None,
    user_agent: str | None = None,
) -> dict[str, Any]:
    """
    Stages a checkout session, Cycle #1 record, optional PENDING mandate (with consent),
    and optional EMI plan — NEVER activates trial or mandate before verified webhook callback.
    """
    plan = (
        await db.execute(
            select(SubscriptionPlan).where(
                SubscriptionPlan.code == plan_code,
                SubscriptionPlan.is_deleted.is_(False),
                SubscriptionPlan.is_active.is_(True),
            )
        )
    ).scalar_one_or_none()
    if plan is None:
        raise ResourceNotFoundException("SubscriptionPlan", plan_code)

    norm_mode = renewal_mode.upper()
    if norm_mode not in {RenewalMode.AUTO_MANDATE.value, RenewalMode.MANUAL.value}:
        raise ValidationException("renewal_mode must be AUTO_MANDATE or MANUAL.")

    if norm_mode == RenewalMode.AUTO_MANDATE.value:
        if not mandate_consent_accepted:
            raise ValidationException(
                "Explicit recurring payment consent is required to authorize automatic renewals."
            )
        if not mandate_method_type or mandate_method_type.upper() not in {
            "CARD",
            "UPI_AUTOPAY",
            "EMANDATE",
        }:
            raise ValidationException(
                "Select a supported recurring mandate method: CARD, UPI_AUTOPAY, or EMANDATE."
            )

    preview = await build_checkout_preview(
        db,
        user=user,
        organization_id=organization_id,
        plan=plan,
        billing_cycle=billing_cycle,
        duration_months=duration_months,
        payment_provider=payment_provider,
        country_code=country_code,
    )
    eligibility = await evaluate_trial_and_promo_eligibility(
        db,
        user=user,
        organization_id=organization_id,
        plan=plan,
        billing_cycle=billing_cycle,
        duration_months=duration_months,
    )
    gateway = await resolve_payment_gateway(db, payment_provider)
    is_sandbox = isinstance(gateway, SandboxMockPaymentGatewayAdapter)
    resolved_provider = "mock" if is_sandbox else payment_provider.lower()

    # Validate EMI selection strictly against provider-confirmed list.
    chosen_emi: dict[str, Any] | None = None
    if emi_plan_ref:
        chosen_emi = next(
            (e for e in preview["emi_options"] if e["plan_ref"] == emi_plan_ref), None
        )
        if chosen_emi is None:
            raise ValidationException(
                "Selected EMI option is not supported or eligible for this plan and provider."
            )
        if norm_mode == RenewalMode.AUTO_MANDATE.value and not chosen_emi["supports_recurring"]:
            raise ValidationException(
                "Automatic recurring subscription payments cannot be attached to an EMI plan that does not support recurring billing."
            )

    # Ensure billing profile exists.
    profile = (
        await db.execute(
            select(BillingProfile).where(
                BillingProfile.organization_id == organization_id,
                BillingProfile.is_deleted.is_(False),
            )
        )
    ).scalar_one_or_none()
    if profile is None:
        profile = BillingProfile(
            id=uuid.uuid4(),
            organization_id=organization_id,
            legal_name=user.full_name or "Customer Organization",
            billing_email=user.email,
            currency=plan.currency,
            default_payment_provider=resolved_provider,
        )
        db.add(profile)
        await db.flush()

    now = datetime.now(timezone.utc)
    period_end = now + timedelta(days=_cycle_days(billing_cycle))
    first_total = Decimal(preview["first_month_payable_amount"])
    recurring_total = Decimal(preview["recurring_payment_amount"])
    discount_pct = Decimal(preview["promo_discount_percent"])
    discount_amt = Decimal(preview["discount_amount"])
    tax_rate = Decimal(preview["tax_rate_percent"])
    tax_amt = Decimal(preview["tax_amount"])

    # Stage subscription strictly in PENDING_ACTIVATION (never TRIALING on checkout init!).
    sub = CustomerSubscription(
        id=uuid.uuid4(),
        organization_id=organization_id,
        plan_id=plan.id,
        status=SubscriptionStatus.PENDING_ACTIVATION.value,
        billing_cycle=billing_cycle.upper(),
        currency=plan.currency,
        unit_price=plan.price,
        duration_months=max(1, int(duration_months)),
        trial_start_at=None,
        trial_end_at=None,
        trial_eligible=bool(eligibility["trial_eligible"]),
        trial_activation_status=(
            TrialActivationStatus.NOT_STARTED.value
            if eligibility["trial_eligible"]
            else TrialActivationStatus.INELIGIBLE.value
        ),
        promo_eligible=bool(eligibility["promo_eligible"]),
        promo_code_applied=eligibility["promo_code"],
        first_month_discount_percent=discount_pct,
        first_month_discount_amount=discount_amt,
        recurring_amount=recurring_total,
        current_period_start=now,
        current_period_end=period_end,
        next_billing_at=period_end,
        renewal_mode=norm_mode,
        payment_authorization_status="PENDING" if norm_mode == RenewalMode.AUTO_MANDATE.value else "NONE",
        payment_provider=resolved_provider,
        metadata_payload={
            "staged_by_user_id": str(user.id),
            "primary_fingerprint": eligibility["primary_fingerprint"],
            "country_code": country_code,
            "trial_duration_days": int(eligibility["trial_duration_days"]),
            "tax_rate_percent": str(tax_rate),
            "renewal_terms": preview["renewal_terms"],
        },
    )
    db.add(sub)
    await db.flush()

    # Create Cycle #1 invoice (OPEN, unpaid until verified webhook).
    inv_id = uuid.uuid4()
    invoice = Invoice(
        id=inv_id,
        organization_id=organization_id,
        billing_profile_id=profile.id,
        subscription_id=sub.id,
        invoice_number=f"INV-{now.year}-{uuid.uuid4().hex[:12].upper()}",
        status=InvoiceStatus.OPEN.value,
        currency=plan.currency,
        subtotal_amount=plan.price,
        discount_amount=discount_amt,
        tax_rate_percent=tax_rate,
        tax_amount=tax_amt,
        total_amount=first_total,
        due_date=now + timedelta(days=7),
        period_start=now,
        period_end=period_end,
        line_items=[
            InvoiceLineItem(
                id=uuid.uuid4(),
                invoice_id=inv_id,
                description=f"{plan.name} — Month 1"
                + (
                    f" ({discount_pct}% Intro Offer: {eligibility['promo_code']})"
                    if discount_pct > Decimal("0.00")
                    else ""
                ),
                quantity=1,
                unit_price=plan.price,
                total_price=plan.price,
                item_type="SUBSCRIPTION",
            )
        ],
    )
    db.add(invoice)
    await db.flush()

    # Create Cycle #1 billing cycle row (unique per (subscription_id, cycle_number)).
    cycle = SubscriptionBillingCycle(
        id=uuid.uuid4(),
        organization_id=organization_id,
        subscription_id=sub.id,
        cycle_number=1,
        period_start=now,
        period_end=period_end,
        base_amount=plan.price,
        discount_percent=discount_pct,
        discount_amount=discount_amt,
        tax_rate_percent=tax_rate,
        tax_amount=tax_amt,
        total_amount=first_total,
        currency=plan.currency,
        is_intro_discounted=discount_pct > Decimal("0.00"),
        payment_mode="EMI" if chosen_emi else norm_mode,
        status=BillingCycleStatus.INVOICED.value,
        invoice_id=invoice.id,
        idempotency_key=f"sub-{sub.id}-cycle-1",
    )
    db.add(cycle)

    # Create provider checkout session.
    checkout_res = await gateway.create_checkout_session(
        customer_id=profile.gateway_customer_id or str(profile.id),
        plan_code=plan.code,
        amount=first_total,
        currency=plan.currency,
        success_url=success_url,
        cancel_url=cancel_url,
        metadata={
            "subscription_id": str(sub.id),
            "invoice_id": str(invoice.id),
            "organization_id": str(organization_id),
        },
    )
    sub.gateway_subscription_id = checkout_res.session_id

    # Create PENDING mandate + consent audit if AUTO_MANDATE.
    mandate_info: dict[str, Any] | None = None
    if norm_mode == RenewalMode.AUTO_MANDATE.value and mandate_method_type:
        consent_text = (
            f"I authorize SocionAI to collect up to {plan.currency} {recurring_total} "
            f"{billing_cycle.upper()} starting {period_end.date().isoformat()} via "
            f"{mandate_method_type.upper()}. First month ({plan.currency} {first_total}) "
            f"includes {discount_pct}% introductory discount."
        )
        mnd_res = await gateway.create_mandate_session(
            customer_id=profile.gateway_customer_id or str(profile.id),
            method_type=mandate_method_type.upper(),
            max_amount=recurring_total,
            currency=plan.currency,
            frequency=billing_cycle.upper(),
            success_url=success_url,
            cancel_url=cancel_url,
            metadata={"subscription_id": str(sub.id), "organization_id": str(organization_id)},
        )
        mandate = PaymentMandate(
            id=uuid.uuid4(),
            organization_id=organization_id,
            subscription_id=sub.id,
            billing_profile_id=profile.id,
            user_id=user.id,
            payment_provider=resolved_provider,
            method_type=mandate_method_type.upper(),
            provider_mandate_ref=mnd_res.provider_mandate_ref,
            provider_customer_ref=profile.gateway_customer_id,
            authorized_max_amount=recurring_total,
            currency=plan.currency,
            frequency=billing_cycle.upper(),
            start_date=period_end,
            next_debit_date=period_end,
            consent_accepted_at=now,
            consent_version="2026-12-01",
            consent_ip=client_ip,
            consent_text_hash=_hash_consent_text(consent_text),
            status=MandateStatus.PENDING.value,
            metadata_payload={"is_sandbox": is_sandbox},
        )
        db.add(mandate)
        await db.flush()
        cycle.mandate_id = mandate.id
        sub.active_mandate_id = mandate.id

        db.add(
            PaymentMandateEvent(
                id=uuid.uuid4(),
                mandate_id=mandate.id,
                organization_id=organization_id,
                event_type="MANDATE_STAGED",
                previous_status=None,
                new_status=MandateStatus.PENDING.value,
                actor_user_id=user.id,
                payload_sanitized={
                    "method_type": mandate.method_type,
                    "authorized_max_amount": str(recurring_total),
                    "currency": plan.currency,
                },
                occurred_at=now,
            )
        )
        db.add(
            UserConsent(
                id=uuid.uuid4(),
                user_id=user.id,
                organization_id=organization_id,
                consent_type="RECURRING_MANDATE",
                document_version="2026-12-01",
                accepted=True,
                accepted_at=now,
                ip_address=client_ip,
                user_agent=(user_agent or "")[:512] or None,
                metadata_json={"mandate_id": str(mandate.id), "consent_hash": mandate.consent_text_hash},
            )
        )
        mandate_info = {
            "mandate_id": str(mandate.id),
            "provider_mandate_ref": mandate.provider_mandate_ref,
            "method_type": mandate.method_type,
            "status": mandate.status,
            "auth_url": mnd_res.auth_url,
            "authorized_max_amount": str(recurring_total),
        }

    # Record pending EMI installment arrangement when chosen.
    emi_info: dict[str, Any] | None = None
    if chosen_emi is not None:
        emi_row = PaymentInstallmentPlan(
            id=uuid.uuid4(),
            organization_id=organization_id,
            invoice_id=invoice.id,
            provider=resolved_provider,
            plan_ref=chosen_emi["plan_ref"],
            issuer_name=chosen_emi["issuer_name"],
            tenure_months=int(chosen_emi["tenure_months"]),
            monthly_installment_amount=Decimal(chosen_emi["monthly_installment_amount"]),
            interest_rate_percent=Decimal(chosen_emi["interest_rate_percent"]),
            total_interest_amount=Decimal(chosen_emi["total_interest_amount"]),
            processing_fee=Decimal(chosen_emi["processing_fee"]),
            tax_amount=Decimal(chosen_emi["tax_amount"]),
            total_payable_amount=Decimal(chosen_emi["total_payable_amount"]),
            currency=chosen_emi["currency"],
            is_no_cost_emi=bool(chosen_emi["is_no_cost_emi"]),
            supports_recurring=bool(chosen_emi["supports_recurring"]),
            status=InstallmentPlanStatus.PENDING.value,
            provider_metadata={"is_sandbox": bool(chosen_emi.get("is_sandbox"))},
        )
        db.add(emi_row)
        emi_info = {
            "installment_plan_id": str(emi_row.id),
            "plan_ref": emi_row.plan_ref,
            "status": emi_row.status,
            "tenure_months": emi_row.tenure_months,
            "total_payable_amount": str(emi_row.total_payable_amount),
            "is_no_cost_emi": emi_row.is_no_cost_emi,
            "supports_recurring": emi_row.supports_recurring,
        }

    db.add(
        SubscriptionHistory(
            subscription_id=sub.id,
            previous_status="NONE",
            new_status=SubscriptionStatus.PENDING_ACTIVATION.value,
            new_plan_id=plan.id,
            changed_by=user.id,
            reason="Checkout staged; awaiting verified payment/mandate webhook",
        )
    )
    await db.commit()

    return {
        "subscription_id": str(sub.id),
        "invoice_id": str(invoice.id),
        "invoice_number": invoice.invoice_number,
        "status": sub.status,
        "trial_activation_status": sub.trial_activation_status,
        "session_id": checkout_res.session_id,
        "checkout_url": checkout_res.checkout_url,
        "payment_provider": resolved_provider,
        "is_sandbox": is_sandbox,
        "preview": preview,
        "mandate": mandate_info,
        "emi": emi_info,
    }


async def apply_mandate_webhook_event(
    db: AsyncSession,
    *,
    provider: str,
    provider_mandate_ref: str,
    new_status: str,
    provider_event_id: str,
    event_created_at: datetime | None = None,
    raw_payload: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Updates mandate status from trusted webhook with out-of-order & terminal-state protection."""
    mandate = (
        await db.execute(
            select(PaymentMandate).where(
                PaymentMandate.payment_provider == provider,
                PaymentMandate.provider_mandate_ref == provider_mandate_ref,
            )
        )
    ).scalar_one_or_none()
    if mandate is None:
        return {"updated": False, "reason": "mandate_not_found"}

    ev_ts = _as_utc(event_created_at) or datetime.now(timezone.utc)
    last_ts = _as_utc(mandate.last_event_at)
    if last_ts is not None and ev_ts < last_ts:
        return {"updated": False, "reason": "out_of_order_ignored"}

    norm_new = new_status.upper()
    prev = mandate.status
    # Never resurrect a revoked/cancelled/expired mandate via stale webhook.
    if prev in _MANDATE_TERMINAL and norm_new != prev:
        return {"updated": False, "reason": "terminal_state_protected"}

    mandate.status = norm_new
    mandate.last_event_at = ev_ts
    if norm_new == MandateStatus.ACTIVE.value and mandate.activated_at is None:
        mandate.activated_at = ev_ts
    elif norm_new == MandateStatus.REVOKED.value:
        mandate.revoked_at = ev_ts
    elif norm_new == MandateStatus.FAILED.value:
        mandate.failure_reason = str((raw_payload or {}).get("reason") or "Mandate authorization failed")

    # Sync subscription payment_authorization_status.
    if mandate.subscription_id is not None:
        sub = (
            await db.execute(
                select(CustomerSubscription).where(
                    CustomerSubscription.id == mandate.subscription_id
                )
            )
        ).scalar_one_or_none()
        if sub is not None:
            sub.payment_authorization_status = norm_new
            if norm_new == MandateStatus.ACTIVE.value:
                sub.active_mandate_id = mandate.id

    db.add(
        PaymentMandateEvent(
            id=uuid.uuid4(),
            mandate_id=mandate.id,
            organization_id=mandate.organization_id,
            event_type=f"WEBHOOK_{norm_new}",
            previous_status=prev,
            new_status=norm_new,
            provider_event_id=provider_event_id,
            payload_sanitized={"status": norm_new},
            occurred_at=ev_ts,
        )
    )
    await db.flush()
    return {"updated": True, "mandate_id": str(mandate.id), "status": norm_new}


async def activate_subscription_from_verified_payment(
    db: AsyncSession,
    *,
    subscription: CustomerSubscription,
    confirmed_at: datetime | None = None,
    invoice_ref: str | None = None,
    amount_paid: Decimal | None = None,
) -> CustomerSubscription:
    """
    Authoritatively activates a PENDING_ACTIVATION subscription after verified payment webhook.
    Enforces all 7 trial rules and records TrialEligibilityLedger & PromotionRedemption once.
    """
    now = _as_utc(confirmed_at) or datetime.now(timezone.utc)
    if subscription.status in {SubscriptionStatus.TRIALING.value, SubscriptionStatus.ACTIVE.value}:
        return subscription

    meta = dict(subscription.metadata_payload or {})
    user_id_raw = meta.get("staged_by_user_id")
    user: User | None = None
    if user_id_raw:
        try:
            user = (
                await db.execute(select(User).where(User.id == uuid.UUID(str(user_id_raw))))
            ).scalar_one_or_none()
        except ValueError:
            user = None

    plan = (
        await db.execute(select(SubscriptionPlan).where(SubscriptionPlan.id == subscription.plan_id))
    ).scalar_one()

    eligibility = await evaluate_trial_and_promo_eligibility(
        db,
        user=user,
        organization_id=subscription.organization_id,
        plan=plan,
        billing_cycle=subscription.billing_cycle,
        duration_months=subscription.duration_months,
    )

    # Check mandate requirement when renewal_mode == AUTO_MANDATE.
    mandate_ok = True
    if subscription.renewal_mode == RenewalMode.AUTO_MANDATE.value:
        if subscription.active_mandate_id is None:
            mandate_ok = False
        else:
            mnd = (
                await db.execute(
                    select(PaymentMandate).where(PaymentMandate.id == subscription.active_mandate_id)
                )
            ).scalar_one_or_none()
            mandate_ok = mnd is not None and mnd.status == MandateStatus.ACTIVE.value

    period_days = _cycle_days(subscription.billing_cycle)
    period_end = now + timedelta(days=period_days)

    prev_status = subscription.status
    subscription.activated_at = now
    subscription.current_period_start = now
    subscription.current_period_end = period_end
    subscription.next_billing_at = period_end

    # Mark Cycle #1 invoice & cycle PAID (never double-charge).
    cycle_1 = (
        await db.execute(
            select(SubscriptionBillingCycle).where(
                SubscriptionBillingCycle.subscription_id == subscription.id,
                SubscriptionBillingCycle.cycle_number == 1,
            )
        )
    ).scalar_one_or_none()
    if cycle_1 is not None:
        cycle_1.status = BillingCycleStatus.PAID.value
        cycle_1.paid_at = now
        cycle_1.period_start = now
        cycle_1.period_end = period_end
        if cycle_1.invoice_id:
            inv = (
                await db.execute(select(Invoice).where(Invoice.id == cycle_1.invoice_id))
            ).scalar_one_or_none()
            if inv is not None and inv.status != InvoiceStatus.PAID.value:
                inv.status = InvoiceStatus.PAID.value
                inv.paid_at = now
                db.add(
                    PaymentTransaction(
                        id=uuid.uuid4(),
                        invoice_id=inv.id,
                        organization_id=subscription.organization_id,
                        payment_provider=subscription.payment_provider,
                        gateway_transaction_id=invoice_ref or f"wh_{uuid.uuid4().hex[:12]}",
                        amount=amount_paid if amount_paid is not None and amount_paid > 0 else inv.total_amount,
                        currency=inv.currency,
                        status=PaymentStatus.SUCCESS.value,
                        metadata_payload={"cycle_number": 1},
                    )
                )

    trial_days = int(eligibility["trial_duration_days"])
    if eligibility["trial_eligible"] and mandate_ok:
        trial_end = now + timedelta(days=trial_days)
        subscription.status = SubscriptionStatus.TRIALING.value
        subscription.trial_start_at = now
        subscription.trial_end_at = trial_end
        subscription.trial_activation_status = TrialActivationStatus.ACTIVE.value
        if cycle_1 is not None:
            cycle_1.trial_window_start = now
            cycle_1.trial_window_end = trial_end
        for fp_type, fp_val in eligibility["fingerprints"]:
            exists = (
                await db.execute(
                    select(TrialEligibilityLedger).where(
                        TrialEligibilityLedger.identity_fingerprint == fp_val,
                        TrialEligibilityLedger.fingerprint_type == fp_type,
                    )
                )
            ).scalar_one_or_none()
            if exists is None:
                db.add(
                    TrialEligibilityLedger(
                        id=uuid.uuid4(),
                        organization_id=subscription.organization_id,
                        user_id=user.id if user else None,
                        subscription_id=subscription.id,
                        identity_fingerprint=fp_val,
                        fingerprint_type=fp_type,
                        trial_started_at=now,
                        trial_ended_at=trial_end,
                        status="CONSUMED",
                    )
                )
    else:
        subscription.status = SubscriptionStatus.ACTIVE.value
        subscription.trial_activation_status = (
            TrialActivationStatus.BLOCKED.value
            if eligibility["trial_eligible"] and not mandate_ok
            else TrialActivationStatus.INELIGIBLE.value
        )

    # Record single-use introductory promo redemption once confirmed.
    if subscription.promo_code_applied and subscription.first_month_discount_amount > Decimal("0.00"):
        existing_red = (
            await db.execute(
                select(PromotionRedemption).where(
                    PromotionRedemption.promo_code == subscription.promo_code_applied,
                    PromotionRedemption.organization_id == subscription.organization_id,
                )
            )
        ).scalar_one_or_none()
        if existing_red is None:
            db.add(
                PromotionRedemption(
                    id=uuid.uuid4(),
                    organization_id=subscription.organization_id,
                    user_id=user.id if user else None,
                    promo_code=subscription.promo_code_applied,
                    subscription_id=subscription.id,
                    invoice_id=cycle_1.invoice_id if cycle_1 else None,
                    identity_fingerprint=str(meta.get("primary_fingerprint") or eligibility["primary_fingerprint"]),
                    discount_percent=subscription.first_month_discount_percent,
                    discount_amount=subscription.first_month_discount_amount,
                    currency=subscription.currency,
                    redeemed_at=now,
                )
            )

    db.add(
        SubscriptionHistory(
            subscription_id=subscription.id,
            previous_status=prev_status,
            new_status=subscription.status,
            previous_plan_id=subscription.plan_id,
            new_plan_id=subscription.plan_id,
            reason=f"Verified payment activation (trial={subscription.trial_activation_status})",
        )
    )
    await db.flush()
    return subscription


async def process_due_subscription_renewal(
    db: AsyncSession, *, subscription: CustomerSubscription, now: datetime | None = None
) -> dict[str, Any]:
    """
    Generates Cycle #N (N >= 2) strictly at 100% FULL normal price + tax (0% intro discount).
    Charges active mandate within authorized_max_amount, or issues open invoice for MANUAL renewal.
    """
    ts = _as_utc(now) or datetime.now(timezone.utc)
    if subscription.cancel_at_period_end:
        subscription.status = SubscriptionStatus.EXPIRED.value
        await db.flush()
        return {"action": "expired_after_cancel", "subscription_id": str(subscription.id)}

    max_cycle_num = int(
        (
            await db.execute(
                select(func.coalesce(func.max(SubscriptionBillingCycle.cycle_number), 0)).where(
                    SubscriptionBillingCycle.subscription_id == subscription.id
                )
            )
        ).scalar()
        or 0
    )
    next_num = max(2, max_cycle_num + 1)

    plan = (
        await db.execute(select(SubscriptionPlan).where(SubscriptionPlan.id == subscription.plan_id))
    ).scalar_one()
    policy = await get_effective_billing_policy(db)
    country = (subscription.metadata_payload or {}).get("country_code")
    tax_rate = resolve_tax_rate_percent(policy, country, plan.currency)
    # ZERO intro discount for Cycle >= 2!
    totals = calculate_first_and_recurring_totals(
        normal_monthly_price=plan.price,
        discount_percent=Decimal("0.00"),
        tax_rate_percent=tax_rate,
    )
    full_total = totals["recurring_payable_amount"]

    period_start = _as_utc(subscription.current_period_end) or ts
    period_end = period_start + timedelta(days=_cycle_days(subscription.billing_cycle))

    profile = (
        await db.execute(
            select(BillingProfile).where(BillingProfile.organization_id == subscription.organization_id)
        )
    ).scalar_one()

    inv_id = uuid.uuid4()
    invoice = Invoice(
        id=inv_id,
        organization_id=subscription.organization_id,
        billing_profile_id=profile.id,
        subscription_id=subscription.id,
        invoice_number=f"INV-{ts.year}-{uuid.uuid4().hex[:12].upper()}",
        status=InvoiceStatus.OPEN.value,
        currency=plan.currency,
        subtotal_amount=plan.price,
        discount_amount=Decimal("0.00"),
        tax_rate_percent=tax_rate,
        tax_amount=totals["recurring_tax_amount"],
        total_amount=full_total,
        due_date=ts + timedelta(days=7),
        period_start=period_start,
        period_end=period_end,
        line_items=[
            InvoiceLineItem(
                id=uuid.uuid4(),
                invoice_id=inv_id,
                description=f"{plan.name} — Renewal Cycle {next_num} (Full Price)",
                quantity=1,
                unit_price=plan.price,
                total_price=plan.price,
                item_type="SUBSCRIPTION_RENEWAL",
            )
        ],
    )
    db.add(invoice)
    await db.flush()

    idem_key = f"sub-{subscription.id}-cycle-{next_num}"
    cycle = SubscriptionBillingCycle(
        id=uuid.uuid4(),
        organization_id=subscription.organization_id,
        subscription_id=subscription.id,
        cycle_number=next_num,
        period_start=period_start,
        period_end=period_end,
        base_amount=plan.price,
        discount_percent=Decimal("0.00"),
        discount_amount=Decimal("0.00"),
        tax_rate_percent=tax_rate,
        tax_amount=totals["recurring_tax_amount"],
        total_amount=full_total,
        currency=plan.currency,
        is_intro_discounted=False,
        payment_mode=subscription.renewal_mode,
        status=BillingCycleStatus.INVOICED.value,
        invoice_id=invoice.id,
        idempotency_key=idem_key,
    )
    db.add(cycle)
    await db.flush()

    if subscription.renewal_mode == RenewalMode.AUTO_MANDATE.value and subscription.active_mandate_id:
        mandate = (
            await db.execute(
                select(PaymentMandate).where(PaymentMandate.id == subscription.active_mandate_id)
            )
        ).scalar_one_or_none()
        if mandate is not None and mandate.status == MandateStatus.ACTIVE.value:
            # Never exceed authorized mandate amount!
            if full_total > mandate.authorized_max_amount:
                cycle.status = BillingCycleStatus.FAILED.value
                subscription.status = SubscriptionStatus.PAST_DUE.value
                subscription.grace_period_end_at = ts + timedelta(days=int(policy["grace_period_days"]))
                db.add(
                    PaymentMandateEvent(
                        id=uuid.uuid4(),
                        mandate_id=mandate.id,
                        organization_id=mandate.organization_id,
                        event_type="DEBIT_BLOCKED_LIMIT_EXCEEDED",
                        previous_status=mandate.status,
                        new_status=mandate.status,
                        payload_sanitized={"attempted": str(full_total), "limit": str(mandate.authorized_max_amount)},
                        occurred_at=ts,
                    )
                )
                await db.commit()
                return {"action": "blocked_mandate_limit", "cycle_number": next_num, "amount": str(full_total)}

            gateway = await resolve_payment_gateway(db, mandate.payment_provider)
            charge_res = await gateway.charge_recurring_mandate(
                provider_mandate_ref=mandate.provider_mandate_ref or "",
                amount=full_total,
                currency=plan.currency,
                idempotency_key=idem_key,
                description=f"SocionAI {plan.name} Cycle {next_num}",
            )
            tx = PaymentTransaction(
                id=uuid.uuid4(),
                invoice_id=invoice.id,
                organization_id=subscription.organization_id,
                payment_provider=mandate.payment_provider,
                gateway_transaction_id=charge_res.transaction_id,
                amount=full_total,
                currency=plan.currency,
                status=PaymentStatus.SUCCESS.value if charge_res.status == "SUCCESS" else PaymentStatus.FAILED.value,
                failure_reason=charge_res.failure_reason,
                metadata_payload={"cycle_number": next_num, "mandate_id": str(mandate.id)},
            )
            db.add(tx)
            await db.flush()
            cycle.payment_transaction_id = tx.id
            cycle.mandate_id = mandate.id

            if charge_res.status == "SUCCESS":
                invoice.status = InvoiceStatus.PAID.value
                invoice.paid_at = ts
                cycle.status = BillingCycleStatus.PAID.value
                cycle.paid_at = ts
                subscription.status = SubscriptionStatus.ACTIVE.value
                subscription.current_period_start = period_start
                subscription.current_period_end = period_end
                subscription.next_billing_at = period_end
                subscription.grace_period_end_at = None
                mandate.next_debit_date = period_end
                await db.commit()
                return {"action": "auto_renewed", "cycle_number": next_num, "amount": str(full_total)}
            else:
                cycle.status = BillingCycleStatus.PAST_DUE.value
                subscription.status = SubscriptionStatus.PAST_DUE.value
                subscription.grace_period_end_at = ts + timedelta(days=int(policy["grace_period_days"]))
                retry_hours = list(policy.get("dunning_retry_schedule_hours") or [24, 72, 120])
                for idx, hours in enumerate(retry_hours, start=1):
                    db.add(
                        PaymentRetryAttempt(
                            id=uuid.uuid4(),
                            organization_id=subscription.organization_id,
                            subscription_id=subscription.id,
                            cycle_id=cycle.id,
                            attempt_number=idx,
                            scheduled_at=ts + timedelta(hours=int(hours)),
                            status="SCHEDULED",
                        )
                    )
                await db.commit()
                return {"action": "renewal_failed_dunning_started", "cycle_number": next_num}

    # Manual renewal path: open invoice created, NO silent automatic debit.
    subscription.status = SubscriptionStatus.PAST_DUE.value
    subscription.grace_period_end_at = ts + timedelta(days=int(policy["grace_period_days"]))
    await db.commit()
    return {"action": "manual_invoice_issued", "cycle_number": next_num, "invoice_id": str(invoice.id), "amount": str(full_total)}


async def revoke_customer_mandate(
    db: AsyncSession,
    *,
    organization_id: uuid.UUID,
    mandate_id: uuid.UUID,
    actor_user_id: uuid.UUID,
    reason: str | None = None,
) -> PaymentMandate:
    mandate = (
        await db.execute(
            select(PaymentMandate).where(
                PaymentMandate.id == mandate_id,
                PaymentMandate.organization_id == organization_id,
            )
        )
    ).scalar_one_or_none()
    if mandate is None:
        raise ResourceNotFoundException("PaymentMandate", str(mandate_id))
    if mandate.status == MandateStatus.REVOKED.value:
        return mandate

    if mandate.provider_mandate_ref:
        gateway = await resolve_payment_gateway(db, mandate.payment_provider)
        try:
            await gateway.revoke_mandate(mandate.provider_mandate_ref)
        except NotImplementedError:
            pass

    now = datetime.now(timezone.utc)
    prev = mandate.status
    mandate.status = MandateStatus.REVOKED.value
    mandate.revoked_at = now
    mandate.revocation_reason = reason or "Revoked by customer"
    mandate.last_event_at = now

    if mandate.subscription_id is not None:
        sub = (
            await db.execute(
                select(CustomerSubscription).where(
                    CustomerSubscription.id == mandate.subscription_id
                )
            )
        ).scalar_one_or_none()
        if sub is not None and sub.active_mandate_id == mandate.id:
            sub.active_mandate_id = None
            sub.renewal_mode = RenewalMode.MANUAL.value
            sub.payment_authorization_status = MandateStatus.REVOKED.value

    db.add(
        PaymentMandateEvent(
            id=uuid.uuid4(),
            mandate_id=mandate.id,
            organization_id=organization_id,
            event_type="CUSTOMER_REVOKED",
            previous_status=prev,
            new_status=MandateStatus.REVOKED.value,
            actor_user_id=actor_user_id,
            payload_sanitized={"reason": mandate.revocation_reason},
            occurred_at=now,
        )
    )
    await db.commit()
    await db.refresh(mandate)
    return mandate


async def expire_completed_trials(db: AsyncSession) -> int:
    """Transitions Day 15 TRIALING subscriptions to ACTIVE inside Month 1 without re-charging."""
    now = datetime.now(timezone.utc)
    rows = (
        await db.execute(
            select(CustomerSubscription).where(
                CustomerSubscription.status == SubscriptionStatus.TRIALING.value,
                CustomerSubscription.trial_end_at.is_not(None),
                CustomerSubscription.trial_end_at <= now,
                CustomerSubscription.is_deleted.is_(False),
            )
        )
    ).scalars().all()
    count = 0
    for sub in rows:
        sub.status = SubscriptionStatus.ACTIVE.value
        sub.trial_activation_status = TrialActivationStatus.EXPIRED.value
        db.add(
            SubscriptionHistory(
                subscription_id=sub.id,
                previous_status=SubscriptionStatus.TRIALING.value,
                new_status=SubscriptionStatus.ACTIVE.value,
                previous_plan_id=sub.plan_id,
                new_plan_id=sub.plan_id,
                reason="15-day trial window ended within Month 1 (no duplicate charge)",
            )
        )
        count += 1
    if count:
        await db.commit()
    return count


async def update_billing_policy_config(
    db: AsyncSession, *, payload: dict[str, Any], actor_user_id: uuid.UUID
) -> BillingPolicyConfig:
    row = (
        await db.execute(
            select(BillingPolicyConfig).where(BillingPolicyConfig.policy_key == "default")
        )
    ).scalar_one_or_none()
    if row is None:
        row = BillingPolicyConfig(id=uuid.uuid4(), policy_key="default")
        db.add(row)

    allowed_fields = {
        "trial_duration_days",
        "min_trial_subscription_months",
        "intro_promo_enabled",
        "intro_promo_code",
        "intro_discount_percent",
        "intro_promo_valid_from",
        "intro_promo_valid_until",
        "tax_rates_by_country",
        "renewal_reminder_days",
        "dunning_retry_schedule_hours",
        "grace_period_days",
        "enabled_payment_methods",
        "emi_enabled",
        "provider_flags",
    }
    for k, v in payload.items():
        if k in allowed_fields and v is not None:
            # Never allow storing secret strings inside provider_flags.
            if k == "provider_flags" and isinstance(v, dict):
                v = {pk: bool(pv) for pk, pv in v.items() if pk in {"mock", "razorpay", "stripe"}}
            setattr(row, k, v)
    row.updated_by = actor_user_id
    await db.commit()
    await db.refresh(row)
    return row
