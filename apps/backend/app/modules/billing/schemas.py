"""
Pydantic v2 Contracts & Schemas for Subscriptions, Billing, Entitlements & Usage.
"""

import uuid
from datetime import datetime
from decimal import Decimal
from typing import Any

from pydantic import BaseModel, ConfigDict, EmailStr, Field, model_validator


# ── Feature Catalogue Schemas ──────────────────────────────────────────────────
class FeatureCatalogueCreateDTO(BaseModel):
    model_config = ConfigDict(extra="forbid")

    feature_key: str = Field(min_length=3, max_length=100)
    name: str = Field(min_length=2, max_length=150)
    description: str | None = Field(default=None, max_length=500)
    category: str = Field(default="GENERAL", max_length=50)
    default_unit: str = Field(default="FEATURE_FLAG", max_length=50)


class FeatureCatalogueResponseDTO(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    feature_key: str
    name: str
    description: str | None = None
    category: str
    default_unit: str
    is_active: bool
    created_at: datetime | None = None


# ── Plan Schemas ───────────────────────────────────────────────────────────────
class PlanFeatureConfigDTO(BaseModel):
    model_config = ConfigDict(extra="forbid")

    feature_key: str
    is_enabled: bool = True
    allowance: int = 0
    period: str = "MONTHLY"
    is_unlimited: bool = False


class SubscriptionPlanCreateDTO(BaseModel):
    model_config = ConfigDict(extra="forbid")

    code: str = Field(min_length=2, max_length=100)
    name: str = Field(min_length=2, max_length=150)
    description: str | None = Field(default=None, max_length=500)
    plan_type: str = Field(default="STANDARD", max_length=50)
    billing_cycle: str = Field(default="MONTHLY", max_length=50)
    price: Decimal = Field(default=Decimal("0.00"), ge=Decimal("0.00"))
    currency: str = Field(default="USD", min_length=3, max_length=3)
    trial_days: int = Field(default=0, ge=0)
    tier_level: int = Field(default=1, ge=1)
    is_public: bool = True
    features: list[PlanFeatureConfigDTO] = Field(default_factory=list)
    limits: dict[str, Any] = Field(default_factory=dict)
    metadata: dict[str, Any] = Field(default_factory=dict)


class SubscriptionPlanUpdateDTO(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str | None = Field(default=None, min_length=2, max_length=150)
    description: str | None = Field(default=None, max_length=500)
    price: Decimal | None = Field(default=None, ge=Decimal("0.00"))
    is_active: bool | None = None
    is_public: bool | None = None
    trial_days: int | None = Field(default=None, ge=0)
    tier_level: int | None = Field(default=None, ge=1)
    features: list[PlanFeatureConfigDTO] | None = None
    limits: dict[str, Any] | None = None
    metadata: dict[str, Any] | None = None


class PlanFeatureResponseDTO(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    feature_key: str
    is_enabled: bool
    allowance: int
    period: str
    is_unlimited: bool


class SubscriptionPlanResponseDTO(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    code: str
    name: str
    description: str | None = None
    plan_type: str
    billing_cycle: str
    price: Decimal
    currency: str
    trial_days: int
    tier_level: int
    is_active: bool
    is_public: bool
    features: list[PlanFeatureResponseDTO] = Field(default_factory=list)
    limits_payload: dict[str, Any] = Field(default_factory=dict)
    created_at: datetime | None = None

    @model_validator(mode="before")
    @classmethod
    def populate_features(cls, data: Any) -> Any:
        if hasattr(data, "plan_features") and getattr(data, "plan_features", None) is not None:
            # If ORM object
            if not isinstance(data, dict):
                data.features = getattr(data, "plan_features", [])
            else:
                data["features"] = data.get("plan_features", [])
        return data


# ── Customer Subscription Schemas ─────────────────────────────────────────────
class SubscriptionCheckoutDTO(BaseModel):
    model_config = ConfigDict(extra="forbid")

    plan_code: str
    billing_cycle: str = "MONTHLY"
    coupon_code: str | None = None
    payment_provider: str = "mock"
    success_url: str = "https://app.socionai.example.com/billing/success"
    cancel_url: str = "https://app.socionai.example.com/billing/cancel"


class SubscriptionResponseDTO(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    organization_id: uuid.UUID
    plan_id: uuid.UUID
    plan_code: str | None = None
    plan_name: str | None = None
    status: str
    billing_cycle: str
    currency: str
    unit_price: Decimal
    trial_start_at: datetime | None = None
    trial_end_at: datetime | None = None
    current_period_start: datetime
    current_period_end: datetime
    cancel_at_period_end: bool
    cancelled_at: datetime | None = None
    grace_period_end_at: datetime | None = None
    created_at: datetime | None = None

    @model_validator(mode="before")
    @classmethod
    def populate_plan_info(cls, data: Any) -> Any:
        if hasattr(data, "plan") and getattr(data, "plan", None) is not None:
            plan_obj = data.plan
            if not isinstance(data, dict):
                data.plan_code = getattr(plan_obj, "code", None)
                data.plan_name = getattr(plan_obj, "name", None)
            else:
                data["plan_code"] = getattr(plan_obj, "code", None)
                data["plan_name"] = getattr(plan_obj, "name", None)
        return data


class SubscriptionCancelDTO(BaseModel):
    model_config = ConfigDict(extra="forbid")

    reason: str | None = Field(default=None, max_length=255)
    immediate: bool = False


# ── Entitlement & Quota Schemas ────────────────────────────────────────────────
class EntitlementCheckResponseDTO(BaseModel):
    is_allowed: bool
    code: str
    message: str
    feature_key: str
    is_unlimited: bool = False
    allowance: int | None = None
    consumed: int = 0
    remaining: int | None = None


class SubscriptionEntitlementOverrideCreateDTO(BaseModel):
    model_config = ConfigDict(extra="forbid")

    feature_key: str
    override_type: str = Field(default="ALLOW", max_length=50)
    allowance_override: int | None = None
    valid_until: datetime | None = None
    reason: str | None = Field(default=None, max_length=255)


# ── Invoicing & Billing Profiles ───────────────────────────────────────────────
class BillingAddressDTO(BaseModel):
    model_config = ConfigDict(extra="forbid")

    address_line1: str = Field(max_length=255)
    address_line2: str | None = Field(default=None, max_length=255)
    city: str = Field(max_length=100)
    state_or_province: str | None = Field(default=None, max_length=100)
    postal_code: str = Field(max_length=50)
    country: str = Field(default="US", min_length=2, max_length=2)


class BillingProfileUpdateDTO(BaseModel):
    model_config = ConfigDict(extra="forbid")

    legal_name: str | None = Field(default=None, max_length=255)
    billing_email: EmailStr | None = None
    tax_id: str | None = Field(default=None, max_length=100)
    currency: str | None = Field(default=None, min_length=3, max_length=3)
    address: BillingAddressDTO | None = None


class BillingProfileResponseDTO(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    organization_id: uuid.UUID
    legal_name: str
    billing_email: str
    tax_id: str | None = None
    currency: str
    default_payment_provider: str
    created_at: datetime | None = None


class InvoiceLineItemResponseDTO(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    description: str
    quantity: int
    unit_price: Decimal
    total_price: Decimal
    item_type: str


class InvoiceResponseDTO(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    organization_id: uuid.UUID
    invoice_number: str
    status: str
    currency: str
    subtotal_amount: Decimal
    tax_amount: Decimal
    tax_rate_percent: Decimal
    discount_amount: Decimal
    total_amount: Decimal
    due_date: datetime
    paid_at: datetime | None = None
    period_start: datetime | None = None
    period_end: datetime | None = None
    line_items: list[InvoiceLineItemResponseDTO] = Field(default_factory=list)
    created_at: datetime | None = None


# ── Coupons & Promotions ───────────────────────────────────────────────────────
class CouponCreateDTO(BaseModel):
    model_config = ConfigDict(extra="forbid")

    code: str = Field(min_length=3, max_length=50)
    discount_type: str = Field(default="PERCENTAGE", max_length=50)
    discount_value: Decimal = Field(gt=Decimal("0.00"))
    currency: str = Field(default="USD", min_length=3, max_length=3)
    max_redemptions: int = Field(default=0, ge=0)
    valid_until: datetime | None = None
    eligible_plan_ids: list[str] = Field(default_factory=list)


class CouponValidateDTO(BaseModel):
    model_config = ConfigDict(extra="forbid")

    code: str
    plan_code: str


class CouponResponseDTO(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    code: str
    discount_type: str
    discount_value: Decimal
    currency: str
    max_redemptions: int
    times_redeemed: int
    valid_from: datetime
    valid_until: datetime | None = None
    is_active: bool


# ── Usage Metering & Reservations ──────────────────────────────────────────────
class UsageRecordCreateDTO(BaseModel):
    model_config = ConfigDict(extra="forbid")

    feature_key: str
    units_consumed: int = Field(default=1, gt=0)
    idempotency_key: str | None = None
    metadata: dict[str, Any] = Field(default_factory=dict)


class UsageReservationCreateDTO(BaseModel):
    model_config = ConfigDict(extra="forbid")

    feature_key: str
    units: int = Field(gt=0)
    ttl_minutes: int = Field(default=60, ge=1, le=1440)


class UsageReservationResponseDTO(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    organization_id: uuid.UUID
    subscription_id: uuid.UUID
    feature_key: str
    reserved_units: int
    confirmed_units: int
    status: str
    expires_at: datetime


class UsageSummaryItemDTO(BaseModel):
    feature_key: str
    allowance: int | None = None
    is_unlimited: bool = False
    consumed: int
    reserved: int
    remaining: int | None = None
    warning_threshold_exceeded: bool = False


class UsageSummaryResponseDTO(BaseModel):
    organization_id: uuid.UUID
    subscription_id: uuid.UUID
    period_start: datetime
    period_end: datetime
    items: list[UsageSummaryItemDTO]
