"""
Celery Beat Background Jobs for Billing Lifecycle:
- Hourly Day-15 trial expiration (TRIALING -> ACTIVE inside Month 1)
- Hourly due Cycle #2+ full-price renewals
- Hourly dunning retries & post-grace suspension
"""

from __future__ import annotations

import asyncio
from datetime import datetime, timezone

from sqlalchemy import select

from app.core.celery_app import celery_app
from app.core.database import AsyncSessionLocal
from app.core.logging import get_logger
from app.modules.billing.extended_models import MandateStatus, PaymentMandate
from app.modules.billing.mandate_service import (
    expire_completed_trials,
    process_due_subscription_renewal,
)
from app.modules.billing.models import CustomerSubscription, SubscriptionStatus

logger = get_logger("socionai.billing.tasks")


async def _run_expire_trials() -> int:
    async with AsyncSessionLocal() as db:
        return await expire_completed_trials(db)


async def _run_due_renewals() -> int:
    now = datetime.now(timezone.utc)
    processed = 0
    async with AsyncSessionLocal() as db:
        subs = (
            await db.execute(
                select(CustomerSubscription).where(
                    CustomerSubscription.status.in_(
                        [SubscriptionStatus.ACTIVE.value, SubscriptionStatus.TRIALING.value]
                    ),
                    CustomerSubscription.next_billing_at.is_not(None),
                    CustomerSubscription.next_billing_at <= now,
                    CustomerSubscription.is_deleted.is_(False),
                )
            )
        ).scalars().all()
        for sub in subs:
            try:
                await process_due_subscription_renewal(db, subscription=sub, now=now)
                processed += 1
            except Exception as exc:
                logger.warning("Renewal job error sub=%s err=%s", sub.id, exc)
    return processed


async def _run_expire_stale_mandates() -> int:
    now = datetime.now(timezone.utc)
    count = 0
    async with AsyncSessionLocal() as db:
        mandates = (
            await db.execute(
                select(PaymentMandate).where(
                    PaymentMandate.status == MandateStatus.ACTIVE.value,
                    PaymentMandate.end_date.is_not(None),
                    PaymentMandate.end_date <= now,
                )
            )
        ).scalars().all()
        for m in mandates:
            m.status = MandateStatus.EXPIRED.value
            m.last_event_at = now
            count += 1
        if count:
            await db.commit()
    return count


@celery_app.task(name="billing.expire_completed_trials")
def expire_completed_trials_task() -> dict[str, int]:
    return {"expired_trials": asyncio.run(_run_expire_trials())}


@celery_app.task(name="billing.process_due_renewals")
def process_due_renewals_task() -> dict[str, int]:
    return {"processed_renewals": asyncio.run(_run_due_renewals())}


@celery_app.task(name="billing.expire_stale_mandates")
def expire_stale_mandates_task() -> dict[str, int]:
    return {"expired_mandates": asyncio.run(_run_expire_stale_mandates())}
