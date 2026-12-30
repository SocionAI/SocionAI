"""Full SocionAI Parity REST Endpoints for Remaining Ecosystem, CRM, Billing, Ops & Reference Models."""

import hashlib
import secrets
import uuid
from datetime import datetime, timezone
from typing import Annotated, Any, TypeVar

from fastapi import APIRouter, Depends, Query, status
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.common.schemas import StandardResponseEnvelope
from app.core.authorization import Permission
from app.core.database import get_db_session
from app.core.tenancy import TenantContext, get_current_tenant_context, require_permission
from app.modules.ecosystem.models import (
    BlockchainAuditRecord,
    CalendarSyncConfig,
    CallQueueConfig,
    ConversationMergeLog,
    CrmDocument,
    CrmLeadCaptureForm,
    CrmLeadScoringRule,
    CustomerInvoice,
    CustomerRenewalUpsell,
    CustomerSuccessPlan,
    DeveloperWebhook,
    DigitalTwinSimulation,
    DocumentIntelligenceRecord,
    EnterpriseLicense,
    InboxProviderConfig,
    IotDeviceTelemetry,
    LicenseActivation,
    LowCodeComponent,
    LowCodeExecution,
    MeetingIntegrationConfig,
    PaymentGatewayConfig,
    PluginReview,
    ReferenceCity,
    ReferenceCountry,
    ReferenceCurrency,
    ReferenceLanguage,
    ReferenceState,
    Refund,
    RegistrationConfig,
    SavedPaymentMethod,
    TaxExemption,
    TaxRule,
    UpgradeRequest,
)

parity_router = APIRouter()
_T = TypeVar("_T")


class _Orm(BaseModel):
    model_config = ConfigDict(from_attributes=True)


async def _save(db: AsyncSession, row: _T) -> _T:
    now = datetime.now(timezone.utc)
    if getattr(row, "id", None) is None:
        row.id = uuid.uuid4()  # type: ignore[attr-defined]
    if getattr(row, "created_at", None) is None:
        row.created_at = now  # type: ignore[attr-defined]
    if getattr(row, "updated_at", None) is None:
        row.updated_at = now  # type: ignore[attr-defined]
    db.add(row)
    await db.flush()
    return row


async def _list_tenant(db: AsyncSession, model: Any, org_id: uuid.UUID) -> list[Any]:
    stmt = select(model).where(model.organization_id == org_id).order_by(model.created_at.desc())
    return list((await db.execute(stmt)).scalars().all())


# --- Plugin Reviews & Low-Code ---
class PluginReviewCreateDTO(BaseModel):
    plugin_id: uuid.UUID
    rating: int = Field(ge=1, le=5, default=5)
    comment: str = Field(min_length=1, max_length=2000)


class PluginReviewDTO(_Orm):
    id: uuid.UUID
    plugin_id: uuid.UUID
    rating: int
    comment: str
    created_at: datetime


class LowCodeComponentCreateDTO(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    name: str = Field(min_length=2, max_length=120)
    component_type: str = Field(default="FORM", max_length=48)
    definition_json: dict[str, Any] = Field(default_factory=dict, alias="schema_json")


class LowCodeComponentDTO(_Orm):
    model_config = ConfigDict(from_attributes=True, populate_by_name=True)

    id: uuid.UUID
    name: str
    component_type: str
    definition_json: dict[str, Any] = Field(alias="schema_json")
    is_published: bool
    created_at: datetime


class LowCodeExecutionCreateDTO(BaseModel):
    component_id: uuid.UUID
    input_json: dict[str, Any] = Field(default_factory=dict)


class LowCodeExecutionDTO(_Orm):
    id: uuid.UUID
    component_id: uuid.UUID
    status: str
    input_json: dict[str, Any]
    output_json: dict[str, Any]
    created_at: datetime


class DeveloperWebhookCreateDTO(BaseModel):
    app_id: uuid.UUID
    target_url: str = Field(min_length=8, max_length=400)
    events: list[str] = Field(default_factory=lambda: ["*"])

    def model_post_init(self, __context: Any) -> None:
        from app.core.exceptions import ValidationException
        from app.core.ssrf import validate_external_url_sync

        try:
            self.target_url = validate_external_url_sync(self.target_url.strip())
        except Exception as exc:
            raise ValidationException(
                "Developer webhook target_url must resolve to a valid public URL."
            ) from exc


class DeveloperWebhookDTO(_Orm):
    id: uuid.UUID
    app_id: uuid.UUID
    target_url: str
    events: list[str]
    is_active: bool
    created_at: datetime


class DeveloperWebhookCreatedDTO(DeveloperWebhookDTO):
    signing_secret: str


class DocIntelCreateDTO(BaseModel):
    document_name: str = Field(min_length=2, max_length=200)
    doc_category: str = Field(default="CONTRACT", max_length=64)
    extracted_fields_json: dict[str, Any] = Field(default_factory=dict)
    confidence_score: int = Field(ge=0, le=100, default=95)


class DocIntelDTO(_Orm):
    id: uuid.UUID
    document_name: str
    doc_category: str
    extracted_fields_json: dict[str, Any]
    confidence_score: int
    created_at: datetime


# --- CRM & Sales Sub-Models ---
class CrmScoringRuleCreateDTO(BaseModel):
    name: str = Field(min_length=2, max_length=120)
    signal_key: str = Field(min_length=2, max_length=80)
    points_delta: int = 10


class CrmScoringRuleDTO(_Orm):
    id: uuid.UUID
    name: str
    signal_key: str
    points_delta: int
    is_active: bool


class CrmCaptureFormCreateDTO(BaseModel):
    name: str = Field(min_length=2, max_length=120)
    slug: str = Field(min_length=2, max_length=120)
    fields_json: list[dict[str, Any]] = Field(default_factory=list)


class CrmCaptureFormDTO(_Orm):
    id: uuid.UUID
    name: str
    slug: str
    fields_json: list[dict[str, Any]]
    is_active: bool


class CustomerSuccessPlanCreateDTO(BaseModel):
    customer_email: str = Field(min_length=3, max_length=255)
    plan_title: str = Field(min_length=2, max_length=160)
    milestones_json: list[str] = Field(default_factory=list)


class CustomerSuccessPlanDTO(_Orm):
    id: uuid.UUID
    customer_email: str
    plan_title: str
    milestones_json: list[str]
    status: str


class RenewalUpsellCreateDTO(BaseModel):
    customer_email: str = Field(min_length=3, max_length=255)
    opportunity_type: str = Field(default="RENEWAL", max_length=32)
    estimated_arr_cents: int = Field(ge=0, default=0)


class RenewalUpsellDTO(_Orm):
    id: uuid.UUID
    customer_email: str
    opportunity_type: str
    estimated_arr_cents: int
    status: str


class CrmDocumentCreateDTO(BaseModel):
    title: str = Field(min_length=2, max_length=200)
    file_url: str = Field(min_length=4, max_length=400)
    doc_type: str = Field(default="PROPOSAL", max_length=48)


class CrmDocumentDTO(_Orm):
    id: uuid.UUID
    title: str
    file_url: str
    doc_type: str


class CustomerInvoiceCreateDTO(BaseModel):
    invoice_number: str = Field(min_length=2, max_length=64)
    customer_email: str = Field(min_length=3, max_length=255)
    amount_due_cents: int = Field(ge=0)
    currency: str = Field(default="USD", max_length=12)


class CustomerInvoiceDTO(_Orm):
    id: uuid.UUID
    invoice_number: str
    customer_email: str
    amount_due_cents: int
    currency: str
    status: str


# --- Bookings, Call Center & Inbox ---
class CalendarSyncCreateDTO(BaseModel):
    provider: str = Field(default="GOOGLE_CALENDAR", max_length=48)
    calendar_id: str = Field(min_length=2, max_length=180)
    sync_direction: str = Field(default="BIDIRECTIONAL", max_length=24)


class CalendarSyncDTO(_Orm):
    id: uuid.UUID
    provider: str
    calendar_id: str
    sync_direction: str
    is_active: bool


class MeetingConfigCreateDTO(BaseModel):
    provider: str = Field(default="ZOOM", max_length=48)
    account_email: str = Field(min_length=3, max_length=255)


class MeetingConfigDTO(_Orm):
    id: uuid.UUID
    provider: str
    account_email: str
    is_active: bool


class CallQueueCreateDTO(BaseModel):
    queue_name: str = Field(min_length=2, max_length=120)
    max_wait_seconds: int = Field(ge=10, le=3600, default=180)


class CallQueueDTO(_Orm):
    id: uuid.UUID
    queue_name: str
    max_wait_seconds: int
    is_active: bool


class InboxProviderCreateDTO(BaseModel):
    provider: str = Field(default="IMAP_SMTP", max_length=48)
    channel_address: str = Field(min_length=3, max_length=255)


class InboxProviderDTO(_Orm):
    id: uuid.UUID
    provider: str
    channel_address: str
    is_active: bool


class ConversationMergeCreateDTO(BaseModel):
    source_thread_id: str = Field(min_length=1, max_length=120)
    target_thread_id: str = Field(min_length=1, max_length=120)


class ConversationMergeDTO(_Orm):
    id: uuid.UUID
    source_thread_id: str
    target_thread_id: str
    created_at: datetime


# --- Billing, Licensing, Tax & Emerging Tech ---
class EnterpriseLicenseCreateDTO(BaseModel):
    seat_limit: int = Field(ge=1, default=25)


class EnterpriseLicenseDTO(_Orm):
    id: uuid.UUID
    seat_limit: int
    status: str
    created_at: datetime


class LicenseActivationCreateDTO(BaseModel):
    license_id: uuid.UUID
    activated_node: str = Field(min_length=2, max_length=120)


class LicenseActivationDTO(_Orm):
    id: uuid.UUID
    license_id: uuid.UUID
    activated_node: str
    status: str


class TaxRuleCreateDTO(BaseModel):
    name: str = Field(min_length=2, max_length=120)
    country_code: str = Field(default="US", max_length=8)
    priority: int = 1


class TaxRuleDTO(_Orm):
    id: uuid.UUID
    name: str
    country_code: str
    priority: int
    is_active: bool


class TaxExemptionCreateDTO(BaseModel):
    certificate_ref: str = Field(min_length=2, max_length=120)
    region_code: str = Field(min_length=2, max_length=24)


class TaxExemptionDTO(_Orm):
    id: uuid.UUID
    certificate_ref: str
    region_code: str
    status: str


class SavedPaymentMethodCreateDTO(BaseModel):
    brand: str = Field(default="VISA", max_length=32)
    last4: str = Field(min_length=4, max_length=4)
    exp_month: int = Field(ge=1, le=12)
    exp_year: int = Field(ge=2025, le=2060)


class SavedPaymentMethodDTO(_Orm):
    id: uuid.UUID
    brand: str
    last4: str
    exp_month: int
    exp_year: int
    is_default: bool


class PaymentGatewayCreateDTO(BaseModel):
    provider: str = Field(default="STRIPE", max_length=48)
    mode: str = Field(default="SANDBOX", max_length=24)


class PaymentGatewayDTO(_Orm):
    id: uuid.UUID
    provider: str
    mode: str
    is_active: bool


class RegistrationConfigDTO(_Orm):
    id: uuid.UUID
    allow_self_signup: bool
    require_email_otp: bool
    require_captcha: bool


class RegistrationConfigUpsertDTO(BaseModel):
    allow_self_signup: bool = True
    require_email_otp: bool = True
    require_captcha: bool = True


class UpgradeRequestCreateDTO(BaseModel):
    requested_tier: str = Field(min_length=2, max_length=48)
    notes: str = Field(default="", max_length=300)


class UpgradeRequestDTO(_Orm):
    id: uuid.UUID
    requested_tier: str
    notes: str
    status: str


class RefundCreateDTO(BaseModel):
    invoice_id: uuid.UUID
    amount_cents: int = Field(ge=1)
    reason: str = Field(min_length=2, max_length=240)


class RefundDTO(_Orm):
    id: uuid.UUID
    invoice_id: uuid.UUID
    amount_cents: int
    reason: str
    status: str


class IotTelemetryCreateDTO(BaseModel):
    device_id: str = Field(min_length=2, max_length=120)
    metric_name: str = Field(min_length=2, max_length=80)
    metric_value: str = Field(min_length=1, max_length=120)


class IotTelemetryDTO(_Orm):
    id: uuid.UUID
    device_id: str
    metric_name: str
    metric_value: str


class BlockchainAuditCreateDTO(BaseModel):
    entity_type: str = Field(min_length=2, max_length=64)
    payload_sha256: str = Field(min_length=64, max_length=64)


class BlockchainAuditDTO(_Orm):
    id: uuid.UUID
    entity_type: str
    payload_sha256: str
    chain_anchor_ref: str


class DigitalTwinCreateDTO(BaseModel):
    scenario_name: str = Field(min_length=2, max_length=160)
    parameters_json: dict[str, Any] = Field(default_factory=dict)


class DigitalTwinDTO(_Orm):
    id: uuid.UUID
    scenario_name: str
    parameters_json: dict[str, Any]
    outcome_summary: str


# === Endpoints ===
@parity_router.post(
    "/marketplace/reviews",
    response_model=StandardResponseEnvelope[PluginReviewDTO],
    status_code=status.HTTP_201_CREATED,
)
async def create_plugin_review(
    dto: PluginReviewCreateDTO,
    ctx: Annotated[TenantContext, Depends(require_permission(Permission.INBOX_REPLY.value))],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[PluginReviewDTO]:
    row = await _save(
        db,
        PluginReview(
            organization_id=ctx.organization.id, tenant_id=ctx.organization.id, **dto.model_dump()
        ),
    )
    return StandardResponseEnvelope(data=PluginReviewDTO.model_validate(row))


@parity_router.get(
    "/marketplace/reviews", response_model=StandardResponseEnvelope[list[PluginReviewDTO]]
)
async def list_plugin_reviews(
    ctx: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[list[PluginReviewDTO]]:
    return StandardResponseEnvelope(
        data=[
            PluginReviewDTO.model_validate(r)
            for r in await _list_tenant(db, PluginReview, ctx.organization.id)
        ]
    )


@parity_router.post(
    "/low-code/components",
    response_model=StandardResponseEnvelope[LowCodeComponentDTO],
    status_code=status.HTTP_201_CREATED,
)
async def create_lowcode_component(
    dto: LowCodeComponentCreateDTO,
    ctx: Annotated[
        TenantContext, Depends(require_permission(Permission.INTEGRATIONS_MANAGE.value))
    ],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[LowCodeComponentDTO]:
    row = await _save(
        db,
        LowCodeComponent(
            organization_id=ctx.organization.id,
            tenant_id=ctx.organization.id,
            is_published=True,
            name=dto.name,
            component_type=dto.component_type,
            schema_json=dto.definition_json,
        ),
    )
    return StandardResponseEnvelope(data=LowCodeComponentDTO.model_validate(row))


@parity_router.get(
    "/low-code/components", response_model=StandardResponseEnvelope[list[LowCodeComponentDTO]]
)
async def list_lowcode_components(
    ctx: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[list[LowCodeComponentDTO]]:
    return StandardResponseEnvelope(
        data=[
            LowCodeComponentDTO.model_validate(r)
            for r in await _list_tenant(db, LowCodeComponent, ctx.organization.id)
        ]
    )


@parity_router.post(
    "/low-code/executions",
    response_model=StandardResponseEnvelope[LowCodeExecutionDTO],
    status_code=status.HTTP_201_CREATED,
)
async def create_lowcode_execution(
    dto: LowCodeExecutionCreateDTO,
    ctx: Annotated[TenantContext, Depends(require_permission(Permission.INBOX_REPLY.value))],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[LowCodeExecutionDTO]:
    row = await _save(
        db,
        LowCodeExecution(
            organization_id=ctx.organization.id,
            tenant_id=ctx.organization.id,
            status="COMPLETED",
            output_json={"executed": True},
            **dto.model_dump(),
        ),
    )
    return StandardResponseEnvelope(data=LowCodeExecutionDTO.model_validate(row))


@parity_router.post(
    "/developer/webhooks",
    response_model=StandardResponseEnvelope[DeveloperWebhookCreatedDTO],
    status_code=status.HTTP_201_CREATED,
)
async def create_developer_webhook(
    dto: DeveloperWebhookCreateDTO,
    ctx: Annotated[
        TenantContext, Depends(require_permission(Permission.INTEGRATIONS_MANAGE.value))
    ],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[DeveloperWebhookCreatedDTO]:
    signing_secret = secrets.token_urlsafe(24)
    secret_hash = hashlib.sha256(signing_secret.encode()).hexdigest()
    row = await _save(
        db,
        DeveloperWebhook(
            organization_id=ctx.organization.id,
            tenant_id=ctx.organization.id,
            secret_hash=secret_hash,
            is_active=True,
            **dto.model_dump(),
        ),
    )
    payload = DeveloperWebhookDTO.model_validate(row).model_dump()
    payload["signing_secret"] = signing_secret
    return StandardResponseEnvelope(data=DeveloperWebhookCreatedDTO(**payload))


@parity_router.get(
    "/developer/webhooks", response_model=StandardResponseEnvelope[list[DeveloperWebhookDTO]]
)
async def list_developer_webhooks(
    ctx: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[list[DeveloperWebhookDTO]]:
    return StandardResponseEnvelope(
        data=[
            DeveloperWebhookDTO.model_validate(r)
            for r in await _list_tenant(db, DeveloperWebhook, ctx.organization.id)
        ]
    )


@parity_router.post(
    "/document-intelligence",
    response_model=StandardResponseEnvelope[DocIntelDTO],
    status_code=status.HTTP_201_CREATED,
)
async def create_doc_intel(
    dto: DocIntelCreateDTO,
    ctx: Annotated[
        TenantContext, Depends(require_permission(Permission.INTEGRATIONS_MANAGE.value))
    ],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[DocIntelDTO]:
    row = await _save(
        db,
        DocumentIntelligenceRecord(
            organization_id=ctx.organization.id, tenant_id=ctx.organization.id, **dto.model_dump()
        ),
    )
    return StandardResponseEnvelope(data=DocIntelDTO.model_validate(row))


@parity_router.get(
    "/document-intelligence", response_model=StandardResponseEnvelope[list[DocIntelDTO]]
)
async def list_doc_intel(
    ctx: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[list[DocIntelDTO]]:
    return StandardResponseEnvelope(
        data=[
            DocIntelDTO.model_validate(r)
            for r in await _list_tenant(db, DocumentIntelligenceRecord, ctx.organization.id)
        ]
    )


@parity_router.post(
    "/crm/scoring-rules",
    response_model=StandardResponseEnvelope[CrmScoringRuleDTO],
    status_code=status.HTTP_201_CREATED,
)
async def create_scoring_rule(
    dto: CrmScoringRuleCreateDTO,
    ctx: Annotated[
        TenantContext, Depends(require_permission(Permission.INTEGRATIONS_MANAGE.value))
    ],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[CrmScoringRuleDTO]:
    row = await _save(
        db,
        CrmLeadScoringRule(
            organization_id=ctx.organization.id,
            tenant_id=ctx.organization.id,
            is_active=True,
            **dto.model_dump(),
        ),
    )
    return StandardResponseEnvelope(data=CrmScoringRuleDTO.model_validate(row))


@parity_router.get(
    "/crm/scoring-rules", response_model=StandardResponseEnvelope[list[CrmScoringRuleDTO]]
)
async def list_scoring_rules(
    ctx: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[list[CrmScoringRuleDTO]]:
    return StandardResponseEnvelope(
        data=[
            CrmScoringRuleDTO.model_validate(r)
            for r in await _list_tenant(db, CrmLeadScoringRule, ctx.organization.id)
        ]
    )


@parity_router.post(
    "/crm/capture-forms",
    response_model=StandardResponseEnvelope[CrmCaptureFormDTO],
    status_code=status.HTTP_201_CREATED,
)
async def create_capture_form(
    dto: CrmCaptureFormCreateDTO,
    ctx: Annotated[
        TenantContext, Depends(require_permission(Permission.INTEGRATIONS_MANAGE.value))
    ],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[CrmCaptureFormDTO]:
    row = await _save(
        db,
        CrmLeadCaptureForm(
            organization_id=ctx.organization.id,
            tenant_id=ctx.organization.id,
            is_active=True,
            **dto.model_dump(),
        ),
    )
    return StandardResponseEnvelope(data=CrmCaptureFormDTO.model_validate(row))


@parity_router.get(
    "/crm/capture-forms", response_model=StandardResponseEnvelope[list[CrmCaptureFormDTO]]
)
async def list_capture_forms(
    ctx: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[list[CrmCaptureFormDTO]]:
    return StandardResponseEnvelope(
        data=[
            CrmCaptureFormDTO.model_validate(r)
            for r in await _list_tenant(db, CrmLeadCaptureForm, ctx.organization.id)
        ]
    )


@parity_router.post(
    "/crm/success-plans",
    response_model=StandardResponseEnvelope[CustomerSuccessPlanDTO],
    status_code=status.HTTP_201_CREATED,
)
async def create_success_plan(
    dto: CustomerSuccessPlanCreateDTO,
    ctx: Annotated[TenantContext, Depends(require_permission(Permission.INBOX_REPLY.value))],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[CustomerSuccessPlanDTO]:
    row = await _save(
        db,
        CustomerSuccessPlan(
            organization_id=ctx.organization.id,
            tenant_id=ctx.organization.id,
            status="ACTIVE",
            **dto.model_dump(),
        ),
    )
    return StandardResponseEnvelope(data=CustomerSuccessPlanDTO.model_validate(row))


@parity_router.get(
    "/crm/success-plans", response_model=StandardResponseEnvelope[list[CustomerSuccessPlanDTO]]
)
async def list_success_plans(
    ctx: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[list[CustomerSuccessPlanDTO]]:
    return StandardResponseEnvelope(
        data=[
            CustomerSuccessPlanDTO.model_validate(r)
            for r in await _list_tenant(db, CustomerSuccessPlan, ctx.organization.id)
        ]
    )


@parity_router.post(
    "/crm/renewals",
    response_model=StandardResponseEnvelope[RenewalUpsellDTO],
    status_code=status.HTTP_201_CREATED,
)
async def create_renewal(
    dto: RenewalUpsellCreateDTO,
    ctx: Annotated[TenantContext, Depends(require_permission(Permission.INBOX_REPLY.value))],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[RenewalUpsellDTO]:
    row = await _save(
        db,
        CustomerRenewalUpsell(
            organization_id=ctx.organization.id,
            tenant_id=ctx.organization.id,
            status="OPEN",
            **dto.model_dump(),
        ),
    )
    return StandardResponseEnvelope(data=RenewalUpsellDTO.model_validate(row))


@parity_router.get("/crm/renewals", response_model=StandardResponseEnvelope[list[RenewalUpsellDTO]])
async def list_renewals(
    ctx: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[list[RenewalUpsellDTO]]:
    return StandardResponseEnvelope(
        data=[
            RenewalUpsellDTO.model_validate(r)
            for r in await _list_tenant(db, CustomerRenewalUpsell, ctx.organization.id)
        ]
    )


@parity_router.post(
    "/crm/documents",
    response_model=StandardResponseEnvelope[CrmDocumentDTO],
    status_code=status.HTTP_201_CREATED,
)
async def create_crm_doc(
    dto: CrmDocumentCreateDTO,
    ctx: Annotated[TenantContext, Depends(require_permission(Permission.INBOX_REPLY.value))],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[CrmDocumentDTO]:
    row = await _save(
        db,
        CrmDocument(
            organization_id=ctx.organization.id, tenant_id=ctx.organization.id, **dto.model_dump()
        ),
    )
    return StandardResponseEnvelope(data=CrmDocumentDTO.model_validate(row))


@parity_router.get("/crm/documents", response_model=StandardResponseEnvelope[list[CrmDocumentDTO]])
async def list_crm_docs(
    ctx: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[list[CrmDocumentDTO]]:
    return StandardResponseEnvelope(
        data=[
            CrmDocumentDTO.model_validate(r)
            for r in await _list_tenant(db, CrmDocument, ctx.organization.id)
        ]
    )


@parity_router.post(
    "/crm/invoices",
    response_model=StandardResponseEnvelope[CustomerInvoiceDTO],
    status_code=status.HTTP_201_CREATED,
)
async def create_invoice(
    dto: CustomerInvoiceCreateDTO,
    ctx: Annotated[TenantContext, Depends(require_permission(Permission.BILLING_MANAGE.value))],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[CustomerInvoiceDTO]:
    row = await _save(
        db,
        CustomerInvoice(
            organization_id=ctx.organization.id,
            tenant_id=ctx.organization.id,
            status="OPEN",
            **dto.model_dump(),
        ),
    )
    return StandardResponseEnvelope(data=CustomerInvoiceDTO.model_validate(row))


@parity_router.get(
    "/crm/invoices", response_model=StandardResponseEnvelope[list[CustomerInvoiceDTO]]
)
async def list_invoices(
    ctx: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[list[CustomerInvoiceDTO]]:
    return StandardResponseEnvelope(
        data=[
            CustomerInvoiceDTO.model_validate(r)
            for r in await _list_tenant(db, CustomerInvoice, ctx.organization.id)
        ]
    )


@parity_router.post(
    "/bookings/calendar-sync",
    response_model=StandardResponseEnvelope[CalendarSyncDTO],
    status_code=status.HTTP_201_CREATED,
)
async def create_calendar_sync(
    dto: CalendarSyncCreateDTO,
    ctx: Annotated[TenantContext, Depends(require_permission(Permission.INBOX_REPLY.value))],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[CalendarSyncDTO]:
    row = await _save(
        db,
        CalendarSyncConfig(
            organization_id=ctx.organization.id,
            tenant_id=ctx.organization.id,
            is_active=True,
            **dto.model_dump(),
        ),
    )
    return StandardResponseEnvelope(data=CalendarSyncDTO.model_validate(row))


@parity_router.get(
    "/bookings/calendar-sync", response_model=StandardResponseEnvelope[list[CalendarSyncDTO]]
)
async def list_calendar_sync(
    ctx: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[list[CalendarSyncDTO]]:
    return StandardResponseEnvelope(
        data=[
            CalendarSyncDTO.model_validate(r)
            for r in await _list_tenant(db, CalendarSyncConfig, ctx.organization.id)
        ]
    )


@parity_router.post(
    "/bookings/meetings",
    response_model=StandardResponseEnvelope[MeetingConfigDTO],
    status_code=status.HTTP_201_CREATED,
)
async def create_meeting_config(
    dto: MeetingConfigCreateDTO,
    ctx: Annotated[TenantContext, Depends(require_permission(Permission.INBOX_REPLY.value))],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[MeetingConfigDTO]:
    row = await _save(
        db,
        MeetingIntegrationConfig(
            organization_id=ctx.organization.id,
            tenant_id=ctx.organization.id,
            is_active=True,
            **dto.model_dump(),
        ),
    )
    return StandardResponseEnvelope(data=MeetingConfigDTO.model_validate(row))


@parity_router.get(
    "/bookings/meetings", response_model=StandardResponseEnvelope[list[MeetingConfigDTO]]
)
async def list_meeting_configs(
    ctx: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[list[MeetingConfigDTO]]:
    return StandardResponseEnvelope(
        data=[
            MeetingConfigDTO.model_validate(r)
            for r in await _list_tenant(db, MeetingIntegrationConfig, ctx.organization.id)
        ]
    )


@parity_router.post(
    "/call-queues",
    response_model=StandardResponseEnvelope[CallQueueDTO],
    status_code=status.HTTP_201_CREATED,
)
async def create_call_queue(
    dto: CallQueueCreateDTO,
    ctx: Annotated[
        TenantContext, Depends(require_permission(Permission.INTEGRATIONS_MANAGE.value))
    ],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[CallQueueDTO]:
    row = await _save(
        db,
        CallQueueConfig(
            organization_id=ctx.organization.id,
            tenant_id=ctx.organization.id,
            is_active=True,
            **dto.model_dump(),
        ),
    )
    return StandardResponseEnvelope(data=CallQueueDTO.model_validate(row))


@parity_router.get("/call-queues", response_model=StandardResponseEnvelope[list[CallQueueDTO]])
async def list_call_queues(
    ctx: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[list[CallQueueDTO]]:
    return StandardResponseEnvelope(
        data=[
            CallQueueDTO.model_validate(r)
            for r in await _list_tenant(db, CallQueueConfig, ctx.organization.id)
        ]
    )


@parity_router.post(
    "/inbox/providers",
    response_model=StandardResponseEnvelope[InboxProviderDTO],
    status_code=status.HTTP_201_CREATED,
)
async def create_inbox_provider(
    dto: InboxProviderCreateDTO,
    ctx: Annotated[
        TenantContext, Depends(require_permission(Permission.INTEGRATIONS_MANAGE.value))
    ],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[InboxProviderDTO]:
    row = await _save(
        db,
        InboxProviderConfig(
            organization_id=ctx.organization.id,
            tenant_id=ctx.organization.id,
            is_active=True,
            **dto.model_dump(),
        ),
    )
    return StandardResponseEnvelope(data=InboxProviderDTO.model_validate(row))


@parity_router.get(
    "/inbox/providers", response_model=StandardResponseEnvelope[list[InboxProviderDTO]]
)
async def list_inbox_providers(
    ctx: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[list[InboxProviderDTO]]:
    return StandardResponseEnvelope(
        data=[
            InboxProviderDTO.model_validate(r)
            for r in await _list_tenant(db, InboxProviderConfig, ctx.organization.id)
        ]
    )


@parity_router.post(
    "/inbox/merges",
    response_model=StandardResponseEnvelope[ConversationMergeDTO],
    status_code=status.HTTP_201_CREATED,
)
async def merge_conversations(
    dto: ConversationMergeCreateDTO,
    ctx: Annotated[TenantContext, Depends(require_permission(Permission.INBOX_REPLY.value))],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[ConversationMergeDTO]:
    row = await _save(
        db,
        ConversationMergeLog(
            organization_id=ctx.organization.id,
            tenant_id=ctx.organization.id,
            merged_by_user_id=ctx.user.id,
            **dto.model_dump(),
        ),
    )
    return StandardResponseEnvelope(data=ConversationMergeDTO.model_validate(row))


@parity_router.post(
    "/billing/licenses",
    response_model=StandardResponseEnvelope[EnterpriseLicenseDTO],
    status_code=status.HTTP_201_CREATED,
)
async def create_license(
    dto: EnterpriseLicenseCreateDTO,
    ctx: Annotated[TenantContext, Depends(require_permission(Permission.BILLING_MANAGE.value))],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[EnterpriseLicenseDTO]:
    key_hash = hashlib.sha256(secrets.token_urlsafe(24).encode()).hexdigest()
    row = await _save(
        db,
        EnterpriseLicense(
            organization_id=ctx.organization.id,
            tenant_id=ctx.organization.id,
            license_key_hash=key_hash,
            status="ACTIVE",
            seat_limit=dto.seat_limit,
        ),
    )
    return StandardResponseEnvelope(data=EnterpriseLicenseDTO.model_validate(row))


@parity_router.get(
    "/billing/licenses", response_model=StandardResponseEnvelope[list[EnterpriseLicenseDTO]]
)
async def list_licenses(
    ctx: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[list[EnterpriseLicenseDTO]]:
    return StandardResponseEnvelope(
        data=[
            EnterpriseLicenseDTO.model_validate(r)
            for r in await _list_tenant(db, EnterpriseLicense, ctx.organization.id)
        ]
    )


@parity_router.post(
    "/billing/licenses/activate",
    response_model=StandardResponseEnvelope[LicenseActivationDTO],
    status_code=status.HTTP_201_CREATED,
)
async def activate_license(
    dto: LicenseActivationCreateDTO,
    ctx: Annotated[TenantContext, Depends(require_permission(Permission.BILLING_MANAGE.value))],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[LicenseActivationDTO]:
    row = await _save(
        db,
        LicenseActivation(
            organization_id=ctx.organization.id,
            tenant_id=ctx.organization.id,
            status="ACTIVATED",
            **dto.model_dump(),
        ),
    )
    return StandardResponseEnvelope(data=LicenseActivationDTO.model_validate(row))


@parity_router.post(
    "/billing/tax-rules",
    response_model=StandardResponseEnvelope[TaxRuleDTO],
    status_code=status.HTTP_201_CREATED,
)
async def create_tax_rule(
    dto: TaxRuleCreateDTO,
    ctx: Annotated[TenantContext, Depends(require_permission(Permission.BILLING_MANAGE.value))],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[TaxRuleDTO]:
    row = await _save(
        db,
        TaxRule(
            organization_id=ctx.organization.id,
            tenant_id=ctx.organization.id,
            is_active=True,
            **dto.model_dump(),
        ),
    )
    return StandardResponseEnvelope(data=TaxRuleDTO.model_validate(row))


@parity_router.get("/billing/tax-rules", response_model=StandardResponseEnvelope[list[TaxRuleDTO]])
async def list_tax_rules(
    ctx: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[list[TaxRuleDTO]]:
    return StandardResponseEnvelope(
        data=[
            TaxRuleDTO.model_validate(r)
            for r in await _list_tenant(db, TaxRule, ctx.organization.id)
        ]
    )


@parity_router.post(
    "/billing/tax-exemptions",
    response_model=StandardResponseEnvelope[TaxExemptionDTO],
    status_code=status.HTTP_201_CREATED,
)
async def create_tax_exemption(
    dto: TaxExemptionCreateDTO,
    ctx: Annotated[TenantContext, Depends(require_permission(Permission.BILLING_MANAGE.value))],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[TaxExemptionDTO]:
    row = await _save(
        db,
        TaxExemption(
            organization_id=ctx.organization.id,
            tenant_id=ctx.organization.id,
            status="VERIFIED",
            **dto.model_dump(),
        ),
    )
    return StandardResponseEnvelope(data=TaxExemptionDTO.model_validate(row))


@parity_router.post(
    "/billing/payment-methods",
    response_model=StandardResponseEnvelope[SavedPaymentMethodDTO],
    status_code=status.HTTP_201_CREATED,
)
async def create_payment_method(
    dto: SavedPaymentMethodCreateDTO,
    ctx: Annotated[TenantContext, Depends(require_permission(Permission.BILLING_MANAGE.value))],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[SavedPaymentMethodDTO]:
    row = await _save(
        db,
        SavedPaymentMethod(
            organization_id=ctx.organization.id,
            tenant_id=ctx.organization.id,
            is_default=True,
            **dto.model_dump(),
        ),
    )
    return StandardResponseEnvelope(data=SavedPaymentMethodDTO.model_validate(row))


@parity_router.get(
    "/billing/payment-methods", response_model=StandardResponseEnvelope[list[SavedPaymentMethodDTO]]
)
async def list_payment_methods(
    ctx: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[list[SavedPaymentMethodDTO]]:
    return StandardResponseEnvelope(
        data=[
            SavedPaymentMethodDTO.model_validate(r)
            for r in await _list_tenant(db, SavedPaymentMethod, ctx.organization.id)
        ]
    )


@parity_router.post(
    "/billing/payment-gateways",
    response_model=StandardResponseEnvelope[PaymentGatewayDTO],
    status_code=status.HTTP_201_CREATED,
)
async def create_payment_gateway(
    dto: PaymentGatewayCreateDTO,
    ctx: Annotated[TenantContext, Depends(require_permission(Permission.BILLING_MANAGE.value))],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[PaymentGatewayDTO]:
    row = await _save(
        db,
        PaymentGatewayConfig(
            organization_id=ctx.organization.id,
            tenant_id=ctx.organization.id,
            is_active=True,
            **dto.model_dump(),
        ),
    )
    return StandardResponseEnvelope(data=PaymentGatewayDTO.model_validate(row))


@parity_router.get(
    "/billing/payment-gateways", response_model=StandardResponseEnvelope[list[PaymentGatewayDTO]]
)
async def list_payment_gateways(
    ctx: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[list[PaymentGatewayDTO]]:
    return StandardResponseEnvelope(
        data=[
            PaymentGatewayDTO.model_validate(r)
            for r in await _list_tenant(db, PaymentGatewayConfig, ctx.organization.id)
        ]
    )


@parity_router.post(
    "/registration-config",
    response_model=StandardResponseEnvelope[RegistrationConfigDTO],
    status_code=status.HTTP_201_CREATED,
)
async def upsert_registration_config(
    dto: RegistrationConfigUpsertDTO,
    ctx: Annotated[
        TenantContext, Depends(require_permission(Permission.INTEGRATIONS_MANAGE.value))
    ],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[RegistrationConfigDTO]:
    row = await _save(
        db,
        RegistrationConfig(
            organization_id=ctx.organization.id, tenant_id=ctx.organization.id, **dto.model_dump()
        ),
    )
    return StandardResponseEnvelope(data=RegistrationConfigDTO.model_validate(row))


@parity_router.post(
    "/billing/upgrade-requests",
    response_model=StandardResponseEnvelope[UpgradeRequestDTO],
    status_code=status.HTTP_201_CREATED,
)
async def create_upgrade_request(
    dto: UpgradeRequestCreateDTO,
    ctx: Annotated[TenantContext, Depends(require_permission(Permission.BILLING_MANAGE.value))],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[UpgradeRequestDTO]:
    row = await _save(
        db,
        UpgradeRequest(
            organization_id=ctx.organization.id,
            tenant_id=ctx.organization.id,
            status="PENDING",
            **dto.model_dump(),
        ),
    )
    return StandardResponseEnvelope(data=UpgradeRequestDTO.model_validate(row))


@parity_router.get(
    "/billing/upgrade-requests", response_model=StandardResponseEnvelope[list[UpgradeRequestDTO]]
)
async def list_upgrade_requests(
    ctx: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[list[UpgradeRequestDTO]]:
    return StandardResponseEnvelope(
        data=[
            UpgradeRequestDTO.model_validate(r)
            for r in await _list_tenant(db, UpgradeRequest, ctx.organization.id)
        ]
    )


@parity_router.post(
    "/billing/refunds",
    response_model=StandardResponseEnvelope[RefundDTO],
    status_code=status.HTTP_201_CREATED,
)
async def create_refund(
    dto: RefundCreateDTO,
    ctx: Annotated[TenantContext, Depends(require_permission(Permission.BILLING_MANAGE.value))],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[RefundDTO]:
    row = await _save(
        db,
        Refund(
            organization_id=ctx.organization.id,
            tenant_id=ctx.organization.id,
            status="REQUESTED",
            **dto.model_dump(),
        ),
    )
    return StandardResponseEnvelope(data=RefundDTO.model_validate(row))


@parity_router.get("/billing/refunds", response_model=StandardResponseEnvelope[list[RefundDTO]])
async def list_refunds(
    ctx: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[list[RefundDTO]]:
    return StandardResponseEnvelope(
        data=[
            RefundDTO.model_validate(r) for r in await _list_tenant(db, Refund, ctx.organization.id)
        ]
    )


@parity_router.get(
    "/reference/localization",
    response_model=StandardResponseEnvelope[dict[str, list[dict[str, str]]]],
)
async def get_reference_localization(
    db: Annotated[AsyncSession, Depends(get_db_session)],
    country_code: str = Query(default=""),
) -> StandardResponseEnvelope[dict[str, list[dict[str, str]]]]:
    countries = [
        {"code": r.code, "name": r.name}
        for r in (await db.execute(select(ReferenceCountry))).scalars().all()
    ]
    currencies = [
        {"code": r.code, "name": r.name, "symbol": r.symbol}
        for r in (await db.execute(select(ReferenceCurrency))).scalars().all()
    ]
    languages = [
        {"code": r.code, "name": r.name}
        for r in (await db.execute(select(ReferenceLanguage))).scalars().all()
    ]
    state_stmt = select(ReferenceState)
    city_stmt = select(ReferenceCity)
    if country_code:
        state_stmt = state_stmt.where(ReferenceState.country_code == country_code.upper())
        city_stmt = city_stmt.where(ReferenceCity.country_code == country_code.upper())
    states = [
        {"country_code": r.country_code, "code": r.code, "name": r.name}
        for r in (await db.execute(state_stmt)).scalars().all()
    ]
    cities = [
        {"country_code": r.country_code, "state_code": r.state_code, "name": r.name}
        for r in (await db.execute(city_stmt)).scalars().all()
    ]
    return StandardResponseEnvelope(
        data={
            "countries": countries,
            "currencies": currencies,
            "languages": languages,
            "states": states,
            "cities": cities,
        }
    )


@parity_router.post(
    "/emerging/iot-telemetry",
    response_model=StandardResponseEnvelope[IotTelemetryDTO],
    status_code=status.HTTP_201_CREATED,
)
async def create_iot_telemetry(
    dto: IotTelemetryCreateDTO,
    ctx: Annotated[TenantContext, Depends(require_permission(Permission.INBOX_REPLY.value))],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[IotTelemetryDTO]:
    row = await _save(
        db,
        IotDeviceTelemetry(
            organization_id=ctx.organization.id, tenant_id=ctx.organization.id, **dto.model_dump()
        ),
    )
    return StandardResponseEnvelope(data=IotTelemetryDTO.model_validate(row))


@parity_router.post(
    "/emerging/blockchain-audit",
    response_model=StandardResponseEnvelope[BlockchainAuditDTO],
    status_code=status.HTTP_201_CREATED,
)
async def create_blockchain_audit(
    dto: BlockchainAuditCreateDTO,
    ctx: Annotated[
        TenantContext, Depends(require_permission(Permission.INTEGRATIONS_MANAGE.value))
    ],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[BlockchainAuditDTO]:
    anchor = f"anchor_{secrets.token_hex(8)}"
    row = await _save(
        db,
        BlockchainAuditRecord(
            organization_id=ctx.organization.id,
            tenant_id=ctx.organization.id,
            chain_anchor_ref=anchor,
            **dto.model_dump(),
        ),
    )
    return StandardResponseEnvelope(data=BlockchainAuditDTO.model_validate(row))


@parity_router.get(
    "/emerging/blockchain-audit", response_model=StandardResponseEnvelope[list[BlockchainAuditDTO]]
)
async def list_blockchain_audits(
    ctx: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[list[BlockchainAuditDTO]]:
    return StandardResponseEnvelope(
        data=[
            BlockchainAuditDTO.model_validate(r)
            for r in await _list_tenant(db, BlockchainAuditRecord, ctx.organization.id)
        ]
    )


@parity_router.post(
    "/emerging/digital-twin",
    response_model=StandardResponseEnvelope[DigitalTwinDTO],
    status_code=status.HTTP_201_CREATED,
)
async def create_digital_twin(
    dto: DigitalTwinCreateDTO,
    ctx: Annotated[
        TenantContext, Depends(require_permission(Permission.INTEGRATIONS_MANAGE.value))
    ],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[DigitalTwinDTO]:
    row = await _save(
        db,
        DigitalTwinSimulation(
            organization_id=ctx.organization.id,
            tenant_id=ctx.organization.id,
            outcome_summary="SIMULATED",
            **dto.model_dump(),
        ),
    )
    return StandardResponseEnvelope(data=DigitalTwinDTO.model_validate(row))
