"""
Centralized SaaS Entitlement Engine, Feature Gating & Quota Reservation.
"""

import uuid
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from typing import Annotated

from fastapi import Depends, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db_session
from app.core.exceptions import BasePlatformException
from app.core.tenancy import TenantContext, get_current_tenant_context
from app.modules.billing.models import (
    CustomerSubscription,
    PlanFeature,
    ReservationStatus,
    SubscriptionEntitlementOverride,
    SubscriptionStatus,
    UsageAggregate,
    UsageRecord,
    UsageReservation,
)


@dataclass
class EntitlementDecision:
    """Detailed result of an entitlement evaluation."""

    is_allowed: bool
    code: str
    message: str
    feature_key: str
    is_unlimited: bool = False
    allowance: int | None = None
    consumed: int = 0
    remaining: int | None = None


class EntitlementDeniedException(BasePlatformException):
    """Raised when an organization lacks the required commercial plan entitlement or quota."""

    def __init__(self, code: str, message: str, feature_key: str, details: dict | None = None):
        super().__init__(
            message=message,
            code=code,
            status_code=status.HTTP_403_FORBIDDEN,
            details=details or {"feature_key": feature_key},
        )


class QuotaExhaustedException(BasePlatformException):
    """Raised when an organization has depleted its allocated usage allowance."""

    def __init__(self, message: str, feature_key: str, allowance: int, consumed: int):
        super().__init__(
            message=message,
            code="QUOTA_EXHAUSTED",
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            details={
                "feature_key": feature_key,
                "allowance": allowance,
                "consumed": consumed,
                "remaining": 0,
            },
        )


async def check_entitlement(
    db: AsyncSession,
    organization_id: uuid.UUID,
    feature_key: str,
    requested_units: int = 1,
    *,
    consumed_override: int | None = None,
) -> EntitlementDecision:
    """
    Evaluates whether an organization possesses commercial entitlement to access a feature.
    Checks subscription state, administrative overrides, plan flags, and remaining quota.
    """
    now = datetime.now(timezone.utc)

    # 1. Fetch active subscription for the tenant organization
    sub_stmt = (
        select(CustomerSubscription)
        .where(
            CustomerSubscription.organization_id == organization_id,
            CustomerSubscription.is_deleted.is_(False),
        )
        .order_by(CustomerSubscription.created_at.desc())
        .limit(1)
    )
    sub_res = await db.execute(sub_stmt)
    sub = sub_res.scalar_one_or_none()

    if not sub:
        return EntitlementDecision(
            is_allowed=False,
            code="SUBSCRIPTION_REQUIRED",
            message="No active subscription found for this organization. A commercial plan is required.",
            feature_key=feature_key,
        )

    # 2. Check subscription status
    if sub.status in [
        SubscriptionStatus.CANCELLED.value,
        SubscriptionStatus.EXPIRED.value,
        SubscriptionStatus.SUSPENDED.value,
        SubscriptionStatus.PENDING_ACTIVATION.value,
    ]:
        return EntitlementDecision(
            is_allowed=False,
            code="SUBSCRIPTION_INACTIVE",
            message=f"Subscription is currently {sub.status}. Please renew or reactivate your plan.",
            feature_key=feature_key,
        )

    # Grace period (PAST_DUE): Read-only allowed; mutating/publishing blocked
    if sub.status == SubscriptionStatus.PAST_DUE.value:
        is_read_only = (
            feature_key.endswith(".view")
            or feature_key.endswith(":view")
            or "read" in feature_key
            or "analytics" in feature_key
        )
        if not is_read_only:
            return EntitlementDecision(
                is_allowed=False,
                code="PAYMENT_PAST_DUE_RESTRICTION",
                message="Account payment is past due (grace period). Outbound publishing and generation are frozen until payment is resolved.",
                feature_key=feature_key,
            )

    # 3. Check administrative overrides for this subscription
    override_stmt = (
        select(SubscriptionEntitlementOverride)
        .where(
            SubscriptionEntitlementOverride.subscription_id == sub.id,
            SubscriptionEntitlementOverride.feature_key == feature_key,
            SubscriptionEntitlementOverride.valid_from <= now,
        )
        .order_by(SubscriptionEntitlementOverride.created_at.desc())
        .limit(1)
    )
    override_res = await db.execute(override_stmt)
    override = override_res.scalar_one_or_none()

    if override and (override.valid_until is None or override.valid_until >= now):
        if override.override_type == "DENY":
            return EntitlementDecision(
                is_allowed=False,
                code="FEATURE_ADMINISTRATIVELY_DISABLED",
                message=f"Feature '{feature_key}' has been administratively disabled for this account.",
                feature_key=feature_key,
            )
        if override.override_type == "ALLOW" and override.allowance_override is None:
            return EntitlementDecision(
                is_allowed=True,
                code="ALLOWED_OVERRIDE_UNLIMITED",
                message="Feature allowed via administrative override.",
                feature_key=feature_key,
                is_unlimited=True,
            )

    # 4. Check Plan Features
    pf_stmt = select(PlanFeature).where(
        PlanFeature.plan_id == sub.plan_id,
        PlanFeature.feature_key == feature_key,
    )
    pf_res = await db.execute(pf_stmt)
    plan_feature = pf_res.scalar_one_or_none()

    if not plan_feature or not plan_feature.is_enabled:
        return EntitlementDecision(
            is_allowed=False,
            code="FEATURE_NOT_INCLUDED_IN_PLAN",
            message=f"Feature '{feature_key}' is not included in your current subscription plan.",
            feature_key=feature_key,
        )

    # If unlimited, permit access
    if plan_feature.is_unlimited:
        return EntitlementDecision(
            is_allowed=True,
            code="ALLOWED_UNLIMITED",
            message="Feature access permitted (unlimited).",
            feature_key=feature_key,
            is_unlimited=True,
        )

    # 5. Check Usage Quota
    allowance = (
        override.allowance_override
        if (override and override.allowance_override is not None)
        else plan_feature.allowance
    )

    agg_stmt = select(UsageAggregate).where(
        UsageAggregate.subscription_id == sub.id,
        UsageAggregate.feature_key == feature_key,
        UsageAggregate.billing_period_start <= now,
        UsageAggregate.billing_period_end >= now,
    )
    agg_res = await db.execute(agg_stmt)
    aggregate = agg_res.scalar_one_or_none()

    consumed = aggregate.units_consumed if aggregate else 0
    reserved = aggregate.units_reserved if aggregate else 0
    if consumed_override is not None:
        consumed = consumed_override
        reserved = 0
    total_in_use = consumed + reserved

    if total_in_use + requested_units > allowance:
        return EntitlementDecision(
            is_allowed=False,
            code="QUOTA_EXHAUSTED",
            message=f"Usage quota for '{feature_key}' exceeded. Allowance: {allowance}, Consumed: {consumed}.",
            feature_key=feature_key,
            is_unlimited=False,
            allowance=allowance,
            consumed=consumed,
            remaining=max(0, allowance - total_in_use),
        )

    return EntitlementDecision(
        is_allowed=True,
        code="ALLOWED_WITHIN_QUOTA",
        message="Feature permitted within quota.",
        feature_key=feature_key,
        is_unlimited=False,
        allowance=allowance,
        consumed=consumed,
        remaining=allowance - (total_in_use + requested_units),
    )


def require_entitlement(feature_key: str, units: int = 1):
    """
    FastAPI Dependency Guard enforcing subscription entitlement before endpoint execution.
    """

    async def _entitlement_guard(
        tenant_context: Annotated[TenantContext, Depends(get_current_tenant_context)],
        db: Annotated[AsyncSession, Depends(get_db_session)],
    ) -> TenantContext:
        decision = await check_entitlement(
            db=db,
            organization_id=tenant_context.organization.id,
            feature_key=feature_key,
            requested_units=units,
        )
        if not decision.is_allowed:
            if decision.code == "QUOTA_EXHAUSTED":
                raise QuotaExhaustedException(
                    message=decision.message,
                    feature_key=feature_key,
                    allowance=decision.allowance or 0,
                    consumed=decision.consumed,
                )
            raise EntitlementDeniedException(
                code=decision.code,
                message=decision.message,
                feature_key=feature_key,
            )
        return tenant_context

    return _entitlement_guard


# ── Two-Phase Quota Reservation Lifecycle ──────────────────────────────────────
async def reserve_quota(
    db: AsyncSession,
    organization_id: uuid.UUID,
    feature_key: str,
    units: int,
    ttl_minutes: int = 60,
) -> UsageReservation:
    """
    Phase 1: Reserve usage quota before starting expensive asynchronous jobs.
    """
    decision = await check_entitlement(db, organization_id, feature_key, requested_units=units)
    if not decision.is_allowed:
        if decision.code == "QUOTA_EXHAUSTED":
            raise QuotaExhaustedException(
                message=decision.message,
                feature_key=feature_key,
                allowance=decision.allowance or 0,
                consumed=decision.consumed,
            )
        raise EntitlementDeniedException(
            code=decision.code, message=decision.message, feature_key=feature_key
        )

    sub_stmt = (
        select(CustomerSubscription)
        .where(
            CustomerSubscription.organization_id == organization_id,
            CustomerSubscription.is_deleted.is_(False),
        )
        .order_by(CustomerSubscription.created_at.desc())
        .limit(1)
        .with_for_update()
    )
    sub = (await db.execute(sub_stmt)).scalar_one_or_none()
    if not sub:
        raise EntitlementDeniedException(
            code="SUBSCRIPTION_REQUIRED",
            message="No active subscription found.",
            feature_key=feature_key,
        )

    now = datetime.now(timezone.utc)
    expires_at = now + timedelta(minutes=ttl_minutes)

    # Lock UsageAggregate row (or serialize via locked CustomerSubscription above) and re-check quota
    agg_stmt = (
        select(UsageAggregate)
        .where(
            UsageAggregate.subscription_id == sub.id,
            UsageAggregate.feature_key == feature_key,
            UsageAggregate.billing_period_start <= now,
            UsageAggregate.billing_period_end >= now,
        )
        .with_for_update()
    )
    aggregate = (await db.execute(agg_stmt)).scalar_one_or_none()
    if not decision.is_unlimited and decision.allowance is not None:
        locked_consumed = aggregate.units_consumed if aggregate else 0
        locked_reserved = aggregate.units_reserved if aggregate else 0
        if locked_consumed + locked_reserved + units > decision.allowance:
            raise QuotaExhaustedException(
                message=(
                    f"Usage quota for '{feature_key}' exceeded. "
                    f"Allowance: {decision.allowance}, Consumed: {locked_consumed}."
                ),
                feature_key=feature_key,
                allowance=decision.allowance,
                consumed=locked_consumed,
            )

    reservation = UsageReservation(
        id=uuid.uuid4(),
        organization_id=organization_id,
        subscription_id=sub.id,
        feature_key=feature_key,
        reserved_units=units,
        confirmed_units=0,
        status=ReservationStatus.PENDING.value,
        expires_at=expires_at,
    )
    db.add(reservation)

    if not aggregate:
        aggregate = UsageAggregate(
            organization_id=organization_id,
            subscription_id=sub.id,
            feature_key=feature_key,
            billing_period_start=sub.current_period_start,
            billing_period_end=sub.current_period_end,
            units_consumed=0,
            units_reserved=units,
        )
        db.add(aggregate)
    else:
        aggregate.units_reserved += units

    await db.commit()
    await db.refresh(reservation)
    return reservation


async def confirm_usage(
    db: AsyncSession,
    reservation_id: uuid.UUID,
    actual_units: int | None = None,
    actor_user_id: uuid.UUID | None = None,
    organization_id: uuid.UUID | None = None,
) -> UsageRecord:
    """
    Phase 2 & 3: Confirm actual usage upon job completion, decrement reservation and increment confirmed consumption.
    """
    stmt = select(UsageReservation).where(UsageReservation.id == reservation_id)
    if organization_id is not None:
        stmt = stmt.where(UsageReservation.organization_id == organization_id)
    res = (await db.execute(stmt)).scalar_one_or_none()
    if not res:
        raise BasePlatformException(
            message="Reservation not found.",
            code="RESERVATION_NOT_FOUND",
            status_code=status.HTTP_404_NOT_FOUND,
        )

    if res.status != ReservationStatus.PENDING.value:
        raise BasePlatformException(
            message=f"Reservation already finalized with status: {res.status}.",
            code="RESERVATION_ALREADY_SETTLED",
            status_code=status.HTTP_400_BAD_REQUEST,
        )

    units_to_settle = actual_units if actual_units is not None else res.reserved_units
    res.confirmed_units = units_to_settle
    res.status = ReservationStatus.CONFIRMED.value

    # Create immutable consumption record
    record = UsageRecord(
        id=uuid.uuid4(),
        organization_id=res.organization_id,
        subscription_id=res.subscription_id,
        feature_key=res.feature_key,
        units_consumed=units_to_settle,
        actor_user_id=actor_user_id,
    )
    db.add(record)

    # Adjust aggregate counters
    now = datetime.now(timezone.utc)
    agg_stmt = select(UsageAggregate).where(
        UsageAggregate.subscription_id == res.subscription_id,
        UsageAggregate.feature_key == res.feature_key,
        UsageAggregate.billing_period_start <= now,
        UsageAggregate.billing_period_end >= now,
    )
    aggregate = (await db.execute(agg_stmt)).scalar_one_or_none()
    if aggregate:
        aggregate.units_reserved = max(0, aggregate.units_reserved - res.reserved_units)
        aggregate.units_consumed += units_to_settle

    await db.commit()
    await db.refresh(record)
    return record


async def release_reservation(
    db: AsyncSession,
    reservation_id: uuid.UUID,
    organization_id: uuid.UUID | None = None,
) -> None:
    """
    Phase 4: Release reserved quota on job failure or cancellation with zero penalty.
    """
    stmt = select(UsageReservation).where(UsageReservation.id == reservation_id)
    if organization_id is not None:
        stmt = stmt.where(UsageReservation.organization_id == organization_id)
    res = (await db.execute(stmt)).scalar_one_or_none()
    if not res:
        if organization_id is not None:
            raise BasePlatformException(
                message="Reservation not found.",
                code="RESERVATION_NOT_FOUND",
                status_code=status.HTTP_404_NOT_FOUND,
            )
        return
    if res.status != ReservationStatus.PENDING.value:
        return

    res.status = ReservationStatus.RELEASED.value

    now = datetime.now(timezone.utc)
    agg_stmt = select(UsageAggregate).where(
        UsageAggregate.subscription_id == res.subscription_id,
        UsageAggregate.feature_key == res.feature_key,
        UsageAggregate.billing_period_start <= now,
        UsageAggregate.billing_period_end >= now,
    )
    aggregate = (await db.execute(agg_stmt)).scalar_one_or_none()
    if aggregate:
        aggregate.units_reserved = max(0, aggregate.units_reserved - res.reserved_units)

    await db.commit()
