"""
RESTful Endpoints for SaaS Subscriptions, Plans, Entitlements, Usage & Invoicing.
"""

import uuid
from typing import Annotated, Any

from fastapi import APIRouter, Depends, Header, Request, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.common.schemas import StandardResponseEnvelope
from app.core.authorization import Permission, PlatformPermission
from app.core.database import bind_organization_context, get_db_session
from app.core.entitlements import (
    check_entitlement,
    confirm_usage,
    release_reservation,
    reserve_quota,
)
from app.core.exceptions import BasePlatformException
from app.core.tenancy import (
    TenantContext,
    get_current_user,
    require_permission,
    require_platform_permission,
)
from app.modules.approvals.service import check_workflow_entitlement
from app.modules.billing import services
from app.modules.billing.schemas import (
    BillingProfileResponseDTO,
    BillingProfileUpdateDTO,
    CouponCreateDTO,
    CouponResponseDTO,
    CouponValidateDTO,
    EntitlementCheckResponseDTO,
    FeatureCatalogueCreateDTO,
    FeatureCatalogueResponseDTO,
    InvoiceResponseDTO,
    SubscriptionCancelDTO,
    SubscriptionCheckoutDTO,
    SubscriptionEntitlementOverrideCreateDTO,
    SubscriptionPlanCreateDTO,
    SubscriptionPlanResponseDTO,
    SubscriptionPlanUpdateDTO,
    SubscriptionResponseDTO,
    UsageRecordCreateDTO,
    UsageReservationCreateDTO,
    UsageReservationResponseDTO,
    UsageSummaryResponseDTO,
)
from app.modules.identity.models import User

router = APIRouter(tags=["SaaS Subscriptions & Billing"])


# ── Public & Admin Subscription Plans ──────────────────────────────────────────
@router.get(
    "/plans",
    response_model=StandardResponseEnvelope[list[SubscriptionPlanResponseDTO]],
    summary="List Public Subscription Plans",
)
async def list_plans_endpoint(
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[list[SubscriptionPlanResponseDTO]]:
    """Lists all active and publicly discoverable commercial subscription plans."""
    plans = await services.list_subscription_plans(db, is_public_only=True, include_inactive=False)
    return StandardResponseEnvelope(
        data=[SubscriptionPlanResponseDTO.model_validate(p) for p in plans],
        meta={"total": len(plans)},
    )


@router.get(
    "/plans/{code}",
    response_model=StandardResponseEnvelope[SubscriptionPlanResponseDTO],
    summary="Get Subscription Plan by Code",
)
async def get_plan_by_code_endpoint(
    code: str,
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[SubscriptionPlanResponseDTO]:
    """Retrieves detailed features, allowances, and pricing for a specific subscription plan."""
    plan = await services.get_subscription_plan_by_code(db, code)
    return StandardResponseEnvelope(data=SubscriptionPlanResponseDTO.model_validate(plan))


@router.get(
    "/admin/plans",
    response_model=StandardResponseEnvelope[list[SubscriptionPlanResponseDTO]],
    summary="List All Subscription Plans (Admin)",
)
async def list_admin_plans_endpoint(
    actor: Annotated[
        User, Depends(require_platform_permission(PlatformPermission.BILLING_ADMIN_READ.value))
    ],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[list[SubscriptionPlanResponseDTO]]:
    """Lists all subscription plans including private and inactive plans for administrators."""
    plans = await services.list_subscription_plans(db, is_public_only=False, include_inactive=True)
    return StandardResponseEnvelope(
        data=[SubscriptionPlanResponseDTO.model_validate(p) for p in plans],
        meta={"total": len(plans)},
    )


@router.post(
    "/admin/plans",
    response_model=StandardResponseEnvelope[SubscriptionPlanResponseDTO],
    status_code=status.HTTP_201_CREATED,
    summary="Create Subscription Plan",
)
async def create_plan_endpoint(
    dto: SubscriptionPlanCreateDTO,
    actor: Annotated[
        User, Depends(require_platform_permission(PlatformPermission.BILLING_ADMIN_MANAGE.value))
    ],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[SubscriptionPlanResponseDTO]:
    """Creates a new administrative subscription plan with configured feature allowances."""
    plan = await services.create_subscription_plan(db, dto, actor.id)
    return StandardResponseEnvelope(data=SubscriptionPlanResponseDTO.model_validate(plan))


@router.patch(
    "/admin/plans/{plan_id}",
    response_model=StandardResponseEnvelope[SubscriptionPlanResponseDTO],
    summary="Update Subscription Plan",
)
async def update_plan_endpoint(
    plan_id: uuid.UUID,
    dto: SubscriptionPlanUpdateDTO,
    actor: Annotated[
        User, Depends(require_platform_permission(PlatformPermission.BILLING_ADMIN_MANAGE.value))
    ],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[SubscriptionPlanResponseDTO]:
    """Updates pricing, active status, or feature mappings for an existing subscription plan."""
    plan = await services.update_subscription_plan(db, plan_id, dto, actor.id)
    return StandardResponseEnvelope(data=SubscriptionPlanResponseDTO.model_validate(plan))


@router.get(
    "/admin/feature-catalogue",
    response_model=StandardResponseEnvelope[list[FeatureCatalogueResponseDTO]],
    summary="List Feature Catalogue",
)
async def list_feature_catalogue_endpoint(
    actor: Annotated[
        User, Depends(require_platform_permission(PlatformPermission.BILLING_ADMIN_READ.value))
    ],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[list[FeatureCatalogueResponseDTO]]:
    """Lists all capabilities and metered features in the global system catalogue."""
    catalogue = await services.list_feature_catalogue(db)
    return StandardResponseEnvelope(
        data=[FeatureCatalogueResponseDTO.model_validate(f) for f in catalogue],
        meta={"total": len(catalogue)},
    )


@router.post(
    "/admin/feature-catalogue",
    response_model=StandardResponseEnvelope[FeatureCatalogueResponseDTO],
    status_code=status.HTTP_201_CREATED,
    summary="Create Feature Catalogue Entry",
)
async def create_feature_catalogue_endpoint(
    dto: FeatureCatalogueCreateDTO,
    actor: Annotated[
        User, Depends(require_platform_permission(PlatformPermission.BILLING_ADMIN_MANAGE.value))
    ],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[FeatureCatalogueResponseDTO]:
    """Registers a new capability or metered unit in the global feature catalogue."""
    entry = await services.create_feature_catalogue_entry(db, dto)
    return StandardResponseEnvelope(data=FeatureCatalogueResponseDTO.model_validate(entry))


# ── Customer Subscriptions ────────────────────────────────────────────────────
@router.get(
    "/subscriptions/current",
    response_model=StandardResponseEnvelope[SubscriptionResponseDTO | None],
    summary="Get Current Tenant Subscription",
)
async def get_current_subscription_endpoint(
    tenant_context: Annotated[
        TenantContext, Depends(require_permission(Permission.BILLING_VIEW.value))
    ],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[SubscriptionResponseDTO | None]:
    """Retrieves the active commercial subscription and plan state for caller's organization."""
    sub = await services.get_tenant_subscription(db, tenant_context.organization.id)
    return StandardResponseEnvelope(
        data=SubscriptionResponseDTO.model_validate(sub) if sub else None,
        meta={"organization_id": str(tenant_context.organization.id)},
    )


@router.post(
    "/subscriptions/checkout",
    response_model=StandardResponseEnvelope[dict[str, Any]],
    status_code=status.HTTP_200_OK,
    summary="Initiate Subscription Checkout",
)
async def checkout_subscription_endpoint(
    dto: SubscriptionCheckoutDTO,
    tenant_context: Annotated[
        TenantContext, Depends(require_permission(Permission.SUBSCRIPTIONS_MANAGE.value))
    ],
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[dict[str, Any]]:
    """Creates a hosted checkout session or stages subscription upgrade via payment gateway."""
    checkout_res = await services.create_checkout_session(
        db=db,
        organization_id=tenant_context.organization.id,
        dto=dto,
        actor_user_id=current_user.id,
        org_legal_name=tenant_context.organization.legal_name or tenant_context.organization.name,
        org_billing_email=tenant_context.organization.primary_email,
    )
    return StandardResponseEnvelope(data=checkout_res)


@router.post(
    "/subscriptions/cancel",
    response_model=StandardResponseEnvelope[SubscriptionResponseDTO],
    summary="Cancel Subscription",
)
async def cancel_subscription_endpoint(
    dto: SubscriptionCancelDTO,
    tenant_context: Annotated[
        TenantContext, Depends(require_permission(Permission.SUBSCRIPTIONS_MANAGE.value))
    ],
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[SubscriptionResponseDTO]:
    """Cancels organization subscription at period end or immediately."""
    sub = await services.cancel_subscription(
        db, tenant_context.organization.id, dto, current_user.id
    )
    return StandardResponseEnvelope(data=SubscriptionResponseDTO.model_validate(sub))


@router.post(
    "/subscriptions/renew",
    response_model=StandardResponseEnvelope[SubscriptionResponseDTO],
    summary="Renew Subscription",
)
async def renew_subscription_endpoint(
    tenant_context: Annotated[
        TenantContext, Depends(require_permission(Permission.SUBSCRIPTIONS_MANAGE.value))
    ],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[SubscriptionResponseDTO]:
    """Payment confirmation, rather than a customer command, authorizes renewal."""
    raise BasePlatformException(
        message="Complete checkout to renew your subscription. Renewal follows verified payment.",
        code="PAYMENT_CONFIRMATION_REQUIRED",
        status_code=status.HTTP_409_CONFLICT,
    )


# ── Feature Entitlements & Overrides ───────────────────────────────────────────
@router.get(
    "/entitlements/check/{feature_key}",
    response_model=StandardResponseEnvelope[EntitlementCheckResponseDTO],
    summary="Check Specific Feature Entitlement",
)
async def check_feature_entitlement_endpoint(
    feature_key: str,
    tenant_context: Annotated[
        TenantContext, Depends(require_permission(Permission.BILLING_VIEW.value))
    ],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[EntitlementCheckResponseDTO]:
    """Evaluates whether caller's organization has commercial access to a specific feature key."""
    if feature_key == "approvals.workflows.max":
        decision = await check_workflow_entitlement(db, tenant_context.organization.id)
    else:
        decision = await check_entitlement(db, tenant_context.organization.id, feature_key)
    return StandardResponseEnvelope(
        data=EntitlementCheckResponseDTO(
            is_allowed=decision.is_allowed,
            code=decision.code,
            message=decision.message,
            feature_key=decision.feature_key,
            is_unlimited=decision.is_unlimited,
            allowance=decision.allowance,
            consumed=decision.consumed,
            remaining=decision.remaining,
        )
    )


@router.post(
    "/admin/subscriptions/{subscription_id}/overrides",
    response_model=StandardResponseEnvelope[dict[str, Any]],
    status_code=status.HTTP_201_CREATED,
    summary="Create Administrative Entitlement Override",
)
async def create_override_endpoint(
    subscription_id: uuid.UUID,
    dto: SubscriptionEntitlementOverrideCreateDTO,
    actor: Annotated[
        User, Depends(require_platform_permission(PlatformPermission.BILLING_ADMIN_MANAGE.value))
    ],
    db: Annotated[AsyncSession, Depends(get_db_session)],
    organization_id: Annotated[uuid.UUID, Header(alias="X-Organization-ID")],
) -> StandardResponseEnvelope[dict[str, Any]]:
    """Creates a custom enterprise override allowing or restricting specific features."""
    await bind_organization_context(db, organization_id)
    override = await services.create_entitlement_override(
        db, subscription_id, dto, actor.id, organization_id=organization_id
    )
    return StandardResponseEnvelope(
        data={
            "id": str(override.id),
            "subscription_id": str(override.subscription_id),
            "feature_key": override.feature_key,
            "override_type": override.override_type,
            "allowance_override": override.allowance_override,
            "valid_until": override.valid_until.isoformat() if override.valid_until else None,
        }
    )


# ── Usage Metering & Two-Phase Reservations ────────────────────────────────────
@router.get(
    "/usage/summary",
    response_model=StandardResponseEnvelope[UsageSummaryResponseDTO],
    summary="Get Usage Summary",
)
async def get_usage_summary_endpoint(
    tenant_context: Annotated[
        TenantContext, Depends(require_permission(Permission.BILLING_VIEW.value))
    ],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[UsageSummaryResponseDTO]:
    """Retrieves roll-up usage across all plan capabilities, quotas, and 80%+ threshold warnings."""
    summary_data = await services.get_usage_summary(db, tenant_context.organization.id)
    return StandardResponseEnvelope(data=UsageSummaryResponseDTO(**summary_data))


@router.post(
    "/usage/record",
    response_model=StandardResponseEnvelope[dict[str, Any]],
    status_code=status.HTTP_201_CREATED,
    summary="Record Usage Consumption Event",
)
async def record_usage_endpoint(
    dto: UsageRecordCreateDTO,
    tenant_context: Annotated[
        TenantContext, Depends(require_permission(Permission.BILLING_MANAGE.value))
    ],
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[dict[str, Any]]:
    """Records an atomic consumption event with idempotency verification."""
    record = await services.record_usage_event(
        db=db,
        organization_id=tenant_context.organization.id,
        dto=dto,
        actor_user_id=current_user.id,
    )
    return StandardResponseEnvelope(
        data={
            "id": str(record.id),
            "feature_key": record.feature_key,
            "units_consumed": record.units_consumed,
            "idempotency_key": record.idempotency_key,
            "created_at": record.created_at.isoformat() if record.created_at else None,
        }
    )


@router.post(
    "/usage/reserve",
    response_model=StandardResponseEnvelope[UsageReservationResponseDTO],
    status_code=status.HTTP_201_CREATED,
    summary="Reserve Usage Quota (Phase 1)",
)
async def reserve_quota_endpoint(
    dto: UsageReservationCreateDTO,
    tenant_context: Annotated[
        TenantContext, Depends(require_permission(Permission.BILLING_MANAGE.value))
    ],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[UsageReservationResponseDTO]:
    """Reserves usage units before executing expensive asynchronous jobs."""
    reservation = await reserve_quota(
        db=db,
        organization_id=tenant_context.organization.id,
        feature_key=dto.feature_key,
        units=dto.units,
        ttl_minutes=dto.ttl_minutes,
    )
    return StandardResponseEnvelope(data=UsageReservationResponseDTO.model_validate(reservation))


@router.post(
    "/usage/confirm/{reservation_id}",
    response_model=StandardResponseEnvelope[dict[str, Any]],
    summary="Confirm Quota Reservation (Phase 2 & 3)",
)
async def confirm_reservation_endpoint(
    reservation_id: uuid.UUID,
    tenant_context: Annotated[
        TenantContext, Depends(require_permission(Permission.BILLING_MANAGE.value))
    ],
    db: Annotated[AsyncSession, Depends(get_db_session)],
    actual_units: int | None = None,
) -> StandardResponseEnvelope[dict[str, Any]]:
    """Settles a pending quota reservation into actual consumption within caller's organization."""
    record = await confirm_usage(
        db=db,
        reservation_id=reservation_id,
        actual_units=actual_units,
        actor_user_id=tenant_context.user.id,
        organization_id=tenant_context.organization.id,
    )
    return StandardResponseEnvelope(
        data={
            "usage_record_id": str(record.id),
            "feature_key": record.feature_key,
            "units_confirmed": record.units_consumed,
        }
    )


@router.post(
    "/usage/release/{reservation_id}",
    response_model=StandardResponseEnvelope[dict[str, str]],
    summary="Release Quota Reservation (Phase 4)",
)
async def release_reservation_endpoint(
    reservation_id: uuid.UUID,
    tenant_context: Annotated[
        TenantContext, Depends(require_permission(Permission.BILLING_MANAGE.value))
    ],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[dict[str, str]]:
    """Releases reserved quota back to organization allowance without penalty."""
    await release_reservation(
        db,
        reservation_id,
        organization_id=tenant_context.organization.id,
    )
    return StandardResponseEnvelope(
        data={"reservation_id": str(reservation_id), "status": "RELEASED"}
    )


# ── Billing Profiles & Invoicing ───────────────────────────────────────────────
@router.get(
    "/billing/profile",
    response_model=StandardResponseEnvelope[BillingProfileResponseDTO | None],
    summary="Get Billing Profile",
)
async def get_billing_profile_endpoint(
    tenant_context: Annotated[
        TenantContext, Depends(require_permission(Permission.BILLING_VIEW.value))
    ],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[BillingProfileResponseDTO | None]:
    """Retrieves tenant billing identity and address details."""
    profile = await services.get_or_create_billing_profile(
        db,
        tenant_context.organization.id,
        tenant_context.organization.legal_name or tenant_context.organization.name,
        tenant_context.organization.primary_email,
    )
    return StandardResponseEnvelope(data=BillingProfileResponseDTO.model_validate(profile))


@router.patch(
    "/billing/profile",
    response_model=StandardResponseEnvelope[BillingProfileResponseDTO],
    summary="Update Billing Profile",
)
async def update_billing_profile_endpoint(
    dto: BillingProfileUpdateDTO,
    tenant_context: Annotated[
        TenantContext, Depends(require_permission(Permission.BILLING_MANAGE.value))
    ],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[BillingProfileResponseDTO]:
    """Updates tenant legal billing name, email, tax identifier, or address."""
    profile = await services.update_billing_profile(db, tenant_context.organization.id, dto)
    return StandardResponseEnvelope(data=BillingProfileResponseDTO.model_validate(profile))


@router.get(
    "/invoices",
    response_model=StandardResponseEnvelope[list[InvoiceResponseDTO]],
    summary="List Organization Invoices",
)
async def list_invoices_endpoint(
    tenant_context: Annotated[
        TenantContext, Depends(require_permission(Permission.BILLING_VIEW.value))
    ],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[list[InvoiceResponseDTO]]:
    """Lists all sequential tax invoices belonging exclusively to caller's organization."""
    invoices = await services.list_organization_invoices(db, tenant_context.organization.id)
    return StandardResponseEnvelope(
        data=[InvoiceResponseDTO.model_validate(i) for i in invoices],
        meta={"total": len(invoices)},
    )


@router.get(
    "/invoices/{invoice_id}",
    response_model=StandardResponseEnvelope[InvoiceResponseDTO],
    summary="Get Invoice by ID",
)
async def get_invoice_endpoint(
    invoice_id: uuid.UUID,
    tenant_context: Annotated[
        TenantContext, Depends(require_permission(Permission.BILLING_VIEW.value))
    ],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[InvoiceResponseDTO]:
    """Retrieves single invoice; strictly enforces tenant isolation."""
    invoice = await services.get_organization_invoice_by_id(
        db, tenant_context.organization.id, invoice_id
    )
    return StandardResponseEnvelope(data=InvoiceResponseDTO.model_validate(invoice))


# ── Coupons & Promotional Discounts ───────────────────────────────────────────
@router.post(
    "/coupons/validate",
    response_model=StandardResponseEnvelope[CouponResponseDTO],
    summary="Validate Promotional Coupon",
)
async def validate_coupon_endpoint(
    dto: CouponValidateDTO,
    tenant_context: Annotated[
        TenantContext, Depends(require_permission(Permission.BILLING_VIEW.value))
    ],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[CouponResponseDTO]:
    """Validates coupon code against plan eligibility, tenant redemption, and limits."""
    coupon = await services.validate_coupon(
        db, dto.code, dto.plan_code, tenant_context.organization.id
    )
    return StandardResponseEnvelope(data=CouponResponseDTO.model_validate(coupon))


@router.get(
    "/admin/coupons",
    response_model=StandardResponseEnvelope[list[CouponResponseDTO]],
    summary="List Administrative Coupons",
)
async def list_admin_coupons_endpoint(
    actor: Annotated[
        User, Depends(require_platform_permission(PlatformPermission.BILLING_ADMIN_READ.value))
    ],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[list[CouponResponseDTO]]:
    """Lists all promotional discount codes."""
    coupons = await services.list_coupons(db)
    return StandardResponseEnvelope(
        data=[CouponResponseDTO.model_validate(c) for c in coupons],
        meta={"total": len(coupons)},
    )


@router.post(
    "/admin/coupons",
    response_model=StandardResponseEnvelope[CouponResponseDTO],
    status_code=status.HTTP_201_CREATED,
    summary="Create Administrative Coupon",
)
async def create_coupon_endpoint(
    dto: CouponCreateDTO,
    actor: Annotated[
        User, Depends(require_platform_permission(PlatformPermission.BILLING_ADMIN_MANAGE.value))
    ],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[CouponResponseDTO]:
    """Registers a promotional discount code with percentage or fixed reduction."""
    coupon = await services.create_coupon(db, dto, actor.id)
    return StandardResponseEnvelope(data=CouponResponseDTO.model_validate(coupon))


# ── Payment Gateway Webhook Ingress ────────────────────────────────────────────
@router.post(
    "/billing/webhooks/{provider}",
    response_model=StandardResponseEnvelope[dict[str, Any]],
    summary="Payment Gateway Webhook Ingress",
)
async def payment_webhook_endpoint(
    provider: str,
    request: Request,
    db: Annotated[AsyncSession, Depends(get_db_session)],
    stripe_signature: Annotated[str | None, Header(alias="Stripe-Signature")] = None,
    razorpay_signature: Annotated[str | None, Header(alias="X-Razorpay-Signature")] = None,
    generic_signature: Annotated[str | None, Header(alias="X-Webhook-Signature")] = None,
) -> StandardResponseEnvelope[dict[str, Any]]:
    """
    Public webhook receiver for external payment gateways (Stripe, Razorpay, Mock).
    Enforces HMAC signature verification and deduplicated idempotent execution.
    """
    payload_bytes = await request.body()
    sig = stripe_signature or razorpay_signature or generic_signature or ""
    result = await services.handle_payment_webhook(db, provider, payload_bytes, sig)
    return StandardResponseEnvelope(data=result)


from app.modules.billing.extended_router import router as billing_extended_router  # noqa: E402

router.include_router(billing_extended_router)
