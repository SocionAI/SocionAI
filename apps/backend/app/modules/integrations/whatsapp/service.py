"""
Meta WhatsApp Business Platform (Cloud API v25.0) Domain Service Layer.
Coordinates RBAC, Tenant & Business/Branch Isolation, AES-256-GCM Token Vault storage,
Embedded Signup / System User / OAuth onboarding (with 14-day PIN /register & webhook subscription),
24h Customer Service Window & 72h Free Entry Point engine, approved template lifecycle,
S3-staged media uploads, consent-gated campaigns, two-phase prepaid wallet accounting
(with 131049 non-billing refund), pricing_analytics sync, webhooks, and operator notifications.
"""

from __future__ import annotations

import base64
import secrets
import uuid
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from typing import Any

from fastapi import status
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.authorization import Permission, PermissionDeniedException
from app.core.config import get_settings
from app.core.entitlements import (
    EntitlementDeniedException,
    QuotaExhaustedException,
    check_entitlement,
)
from app.core.exceptions import (
    BasePlatformException,
    ConflictException,
    ResourceNotFoundException,
    ValidationException,
)
from app.core.logging import get_logger
from app.core.storage import build_presigned_media_url, head_object, put_and_get_object
from app.core.tenancy import TenantContext
from app.modules.billing.models import (
    CustomerSubscription,
    PlanFeature,
    SubscriptionStatus,
    UsageAggregate,
    UsageRecord,
)
from app.modules.business.services import authorize_business_access
from app.modules.integrations import services as int_services
from app.modules.integrations.models import (
    ConnectionLifecycleStatus,
    ExternalAccount,
    GrantedScope,
    IntegrationConnection,
    ProviderKey,
    WebhookRoutingIndex,
)
from app.modules.integrations.resilience import (
    check_and_consume_rate_limit,
    classify_provider_error,
    record_rate_limit_outcome,
)
from app.modules.integrations.vault import TokenVaultService
from app.modules.integrations.whatsapp.adapter import WhatsAppBusinessAdapter
from app.modules.integrations.whatsapp.client import WhatsAppProviderException
from app.modules.integrations.whatsapp.models import (
    WhatsAppAccount,
    WhatsAppAnalyticsRecord,
    WhatsAppBusinessMapping,
    WhatsAppCampaign,
    WhatsAppCampaignRecipient,
    WhatsAppCampaignStatus,
    WhatsAppContact,
    WhatsAppConversation,
    WhatsAppConversationStatus,
    WhatsAppDeliveryStatus,
    WhatsAppMediaAsset,
    WhatsAppMediaState,
    WhatsAppMessage,
    WhatsAppMessageDirection,
    WhatsAppMessageType,
    WhatsAppNotification,
    WhatsAppNotificationType,
    WhatsAppOnboardingMethod,
    WhatsAppOptInStatus,
    WhatsAppPhoneNumber,
    WhatsAppRecipientStatus,
    WhatsAppSyncLog,
    WhatsAppTemplate,
    WhatsAppTemplateCategory,
    WhatsAppTemplateStatus,
    WhatsAppWalletAccount,
    WhatsAppWalletTransaction,
    WhatsAppWalletTxType,
)
from app.modules.integrations.whatsapp.schemas import (
    WhatsAppAnalyticsQueryRequestDTO,
    WhatsAppBusinessProfileUpdateRequestDTO,
    WhatsAppCampaignCreateRequestDTO,
    WhatsAppCampaignFunnelDTO,
    WhatsAppCampaignParseRecipientsRequestDTO,
    WhatsAppCampaignParseRecipientsResponseDTO,
    WhatsAppCampaignPauseRequestDTO,
    WhatsAppContactOptStatusUpdateDTO,
    WhatsAppContactUpsertRequestDTO,
    WhatsAppConversationStatusUpdateDTO,
    WhatsAppEmbeddedSignupCompleteRequestDTO,
    WhatsAppGroupsEligibilityDTO,
    WhatsAppMappingCreateRequestDTO,
    WhatsAppMediaPresignRequestDTO,
    WhatsAppPhoneRegisterRequestDTO,
    WhatsAppSendMessageRequestDTO,
    WhatsAppTemplateCreateRequestDTO,
    WhatsAppWalletTopUpRequestDTO,
)
from app.modules.integrations.whatsapp.bulk_helpers import (
    build_csv_bytes,
    build_official_groups_eligibility,
    parse_campaign_recipients,
    validate_campaign_pacing,
)
from app.modules.integrations.whatsapp.validators import (
    WHATSAPP_DEFAULT_SCOPES,
    WHATSAPP_EMBEDDED_SIGNUP_SCOPES,
    WHATSAPP_SCOPE_MESSAGING,
    compute_window_deadlines,
    detect_inbound_consent_keyword,
    estimate_message_cost_usd,
    has_required_whatsapp_scopes,
    is_customer_service_window_open,
    is_free_entry_point_active,
    normalize_e164_phone,
    validate_interactive_payload,
    validate_template_definition,
    validate_two_step_pin,
    validate_whatsapp_external_url,
    validate_whatsapp_media_constraints,
)

logger = get_logger("socionai.integrations.whatsapp.service")


def _get_whatsapp_adapter(*, force_mock: bool = False) -> WhatsAppBusinessAdapter:
    settings = get_settings()
    is_sandbox = (
        force_mock
        or settings.ENABLE_SANDBOX_MODE
        or settings.ENVIRONMENT in ("development", "testing", "sandbox")
    )
    return WhatsAppBusinessAdapter(sandbox_mode=is_sandbox)


async def _enforce_optional_whatsapp_entitlement(
    db: AsyncSession,
    *,
    organization_id: uuid.UUID,
    feature_key: str,
    units: int = 1,
    active_count: int | None = None,
) -> None:
    """Enforces Prompt 15 SaaS quota only when active subscription enables the feature."""
    now = datetime.now(timezone.utc)
    sub = (
        await db.execute(
            select(CustomerSubscription)
            .where(
                CustomerSubscription.organization_id == organization_id,
                CustomerSubscription.is_deleted.is_(False),
                CustomerSubscription.status.in_(
                    [SubscriptionStatus.ACTIVE.value, SubscriptionStatus.TRIALING.value]
                ),
            )
            .order_by(CustomerSubscription.created_at.desc())
            .limit(1)
        )
    ).scalar_one_or_none()
    if sub is None:
        return
    pf = (
        await db.execute(
            select(PlanFeature).where(
                PlanFeature.plan_id == sub.plan_id,
                PlanFeature.feature_key == feature_key,
            )
        )
    ).scalar_one_or_none()
    if pf is None:
        return

    decision = await check_entitlement(db, organization_id, feature_key, requested_units=units)
    if not decision.is_allowed:
        if decision.code == "QUOTA_EXHAUSTED":
            raise QuotaExhaustedException(
                decision.message,
                feature_key=feature_key,
                allowance=decision.allowance or 0,
                consumed=decision.consumed,
            )
        raise EntitlementDeniedException(decision.code, decision.message, feature_key=feature_key)

    if active_count is not None and not decision.is_unlimited and decision.allowance is not None:
        if active_count + units > decision.allowance:
            raise QuotaExhaustedException(
                f"Active WhatsApp quota exceeded for '{feature_key}' ({active_count}/{decision.allowance}).",
                feature_key=feature_key,
                allowance=decision.allowance,
                consumed=active_count,
            )
    elif units > 0 and active_count is None:
        agg = (
            await db.execute(
                select(UsageAggregate).where(
                    UsageAggregate.subscription_id == sub.id,
                    UsageAggregate.feature_key == feature_key,
                    UsageAggregate.billing_period_start <= now,
                    UsageAggregate.billing_period_end >= now,
                )
            )
        ).scalar_one_or_none()
        if agg is not None:
            agg.units_consumed += units
        else:
            db.add(
                UsageAggregate(
                    id=uuid.uuid4(),
                    organization_id=organization_id,
                    subscription_id=sub.id,
                    feature_key=feature_key,
                    billing_period_start=sub.current_period_start,
                    billing_period_end=sub.current_period_end,
                    units_consumed=units,
                    units_reserved=0,
                )
            )
        db.add(
            UsageRecord(
                id=uuid.uuid4(),
                organization_id=organization_id,
                subscription_id=sub.id,
                feature_key=feature_key,
                units_consumed=units,
                metadata_payload={"event": "whatsapp_operation"},
            )
        )
        await db.flush()


async def _get_connection_and_token(
    db: AsyncSession,
    *,
    organization_id: uuid.UUID,
    connection_id: uuid.UUID,
) -> tuple[IntegrationConnection, str]:
    conn = (
        await db.execute(
            select(IntegrationConnection).where(
                IntegrationConnection.id == connection_id,
                IntegrationConnection.organization_id == organization_id,
                IntegrationConnection.is_deleted.is_(False),
            )
        )
    ).scalar_one_or_none()
    if conn is None:
        raise ResourceNotFoundException("IntegrationConnection", str(connection_id))
    bundle = await TokenVaultService().retrieve_credentials(
        db, organization_id=organization_id, connection_id=connection_id
    )
    return conn, bundle.access_token


async def _get_connection_scopes(db: AsyncSession, *, connection_id: uuid.UUID) -> list[str]:
    rows = (
        (
            await db.execute(
                select(GrantedScope.scope_name).where(
                    GrantedScope.connection_id == connection_id,
                )
            )
        )
        .scalars()
        .all()
    )
    return [str(r) for r in rows]


def _record_sync_log(
    db: AsyncSession,
    *,
    organization_id: uuid.UUID,
    whatsapp_account_db_id: uuid.UUID | None,
    sync_type: str,
    status_val: str,
    items_processed: int = 0,
    api_calls_made: int = 0,
    sanitized_error: str | None = None,
    details_json: dict[str, Any] | None = None,
) -> WhatsAppSyncLog:
    now = datetime.now(timezone.utc)
    log = WhatsAppSyncLog(
        id=uuid.uuid4(),
        organization_id=organization_id,
        whatsapp_account_db_id=whatsapp_account_db_id,
        sync_type=sync_type,
        status=status_val,
        items_processed=items_processed,
        api_calls_made=api_calls_made,
        started_at=now,
        completed_at=now,
        sanitized_error=sanitized_error,
        details_json=details_json or {},
    )
    db.add(log)
    return log


def _emit_notification(
    db: AsyncSession,
    *,
    organization_id: uuid.UUID,
    notification_type: str,
    title: str,
    message: str,
    severity: str = "INFO",
    whatsapp_account_db_id: uuid.UUID | None = None,
    whatsapp_phone_db_id: uuid.UUID | None = None,
    conversation_db_id: uuid.UUID | None = None,
    metadata_json: dict[str, Any] | None = None,
) -> WhatsAppNotification:
    notif = WhatsAppNotification(
        id=uuid.uuid4(),
        organization_id=organization_id,
        whatsapp_account_db_id=whatsapp_account_db_id,
        whatsapp_phone_db_id=whatsapp_phone_db_id,
        conversation_db_id=conversation_db_id,
        notification_type=notification_type,
        severity=severity,
        title=title[:255],
        message=message,
        is_read=False,
        metadata_json=metadata_json or {},
    )
    db.add(notif)
    return notif


# ── Prepaid Messaging Wallet (Two-Phase Reserve / Settle / Release / 131049) ─


async def get_or_create_wallet(
    db: AsyncSession,
    *,
    organization_id: uuid.UUID,
    currency: str = "USD",
) -> WhatsAppWalletAccount:
    wallet = (
        await db.execute(
            select(WhatsAppWalletAccount).where(
                WhatsAppWalletAccount.organization_id == organization_id,
                WhatsAppWalletAccount.currency == currency,
            )
        )
    ).scalar_one_or_none()
    if wallet is None:
        wallet = WhatsAppWalletAccount(
            id=uuid.uuid4(),
            organization_id=organization_id,
            currency=currency,
            available_balance_usd=Decimal("0.0000"),
            reserved_balance_usd=Decimal("0.0000"),
            lifetime_credited_usd=Decimal("0.0000"),
            lifetime_spent_usd=Decimal("0.0000"),
            low_balance_threshold_usd=Decimal("5.0000"),
            auto_pause_on_zero=False,
        )
        db.add(wallet)
        await db.flush()
    return wallet


async def get_wallet_summary(
    db: AsyncSession,
    tenant_context: TenantContext,
) -> tuple[WhatsAppWalletAccount, list[WhatsAppWalletTransaction]]:
    if not tenant_context.has_permission(Permission.WHATSAPP_VIEW.value):
        raise PermissionDeniedException(Permission.WHATSAPP_VIEW.value)
    wallet = await get_or_create_wallet(db, organization_id=tenant_context.organization.id)
    txs = list(
        (
            await db.execute(
                select(WhatsAppWalletTransaction)
                .where(WhatsAppWalletTransaction.organization_id == tenant_context.organization.id)
                .order_by(WhatsAppWalletTransaction.created_at.desc())
                .limit(50)
            )
        )
        .scalars()
        .all()
    )
    await db.commit()
    return wallet, txs


async def top_up_wallet(
    db: AsyncSession,
    dto: WhatsAppWalletTopUpRequestDTO,
    tenant_context: TenantContext,
    *,
    idempotency_key: str | None = None,
) -> WhatsAppWalletAccount:
    if not tenant_context.has_permission(Permission.BILLING_MANAGE.value):
        raise PermissionDeniedException(Permission.BILLING_MANAGE.value)
    org_id = tenant_context.organization.id
    if idempotency_key:
        dup = (
            await db.execute(
                select(WhatsAppWalletTransaction).where(
                    WhatsAppWalletTransaction.organization_id == org_id,
                    WhatsAppWalletTransaction.idempotency_key == idempotency_key,
                    WhatsAppWalletTransaction.transaction_type == WhatsAppWalletTxType.TOPUP.value,
                )
            )
        ).scalar_one_or_none()
        if dup is not None:
            return await get_or_create_wallet(db, organization_id=org_id)

    wallet = await get_or_create_wallet(db, organization_id=org_id)
    credit = Decimal(dto.amount_usd).quantize(Decimal("0.0001"))
    wallet.available_balance_usd = (wallet.available_balance_usd + credit).quantize(
        Decimal("0.0001")
    )
    wallet.lifetime_credited_usd = (wallet.lifetime_credited_usd + credit).quantize(
        Decimal("0.0001")
    )
    wallet.auto_pause_on_zero = True
    db.add(
        WhatsAppWalletTransaction(
            id=uuid.uuid4(),
            organization_id=org_id,
            wallet_id=wallet.id,
            transaction_type=WhatsAppWalletTxType.TOPUP.value,
            amount_usd=credit,
            balance_after_usd=wallet.available_balance_usd,
            idempotency_key=idempotency_key,
            description=dto.description,
            metadata_json={"actor_user_id": str(tenant_context.user.id)},
        )
    )
    int_services._record_integration_audit(
        db,
        organization_id=org_id,
        action="whatsapp:wallet_topup",
        resource_type="whatsapp_wallet",
        resource_id=str(wallet.id),
        actor_user_id=tenant_context.user.id,
        payload={"amount_usd": str(credit)},
    )
    await db.commit()
    await db.refresh(wallet)
    return wallet


async def _reserve_wallet_for_message(
    db: AsyncSession,
    *,
    organization_id: uuid.UUID,
    estimated_cost: Decimal,
    description: str,
    idempotency_key: str | None = None,
) -> WhatsAppWalletAccount | None:
    if estimated_cost <= Decimal("0"):
        return None
    wallet = (
        await db.execute(
            select(WhatsAppWalletAccount).where(
                WhatsAppWalletAccount.organization_id == organization_id,
                WhatsAppWalletAccount.currency == "USD",
            )
        )
    ).scalar_one_or_none()
    if wallet is None:
        return None

    cost_4dp = estimated_cost.quantize(Decimal("0.0001"))
    if wallet.auto_pause_on_zero and wallet.available_balance_usd < cost_4dp:
        _emit_notification(
            db,
            organization_id=organization_id,
            notification_type=WhatsAppNotificationType.LOW_WALLET_BALANCE.value,
            severity="WARNING",
            title="WhatsApp Prepaid Wallet Insufficient",
            message=(
                f"Available balance ${wallet.available_balance_usd} cannot cover estimated message "
                f"cost ${estimated_cost}. Top up WhatsApp Wallet to resume billable dispatches."
            ),
        )
        await db.commit()
        raise BasePlatformException(
            message="WhatsApp prepaid messaging wallet balance is insufficient for billable template dispatch.",
            code="WHATSAPP_WALLET_INSUFFICIENT_BALANCE",
            status_code=status.HTTP_402_PAYMENT_REQUIRED,
            details={
                "available_balance_usd": str(wallet.available_balance_usd),
                "required_usd": str(estimated_cost),
            },
        )

    wallet.available_balance_usd = (wallet.available_balance_usd - cost_4dp).quantize(
        Decimal("0.0001")
    )
    wallet.reserved_balance_usd = (wallet.reserved_balance_usd + cost_4dp).quantize(
        Decimal("0.0001")
    )
    db.add(
        WhatsAppWalletTransaction(
            id=uuid.uuid4(),
            organization_id=organization_id,
            wallet_id=wallet.id,
            transaction_type=WhatsAppWalletTxType.RESERVE.value,
            amount_usd=estimated_cost,
            balance_after_usd=wallet.available_balance_usd,
            idempotency_key=idempotency_key,
            description=description,
        )
    )
    await db.flush()
    return wallet


async def _finalize_wallet_for_message(
    db: AsyncSession,
    *,
    msg: WhatsAppMessage,
    settle: bool,
    refund_reason_code: str | None = None,
) -> None:
    if msg.estimated_cost_usd <= Decimal("0"):
        return
    wallet = (
        await db.execute(
            select(WhatsAppWalletAccount).where(
                WhatsAppWalletAccount.organization_id == msg.organization_id,
                WhatsAppWalletAccount.currency == "USD",
            )
        )
    ).scalar_one_or_none()
    if wallet is None or wallet.reserved_balance_usd <= Decimal("0"):
        return

    amt_4dp = min(wallet.reserved_balance_usd, msg.estimated_cost_usd.quantize(Decimal("0.0001")))
    if amt_4dp <= Decimal("0"):
        return

    wallet.reserved_balance_usd = (wallet.reserved_balance_usd - amt_4dp).quantize(
        Decimal("0.0001")
    )
    if settle:
        wallet.lifetime_spent_usd = (wallet.lifetime_spent_usd + amt_4dp).quantize(
            Decimal("0.0001")
        )
        msg.billed_cost_usd = msg.estimated_cost_usd
        tx_type = WhatsAppWalletTxType.SETTLE.value
        desc_text = f"Settled per-message delivery ({msg.pricing_category or 'UTILITY'})"
    else:
        wallet.available_balance_usd = (wallet.available_balance_usd + amt_4dp).quantize(
            Decimal("0.0001")
        )
        msg.billed_cost_usd = Decimal("0.000000")
        msg.is_billable = False
        tx_type = (
            WhatsAppWalletTxType.REFUND_131049.value
            if refund_reason_code == "131049"
            else WhatsAppWalletTxType.RELEASE.value
        )
        desc_text = f"Released reservation (reason={refund_reason_code or 'failed_send'})"

    db.add(
        WhatsAppWalletTransaction(
            id=uuid.uuid4(),
            organization_id=msg.organization_id,
            wallet_id=wallet.id,
            message_db_id=msg.id,
            transaction_type=tx_type,
            amount_usd=msg.estimated_cost_usd,
            balance_after_usd=wallet.available_balance_usd,
            description=desc_text,
        )
    )
    await db.flush()


# ── Onboarding, Embedded Signup & Phone Number Lifecycle ──────────────────────


async def _upsert_discovered_assets(
    db: AsyncSession,
    *,
    organization_id: uuid.UUID,
    connection: IntegrationConnection,
    wabas_payload: list[dict[str, Any]],
    granted_scopes: list[str],
    onboarding_method: str = WhatsAppOnboardingMethod.EMBEDDED_SIGNUP.value,
    actor_user_id: uuid.UUID | None = None,
    subscribe_webhooks: bool = True,
    access_token: str | None = None,
) -> tuple[list[WhatsAppAccount], list[WhatsAppPhoneNumber]]:
    adapter = _get_whatsapp_adapter()
    now = datetime.now(timezone.utc)
    provider = await int_services.resolve_provider(db, ProviderKey.WHATSAPP_BUSINESS.value)
    waba_models: list[WhatsAppAccount] = []
    phone_models: list[WhatsAppPhoneNumber] = []

    for w_data in wabas_payload:
        waba_id = str(w_data["waba_id"])
        w_row = (
            await db.execute(
                select(WhatsAppAccount).where(
                    WhatsAppAccount.organization_id == organization_id,
                    WhatsAppAccount.connection_id == connection.id,
                    WhatsAppAccount.waba_id == waba_id,
                    WhatsAppAccount.is_deleted.is_(False),
                )
            )
        ).scalar_one_or_none()
        if w_row is None:
            active_waba_count = int(
                (
                    await db.execute(
                        select(func.count())
                        .select_from(WhatsAppAccount)
                        .where(
                            WhatsAppAccount.organization_id == organization_id,
                            WhatsAppAccount.is_deleted.is_(False),
                        )
                    )
                ).scalar_one()
            )
            await _enforce_optional_whatsapp_entitlement(
                db,
                organization_id=organization_id,
                feature_key="whatsapp.wabas.max",
                units=1,
                active_count=active_waba_count,
            )
            w_row = WhatsAppAccount(
                id=uuid.uuid4(),
                organization_id=organization_id,
                connection_id=connection.id,
                waba_id=waba_id,
                name=str(w_data.get("name") or f"WABA {waba_id}"),
                sync_interval_seconds=300,
                onboarding_method=onboarding_method,
                embedded_signup_completed_at=(
                    now
                    if onboarding_method == WhatsAppOnboardingMethod.EMBEDDED_SIGNUP.value
                    else None
                ),
            )
            db.add(w_row)
            await db.flush()

        w_row.name = str(w_data.get("name") or w_row.name)
        w_row.business_id_meta = w_data.get("business_id_meta") or w_row.business_id_meta
        w_row.currency = str(w_data.get("currency") or w_row.currency)
        w_row.timezone_id = w_data.get("timezone_id") or w_row.timezone_id
        w_row.account_review_status = str(
            w_data.get("account_review_status") or w_row.account_review_status
        )
        w_row.business_verification_status = str(
            w_data.get("business_verification_status") or w_row.business_verification_status
        )
        w_row.messaging_limit_tier = str(
            w_data.get("messaging_limit_tier") or w_row.messaging_limit_tier
        )
        w_row.daily_portfolio_limit = int(
            w_data.get("daily_portfolio_limit") or w_row.daily_portfolio_limit
        )
        w_row.granted_scopes_json = list(granted_scopes)
        w_row.last_synced_at = now
        w_row.next_sync_at = now + timedelta(seconds=w_row.sync_interval_seconds or 300)

        if subscribe_webhooks and access_token:
            await adapter.subscribe_waba_webhooks(waba_id=waba_id, access_token=access_token)
            w_row.is_app_subscribed = True
            w_row.webhook_subscribed_at = now

        # Register WABA webhook routing index cleanly
        route_waba = (
            await db.execute(
                select(WebhookRoutingIndex).where(
                    WebhookRoutingIndex.provider_key == ProviderKey.WHATSAPP_BUSINESS.value,
                    WebhookRoutingIndex.route_key == waba_id,
                )
            )
        ).scalar_one_or_none()
        if route_waba is None:
            db.add(
                WebhookRoutingIndex(
                    id=uuid.uuid4(),
                    organization_id=organization_id,
                    provider_key=ProviderKey.WHATSAPP_BUSINESS.value,
                    connection_id=connection.id,
                    route_key=waba_id,
                )
            )

        waba_models.append(w_row)

        for p_data in w_data.get("phone_numbers", []):
            pid = str(p_data["phone_number_id"])
            ext_acc = (
                await db.execute(
                    select(ExternalAccount).where(
                        ExternalAccount.organization_id == organization_id,
                        ExternalAccount.connection_id == connection.id,
                        ExternalAccount.provider_account_id == pid,
                    )
                )
            ).scalar_one_or_none()
            if ext_acc is None:
                ext_acc = ExternalAccount(
                    id=uuid.uuid4(),
                    organization_id=organization_id,
                    provider_id=provider.id,
                    connection_id=connection.id,
                    provider_account_id=pid,
                    provider_user_id=waba_id,
                    account_name=str(p_data.get("display_phone_number") or pid),
                    display_name=f"{p_data.get('verified_name', '')} ({p_data.get('display_phone_number', pid)})",
                    account_type="WHATSAPP_PHONE_NUMBER",
                    granted_scopes=granted_scopes,
                    available_capabilities=[
                        c.capability_key
                        for c in adapter.get_capabilities(ProviderKey.WHATSAPP_BUSINESS.value)
                        if c.is_supported
                    ],
                    provider_metadata={"waba_id": waba_id},
                    last_discovered_at=now,
                )
                db.add(ext_acc)
                await db.flush()

            p_row = (
                await db.execute(
                    select(WhatsAppPhoneNumber).where(
                        WhatsAppPhoneNumber.organization_id == organization_id,
                        WhatsAppPhoneNumber.phone_number_id == pid,
                        WhatsAppPhoneNumber.is_deleted.is_(False),
                    )
                )
            ).scalar_one_or_none()
            if p_row is None:
                p_count = int(
                    (
                        await db.execute(
                            select(func.count())
                            .select_from(WhatsAppPhoneNumber)
                            .where(
                                WhatsAppPhoneNumber.organization_id == organization_id,
                                WhatsAppPhoneNumber.is_deleted.is_(False),
                            )
                        )
                    ).scalar_one()
                )
                await _enforce_optional_whatsapp_entitlement(
                    db,
                    organization_id=organization_id,
                    feature_key="whatsapp.phone_numbers.max",
                    units=1,
                    active_count=p_count,
                )
                p_row = WhatsAppPhoneNumber(
                    id=uuid.uuid4(),
                    organization_id=organization_id,
                    whatsapp_account_db_id=w_row.id,
                    connection_id=connection.id,
                    external_account_id=ext_acc.id,
                    phone_number_id=pid,
                    display_phone_number=str(p_data.get("display_phone_number") or ""),
                    verified_name=str(p_data.get("verified_name") or "WhatsApp Business"),
                    registration_deadline_at=now + timedelta(days=14),
                )
                db.add(p_row)
                await db.flush()

            p_row.display_phone_number = str(
                p_data.get("display_phone_number") or p_row.display_phone_number
            )
            p_row.verified_name = str(p_data.get("verified_name") or p_row.verified_name)
            p_row.name_status = str(p_data.get("name_status") or p_row.name_status)
            p_row.quality_rating = str(p_data.get("quality_rating") or p_row.quality_rating)
            p_row.code_verification_status = str(
                p_data.get("code_verification_status") or p_row.code_verification_status
            )
            p_row.platform_type = str(p_data.get("platform_type") or p_row.platform_type)
            p_row.throughput_level = str(p_data.get("throughput_level") or p_row.throughput_level)
            p_row.throughput_mps = int(p_data.get("throughput_mps") or p_row.throughput_mps)
            p_row.business_profile_json = dict(
                p_data.get("business_profile") or p_row.business_profile_json
            )
            phone_models.append(p_row)

            # Route webhooks matching phone_number_id as well as waba_id
            route_pid = (
                await db.execute(
                    select(WebhookRoutingIndex).where(
                        WebhookRoutingIndex.provider_key == ProviderKey.WHATSAPP_BUSINESS.value,
                        WebhookRoutingIndex.route_key == pid,
                    )
                )
            ).scalar_one_or_none()
            if route_pid is None:
                db.add(
                    WebhookRoutingIndex(
                        id=uuid.uuid4(),
                        organization_id=organization_id,
                        provider_key=ProviderKey.WHATSAPP_BUSINESS.value,
                        connection_id=connection.id,
                        route_key=pid,
                    )
                )

    _record_sync_log(
        db,
        organization_id=organization_id,
        whatsapp_account_db_id=waba_models[0].id if waba_models else None,
        sync_type="ACCOUNT_DISCOVERY",
        status_val="SUCCEEDED",
        items_processed=len(phone_models),
        api_calls_made=max(1, len(waba_models)),
        details_json={"wabas": len(waba_models), "phones": len(phone_models)},
    )
    return waba_models, phone_models


async def _reload_wabas_with_phones(
    db: AsyncSession, wabas: list[WhatsAppAccount]
) -> list[WhatsAppAccount]:
    """Re-loads WABA rows with phone_numbers eagerly populated after commit to avoid async MissingGreenlet."""
    waba_ids = [w.id for w in wabas]
    if not waba_ids:
        return []
    return list(
        (
            await db.execute(
                select(WhatsAppAccount)
                .options(selectinload(WhatsAppAccount.phone_numbers))
                .execution_options(populate_existing=True)
                .where(WhatsAppAccount.id.in_(waba_ids))
            )
        )
        .scalars()
        .all()
    )


async def complete_embedded_signup(
    db: AsyncSession,
    dto: WhatsAppEmbeddedSignupCompleteRequestDTO,
    tenant_context: TenantContext,
) -> dict[str, Any]:
    """Completes Meta Embedded Signup or System User onboarding, subscribes webhooks, and optionally registers phone PIN."""
    if not tenant_context.has_permission(Permission.INTEGRATIONS_CONNECT.value):
        raise PermissionDeniedException(Permission.INTEGRATIONS_CONNECT.value)
    org_id = tenant_context.organization.id
    adapter = _get_whatsapp_adapter()
    provider = await int_services.resolve_provider(db, ProviderKey.WHATSAPP_BUSINESS.value)
    oauth_cfg = await int_services._resolve_oauth_config(db, provider.id)

    if not dto.code and not dto.system_user_token:
        raise ValidationException(
            "Provide either Embedded Signup authorization 'code' or a 'system_user_token'."
        )

    if dto.code:
        cid, csec, _ = int_services.resolve_connection_oauth_client_pair(oauth_cfg)
        token_bundle = await adapter.exchange_authorization_code(
            provider_key=provider.provider_key,
            token_url=oauth_cfg.token_url,
            code=dto.code,
            redirect_uri=dto.redirect_uri,
            client_id=cid,
            client_secret=csec,
        )
        onboarding_method = WhatsAppOnboardingMethod.EMBEDDED_SIGNUP.value
    else:
        from app.modules.integrations.ports.base import OAuthTokenBundle

        token_bundle = OAuthTokenBundle(
            access_token=str(dto.system_user_token),
            refresh_token=None,
            token_type="Bearer",
            expires_in_seconds=5184000,
            granted_scopes=list(WHATSAPP_EMBEDDED_SIGNUP_SCOPES),
        )
        onboarding_method = WhatsAppOnboardingMethod.SYSTEM_USER.value

    if not has_required_whatsapp_scopes(token_bundle.granted_scopes, WHATSAPP_DEFAULT_SCOPES):
        raise PermissionDeniedException(
            "whatsapp_business_management + whatsapp_business_messaging"
        )

    assets = await adapter.discover_waba_assets(
        access_token=token_bundle.access_token,
        granted_scopes=token_bundle.granted_scopes,
        hint_waba_id=dto.waba_id,
        hint_phone_number_id=dto.phone_number_id,
    )
    wabas_data = assets.get("wabas") or []
    if not wabas_data:
        raise ValidationException(
            "No eligible WhatsApp Business Account (WABA) discovered for this Meta Business Portfolio."
        )

    first_waba = wabas_data[0]
    conn = IntegrationConnection(
        id=uuid.uuid4(),
        organization_id=org_id,
        provider_id=provider.id,
        business_id=dto.business_id,
        location_id=dto.location_id,
        connected_by_user_id=tenant_context.user.id,
        display_label=str(first_waba["name"])[:200],
        status=ConnectionLifecycleStatus.CONNECTED.value,
        health_status="HEALTHY",
        last_health_check_at=datetime.now(timezone.utc),
        metadata_json={
            "waba_id": str(first_waba["waba_id"]),
            "onboarding_method": onboarding_method,
        },
    )
    db.add(conn)
    await db.flush()

    await TokenVaultService().store_credentials(
        db,
        organization_id=org_id,
        connection=conn,
        access_token=token_bundle.access_token,
        refresh_token=None,
        token_type="Bearer",
        expires_in_seconds=token_bundle.expires_in_seconds,
    )
    for scope_name in token_bundle.granted_scopes:
        db.add(
            GrantedScope(
                id=uuid.uuid4(),
                organization_id=org_id,
                connection_id=conn.id,
                scope_name=scope_name,
            )
        )

    wabas, phones = await _upsert_discovered_assets(
        db,
        organization_id=org_id,
        connection=conn,
        wabas_payload=wabas_data,
        granted_scopes=token_bundle.granted_scopes,
        onboarding_method=onboarding_method,
        actor_user_id=tenant_context.user.id,
        subscribe_webhooks=dto.subscribe_webhooks,
        access_token=token_bundle.access_token,
    )

    if dto.pin and phones:
        clean_pin = validate_two_step_pin(dto.pin)
        for p in phones:
            await adapter.register_phone_number(
                phone_number_id=p.phone_number_id,
                access_token=token_bundle.access_token,
                pin=clean_pin,
            )
            p.is_registered = True
            p.registered_at = datetime.now(timezone.utc)
            p.two_step_pin_configured = True

    if dto.business_id and phones:
        await authorize_business_access(
            db,
            tenant_context,
            business_id=dto.business_id,
            permission=Permission.INTEGRATIONS_CONNECT.value,
            location_id=dto.location_id,
        )
        db.add(
            WhatsAppBusinessMapping(
                id=uuid.uuid4(),
                organization_id=org_id,
                business_id=dto.business_id,
                location_id=dto.location_id,
                whatsapp_account_db_id=wabas[0].id,
                whatsapp_phone_db_id=phones[0].id,
                is_active=True,
                is_default_sender=True,
                created_by_user_id=tenant_context.user.id,
            )
        )

    int_services._record_integration_audit(
        db,
        organization_id=org_id,
        connection_id=conn.id,
        action="whatsapp:embedded_signup_completed",
        resource_type="whatsapp_account",
        resource_id=str(wabas[0].id),
        actor_user_id=tenant_context.user.id,
        payload={
            "onboarding_method": onboarding_method,
            "waba_id": wabas[0].waba_id,
            "phones_count": len(phones),
            "pin_registered": bool(dto.pin),
        },
    )
    await db.commit()
    await db.refresh(conn)
    wabas = await _reload_wabas_with_phones(db, wabas)
    return {"connection": conn, "wabas": wabas, "phones": phones}


async def discover_wabas(
    db: AsyncSession,
    *,
    connection_id: uuid.UUID,
    tenant_context: TenantContext,
    hint_waba_id: str | None = None,
) -> dict[str, Any]:
    if not tenant_context.has_permission(Permission.INTEGRATIONS_SYNC.value):
        raise PermissionDeniedException(Permission.INTEGRATIONS_SYNC.value)
    org_id = tenant_context.organization.id
    conn, access_token = await _get_connection_and_token(
        db, organization_id=org_id, connection_id=connection_id
    )
    scopes = await _get_connection_scopes(db, connection_id=connection_id)
    assets = await _get_whatsapp_adapter().discover_waba_assets(
        access_token=access_token,
        granted_scopes=scopes or WHATSAPP_DEFAULT_SCOPES,
        hint_waba_id=hint_waba_id,
    )
    wabas, phones = await _upsert_discovered_assets(
        db,
        organization_id=org_id,
        connection=conn,
        wabas_payload=assets.get("wabas") or [],
        granted_scopes=scopes or WHATSAPP_DEFAULT_SCOPES,
        actor_user_id=tenant_context.user.id,
        subscribe_webhooks=True,
        access_token=access_token,
    )
    await db.commit()
    wabas = await _reload_wabas_with_phones(db, wabas)
    return {"wabas": wabas, "phones": phones}


async def register_phone_number_pin(
    db: AsyncSession,
    *,
    phone_db_id: uuid.UUID,
    dto: WhatsAppPhoneRegisterRequestDTO,
    tenant_context: TenantContext,
) -> WhatsAppPhoneNumber:
    """Executes Cloud API POST /{phone_number_id}/register within 14-day window (PIN never stored)."""
    if not tenant_context.has_permission(Permission.INTEGRATIONS_MANAGE.value):
        raise PermissionDeniedException(Permission.INTEGRATIONS_MANAGE.value)
    org_id = tenant_context.organization.id
    phone = (
        await db.execute(
            select(WhatsAppPhoneNumber).where(
                WhatsAppPhoneNumber.id == phone_db_id,
                WhatsAppPhoneNumber.organization_id == org_id,
                WhatsAppPhoneNumber.is_deleted.is_(False),
            )
        )
    ).scalar_one_or_none()
    if phone is None:
        raise ResourceNotFoundException("WhatsAppPhoneNumber", str(phone_db_id))

    clean_pin = validate_two_step_pin(dto.pin)
    _, access_token = await _get_connection_and_token(
        db, organization_id=org_id, connection_id=phone.connection_id
    )
    await _get_whatsapp_adapter().register_phone_number(
        phone_number_id=phone.phone_number_id,
        access_token=access_token,
        pin=clean_pin,
    )
    phone.is_registered = True
    phone.registered_at = datetime.now(timezone.utc)
    phone.two_step_pin_configured = True
    int_services._record_integration_audit(
        db,
        organization_id=org_id,
        connection_id=phone.connection_id,
        action="whatsapp:phone_registered",
        resource_type="whatsapp_phone_number",
        resource_id=str(phone.id),
        actor_user_id=tenant_context.user.id,
        payload={"phone_number_id": phone.phone_number_id},
    )
    await db.commit()
    await db.refresh(phone)
    return phone


async def update_phone_business_profile(
    db: AsyncSession,
    *,
    phone_db_id: uuid.UUID,
    dto: WhatsAppBusinessProfileUpdateRequestDTO,
    tenant_context: TenantContext,
) -> WhatsAppPhoneNumber:
    if not tenant_context.has_permission(Permission.INTEGRATIONS_MANAGE.value):
        raise PermissionDeniedException(Permission.INTEGRATIONS_MANAGE.value)
    org_id = tenant_context.organization.id
    phone = (
        await db.execute(
            select(WhatsAppPhoneNumber).where(
                WhatsAppPhoneNumber.id == phone_db_id,
                WhatsAppPhoneNumber.organization_id == org_id,
                WhatsAppPhoneNumber.is_deleted.is_(False),
            )
        )
    ).scalar_one_or_none()
    if phone is None:
        raise ResourceNotFoundException("WhatsAppPhoneNumber", str(phone_db_id))
    _, access_token = await _get_connection_and_token(
        db, organization_id=org_id, connection_id=phone.connection_id
    )
    patch_body = dto.model_dump(exclude_none=True)
    for url in dto.websites:
        await validate_whatsapp_external_url(url, allow_local_mock=True)
    await _get_whatsapp_adapter().update_business_profile(
        phone_number_id=phone.phone_number_id,
        access_token=access_token,
        profile=patch_body,
    )
    merged = dict(phone.business_profile_json or {})
    merged.update(patch_body)
    phone.business_profile_json = merged
    await db.commit()
    await db.refresh(phone)
    return phone


async def create_mapping(
    db: AsyncSession,
    dto: WhatsAppMappingCreateRequestDTO,
    tenant_context: TenantContext,
) -> WhatsAppBusinessMapping:
    if not tenant_context.has_permission(Permission.INTEGRATIONS_MANAGE.value):
        raise PermissionDeniedException(Permission.INTEGRATIONS_MANAGE.value)
    org_id = tenant_context.organization.id
    await authorize_business_access(
        db,
        tenant_context,
        business_id=dto.business_id,
        permission=Permission.INTEGRATIONS_MANAGE.value,
        location_id=dto.location_id,
    )
    phone = (
        await db.execute(
            select(WhatsAppPhoneNumber).where(
                WhatsAppPhoneNumber.id == dto.whatsapp_phone_db_id,
                WhatsAppPhoneNumber.organization_id == org_id,
                WhatsAppPhoneNumber.is_deleted.is_(False),
            )
        )
    ).scalar_one_or_none()
    if phone is None:
        raise ResourceNotFoundException("WhatsAppPhoneNumber", str(dto.whatsapp_phone_db_id))

    if dto.is_default_sender:
        existing_defaults = (
            (
                await db.execute(
                    select(WhatsAppBusinessMapping).where(
                        WhatsAppBusinessMapping.organization_id == org_id,
                        WhatsAppBusinessMapping.business_id == dto.business_id,
                        WhatsAppBusinessMapping.is_default_sender.is_(True),
                    )
                )
            )
            .scalars()
            .all()
        )
        for ed in existing_defaults:
            ed.is_default_sender = False

    mapping = WhatsAppBusinessMapping(
        id=uuid.uuid4(),
        organization_id=org_id,
        business_id=dto.business_id,
        location_id=dto.location_id,
        whatsapp_account_db_id=phone.whatsapp_account_db_id,
        whatsapp_phone_db_id=phone.id,
        is_active=True,
        is_default_sender=dto.is_default_sender,
        created_by_user_id=tenant_context.user.id,
    )
    db.add(mapping)
    await db.commit()
    await db.refresh(mapping)
    return mapping


# ── Templates Lifecycle ───────────────────────────────────────────────────────


async def sync_templates(
    db: AsyncSession,
    *,
    waba_db_id: uuid.UUID,
    tenant_context: TenantContext,
) -> list[WhatsAppTemplate]:
    if not tenant_context.has_permission(Permission.WHATSAPP_VIEW.value):
        raise PermissionDeniedException(Permission.WHATSAPP_VIEW.value)
    org_id = tenant_context.organization.id
    waba = (
        await db.execute(
            select(WhatsAppAccount).where(
                WhatsAppAccount.id == waba_db_id,
                WhatsAppAccount.organization_id == org_id,
                WhatsAppAccount.is_deleted.is_(False),
            )
        )
    ).scalar_one_or_none()
    if waba is None:
        raise ResourceNotFoundException("WhatsAppAccount", str(waba_db_id))
    _, access_token = await _get_connection_and_token(
        db, organization_id=org_id, connection_id=waba.connection_id
    )
    remote_list = await _get_whatsapp_adapter().list_templates(
        waba_id=waba.waba_id, access_token=access_token
    )
    now = datetime.now(timezone.utc)
    out: list[WhatsAppTemplate] = []
    for item in remote_list:
        tpl_name = str(item.get("name") or "")
        tpl_lang = str(item.get("language") or "en_US")
        components = list(item.get("components") or [])
        body_comp = next((c for c in components if str(c.get("type")).upper() == "BODY"), {})
        footer_comp = next((c for c in components if str(c.get("type")).upper() == "FOOTER"), {})
        header_comp = next((c for c in components if str(c.get("type")).upper() == "HEADER"), {})
        body_text = str(body_comp.get("text") or "Template message")
        validated = validate_template_definition(
            name=tpl_name,
            language=tpl_lang,
            category=str(item.get("category") or WhatsAppTemplateCategory.UTILITY.value),
            body_text=body_text,
            footer_text=footer_comp.get("text"),
            components=components,
        )
        row = (
            await db.execute(
                select(WhatsAppTemplate).where(
                    WhatsAppTemplate.organization_id == org_id,
                    WhatsAppTemplate.whatsapp_account_db_id == waba.id,
                    WhatsAppTemplate.name == validated["name"],
                    WhatsAppTemplate.language == validated["language"],
                    WhatsAppTemplate.is_deleted.is_(False),
                )
            )
        ).scalar_one_or_none()
        qs = item.get("quality_score")
        q_val = str(qs.get("score") if isinstance(qs, dict) else (qs or "UNKNOWN"))
        if row is None:
            row = WhatsAppTemplate(
                id=uuid.uuid4(),
                organization_id=org_id,
                whatsapp_account_db_id=waba.id,
                external_template_id=str(item.get("id") or "") or None,
                name=validated["name"],
                language=validated["language"],
                category=validated["category"],
                status=str(item.get("status") or WhatsAppTemplateStatus.PENDING.value).upper(),
                quality_score=q_val.upper(),
                header_type=str(header_comp.get("format") or "").upper() or None,
                body_text=validated["body_text"],
                footer_text=validated["footer_text"],
                components_json=validated["components"],
                variable_names_json=validated["variable_names"],
                last_synced_at=now,
                raw_metadata=item,
            )
            db.add(row)
        else:
            row.external_template_id = str(item.get("id") or row.external_template_id or "") or None
            row.status = str(item.get("status") or row.status).upper()
            row.quality_score = q_val.upper()
            row.components_json = validated["components"]
            row.body_text = validated["body_text"]
            row.footer_text = validated["footer_text"]
            row.variable_names_json = validated["variable_names"]
            row.last_synced_at = now
        out.append(row)

    _record_sync_log(
        db,
        organization_id=org_id,
        whatsapp_account_db_id=waba.id,
        sync_type="TEMPLATES",
        status_val="SUCCEEDED",
        items_processed=len(out),
        api_calls_made=1,
    )
    await db.commit()
    return out


async def create_template(
    db: AsyncSession,
    dto: WhatsAppTemplateCreateRequestDTO,
    tenant_context: TenantContext,
) -> WhatsAppTemplate:
    if not tenant_context.has_permission(Permission.WHATSAPP_TEMPLATES_MANAGE.value):
        raise PermissionDeniedException(Permission.WHATSAPP_TEMPLATES_MANAGE.value)
    org_id = tenant_context.organization.id
    waba = (
        await db.execute(
            select(WhatsAppAccount).where(
                WhatsAppAccount.id == dto.whatsapp_account_db_id,
                WhatsAppAccount.organization_id == org_id,
                WhatsAppAccount.is_deleted.is_(False),
            )
        )
    ).scalar_one_or_none()
    if waba is None:
        raise ResourceNotFoundException("WhatsAppAccount", str(dto.whatsapp_account_db_id))

    tpl_count = int(
        (
            await db.execute(
                select(func.count())
                .select_from(WhatsAppTemplate)
                .where(
                    WhatsAppTemplate.organization_id == org_id,
                    WhatsAppTemplate.is_deleted.is_(False),
                )
            )
        ).scalar_one()
    )
    await _enforce_optional_whatsapp_entitlement(
        db,
        organization_id=org_id,
        feature_key="whatsapp.templates.max",
        units=1,
        active_count=tpl_count,
    )

    spec = validate_template_definition(
        name=dto.name,
        language=dto.language,
        category=dto.category,
        body_text=dto.body_text,
        footer_text=dto.footer_text,
        components=dto.components,
    )
    existing = (
        await db.execute(
            select(WhatsAppTemplate).where(
                WhatsAppTemplate.organization_id == org_id,
                WhatsAppTemplate.whatsapp_account_db_id == waba.id,
                WhatsAppTemplate.name == spec["name"],
                WhatsAppTemplate.language == spec["language"],
                WhatsAppTemplate.is_deleted.is_(False),
            )
        )
    ).scalar_one_or_none()
    if existing is not None:
        raise ConflictException(
            f"Template '{spec['name']}' ({spec['language']}) already exists on this WABA."
        )

    _, access_token = await _get_connection_and_token(
        db, organization_id=org_id, connection_id=waba.connection_id
    )
    remote = await _get_whatsapp_adapter().create_template(
        waba_id=waba.waba_id,
        access_token=access_token,
        payload={
            "name": spec["name"],
            "language": spec["language"],
            "category": spec["category"],
            "allow_category_change": dto.allow_category_change,
            "components": spec["components"],
        },
    )
    tpl = WhatsAppTemplate(
        id=uuid.uuid4(),
        organization_id=org_id,
        whatsapp_account_db_id=waba.id,
        created_by_user_id=tenant_context.user.id,
        external_template_id=str(remote.get("id") or "") or None,
        name=spec["name"],
        language=spec["language"],
        category=spec["category"],
        sub_category=dto.sub_category,
        status=str(remote.get("status") or WhatsAppTemplateStatus.PENDING.value).upper(),
        quality_score="GREEN",
        header_type=dto.header_type.upper() if dto.header_type else None,
        body_text=spec["body_text"],
        footer_text=spec["footer_text"],
        components_json=spec["components"],
        variable_names_json=spec["variable_names"],
        allow_category_change=dto.allow_category_change,
        last_synced_at=datetime.now(timezone.utc),
        raw_metadata=remote,
    )
    db.add(tpl)
    await db.commit()
    await db.refresh(tpl)
    return tpl


async def delete_template(
    db: AsyncSession,
    *,
    template_id: uuid.UUID,
    confirm: bool,
    tenant_context: TenantContext,
) -> dict[str, Any]:
    if not tenant_context.has_permission(Permission.WHATSAPP_TEMPLATES_MANAGE.value):
        raise PermissionDeniedException(Permission.WHATSAPP_TEMPLATES_MANAGE.value)
    if not confirm:
        raise ValidationException("Deleting a WhatsApp message template requires 'confirm=true'.")
    org_id = tenant_context.organization.id
    tpl = (
        await db.execute(
            select(WhatsAppTemplate).where(
                WhatsAppTemplate.id == template_id,
                WhatsAppTemplate.organization_id == org_id,
                WhatsAppTemplate.is_deleted.is_(False),
            )
        )
    ).scalar_one_or_none()
    if tpl is None:
        raise ResourceNotFoundException("WhatsAppTemplate", str(template_id))
    waba = (
        await db.execute(
            select(WhatsAppAccount).where(WhatsAppAccount.id == tpl.whatsapp_account_db_id)
        )
    ).scalar_one()
    _, access_token = await _get_connection_and_token(
        db, organization_id=org_id, connection_id=waba.connection_id
    )
    await _get_whatsapp_adapter().delete_template(
        waba_id=waba.waba_id,
        access_token=access_token,
        name=tpl.name,
        hsm_id=tpl.external_template_id,
    )
    tpl.is_deleted = True
    tpl.deleted_at = datetime.now(timezone.utc)
    tpl.status = WhatsAppTemplateStatus.PENDING_DELETION.value
    await db.commit()
    return {"deleted": True, "template_id": str(template_id), "name": tpl.name}


# ── Contacts, Opt-In Consent & Conversations ──────────────────────────────────


async def upsert_contact(
    db: AsyncSession,
    dto: WhatsAppContactUpsertRequestDTO,
    tenant_context: TenantContext,
) -> WhatsAppContact:
    if not tenant_context.has_permission(Permission.WHATSAPP_CONTACTS_MANAGE.value):
        raise PermissionDeniedException(Permission.WHATSAPP_CONTACTS_MANAGE.value)
    org_id = tenant_context.organization.id
    if dto.business_id:
        await authorize_business_access(
            db,
            tenant_context,
            business_id=dto.business_id,
            permission=Permission.WHATSAPP_CONTACTS_MANAGE.value,
            location_id=dto.location_id,
        )
    phone_e164 = normalize_e164_phone(dto.phone_e164)
    now = datetime.now(timezone.utc)
    contact = (
        await db.execute(
            select(WhatsAppContact).where(
                WhatsAppContact.organization_id == org_id,
                WhatsAppContact.phone_e164 == phone_e164,
                WhatsAppContact.is_deleted.is_(False),
            )
        )
    ).scalar_one_or_none()
    if contact is None:
        contact = WhatsAppContact(
            id=uuid.uuid4(),
            organization_id=org_id,
            business_id=dto.business_id,
            location_id=dto.location_id,
            phone_e164=phone_e164,
            wa_id=phone_e164.lstrip("+"),
            profile_name=dto.profile_name,
            opt_in_status=dto.opt_in_status,
            opt_in_source=dto.opt_in_source,
            opt_in_at=now if dto.opt_in_status == WhatsAppOptInStatus.OPTED_IN.value else None,
            opt_out_at=now if dto.opt_in_status == WhatsAppOptInStatus.OPTED_OUT.value else None,
            tags_json=list(dto.tags),
        )
        db.add(contact)
    else:
        if dto.profile_name is not None:
            contact.profile_name = dto.profile_name
        if dto.business_id is not None:
            contact.business_id = dto.business_id
        if dto.location_id is not None:
            contact.location_id = dto.location_id
        contact.opt_in_status = dto.opt_in_status
        contact.opt_in_source = dto.opt_in_source or contact.opt_in_source
        if dto.opt_in_status == WhatsAppOptInStatus.OPTED_IN.value:
            contact.opt_in_at = now
        elif dto.opt_in_status == WhatsAppOptInStatus.OPTED_OUT.value:
            contact.opt_out_at = now
        if dto.tags:
            contact.tags_json = list(dict.fromkeys([*contact.tags_json, *dto.tags]))
    await db.commit()
    await db.refresh(contact)
    return contact


async def _get_or_create_contact_and_conversation(
    db: AsyncSession,
    *,
    organization_id: uuid.UUID,
    phone: WhatsAppPhoneNumber,
    phone_e164: str,
    business_id: uuid.UUID | None = None,
    profile_name: str | None = None,
) -> tuple[WhatsAppContact, WhatsAppConversation]:
    contact = (
        await db.execute(
            select(WhatsAppContact).where(
                WhatsAppContact.organization_id == organization_id,
                WhatsAppContact.phone_e164 == phone_e164,
                WhatsAppContact.is_deleted.is_(False),
            )
        )
    ).scalar_one_or_none()
    if contact is None:
        contact = WhatsAppContact(
            id=uuid.uuid4(),
            organization_id=organization_id,
            business_id=business_id,
            phone_e164=phone_e164,
            wa_id=phone_e164.lstrip("+"),
            profile_name=profile_name,
            opt_in_status=WhatsAppOptInStatus.UNKNOWN.value,
        )
        db.add(contact)
        await db.flush()
    elif profile_name and not contact.profile_name:
        contact.profile_name = profile_name

    conv = (
        await db.execute(
            select(WhatsAppConversation).where(
                WhatsAppConversation.organization_id == organization_id,
                WhatsAppConversation.whatsapp_phone_db_id == phone.id,
                WhatsAppConversation.contact_db_id == contact.id,
            )
        )
    ).scalar_one_or_none()
    if conv is None:
        conv = WhatsAppConversation(
            id=uuid.uuid4(),
            organization_id=organization_id,
            whatsapp_phone_db_id=phone.id,
            contact_db_id=contact.id,
            business_id=business_id or contact.business_id,
            status=WhatsAppConversationStatus.OPEN.value,
        )
        db.add(conv)
        await db.flush()
    return contact, conv


# ── S3 Media Staging & Cloud API Upload ───────────────────────────────────────


async def presign_media_upload(
    db: AsyncSession,
    dto: WhatsAppMediaPresignRequestDTO,
    tenant_context: TenantContext,
) -> dict[str, Any]:
    if not tenant_context.has_permission(Permission.WHATSAPP_MESSAGES_SEND.value):
        raise PermissionDeniedException(Permission.WHATSAPP_MESSAGES_SEND.value)
    org_id = tenant_context.organization.id
    phone = (
        await db.execute(
            select(WhatsAppPhoneNumber).where(
                WhatsAppPhoneNumber.id == dto.whatsapp_phone_db_id,
                WhatsAppPhoneNumber.organization_id == org_id,
                WhatsAppPhoneNumber.is_deleted.is_(False),
            )
        )
    ).scalar_one_or_none()
    if phone is None:
        raise ResourceNotFoundException("WhatsAppPhoneNumber", str(dto.whatsapp_phone_db_id))

    kind, norm_mime = validate_whatsapp_media_constraints(
        media_kind=dto.media_kind,
        mime_type=dto.mime_type,
        byte_length=dto.byte_length,
        is_animated_sticker=dto.is_animated_sticker,
    )
    media_id = uuid.uuid4()
    safe_name = dto.filename.replace("/", "_").replace("..", "_")
    s3_key = f"tenants/{org_id}/whatsapp/media/{media_id}/{safe_name}"
    presigned_url = build_presigned_media_url(s3_key, expires_in_seconds=900, method="PUT")

    asset = WhatsAppMediaAsset(
        id=media_id,
        organization_id=org_id,
        whatsapp_phone_db_id=phone.id,
        uploaded_by_user_id=tenant_context.user.id,
        media_kind=kind,
        filename=safe_name,
        mime_type=norm_mime,
        byte_length=dto.byte_length,
        s3_key=s3_key,
        media_ref_token=f"wa_ref_{secrets.token_hex(12)}",
        upload_state=WhatsAppMediaState.PRESIGNED.value,
    )
    db.add(asset)
    await db.commit()
    return {
        "media_asset_id": asset.id,
        "media_ref_token": asset.media_ref_token,
        "media_kind": asset.media_kind,
        "presigned_upload_url": presigned_url,
        "expires_in_seconds": 900,
        "upload_state": asset.upload_state,
    }


async def complete_media_upload(
    db: AsyncSession,
    *,
    media_asset_id: uuid.UUID,
    tenant_context: TenantContext,
    content_base64: str | None = None,
    sha256_checksum: str | None = None,
) -> WhatsAppMediaAsset:
    if not tenant_context.has_permission(Permission.WHATSAPP_MESSAGES_SEND.value):
        raise PermissionDeniedException(Permission.WHATSAPP_MESSAGES_SEND.value)
    org_id = tenant_context.organization.id
    asset = (
        await db.execute(
            select(WhatsAppMediaAsset).where(
                WhatsAppMediaAsset.id == media_asset_id,
                WhatsAppMediaAsset.organization_id == org_id,
            )
        )
    ).scalar_one_or_none()
    if asset is None:
        raise ResourceNotFoundException("WhatsAppMediaAsset", str(media_asset_id))
    phone = (
        await db.execute(
            select(WhatsAppPhoneNumber).where(
                WhatsAppPhoneNumber.id == asset.whatsapp_phone_db_id,
                WhatsAppPhoneNumber.organization_id == org_id,
            )
        )
    ).scalar_one()

    settings = get_settings()
    raw_bytes = b""
    if content_base64:
        try:
            raw_bytes = base64.b64decode(content_base64)
            await put_and_get_object(asset.s3_key, raw_bytes, content_type=asset.mime_type)
        except Exception:
            pass
    elif not (
        settings.ENABLE_SANDBOX_MODE
        or settings.ENVIRONMENT in ("development", "testing", "sandbox")
    ):
        exists, length, _ = await head_object(asset.s3_key)
        if not exists or length <= 0:
            raise ValidationException(
                "Media binary has not finished uploading to S3 staging bucket."
            )

    _, access_token = await _get_connection_and_token(
        db, organization_id=org_id, connection_id=phone.connection_id
    )
    meta_res = await _get_whatsapp_adapter().upload_media(
        phone_number_id=phone.phone_number_id,
        access_token=access_token,
        filename=asset.filename,
        mime_type=asset.mime_type,
        content_bytes=raw_bytes or b"mock_media_payload",
    )
    asset.wa_media_id = str(meta_res.get("id") or "")
    asset.sha256_checksum = sha256_checksum or asset.sha256_checksum
    asset.upload_state = WhatsAppMediaState.UPLOADED.value
    asset.expires_at = datetime.now(timezone.utc) + timedelta(days=30)
    await db.commit()
    await db.refresh(asset)
    return asset


# ── Cloud API Messaging & 24h Window Engine ───────────────────────────────────


async def send_message(
    db: AsyncSession,
    dto: WhatsAppSendMessageRequestDTO,
    tenant_context: TenantContext,
    *,
    idempotency_key: str | None = None,
    campaign_db_id: uuid.UUID | None = None,
) -> WhatsAppMessage:
    """
    Sends a Cloud API message with strict pre-flight policy guards:
    - Idempotency deduplication
    - 24h Customer Service Window check (blocks free-form/interactive outside 24h -> 131047 protection)
    - Approved template validation + opt-in enforcement + 131049 cooldown protection
    - Rate limiting & circuit breaker + two-phase wallet reservation & settlement
    """
    if not tenant_context.has_permission(Permission.WHATSAPP_MESSAGES_SEND.value):
        raise PermissionDeniedException(Permission.WHATSAPP_MESSAGES_SEND.value)
    org_id = tenant_context.organization.id
    if idempotency_key:
        existing_msg = (
            await db.execute(
                select(WhatsAppMessage).where(
                    WhatsAppMessage.organization_id == org_id,
                    WhatsAppMessage.idempotency_key == idempotency_key,
                )
            )
        ).scalar_one_or_none()
        if existing_msg is not None:
            return existing_msg

    if dto.business_id:
        await authorize_business_access(
            db,
            tenant_context,
            business_id=dto.business_id,
            permission=Permission.WHATSAPP_MESSAGES_SEND.value,
        )

    phone = (
        await db.execute(
            select(WhatsAppPhoneNumber).where(
                WhatsAppPhoneNumber.id == dto.whatsapp_phone_db_id,
                WhatsAppPhoneNumber.organization_id == org_id,
                WhatsAppPhoneNumber.is_deleted.is_(False),
            )
        )
    ).scalar_one_or_none()
    if phone is None:
        raise ResourceNotFoundException("WhatsAppPhoneNumber", str(dto.whatsapp_phone_db_id))

    scopes = await _get_connection_scopes(db, connection_id=phone.connection_id)
    if scopes and not has_required_whatsapp_scopes(scopes, [WHATSAPP_SCOPE_MESSAGING]):
        raise PermissionDeniedException(WHATSAPP_SCOPE_MESSAGING)

    to_e164 = normalize_e164_phone(dto.to_phone_e164)
    contact, conv = await _get_or_create_contact_and_conversation(
        db,
        organization_id=org_id,
        phone=phone,
        phone_e164=to_e164,
        business_id=dto.business_id,
    )
    now = datetime.now(timezone.utc)
    if dto.simulate_inbound_open_window:
        csw, _ = compute_window_deadlines(now)
        conv.last_inbound_at = now
        conv.window_expires_at = csw
        contact.last_inbound_at = now
        if contact.opt_in_status == WhatsAppOptInStatus.UNKNOWN.value:
            contact.opt_in_status = WhatsAppOptInStatus.OPTED_IN.value
            contact.opt_in_source = "INBOUND_CONVERSATION"
            contact.opt_in_at = now

    csw_open = is_customer_service_window_open(conv.window_expires_at, now=now)
    fep_open = is_free_entry_point_active(conv.free_entry_point_expires_at, now=now)
    mtype = dto.message_type.lower()

    template_row: WhatsAppTemplate | None = None
    media_row: WhatsAppMediaAsset | None = None
    pricing_category = "SERVICE"
    wa_payload: dict[str, Any] = {"to": to_e164.lstrip("+"), "type": mtype}
    preview_text = ""

    if mtype == WhatsAppMessageType.TEMPLATE.value:
        if not dto.template_id:
            raise ValidationException("Template message dispatch requires 'template_id'.")
        template_row = (
            await db.execute(
                select(WhatsAppTemplate).where(
                    WhatsAppTemplate.id == dto.template_id,
                    WhatsAppTemplate.organization_id == org_id,
                    WhatsAppTemplate.is_deleted.is_(False),
                )
            )
        ).scalar_one_or_none()
        if template_row is None:
            raise ResourceNotFoundException("WhatsAppTemplate", str(dto.template_id))
        if template_row.status != WhatsAppTemplateStatus.APPROVED.value:
            raise BasePlatformException(
                message=(
                    f"Template '{template_row.name}' cannot be sent while status is "
                    f"'{template_row.status}' (must be APPROVED)."
                ),
                code="WHATSAPP_TEMPLATE_NOT_APPROVED",
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            )
        pricing_category = "FREE_ENTRY_POINT" if fep_open else template_row.category
        if template_row.category == WhatsAppTemplateCategory.MARKETING.value:
            if contact.opt_in_status == WhatsAppOptInStatus.OPTED_OUT.value:
                raise BasePlatformException(
                    message="Recipient contact has opted out (STOP); marketing messages prohibited.",
                    code="WHATSAPP_CONTACT_OPTED_OUT",
                    status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                )
            if contact.opt_in_status != WhatsAppOptInStatus.OPTED_IN.value:
                raise BasePlatformException(
                    message="Explicit OPTED_IN consent is required before sending MARKETING templates.",
                    code="WHATSAPP_OPT_IN_REQUIRED",
                    status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                )
            if contact.marketing_cooldown_until and contact.marketing_cooldown_until > now:
                raise BasePlatformException(
                    message=(
                        "Recipient is in 24h Meta frequency-cap cooldown after 131049; "
                        "marketing dispatch skipped without retry or billing."
                    ),
                    code="WHATSAPP_FREQUENCY_CAPPED_131049",
                    status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                )

        body_params = [
            {"type": "text", "text": str(dto.template_variables[k])}
            for k in sorted(dto.template_variables.keys())
        ]
        tpl_components = [{"type": "body", "parameters": body_params}] if body_params else []
        wa_payload["template"] = {
            "name": template_row.name,
            "language": {"code": template_row.language},
            "components": tpl_components,
        }
        preview_text = f"[Template:{template_row.name}] {template_row.body_text[:120]}"

    else:
        # Strict 24h Customer Service Window enforcement for all non-template outbound messages
        if not csw_open and not fep_open:
            raise WhatsAppProviderException(
                "24-hour Customer Service Window is closed for this contact (would fail with 131047). "
                "Send a Meta-approved template message instead.",
                code="WHATSAPP_24H_WINDOW_CLOSED",
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                wa_error_code=131047,
            )
        if contact.opt_in_status == WhatsAppOptInStatus.OPTED_OUT.value:
            raise BasePlatformException(
                message="Recipient opted out; outbound dispatch blocked.",
                code="WHATSAPP_CONTACT_OPTED_OUT",
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            )
        pricing_category = "FREE_ENTRY_POINT" if fep_open else "SERVICE"

        if mtype == WhatsAppMessageType.TEXT.value:
            if not dto.text_body or not dto.text_body.strip():
                raise ValidationException("Text message requires non-empty 'text_body'.")
            wa_payload["text"] = {"preview_url": True, "body": dto.text_body.strip()}
            preview_text = dto.text_body.strip()[:200]
        elif mtype == WhatsAppMessageType.INTERACTIVE.value:
            inter = validate_interactive_payload(dto.interactive or {})
            wa_payload["interactive"] = inter
            preview_text = f"[Interactive:{inter.get('type')}]"
        elif mtype in ("image", "video", "audio", "document", "sticker"):
            media_obj: dict[str, Any] = {}
            if dto.media_asset_id:
                media_row = (
                    await db.execute(
                        select(WhatsAppMediaAsset).where(
                            WhatsAppMediaAsset.id == dto.media_asset_id,
                            WhatsAppMediaAsset.organization_id == org_id,
                        )
                    )
                ).scalar_one_or_none()
                if media_row is None or not media_row.wa_media_id:
                    raise ValidationException(
                        "Referenced WhatsAppMediaAsset is missing or not yet uploaded to Cloud API."
                    )
                media_obj["id"] = media_row.wa_media_id
            elif dto.media_url:
                await validate_whatsapp_external_url(dto.media_url, allow_local_mock=True)
                media_obj["link"] = dto.media_url
            else:
                raise ValidationException(
                    f"Media message '{mtype}' requires either 'media_asset_id' or HTTPS 'media_url'."
                )
            if dto.caption and mtype in ("image", "video", "document"):
                media_obj["caption"] = dto.caption
            wa_payload[mtype] = media_obj
            preview_text = f"[{mtype.upper()}] {dto.caption or ''}".strip()[:200]
        elif mtype == WhatsAppMessageType.LOCATION.value:
            if not dto.location_payload or "latitude" not in dto.location_payload:
                raise ValidationException(
                    "Location message requires 'location_payload' with latitude/longitude."
                )
            wa_payload["location"] = dto.location_payload
            preview_text = "[Location]"
        elif mtype == WhatsAppMessageType.CONTACTS.value:
            if not dto.contacts_payload:
                raise ValidationException("Contacts message requires 'contacts_payload'.")
            wa_payload["contacts"] = dto.contacts_payload
            preview_text = "[Contact Card]"

    if dto.reply_to_wa_message_id:
        wa_payload["context"] = {"message_id": dto.reply_to_wa_message_id}

    # Entitlement quota + Rate-limit + Two-phase prepaid wallet reservation
    await _enforce_optional_whatsapp_entitlement(
        db, organization_id=org_id, feature_key="whatsapp.messages.monthly", units=1
    )
    conn, access_token = await _get_connection_and_token(
        db, organization_id=org_id, connection_id=phone.connection_id
    )
    rl_state = await check_and_consume_rate_limit(
        db,
        organization_id=org_id,
        provider_id=conn.provider_id,
        provider_key=ProviderKey.WHATSAPP_BUSINESS.value,
        connection_id=conn.id,
        max_requests_per_window=max(1, (phone.throughput_mps or 80) * 60),
        window_seconds=60,
    )

    est_cost = estimate_message_cost_usd(
        pricing_category,
        within_free_entry_point=fep_open,
        within_csw=csw_open,
    )
    await _reserve_wallet_for_message(
        db,
        organization_id=org_id,
        estimated_cost=est_cost,
        description=f"Reserve {pricing_category} WhatsApp message to {to_e164}",
        idempotency_key=idempotency_key,
    )

    msg = WhatsAppMessage(
        id=uuid.uuid4(),
        organization_id=org_id,
        conversation_db_id=conv.id,
        whatsapp_phone_db_id=phone.id,
        contact_db_id=contact.id,
        template_db_id=template_row.id if template_row else None,
        media_asset_db_id=media_row.id if media_row else None,
        campaign_db_id=campaign_db_id,
        sent_by_user_id=tenant_context.user.id,
        direction=WhatsAppMessageDirection.OUTBOUND.value,
        message_type=mtype,
        idempotency_key=idempotency_key,
        delivery_status=WhatsAppDeliveryStatus.QUEUED.value,
        pricing_category=pricing_category,
        estimated_cost_usd=est_cost,
        billed_cost_usd=Decimal("0.000000"),
        is_billable=est_cost > Decimal("0"),
        text_body=dto.text_body or (template_row.body_text if template_row else None),
        payload_json=wa_payload,
    )
    db.add(msg)
    await db.flush()

    try:
        res = await _get_whatsapp_adapter().send_message(
            phone_number_id=phone.phone_number_id,
            access_token=access_token,
            payload=wa_payload,
            idempotency_hint=idempotency_key or str(msg.id),
        )
        await record_rate_limit_outcome(db, rl_state, success=True)
    except WhatsAppProviderException as exc:
        _, should_retry = classify_provider_error(
            status_code=exc.status_code, error_code=exc.code, message=exc.message
        )
        await record_rate_limit_outcome(
            db,
            rl_state,
            success=False,
            retry_after_seconds=exc.retry_after_seconds if should_retry else None,
        )
        err_code_str = str(exc.wa_error_code or exc.code)
        msg.delivery_status = (
            WhatsAppDeliveryStatus.SUPPRESSED.value
            if exc.wa_error_code == 131049
            else WhatsAppDeliveryStatus.FAILED.value
        )
        msg.error_code = err_code_str
        msg.error_message = exc.message[:500]
        msg.failed_at = now
        if exc.wa_error_code == 131049:
            contact.marketing_cooldown_until = now + timedelta(hours=24)
        await _finalize_wallet_for_message(
            db, msg=msg, settle=False, refund_reason_code=err_code_str
        )
        _emit_notification(
            db,
            organization_id=org_id,
            whatsapp_phone_db_id=phone.id,
            conversation_db_id=conv.id,
            notification_type=WhatsAppNotificationType.DELIVERY_FAILED.value,
            severity="WARNING" if exc.wa_error_code == 131049 else "ERROR",
            title=f"WhatsApp Dispatch Failed ({err_code_str})",
            message=exc.message,
        )
        await db.commit()
        raise

    msgs_arr = list(res.get("messages") or [])
    wamid = str(msgs_arr[0].get("id")) if msgs_arr else f"wamid.{msg.id}"
    msg.wa_message_id = wamid
    msg.delivery_status = WhatsAppDeliveryStatus.SENT.value
    msg.sent_at = now
    contact.last_outbound_at = now
    conv.last_message_at = now
    conv.last_message_preview = preview_text or f"[{mtype}]"
    await _finalize_wallet_for_message(db, msg=msg, settle=True)
    int_services._record_integration_audit(
        db,
        organization_id=org_id,
        connection_id=phone.connection_id,
        action="whatsapp:message_sent",
        resource_type="whatsapp_message",
        resource_id=str(msg.id),
        actor_user_id=tenant_context.user.id,
        payload={
            "message_type": mtype,
            "pricing_category": pricing_category,
            "wa_message_id": wamid,
        },
    )
    await db.commit()
    await db.refresh(msg)
    return msg


# ── Campaigns & Scheduled Broadcasts ──────────────────────────────────────────


async def create_campaign(
    db: AsyncSession,
    dto: WhatsAppCampaignCreateRequestDTO,
    tenant_context: TenantContext,
    *,
    idempotency_key: str | None = None,
) -> WhatsAppCampaign:
    if not tenant_context.has_permission(Permission.WHATSAPP_CAMPAIGNS_MANAGE.value):
        raise PermissionDeniedException(Permission.WHATSAPP_CAMPAIGNS_MANAGE.value)
    org_id = tenant_context.organization.id
    if idempotency_key:
        dup = (
            await db.execute(
                select(WhatsAppCampaign).where(
                    WhatsAppCampaign.organization_id == org_id,
                    WhatsAppCampaign.idempotency_key == idempotency_key,
                    WhatsAppCampaign.is_deleted.is_(False),
                )
            )
        ).scalar_one_or_none()
        if dup is not None:
            return dup

    if dto.business_id:
        await authorize_business_access(
            db,
            tenant_context,
            business_id=dto.business_id,
            permission=Permission.WHATSAPP_CAMPAIGNS_MANAGE.value,
        )
    await _enforce_optional_whatsapp_entitlement(
        db, organization_id=org_id, feature_key="whatsapp.campaigns.monthly", units=1
    )

    phone = (
        await db.execute(
            select(WhatsAppPhoneNumber).where(
                WhatsAppPhoneNumber.id == dto.whatsapp_phone_db_id,
                WhatsAppPhoneNumber.organization_id == org_id,
                WhatsAppPhoneNumber.is_deleted.is_(False),
            )
        )
    ).scalar_one_or_none()
    if phone is None:
        raise ResourceNotFoundException("WhatsAppPhoneNumber", str(dto.whatsapp_phone_db_id))
    tpl = (
        await db.execute(
            select(WhatsAppTemplate).where(
                WhatsAppTemplate.id == dto.template_db_id,
                WhatsAppTemplate.organization_id == org_id,
                WhatsAppTemplate.is_deleted.is_(False),
            )
        )
    ).scalar_one_or_none()
    if tpl is None:
        raise ResourceNotFoundException("WhatsAppTemplate", str(dto.template_db_id))
    if tpl.status != WhatsAppTemplateStatus.APPROVED.value:
        raise ValidationException(
            f"Campaign template '{tpl.name}' must have Meta status APPROVED before launch."
        )

    validate_campaign_pacing(dto.min_delay_seconds, dto.max_delay_seconds)
    contacts_by_id: dict[uuid.UUID, WhatsAppContact] = {}
    recipient_vars_by_contact_id: dict[uuid.UUID, dict[str, Any]] = {}

    if dto.recipient_contact_ids:
        existing_contacts = list(
            (
                await db.execute(
                    select(WhatsAppContact).where(
                        WhatsAppContact.organization_id == org_id,
                        WhatsAppContact.id.in_(list(dict.fromkeys(dto.recipient_contact_ids))),
                        WhatsAppContact.is_deleted.is_(False),
                    )
                )
            )
            .scalars()
            .all()
        )
        for c in existing_contacts:
            contacts_by_id[c.id] = c
            recipient_vars_by_contact_id[c.id] = {
                **dict(dto.variables_payload),
                **({"name": c.profile_name} if c.profile_name else {}),
            }

    if dto.recipient_rows:
        for row_in in dto.recipient_rows:
            norm_phone = normalize_e164_phone(row_in.phone_e164)
            contact = (
                await db.execute(
                    select(WhatsAppContact).where(
                        WhatsAppContact.organization_id == org_id,
                        WhatsAppContact.phone_e164 == norm_phone,
                        WhatsAppContact.is_deleted.is_(False),
                    )
                )
            ).scalar_one_or_none()
            if contact is None:
                contact = WhatsAppContact(
                    id=uuid.uuid4(),
                    organization_id=org_id,
                    business_id=dto.business_id,
                    phone_e164=norm_phone,
                    wa_id=norm_phone.lstrip("+"),
                    profile_name=row_in.profile_name,
                    opt_in_status=WhatsAppOptInStatus.OPTED_IN.value,
                    opt_in_source="BULK_CAMPAIGN_IMPORT",
                    opt_in_at=datetime.now(timezone.utc),
                    tags_json=["bulk-import"],
                )
                db.add(contact)
                await db.flush()
            elif row_in.profile_name and not contact.profile_name:
                contact.profile_name = row_in.profile_name
            contacts_by_id[contact.id] = contact
            merged_vars = dict(dto.variables_payload)
            if contact.profile_name:
                merged_vars.setdefault("name", contact.profile_name)
            merged_vars.update(dict(row_in.variables or {}))
            recipient_vars_by_contact_id[contact.id] = merged_vars

    contacts = list(contacts_by_id.values())
    if not contacts:
        raise ValidationException("No valid contacts or recipient rows provided for campaign.")

    valid_rotation_ids: list[str] = []
    if dto.rotation_phone_ids:
        rot_phones = list(
            (
                await db.execute(
                    select(WhatsAppPhoneNumber.id).where(
                        WhatsAppPhoneNumber.organization_id == org_id,
                        WhatsAppPhoneNumber.id.in_(list(dict.fromkeys(dto.rotation_phone_ids))),
                        WhatsAppPhoneNumber.is_deleted.is_(False),
                    )
                )
            )
            .scalars()
            .all()
        )
        valid_rotation_ids = [str(pid) for pid in rot_phones]

    init_status = (
        WhatsAppCampaignStatus.SCHEDULED.value
        if (dto.scheduled_for or dto.dispatch_immediately)
        else WhatsAppCampaignStatus.DRAFT.value
    )
    camp = WhatsAppCampaign(
        id=uuid.uuid4(),
        organization_id=org_id,
        whatsapp_phone_db_id=phone.id,
        template_db_id=tpl.id,
        business_id=dto.business_id,
        created_by_user_id=tenant_context.user.id,
        name=dto.name.strip(),
        status=init_status,
        scheduled_for=dto.scheduled_for
        or (datetime.now(timezone.utc) if dto.dispatch_immediately else None),
        timezone_name=(dto.timezone_name or "UTC").strip()[:64],
        min_delay_seconds=dto.min_delay_seconds,
        max_delay_seconds=dto.max_delay_seconds,
        batch_size=dto.batch_size,
        batch_break_seconds=dto.batch_break_seconds,
        daily_send_cap=dto.daily_send_cap,
        warmup_enabled=dto.warmup_enabled,
        auto_pause_on_quality_drop=dto.auto_pause_on_quality_drop,
        rotation_phone_ids_json=valid_rotation_ids,
        variables_payload_json=dict(dto.variables_payload),
        total_recipients=len(contacts),
        idempotency_key=idempotency_key,
    )
    db.add(camp)
    await db.flush()

    skipped = 0
    for c in contacts:
        opt_ok = c.opt_in_status == WhatsAppOptInStatus.OPTED_IN.value
        if tpl.category == WhatsAppTemplateCategory.MARKETING.value and not opt_ok:
            recip_status = WhatsAppRecipientStatus.SKIPPED_OPT_OUT.value
            skipped += 1
        elif c.opt_in_status == WhatsAppOptInStatus.OPTED_OUT.value:
            recip_status = WhatsAppRecipientStatus.SKIPPED_OPT_OUT.value
            skipped += 1
        else:
            recip_status = WhatsAppRecipientStatus.PENDING.value
        db.add(
            WhatsAppCampaignRecipient(
                id=uuid.uuid4(),
                organization_id=org_id,
                campaign_db_id=camp.id,
                contact_db_id=c.id,
                recipient_phone_e164=c.phone_e164,
                status=recip_status,
                resolved_vars_json=recipient_vars_by_contact_id.get(
                    c.id, dict(dto.variables_payload)
                ),
            )
        )
    camp.opt_out_skipped_count = skipped
    await db.commit()
    await db.refresh(camp)

    if dto.dispatch_immediately:
        camp = await dispatch_campaign(db, campaign_id=camp.id, tenant_context=tenant_context)
    return camp


async def dispatch_campaign(
    db: AsyncSession,
    *,
    campaign_id: uuid.UUID,
    tenant_context: TenantContext,
) -> WhatsAppCampaign:
    org_id = tenant_context.organization.id
    camp = (
        await db.execute(
            select(WhatsAppCampaign).where(
                WhatsAppCampaign.id == campaign_id,
                WhatsAppCampaign.organization_id == org_id,
                WhatsAppCampaign.is_deleted.is_(False),
            )
        )
    ).scalar_one_or_none()
    if camp is None:
        raise ResourceNotFoundException("WhatsAppCampaign", str(campaign_id))
    if camp.status == WhatsAppCampaignStatus.CANCELLED.value:
        raise ConflictException("Cancelled campaign cannot be dispatched.")
    if camp.status == WhatsAppCampaignStatus.PAUSED.value:
        raise ConflictException("Paused campaign must be resumed before dispatch.")

    # Auto-pause guard when primary sender quality drops to RED
    primary_phone = (
        await db.execute(
            select(WhatsAppPhoneNumber).where(
                WhatsAppPhoneNumber.id == camp.whatsapp_phone_db_id,
                WhatsAppPhoneNumber.organization_id == org_id,
            )
        )
    ).scalar_one_or_none()
    if (
        camp.auto_pause_on_quality_drop
        and primary_phone is not None
        and str(primary_phone.quality_rating or "").upper() == "RED"
    ):
        camp.status = WhatsAppCampaignStatus.PAUSED.value
        camp.paused_reason = "AUTO_PAUSED_QUALITY_RATING_RED"
        await db.commit()
        await db.refresh(camp)
        return camp

    now = datetime.now(timezone.utc)
    camp.status = WhatsAppCampaignStatus.DISPATCHING.value
    camp.started_at = camp.started_at or now
    camp.paused_reason = None
    recipients = list(
        (
            await db.execute(
                select(WhatsAppCampaignRecipient).where(
                    WhatsAppCampaignRecipient.campaign_db_id == camp.id,
                    WhatsAppCampaignRecipient.organization_id == org_id,
                    WhatsAppCampaignRecipient.status == WhatsAppRecipientStatus.PENDING.value,
                )
            )
        )
        .scalars()
        .all()
    )

    sender_pool: list[uuid.UUID] = [camp.whatsapp_phone_db_id]
    for raw_pid in camp.rotation_phone_ids_json or []:
        try:
            pid = uuid.UUID(str(raw_pid))
            if pid not in sender_pool:
                sender_pool.append(pid)
        except ValueError:
            continue

    dispatched_this_run = 0
    cap_hit = False
    for idx, rec in enumerate(recipients):
        if camp.daily_send_cap is not None and (camp.sent_count >= camp.daily_send_cap):
            cap_hit = True
            break
        selected_phone_id = sender_pool[idx % len(sender_pool)]
        send_dto = WhatsAppSendMessageRequestDTO(
            whatsapp_phone_db_id=selected_phone_id,
            to_phone_e164=rec.recipient_phone_e164,
            message_type="template",
            template_id=camp.template_db_id,
            template_variables=rec.resolved_vars_json,
            business_id=camp.business_id,
        )
        try:
            msg = await send_message(
                db,
                send_dto,
                tenant_context,
                idempotency_key=f"wa_camp_{camp.id}_{rec.id}",
                campaign_db_id=camp.id,
            )
            rec.message_db_id = msg.id
            rec.status = WhatsAppRecipientStatus.DISPATCHED.value
            camp.sent_count += 1
            dispatched_this_run += 1
        except BasePlatformException as exc:
            err_code = str(getattr(exc, "wa_error_code", None) or exc.code)
            rec.error_code = err_code
            if "131049" in err_code:
                rec.status = WhatsAppRecipientStatus.SUPPRESSED_131049.value
                camp.suppressed_131049_count += 1
            elif "OPTED_OUT" in err_code or "OPT_IN" in err_code:
                rec.status = WhatsAppRecipientStatus.SKIPPED_OPT_OUT.value
                camp.opt_out_skipped_count += 1
            else:
                rec.status = WhatsAppRecipientStatus.FAILED.value
                camp.failed_count += 1

    if cap_hit:
        camp.status = WhatsAppCampaignStatus.PAUSED.value
        camp.paused_reason = f"DAILY_SEND_CAP_REACHED ({camp.daily_send_cap})"
    else:
        camp.completed_at = datetime.now(timezone.utc)
        camp.status = (
            WhatsAppCampaignStatus.PARTIAL_FAILURE.value
            if camp.failed_count > 0
            else WhatsAppCampaignStatus.COMPLETED.value
        )
    await db.commit()
    await db.refresh(camp)
    return camp


async def pause_campaign(
    db: AsyncSession,
    *,
    campaign_id: uuid.UUID,
    dto: WhatsAppCampaignPauseRequestDTO,
    tenant_context: TenantContext,
) -> WhatsAppCampaign:
    if not tenant_context.has_permission(Permission.WHATSAPP_CAMPAIGNS_MANAGE.value):
        raise PermissionDeniedException(Permission.WHATSAPP_CAMPAIGNS_MANAGE.value)
    camp = (
        await db.execute(
            select(WhatsAppCampaign).where(
                WhatsAppCampaign.id == campaign_id,
                WhatsAppCampaign.organization_id == tenant_context.organization.id,
                WhatsAppCampaign.is_deleted.is_(False),
            )
        )
    ).scalar_one_or_none()
    if camp is None:
        raise ResourceNotFoundException("WhatsAppCampaign", str(campaign_id))
    if camp.status in {
        WhatsAppCampaignStatus.COMPLETED.value,
        WhatsAppCampaignStatus.CANCELLED.value,
    }:
        raise ConflictException(f"Cannot pause campaign in status '{camp.status}'.")
    camp.status = WhatsAppCampaignStatus.PAUSED.value
    camp.paused_reason = (dto.reason or "Manual operator pause").strip()[:255]
    await db.commit()
    await db.refresh(camp)
    return camp


async def resume_campaign(
    db: AsyncSession,
    *,
    campaign_id: uuid.UUID,
    tenant_context: TenantContext,
) -> WhatsAppCampaign:
    if not tenant_context.has_permission(Permission.WHATSAPP_CAMPAIGNS_MANAGE.value):
        raise PermissionDeniedException(Permission.WHATSAPP_CAMPAIGNS_MANAGE.value)
    camp = (
        await db.execute(
            select(WhatsAppCampaign).where(
                WhatsAppCampaign.id == campaign_id,
                WhatsAppCampaign.organization_id == tenant_context.organization.id,
                WhatsAppCampaign.is_deleted.is_(False),
            )
        )
    ).scalar_one_or_none()
    if camp is None:
        raise ResourceNotFoundException("WhatsAppCampaign", str(campaign_id))
    if camp.status != WhatsAppCampaignStatus.PAUSED.value:
        raise ConflictException(f"Only PAUSED campaigns can be resumed (got '{camp.status}').")
    camp.status = WhatsAppCampaignStatus.SCHEDULED.value
    camp.paused_reason = None
    await db.commit()
    await db.refresh(camp)
    return camp


async def cancel_campaign(
    db: AsyncSession,
    *,
    campaign_id: uuid.UUID,
    tenant_context: TenantContext,
) -> WhatsAppCampaign:
    if not tenant_context.has_permission(Permission.WHATSAPP_CAMPAIGNS_MANAGE.value):
        raise PermissionDeniedException(Permission.WHATSAPP_CAMPAIGNS_MANAGE.value)
    camp = (
        await db.execute(
            select(WhatsAppCampaign).where(
                WhatsAppCampaign.id == campaign_id,
                WhatsAppCampaign.organization_id == tenant_context.organization.id,
                WhatsAppCampaign.is_deleted.is_(False),
            )
        )
    ).scalar_one_or_none()
    if camp is None:
        raise ResourceNotFoundException("WhatsAppCampaign", str(campaign_id))
    if camp.status == WhatsAppCampaignStatus.COMPLETED.value:
        raise ConflictException("Completed campaign cannot be cancelled.")
    camp.status = WhatsAppCampaignStatus.CANCELLED.value
    camp.paused_reason = "CANCELLED_BY_OPERATOR"
    await db.commit()
    await db.refresh(camp)
    return camp


async def get_campaign_funnel(
    db: AsyncSession,
    *,
    campaign_id: uuid.UUID,
    tenant_context: TenantContext,
) -> WhatsAppCampaignFunnelDTO:
    if not tenant_context.has_permission(Permission.WHATSAPP_VIEW.value):
        raise PermissionDeniedException(Permission.WHATSAPP_VIEW.value)
    org_id = tenant_context.organization.id
    camp = (
        await db.execute(
            select(WhatsAppCampaign).where(
                WhatsAppCampaign.id == campaign_id,
                WhatsAppCampaign.organization_id == org_id,
                WhatsAppCampaign.is_deleted.is_(False),
            )
        )
    ).scalar_one_or_none()
    if camp is None:
        raise ResourceNotFoundException("WhatsAppCampaign", str(campaign_id))

    recipients = list(
        (
            await db.execute(
                select(WhatsAppCampaignRecipient).where(
                    WhatsAppCampaignRecipient.organization_id == org_id,
                    WhatsAppCampaignRecipient.campaign_db_id == campaign_id,
                )
            )
        )
        .scalars()
        .all()
    )
    pending_count = sum(1 for r in recipients if r.status == WhatsAppRecipientStatus.PENDING.value)
    sent_count = max(
        camp.sent_count,
        sum(
            1
            for r in recipients
            if r.status
            in {
                WhatsAppRecipientStatus.DISPATCHED.value,
                WhatsAppRecipientStatus.DELIVERED.value,
                WhatsAppRecipientStatus.READ.value,
            }
        ),
    )
    delivered_count = max(
        camp.delivered_count,
        sum(
            1
            for r in recipients
            if r.status
            in {WhatsAppRecipientStatus.DELIVERED.value, WhatsAppRecipientStatus.READ.value}
        ),
    )
    read_count = max(
        camp.read_count,
        sum(1 for r in recipients if r.status == WhatsAppRecipientStatus.READ.value),
    )
    failed_count = max(
        camp.failed_count,
        sum(1 for r in recipients if r.status == WhatsAppRecipientStatus.FAILED.value),
    )
    # Count distinct contacts who sent an inbound message after campaign started
    replied_count = 0
    if camp.started_at and recipients:
        contact_ids = [r.contact_db_id for r in recipients]
        replied_count = int(
            (
                await db.execute(
                    select(func.count(func.distinct(WhatsAppMessage.contact_db_id))).where(
                        WhatsAppMessage.organization_id == org_id,
                        WhatsAppMessage.contact_db_id.in_(contact_ids),
                        WhatsAppMessage.direction == WhatsAppMessageDirection.INBOUND.value,
                        WhatsAppMessage.created_at >= camp.started_at,
                    )
                )
            ).scalar_one()
            or 0
        )

    denom = max(sent_count, 1)
    return WhatsAppCampaignFunnelDTO(
        campaign_id=camp.id,
        campaign_name=camp.name,
        status=camp.status,
        total_recipients=camp.total_recipients,
        pending_count=pending_count,
        sent_count=sent_count,
        delivered_count=delivered_count,
        read_count=read_count,
        replied_count=replied_count,
        failed_count=failed_count,
        suppressed_131049_count=camp.suppressed_131049_count,
        opt_out_skipped_count=camp.opt_out_skipped_count,
        delivery_rate_pct=round((delivered_count / denom) * 100, 1) if sent_count else 0.0,
        read_rate_pct=round((read_count / denom) * 100, 1) if sent_count else 0.0,
        reply_rate_pct=round((replied_count / denom) * 100, 1) if sent_count else 0.0,
        failure_rate_pct=round((failed_count / max(camp.total_recipients, 1)) * 100, 1)
        if camp.total_recipients
        else 0.0,
    )


async def export_campaign_recipients_csv(
    db: AsyncSession,
    *,
    campaign_id: uuid.UUID,
    tenant_context: TenantContext,
) -> bytes:
    recipients = await list_campaign_recipients(
        db, campaign_id=campaign_id, tenant_context=tenant_context
    )
    rows = [
        [
            str(r.id),
            r.recipient_phone_e164,
            r.status,
            r.error_code or "",
            r.retry_count,
            str(r.resolved_vars_json or {}),
        ]
        for r in recipients
    ]
    return build_csv_bytes(
        ["recipient_id", "phone_e164", "status", "error_code", "retry_count", "variables"],
        rows,
    )


async def update_contact_opt_status(
    db: AsyncSession,
    *,
    contact_id: uuid.UUID,
    dto: WhatsAppContactOptStatusUpdateDTO,
    tenant_context: TenantContext,
) -> WhatsAppContact:
    if not tenant_context.has_permission(Permission.WHATSAPP_CONTACTS_MANAGE.value):
        raise PermissionDeniedException(Permission.WHATSAPP_CONTACTS_MANAGE.value)
    org_id = tenant_context.organization.id
    contact = (
        await db.execute(
            select(WhatsAppContact).where(
                WhatsAppContact.id == contact_id,
                WhatsAppContact.organization_id == org_id,
                WhatsAppContact.is_deleted.is_(False),
            )
        )
    ).scalar_one_or_none()
    if contact is None:
        raise ResourceNotFoundException("WhatsAppContact", str(contact_id))
    now = datetime.now(timezone.utc)
    next_status = dto.opt_in_status.upper().strip()
    contact.opt_in_status = next_status
    if next_status == WhatsAppOptInStatus.OPTED_OUT.value:
        contact.opt_out_at = now
        contact.opt_out_reason = dto.reason.strip()[:255]
    elif next_status == WhatsAppOptInStatus.OPTED_IN.value:
        contact.opt_in_at = now
        contact.opt_in_source = dto.reason.strip()[:120]
        contact.opt_out_at = None
        contact.opt_out_reason = None
    await db.commit()
    await db.refresh(contact)
    return contact


async def export_opt_outs_csv(
    db: AsyncSession,
    *,
    tenant_context: TenantContext,
) -> bytes:
    if not tenant_context.has_permission(Permission.WHATSAPP_VIEW.value):
        raise PermissionDeniedException(Permission.WHATSAPP_VIEW.value)
    rows_orm = list(
        (
            await db.execute(
                select(WhatsAppContact)
                .where(
                    WhatsAppContact.organization_id == tenant_context.organization.id,
                    WhatsAppContact.is_deleted.is_(False),
                    WhatsAppContact.opt_in_status == WhatsAppOptInStatus.OPTED_OUT.value,
                )
                .order_by(WhatsAppContact.opt_out_at.desc())
            )
        )
        .scalars()
        .all()
    )
    rows = [
        [
            c.phone_e164,
            c.profile_name or "",
            c.opt_in_status,
            c.opt_out_at.isoformat() if c.opt_out_at else "",
            c.opt_out_reason or "",
            ",".join(c.tags_json or []),
        ]
        for c in rows_orm
    ]
    return build_csv_bytes(
        ["phone_e164", "profile_name", "opt_in_status", "opt_out_at", "opt_out_reason", "tags"],
        rows,
    )


def get_official_groups_eligibility() -> WhatsAppGroupsEligibilityDTO:
    settings = get_settings()
    return build_official_groups_eligibility(
        enabled=bool(getattr(settings, "WHATSAPP_OFFICIAL_GROUPS_API_ENABLED", False))
    )


def parse_bulk_campaign_recipients(
    dto: WhatsAppCampaignParseRecipientsRequestDTO,
) -> WhatsAppCampaignParseRecipientsResponseDTO:
    return parse_campaign_recipients(dto)


# ── Pricing Analytics (Replaces Deprecated conversation_analytics) ───────────


async def query_pricing_analytics(
    db: AsyncSession,
    dto: WhatsAppAnalyticsQueryRequestDTO,
    tenant_context: TenantContext,
) -> dict[str, Any]:
    if not tenant_context.has_permission(Permission.ANALYTICS_VIEW.value):
        raise PermissionDeniedException(Permission.ANALYTICS_VIEW.value)
    org_id = tenant_context.organization.id
    waba = (
        await db.execute(
            select(WhatsAppAccount).where(
                WhatsAppAccount.id == dto.whatsapp_account_db_id,
                WhatsAppAccount.organization_id == org_id,
                WhatsAppAccount.is_deleted.is_(False),
            )
        )
    ).scalar_one_or_none()
    if waba is None:
        raise ResourceNotFoundException("WhatsAppAccount", str(dto.whatsapp_account_db_id))

    await _enforce_optional_whatsapp_entitlement(
        db, organization_id=org_id, feature_key="whatsapp.analytics.read", units=1
    )
    now = datetime.now(timezone.utc)
    end_dt = (
        datetime.fromisoformat(dto.end_date).replace(tzinfo=timezone.utc) if dto.end_date else now
    )
    start_dt = (
        datetime.fromisoformat(dto.start_date).replace(tzinfo=timezone.utc)
        if dto.start_date
        else (end_dt - timedelta(days=7))
    )

    if dto.refresh_remote:
        _, access_token = await _get_connection_and_token(
            db, organization_id=org_id, connection_id=waba.connection_id
        )
        points = await _get_whatsapp_adapter().fetch_pricing_analytics(
            waba_id=waba.waba_id,
            access_token=access_token,
            start_ts=int(start_dt.timestamp()),
            end_ts=int(end_dt.timestamp()),
            granularity=dto.granularity,
        )
        for pt in points:
            p_start = datetime.fromtimestamp(int(pt["start"]), tz=timezone.utc)
            p_end = datetime.fromtimestamp(int(pt["end"]), tz=timezone.utc)
            rec = (
                await db.execute(
                    select(WhatsAppAnalyticsRecord).where(
                        WhatsAppAnalyticsRecord.organization_id == org_id,
                        WhatsAppAnalyticsRecord.whatsapp_account_db_id == waba.id,
                        WhatsAppAnalyticsRecord.date_key == pt["date_key"],
                        WhatsAppAnalyticsRecord.pricing_category == pt["pricing_category"],
                        WhatsAppAnalyticsRecord.country_code == pt["country_code"],
                    )
                )
            ).scalar_one_or_none()
            cost_dec = Decimal(str(pt.get("cost") or 0)).quantize(Decimal("0.000001"))
            vol = int(pt.get("volume") or 0)
            if rec is None:
                rec = WhatsAppAnalyticsRecord(
                    id=uuid.uuid4(),
                    organization_id=org_id,
                    whatsapp_account_db_id=waba.id,
                    date_key=pt["date_key"],
                    period_start=p_start,
                    period_end=p_end,
                    pricing_category=pt["pricing_category"],
                    country_code=pt["country_code"],
                    volume=vol,
                    cost_usd=cost_dec,
                    sent_count=vol,
                    delivered_count=vol,
                    metrics_json=pt,
                )
                db.add(rec)
            else:
                rec.volume = vol
                rec.cost_usd = cost_dec
                rec.sent_count = vol
                rec.delivered_count = vol
                rec.metrics_json = pt
        _record_sync_log(
            db,
            organization_id=org_id,
            whatsapp_account_db_id=waba.id,
            sync_type="PRICING_ANALYTICS",
            status_val="SUCCEEDED",
            items_processed=len(points),
            api_calls_made=1,
        )
        await db.commit()

    records = list(
        (
            await db.execute(
                select(WhatsAppAnalyticsRecord)
                .where(
                    WhatsAppAnalyticsRecord.organization_id == org_id,
                    WhatsAppAnalyticsRecord.whatsapp_account_db_id == waba.id,
                )
                .order_by(WhatsAppAnalyticsRecord.date_key.desc())
                .limit(100)
            )
        )
        .scalars()
        .all()
    )
    total_vol = sum(r.volume for r in records)
    total_cost = sum((r.cost_usd for r in records), Decimal("0.000000"))
    return {
        "whatsapp_account_db_id": waba.id,
        "waba_id": waba.waba_id,
        "pricing_model": "PER_DELIVERED_MESSAGE_JULY_2025",
        "total_volume": total_vol,
        "total_cost_usd": total_cost,
        "records": records,
    }


# ── Verified Webhook Processor ────────────────────────────────────────────────


async def handle_whatsapp_webhook_event(
    db: AsyncSession,
    *,
    organization_id: uuid.UUID,
    connection_id: uuid.UUID | None,
    event_type: str,
    payload: dict[str, Any],
) -> None:
    """
    Processes verified Meta Cloud API webhooks:
    - messages: opens/extends 24h CSW (+ 72h CTWA Free Entry Point), creates inbound record & alert,
      and honors STOP/UNSUBSCRIBE opt-out keywords automatically
    - statuses: updates sent/delivered/read/failed receipts, handles 131049 cooldown + non-billing refund
    - message_template_status_update: updates template APPROVED/REJECTED/PAUSED status & emits alert
    - phone_number_quality_update & account_update: syncs GREEN/YELLOW/RED quality & tier changes
    """
    entries = payload.get("entry") if isinstance(payload.get("entry"), list) else []
    processed = 0
    now = datetime.now(timezone.utc)
    first_waba_db_id: uuid.UUID | None = None

    for entry in entries:
        if not isinstance(entry, dict):
            continue
        waba_ext_id = str(entry.get("id") or "")
        waba = (
            await db.execute(
                select(WhatsAppAccount).where(
                    WhatsAppAccount.organization_id == organization_id,
                    WhatsAppAccount.waba_id == waba_ext_id,
                    WhatsAppAccount.is_deleted.is_(False),
                )
            )
        ).scalar_one_or_none()
        if waba is not None:
            first_waba_db_id = waba.id

        for change in entry.get("changes") or []:
            if not isinstance(change, dict):
                continue
            field = str(change.get("field") or "")
            val = change.get("value") if isinstance(change.get("value"), dict) else {}

            if field == "messages":
                meta = val.get("metadata") if isinstance(val.get("metadata"), dict) else {}
                phone_ext_id = str(meta.get("phone_number_id") or "")
                phone = (
                    await db.execute(
                        select(WhatsAppPhoneNumber).where(
                            WhatsAppPhoneNumber.organization_id == organization_id,
                            WhatsAppPhoneNumber.phone_number_id == phone_ext_id,
                            WhatsAppPhoneNumber.is_deleted.is_(False),
                        )
                    )
                ).scalar_one_or_none()
                if phone is None and waba is not None:
                    phone = (
                        (
                            await db.execute(
                                select(WhatsAppPhoneNumber).where(
                                    WhatsAppPhoneNumber.organization_id == organization_id,
                                    WhatsAppPhoneNumber.whatsapp_account_db_id == waba.id,
                                    WhatsAppPhoneNumber.is_deleted.is_(False),
                                )
                            )
                        )
                        .scalars()
                        .first()
                    )
                if phone is None:
                    continue

                profile_map: dict[str, str] = {}
                for c_obj in val.get("contacts") or []:
                    if isinstance(c_obj, dict) and c_obj.get("wa_id"):
                        p_info = c_obj.get("profile") or {}
                        if p_info.get("name"):
                            profile_map[str(c_obj["wa_id"])] = str(p_info["name"])

                # 1. Inbound Messages
                for im in val.get("messages") or []:
                    if not isinstance(im, dict):
                        continue
                    wa_mid = str(im.get("id") or "")
                    existing_in = (
                        await db.execute(
                            select(WhatsAppMessage).where(
                                WhatsAppMessage.organization_id == organization_id,
                                WhatsAppMessage.wa_message_id == wa_mid,
                            )
                        )
                    ).scalar_one_or_none()
                    if existing_in is not None:
                        continue

                    from_raw = str(im.get("from") or "")
                    from_e164 = normalize_e164_phone(from_raw)
                    ts_raw = im.get("timestamp")
                    inbound_dt = (
                        datetime.fromtimestamp(float(ts_raw), tz=timezone.utc)
                        if ts_raw and str(ts_raw).isdigit()
                        else now
                    )
                    ref = im.get("referral") if isinstance(im.get("referral"), dict) else None
                    has_fep = bool(ref and (ref.get("ctwa_clid") or ref.get("source_type")))
                    csw_exp, fep_exp = compute_window_deadlines(
                        inbound_dt, has_referral_fep=has_fep
                    )
                    contact, conv = await _get_or_create_contact_and_conversation(
                        db,
                        organization_id=organization_id,
                        phone=phone,
                        phone_e164=from_e164,
                        profile_name=profile_map.get(str(from_raw).lstrip("+")),
                    )
                    contact.last_inbound_at = inbound_dt
                    conv.last_inbound_at = inbound_dt
                    conv.window_expires_at = csw_exp
                    if fep_exp is not None:
                        conv.free_entry_point_expires_at = fep_exp
                        conv.referral_source_type = str(ref.get("source_type") or "AD")
                        conv.referral_ctwa_clid = str(ref.get("ctwa_clid") or "") or None
                    conv.status = WhatsAppConversationStatus.OPEN.value
                    conv.unread_count = (conv.unread_count or 0) + 1
                    conv.last_message_at = inbound_dt

                    msg_type = str(im.get("type") or "text").lower()
                    body_text = (
                        str((im.get("text") or {}).get("body") or "")
                        if msg_type == "text"
                        else f"[{msg_type.upper()}]"
                    )
                    conv.last_message_preview = body_text[:200]

                    # Automatic STOP / UNSUBSCRIBE opt-out detection & START opt-in detection
                    consent_kw = detect_inbound_consent_keyword(
                        (im.get("text") or {}).get("body") if msg_type == "text" else None
                    )
                    if consent_kw == WhatsAppOptInStatus.OPTED_OUT.value:
                        contact.opt_in_status = WhatsAppOptInStatus.OPTED_OUT.value
                        contact.opt_out_at = inbound_dt
                        contact.opt_out_reason = "INBOUND_KEYWORD_STOP"
                        pending_recips = (
                            (
                                await db.execute(
                                    select(WhatsAppCampaignRecipient).where(
                                        WhatsAppCampaignRecipient.organization_id
                                        == organization_id,
                                        WhatsAppCampaignRecipient.contact_db_id == contact.id,
                                        WhatsAppCampaignRecipient.status
                                        == WhatsAppRecipientStatus.PENDING.value,
                                    )
                                )
                            )
                            .scalars()
                            .all()
                        )
                        for pr in pending_recips:
                            pr.status = WhatsAppRecipientStatus.SKIPPED_OPT_OUT.value
                    elif consent_kw == WhatsAppOptInStatus.OPTED_IN.value:
                        contact.opt_in_status = WhatsAppOptInStatus.OPTED_IN.value
                        contact.opt_in_at = inbound_dt
                        contact.opt_in_source = "INBOUND_KEYWORD_START"
                    elif contact.opt_in_status == WhatsAppOptInStatus.UNKNOWN.value:
                        contact.opt_in_status = WhatsAppOptInStatus.OPTED_IN.value
                        contact.opt_in_at = inbound_dt
                        contact.opt_in_source = "INBOUND_CUSTOMER_INITIATED"

                    wa_msg_row = WhatsAppMessage(
                        id=uuid.uuid4(),
                        organization_id=organization_id,
                        conversation_db_id=conv.id,
                        whatsapp_phone_db_id=phone.id,
                        contact_db_id=contact.id,
                        direction=WhatsAppMessageDirection.INBOUND.value,
                        message_type=msg_type,
                        wa_message_id=wa_mid,
                        delivery_status=WhatsAppDeliveryStatus.RECEIVED.value,
                        is_billable=False,
                        text_body=body_text,
                        payload_json=im,
                        sent_at=inbound_dt,
                    )
                    db.add(wa_msg_row)
                    await db.flush()
                    from app.modules.inbox.normalizer import project_whatsapp_message

                    await project_whatsapp_message(
                        db,
                        message=wa_msg_row,
                        conversation=conv,
                        contact=contact,
                        phone=phone,
                    )
                    _emit_notification(
                        db,
                        organization_id=organization_id,
                        whatsapp_account_db_id=phone.whatsapp_account_db_id,
                        whatsapp_phone_db_id=phone.id,
                        conversation_db_id=conv.id,
                        notification_type=WhatsAppNotificationType.INBOUND_MESSAGE.value,
                        severity="INFO",
                        title=f"Inbound WhatsApp message from {contact.profile_name or from_e164}",
                        message=body_text[:250],
                    )
                    processed += 1

                # 2. Outbound Status Webhooks (sent / delivered / read / failed / 131049)
                for st in val.get("statuses") or []:
                    if not isinstance(st, dict):
                        continue
                    wa_mid = str(st.get("id") or "")
                    status_str = str(st.get("status") or "").lower()
                    msg_row = (
                        await db.execute(
                            select(WhatsAppMessage).where(
                                WhatsAppMessage.organization_id == organization_id,
                                WhatsAppMessage.wa_message_id == wa_mid,
                            )
                        )
                    ).scalar_one_or_none()
                    if msg_row is None:
                        continue
                    if status_str == "sent":
                        msg_row.delivery_status = WhatsAppDeliveryStatus.SENT.value
                        msg_row.sent_at = msg_row.sent_at or now
                    elif status_str == "delivered":
                        msg_row.delivery_status = WhatsAppDeliveryStatus.DELIVERED.value
                        msg_row.delivered_at = now
                    elif status_str == "read":
                        msg_row.delivery_status = WhatsAppDeliveryStatus.READ.value
                        msg_row.read_at = now
                    elif status_str == "failed":
                        errs = list(st.get("errors") or [])
                        first_err = errs[0] if errs and isinstance(errs[0], dict) else {}
                        ecode = str(first_err.get("code") or "FAILED")
                        etitle = str(
                            first_err.get("title") or first_err.get("message") or "Delivery failed"
                        )
                        msg_row.delivery_status = (
                            WhatsAppDeliveryStatus.SUPPRESSED.value
                            if ecode == "131049"
                            else WhatsAppDeliveryStatus.FAILED.value
                        )
                        msg_row.error_code = ecode
                        msg_row.error_message = etitle[:500]
                        msg_row.failed_at = now
                        if ecode == "131049":
                            contact_row = (
                                await db.execute(
                                    select(WhatsAppContact).where(
                                        WhatsAppContact.id == msg_row.contact_db_id
                                    )
                                )
                            ).scalar_one_or_none()
                            if contact_row is not None:
                                contact_row.marketing_cooldown_until = now + timedelta(hours=24)
                        await _finalize_wallet_for_message(
                            db, msg=msg_row, settle=False, refund_reason_code=ecode
                        )
                        _emit_notification(
                            db,
                            organization_id=organization_id,
                            whatsapp_phone_db_id=phone.id,
                            conversation_db_id=msg_row.conversation_db_id,
                            notification_type=WhatsAppNotificationType.DELIVERY_FAILED.value,
                            severity="WARNING" if ecode == "131049" else "ERROR",
                            title=f"WhatsApp Delivery {ecode}",
                            message=etitle,
                        )
                    from app.modules.inbox.normalizer import project_whatsapp_message

                    await project_whatsapp_message(db, message=msg_row, phone=phone)
                    processed += 1

            elif field == "message_template_status_update" and waba is not None:
                tpl_name = str(val.get("message_template_name") or "").lower()
                new_status = str(val.get("event") or val.get("status") or "").upper()
                tpl_row = (
                    await db.execute(
                        select(WhatsAppTemplate).where(
                            WhatsAppTemplate.organization_id == organization_id,
                            WhatsAppTemplate.whatsapp_account_db_id == waba.id,
                            WhatsAppTemplate.name == tpl_name,
                            WhatsAppTemplate.is_deleted.is_(False),
                        )
                    )
                ).scalar_one_or_none()
                if tpl_row is not None and new_status:
                    tpl_row.status = new_status
                    tpl_row.rejected_reason = (
                        str(val.get("reason") or "") or tpl_row.rejected_reason
                    )
                    _emit_notification(
                        db,
                        organization_id=organization_id,
                        whatsapp_account_db_id=waba.id,
                        notification_type=WhatsAppNotificationType.TEMPLATE_STATUS.value,
                        severity="WARNING"
                        if new_status in ("REJECTED", "PAUSED", "DISABLED")
                        else "INFO",
                        title=f"Template '{tpl_name}' -> {new_status}",
                        message=str(
                            val.get("reason") or f"Meta template status updated to {new_status}."
                        ),
                    )
                    processed += 1

            elif field in ("phone_number_quality_update", "account_update") and waba is not None:
                if val.get("current_limit"):
                    waba.messaging_limit_tier = str(val["current_limit"])
                disp = str(val.get("display_phone_number") or "")
                new_qual = str(val.get("event") or "").upper()
                if disp and new_qual:
                    p_row = (
                        (
                            await db.execute(
                                select(WhatsAppPhoneNumber).where(
                                    WhatsAppPhoneNumber.organization_id == organization_id,
                                    WhatsAppPhoneNumber.whatsapp_account_db_id == waba.id,
                                )
                            )
                        )
                        .scalars()
                        .first()
                    )
                    if p_row is not None and new_qual in ("GREEN", "YELLOW", "RED", "FLAGGED"):
                        p_row.quality_rating = "RED" if new_qual == "FLAGGED" else new_qual
                _emit_notification(
                    db,
                    organization_id=organization_id,
                    whatsapp_account_db_id=waba.id,
                    notification_type=WhatsAppNotificationType.QUALITY_ALERT.value,
                    severity="WARNING",
                    title=f"WhatsApp Quality / Account Update ({field})",
                    message=str(val)[:300],
                )
                processed += 1

    _record_sync_log(
        db,
        organization_id=organization_id,
        whatsapp_account_db_id=first_waba_db_id,
        sync_type="WEBHOOK",
        status_val="SUCCEEDED",
        items_processed=processed,
        details_json={"event_type": event_type},
    )
    await db.flush()


# ── Query Helpers & Status Summary ────────────────────────────────────────────


async def get_whatsapp_status(
    db: AsyncSession,
    tenant_context: TenantContext,
) -> dict[str, Any]:
    if not tenant_context.has_permission(Permission.WHATSAPP_VIEW.value):
        raise PermissionDeniedException(Permission.WHATSAPP_VIEW.value)
    org_id = tenant_context.organization.id
    settings = get_settings()
    now = datetime.now(timezone.utc)

    wabas_cnt = int(
        (
            await db.execute(
                select(func.count())
                .select_from(WhatsAppAccount)
                .where(
                    WhatsAppAccount.organization_id == org_id,
                    WhatsAppAccount.is_deleted.is_(False),
                )
            )
        ).scalar_one()
    )
    phones_cnt = int(
        (
            await db.execute(
                select(func.count())
                .select_from(WhatsAppPhoneNumber)
                .where(
                    WhatsAppPhoneNumber.organization_id == org_id,
                    WhatsAppPhoneNumber.is_deleted.is_(False),
                )
            )
        ).scalar_one()
    )
    maps_cnt = int(
        (
            await db.execute(
                select(func.count())
                .select_from(WhatsAppBusinessMapping)
                .where(
                    WhatsAppBusinessMapping.organization_id == org_id,
                    WhatsAppBusinessMapping.is_active.is_(True),
                )
            )
        ).scalar_one()
    )
    tpls_cnt = int(
        (
            await db.execute(
                select(func.count())
                .select_from(WhatsAppTemplate)
                .where(
                    WhatsAppTemplate.organization_id == org_id,
                    WhatsAppTemplate.status == WhatsAppTemplateStatus.APPROVED.value,
                    WhatsAppTemplate.is_deleted.is_(False),
                )
            )
        ).scalar_one()
    )
    convs_cnt = int(
        (
            await db.execute(
                select(func.count())
                .select_from(WhatsAppConversation)
                .where(
                    WhatsAppConversation.organization_id == org_id,
                    WhatsAppConversation.status.in_(["OPEN", "PENDING"]),
                )
            )
        ).scalar_one()
    )
    win_cnt = int(
        (
            await db.execute(
                select(func.count())
                .select_from(WhatsAppConversation)
                .where(
                    WhatsAppConversation.organization_id == org_id,
                    WhatsAppConversation.window_expires_at.is_not(None),
                    WhatsAppConversation.window_expires_at > now,
                )
            )
        ).scalar_one()
    )
    unread_notif = int(
        (
            await db.execute(
                select(func.count())
                .select_from(WhatsAppNotification)
                .where(
                    WhatsAppNotification.organization_id == org_id,
                    WhatsAppNotification.is_read.is_(False),
                )
            )
        ).scalar_one()
    )
    wallet = (
        await db.execute(
            select(WhatsAppWalletAccount).where(
                WhatsAppWalletAccount.organization_id == org_id,
                WhatsAppWalletAccount.currency == "USD",
            )
        )
    ).scalar_one_or_none()
    provider = await int_services.resolve_provider(db, ProviderKey.WHATSAPP_BUSINESS.value)
    latest_conn = (
        await db.execute(
            select(IntegrationConnection)
            .where(
                IntegrationConnection.organization_id == org_id,
                IntegrationConnection.provider_id == provider.id,
                IntegrationConnection.is_deleted.is_(False),
            )
            .order_by(IntegrationConnection.created_at.desc())
            .limit(1)
        )
    ).scalar_one_or_none()

    return {
        "provider_key": ProviderKey.WHATSAPP_BUSINESS.value,
        "api_version": settings.WHATSAPP_GRAPH_API_VERSION,
        "sandbox_mode": bool(
            settings.ENABLE_SANDBOX_MODE
            or settings.ENVIRONMENT in ("development", "testing", "sandbox")
        ),
        "connected_wabas_count": wabas_cnt,
        "registered_phones_count": phones_cnt,
        "mappings_count": maps_cnt,
        "approved_templates_count": tpls_cnt,
        "open_conversations_count": convs_cnt,
        "active_windows_count": win_cnt,
        "unread_notifications_count": unread_notif,
        "wallet_available_usd": wallet.available_balance_usd if wallet else Decimal("0.0000"),
        "latest_connection_status": latest_conn.status if latest_conn else None,
        "official_groups_api_enabled": bool(
            getattr(settings, "WHATSAPP_OFFICIAL_GROUPS_API_ENABLED", False)
        ),
    }


async def list_wabas(db: AsyncSession, tenant_context: TenantContext) -> list[WhatsAppAccount]:
    if not tenant_context.has_permission(Permission.WHATSAPP_VIEW.value):
        raise PermissionDeniedException(Permission.WHATSAPP_VIEW.value)
    return list(
        (
            await db.execute(
                select(WhatsAppAccount)
                .options(selectinload(WhatsAppAccount.phone_numbers))
                .where(
                    WhatsAppAccount.organization_id == tenant_context.organization.id,
                    WhatsAppAccount.is_deleted.is_(False),
                )
                .order_by(WhatsAppAccount.created_at.desc())
            )
        )
        .scalars()
        .all()
    )


async def list_phone_numbers(
    db: AsyncSession, tenant_context: TenantContext
) -> list[WhatsAppPhoneNumber]:
    if not tenant_context.has_permission(Permission.WHATSAPP_VIEW.value):
        raise PermissionDeniedException(Permission.WHATSAPP_VIEW.value)
    return list(
        (
            await db.execute(
                select(WhatsAppPhoneNumber)
                .where(
                    WhatsAppPhoneNumber.organization_id == tenant_context.organization.id,
                    WhatsAppPhoneNumber.is_deleted.is_(False),
                )
                .order_by(WhatsAppPhoneNumber.created_at.desc())
            )
        )
        .scalars()
        .all()
    )


async def list_mappings(
    db: AsyncSession, tenant_context: TenantContext, *, business_id: uuid.UUID | None = None
) -> list[WhatsAppBusinessMapping]:
    if not tenant_context.has_permission(Permission.WHATSAPP_VIEW.value):
        raise PermissionDeniedException(Permission.WHATSAPP_VIEW.value)
    stmt = select(WhatsAppBusinessMapping).where(
        WhatsAppBusinessMapping.organization_id == tenant_context.organization.id,
        WhatsAppBusinessMapping.is_active.is_(True),
    )
    if business_id is not None:
        stmt = stmt.where(WhatsAppBusinessMapping.business_id == business_id)
    return list(
        (await db.execute(stmt.order_by(WhatsAppBusinessMapping.created_at.desc()))).scalars().all()
    )


async def list_templates(
    db: AsyncSession, tenant_context: TenantContext, *, waba_db_id: uuid.UUID | None = None
) -> list[WhatsAppTemplate]:
    if not tenant_context.has_permission(Permission.WHATSAPP_VIEW.value):
        raise PermissionDeniedException(Permission.WHATSAPP_VIEW.value)
    stmt = select(WhatsAppTemplate).where(
        WhatsAppTemplate.organization_id == tenant_context.organization.id,
        WhatsAppTemplate.is_deleted.is_(False),
    )
    if waba_db_id is not None:
        stmt = stmt.where(WhatsAppTemplate.whatsapp_account_db_id == waba_db_id)
    return list(
        (await db.execute(stmt.order_by(WhatsAppTemplate.created_at.desc()))).scalars().all()
    )


async def list_contacts(
    db: AsyncSession,
    tenant_context: TenantContext,
    *,
    opt_in_status: str | None = None,
    q: str | None = None,
) -> list[WhatsAppContact]:
    if not tenant_context.has_permission(Permission.WHATSAPP_VIEW.value):
        raise PermissionDeniedException(Permission.WHATSAPP_VIEW.value)
    stmt = select(WhatsAppContact).where(
        WhatsAppContact.organization_id == tenant_context.organization.id,
        WhatsAppContact.is_deleted.is_(False),
    )
    if opt_in_status and opt_in_status.strip():
        stmt = stmt.where(WhatsAppContact.opt_in_status == opt_in_status.upper().strip())
    if q and q.strip():
        pat = f"%{q.strip()}%"
        stmt = stmt.where(
            WhatsAppContact.phone_e164.ilike(pat) | WhatsAppContact.profile_name.ilike(pat)
        )
    return list(
        (await db.execute(stmt.order_by(WhatsAppContact.created_at.desc()).limit(500)))
        .scalars()
        .all()
    )


async def list_conversations(
    db: AsyncSession, tenant_context: TenantContext, *, status_filter: str | None = None
) -> list[WhatsAppConversation]:
    if not tenant_context.has_permission(Permission.WHATSAPP_VIEW.value):
        raise PermissionDeniedException(Permission.WHATSAPP_VIEW.value)
    stmt = select(WhatsAppConversation).where(
        WhatsAppConversation.organization_id == tenant_context.organization.id
    )
    if status_filter:
        stmt = stmt.where(WhatsAppConversation.status == status_filter.upper())
    return list(
        (await db.execute(stmt.order_by(WhatsAppConversation.updated_at.desc()).limit(100)))
        .scalars()
        .all()
    )


async def update_conversation_status(
    db: AsyncSession,
    *,
    conversation_id: uuid.UUID,
    dto: WhatsAppConversationStatusUpdateDTO,
    tenant_context: TenantContext,
) -> WhatsAppConversation:
    if not tenant_context.has_permission(Permission.WHATSAPP_MESSAGES_SEND.value):
        raise PermissionDeniedException(Permission.WHATSAPP_MESSAGES_SEND.value)
    conv = (
        await db.execute(
            select(WhatsAppConversation).where(
                WhatsAppConversation.id == conversation_id,
                WhatsAppConversation.organization_id == tenant_context.organization.id,
            )
        )
    ).scalar_one_or_none()
    if conv is None:
        raise ResourceNotFoundException("WhatsAppConversation", str(conversation_id))
    conv.status = dto.status
    if dto.assigned_user_id is not None:
        conv.assigned_user_id = dto.assigned_user_id
    if dto.mark_read:
        conv.unread_count = 0
    await db.commit()
    await db.refresh(conv)
    return conv


async def list_messages_for_conversation(
    db: AsyncSession,
    *,
    conversation_id: uuid.UUID,
    tenant_context: TenantContext,
) -> list[WhatsAppMessage]:
    if not tenant_context.has_permission(Permission.WHATSAPP_VIEW.value):
        raise PermissionDeniedException(Permission.WHATSAPP_VIEW.value)
    return list(
        (
            await db.execute(
                select(WhatsAppMessage)
                .where(
                    WhatsAppMessage.organization_id == tenant_context.organization.id,
                    WhatsAppMessage.conversation_db_id == conversation_id,
                )
                .order_by(WhatsAppMessage.created_at.asc())
                .limit(200)
            )
        )
        .scalars()
        .all()
    )


async def list_campaigns(db: AsyncSession, tenant_context: TenantContext) -> list[WhatsAppCampaign]:
    if not tenant_context.has_permission(Permission.WHATSAPP_VIEW.value):
        raise PermissionDeniedException(Permission.WHATSAPP_VIEW.value)
    return list(
        (
            await db.execute(
                select(WhatsAppCampaign)
                .where(
                    WhatsAppCampaign.organization_id == tenant_context.organization.id,
                    WhatsAppCampaign.is_deleted.is_(False),
                )
                .order_by(WhatsAppCampaign.created_at.desc())
                .limit(100)
            )
        )
        .scalars()
        .all()
    )


async def list_campaign_recipients(
    db: AsyncSession, *, campaign_id: uuid.UUID, tenant_context: TenantContext
) -> list[WhatsAppCampaignRecipient]:
    if not tenant_context.has_permission(Permission.WHATSAPP_VIEW.value):
        raise PermissionDeniedException(Permission.WHATSAPP_VIEW.value)
    return list(
        (
            await db.execute(
                select(WhatsAppCampaignRecipient).where(
                    WhatsAppCampaignRecipient.organization_id == tenant_context.organization.id,
                    WhatsAppCampaignRecipient.campaign_db_id == campaign_id,
                )
            )
        )
        .scalars()
        .all()
    )


async def list_notifications(
    db: AsyncSession, tenant_context: TenantContext
) -> list[WhatsAppNotification]:
    if not tenant_context.has_permission(Permission.WHATSAPP_VIEW.value):
        raise PermissionDeniedException(Permission.WHATSAPP_VIEW.value)
    return list(
        (
            await db.execute(
                select(WhatsAppNotification)
                .where(WhatsAppNotification.organization_id == tenant_context.organization.id)
                .order_by(WhatsAppNotification.created_at.desc())
                .limit(100)
            )
        )
        .scalars()
        .all()
    )


async def mark_notification_read(
    db: AsyncSession, *, notification_id: uuid.UUID, tenant_context: TenantContext
) -> WhatsAppNotification:
    if not tenant_context.has_permission(Permission.WHATSAPP_VIEW.value):
        raise PermissionDeniedException(Permission.WHATSAPP_VIEW.value)
    notif = (
        await db.execute(
            select(WhatsAppNotification).where(
                WhatsAppNotification.id == notification_id,
                WhatsAppNotification.organization_id == tenant_context.organization.id,
            )
        )
    ).scalar_one_or_none()
    if notif is None:
        raise ResourceNotFoundException("WhatsAppNotification", str(notification_id))
    notif.is_read = True
    notif.read_at = datetime.now(timezone.utc)
    await db.commit()
    await db.refresh(notif)
    return notif


async def list_sync_logs(db: AsyncSession, tenant_context: TenantContext) -> list[WhatsAppSyncLog]:
    if not tenant_context.has_permission(Permission.INTEGRATIONS_VIEW.value):
        raise PermissionDeniedException(Permission.INTEGRATIONS_VIEW.value)
    return list(
        (
            await db.execute(
                select(WhatsAppSyncLog)
                .where(WhatsAppSyncLog.organization_id == tenant_context.organization.id)
                .order_by(WhatsAppSyncLog.created_at.desc())
                .limit(50)
            )
        )
        .scalars()
        .all()
    )


# ── Celery Background Worker Sweeps ───────────────────────────────────────────


async def _build_system_tenant_context(
    db: AsyncSession, *, organization_id: uuid.UUID
) -> TenantContext | None:
    from app.modules.identity.models import User
    from app.modules.tenancy.models import Organization, OrganizationMembership

    org = (
        await db.execute(
            select(Organization).where(
                Organization.id == organization_id, Organization.is_deleted.is_(False)
            )
        )
    ).scalar_one_or_none()
    if org is None:
        return None
    mem = (
        await db.execute(
            select(OrganizationMembership)
            .where(OrganizationMembership.organization_id == organization_id)
            .order_by(OrganizationMembership.created_at.asc())
            .limit(1)
        )
    ).scalar_one_or_none()
    user: User | None = None
    if mem is not None:
        user = (await db.execute(select(User).where(User.id == mem.user_id))).scalar_one_or_none()
    if user is None:
        return None
    return TenantContext(user=user, organization=org, membership=mem, role="OWNER")


async def dispatch_due_campaigns_for_org(
    db: AsyncSession, *, organization_id: uuid.UUID
) -> dict[str, Any]:
    """Celery worker sweep executing scheduled consent-gated WhatsApp campaigns."""
    tctx = await _build_system_tenant_context(db, organization_id=organization_id)
    if tctx is None:
        return {"organization_id": str(organization_id), "dispatched": 0}
    now = datetime.now(timezone.utc)
    due = list(
        (
            await db.execute(
                select(WhatsAppCampaign).where(
                    WhatsAppCampaign.organization_id == organization_id,
                    WhatsAppCampaign.is_deleted.is_(False),
                    WhatsAppCampaign.status == WhatsAppCampaignStatus.SCHEDULED.value,
                    WhatsAppCampaign.scheduled_for.is_not(None),
                    WhatsAppCampaign.scheduled_for <= now,
                )
            )
        )
        .scalars()
        .all()
    )
    for camp in due:
        await dispatch_campaign(db, campaign_id=camp.id, tenant_context=tctx)
    return {"organization_id": str(organization_id), "dispatched": len(due)}


async def sync_due_whatsapp_accounts_for_org(
    db: AsyncSession, *, organization_id: uuid.UUID
) -> dict[str, Any]:
    """Celery worker 300s sweep syncing WABA templates & emitting 24h expiring window alerts."""
    tctx = await _build_system_tenant_context(db, organization_id=organization_id)
    if tctx is None:
        return {"organization_id": str(organization_id), "synced_wabas": 0, "expiring_alerts": 0}
    now = datetime.now(timezone.utc)
    wabas = list(
        (
            await db.execute(
                select(WhatsAppAccount).where(
                    WhatsAppAccount.organization_id == organization_id,
                    WhatsAppAccount.is_deleted.is_(False),
                )
            )
        )
        .scalars()
        .all()
    )
    synced = 0
    for w in wabas:
        if w.next_sync_at is None or w.next_sync_at <= now:
            await sync_templates(db, waba_db_id=w.id, tenant_context=tctx)
            w.last_synced_at = now
            w.next_sync_at = now + timedelta(seconds=w.sync_interval_seconds)
            synced += 1

    # Warn operators when an open 24h CSW expires within 2 hours
    warn_cutoff = now + timedelta(hours=2)
    expiring_convs = list(
        (
            await db.execute(
                select(WhatsAppConversation).where(
                    WhatsAppConversation.organization_id == organization_id,
                    WhatsAppConversation.status == WhatsAppConversationStatus.OPEN.value,
                    WhatsAppConversation.window_expires_at.is_not(None),
                    WhatsAppConversation.window_expires_at > now,
                    WhatsAppConversation.window_expires_at <= warn_cutoff,
                )
            )
        )
        .scalars()
        .all()
    )
    alerts = 0
    for conv in expiring_convs:
        already = (
            await db.execute(
                select(WhatsAppNotification.id)
                .where(
                    WhatsAppNotification.organization_id == organization_id,
                    WhatsAppNotification.conversation_db_id == conv.id,
                    WhatsAppNotification.notification_type
                    == WhatsAppNotificationType.WINDOW_EXPIRING.value,
                    WhatsAppNotification.created_at >= now - timedelta(hours=4),
                )
                .limit(1)
            )
        ).scalar_one_or_none()
        if already is None:
            _emit_notification(
                db,
                organization_id=organization_id,
                whatsapp_phone_db_id=conv.whatsapp_phone_db_id,
                conversation_db_id=conv.id,
                notification_type=WhatsAppNotificationType.WINDOW_EXPIRING.value,
                severity="WARNING",
                title="WhatsApp 24h Customer Service Window Expiring Soon",
                message="Reply before the 24-hour window closes or re-engage with an APPROVED template.",
            )
            alerts += 1
    await db.commit()
    return {
        "organization_id": str(organization_id),
        "synced_wabas": synced,
        "expiring_alerts": alerts,
    }
