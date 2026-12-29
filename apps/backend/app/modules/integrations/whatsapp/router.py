"""
RESTful Endpoints for Meta WhatsApp Business Platform (Cloud API v25.0) Integration.
Mounted under /api/v1/integrations/whatsapp.
Reuses Prompt 17 OAuth/Vault/Webhook/Sync framework, enforces Tenant RLS + RBAC,
Idempotency-Key headers, 24h CSW vs Approved Template guards, confirmed deletions,
two-phase prepaid wallet accounting, and explicit HTTP 422 unsupported capability guards.
"""

from __future__ import annotations

import uuid
from datetime import datetime, timezone
from typing import Annotated, Any

from fastapi import APIRouter, Depends, Header, Query, Request, status
from fastapi.responses import PlainTextResponse, Response
from sqlalchemy.ext.asyncio import AsyncSession

from app.common.schemas import StandardResponseEnvelope
from app.core.database import get_db_session
from app.core.tenancy import TenantContext, get_current_tenant_context
from app.modules.integrations import services as int_services
from app.modules.integrations.models import ProviderKey
from app.modules.integrations.schemas import (
    OAuthAuthorizeRequestDTO,
    OAuthAuthorizeResponseDTO,
    OAuthCallbackResultDTO,
    ProviderCapabilityDTO,
    WebhookIngestResponseDTO,
)
from app.modules.integrations.whatsapp import phase2_service, service
from app.modules.integrations.whatsapp.phase2_schemas import (
    WhatsAppDripEnrollmentResponseDTO,
    WhatsAppDripEnrollRequestDTO,
    WhatsAppDripExecuteSummaryDTO,
    WhatsAppDripSequenceCreateDTO,
    WhatsAppDripSequenceResponseDTO,
    WhatsAppLeadRadarNudgeRequestDTO,
    WhatsAppLeadRadarResponseDTO,
    WhatsAppPhoneAiConfigDTO,
    WhatsAppPhoneAiConfigUpdateDTO,
    WhatsAppPhoneAiTestRequestDTO,
    WhatsAppPhoneAiTestResponseDTO,
)
from app.modules.integrations.whatsapp.schemas import (
    WhatsAppAccountResponseDTO,
    WhatsAppAnalyticsQueryRequestDTO,
    WhatsAppAnalyticsSummaryDTO,
    WhatsAppBusinessProfileUpdateRequestDTO,
    WhatsAppCampaignCreateRequestDTO,
    WhatsAppCampaignFunnelDTO,
    WhatsAppCampaignParseRecipientsRequestDTO,
    WhatsAppCampaignParseRecipientsResponseDTO,
    WhatsAppCampaignPauseRequestDTO,
    WhatsAppCampaignRecipientResponseDTO,
    WhatsAppCampaignResponseDTO,
    WhatsAppContactOptStatusUpdateDTO,
    WhatsAppContactResponseDTO,
    WhatsAppContactUpsertRequestDTO,
    WhatsAppConversationResponseDTO,
    WhatsAppConversationStatusUpdateDTO,
    WhatsAppDiscoverRequestDTO,
    WhatsAppEmbeddedSignupCompleteRequestDTO,
    WhatsAppGroupsEligibilityDTO,
    WhatsAppMappingCreateRequestDTO,
    WhatsAppMappingResponseDTO,
    WhatsAppMediaAssetResponseDTO,
    WhatsAppMediaCompleteRequestDTO,
    WhatsAppMediaPresignRequestDTO,
    WhatsAppMediaPresignResponseDTO,
    WhatsAppMessageResponseDTO,
    WhatsAppNotificationResponseDTO,
    WhatsAppOAuthAuthorizeRequestDTO,
    WhatsAppOAuthCallbackRequestDTO,
    WhatsAppPhoneNumberResponseDTO,
    WhatsAppPhoneRegisterRequestDTO,
    WhatsAppSendMessageRequestDTO,
    WhatsAppStatusResponseDTO,
    WhatsAppSyncLogResponseDTO,
    WhatsAppTemplateCreateRequestDTO,
    WhatsAppTemplateResponseDTO,
    WhatsAppUnsupportedActionRequestDTO,
    WhatsAppWalletAccountResponseDTO,
    WhatsAppWalletTopUpRequestDTO,
    WhatsAppWalletTransactionResponseDTO,
)
from app.modules.integrations.whatsapp.validators import (
    WHATSAPP_DEFAULT_SCOPES,
    WHATSAPP_EMBEDDED_SIGNUP_SCOPES,
    is_customer_service_window_open,
    is_free_entry_point_active,
    raise_unsupported_whatsapp_operation,
)

router = APIRouter(
    prefix="/integrations/whatsapp",
    tags=["WhatsApp Business Platform (Cloud API)"],
)


def _serialize_conversation(conv: Any) -> WhatsAppConversationResponseDTO:
    now = datetime.now(timezone.utc)
    dto = WhatsAppConversationResponseDTO.model_validate(conv)
    dto.window_open = is_customer_service_window_open(conv.window_expires_at, now=now)
    dto.free_entry_point_active = is_free_entry_point_active(
        conv.free_entry_point_expires_at, now=now
    )
    return dto


# ── Status & Capability Matrix ────────────────────────────────────────────────


@router.get(
    "/status",
    response_model=StandardResponseEnvelope[WhatsAppStatusResponseDTO],
    summary="Get WhatsApp Business Cloud API Integration Status",
)
async def get_whatsapp_status_endpoint(
    tenant_context: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[WhatsAppStatusResponseDTO]:
    data = await service.get_whatsapp_status(db, tenant_context)
    return StandardResponseEnvelope(data=WhatsAppStatusResponseDTO(**data))


@router.get(
    "/capabilities",
    response_model=StandardResponseEnvelope[list[ProviderCapabilityDTO]],
    summary="List Verified WhatsApp Cloud API Capabilities & Policy Guardrails",
)
async def list_whatsapp_capabilities_endpoint(
    db: Annotated[AsyncSession, Depends(get_db_session)],
    include_unsupported: bool = Query(default=True),
) -> StandardResponseEnvelope[list[ProviderCapabilityDTO]]:
    caps = await int_services.list_provider_capabilities(
        db, ProviderKey.WHATSAPP_BUSINESS.value, include_unsupported=include_unsupported
    )
    return StandardResponseEnvelope(
        data=[ProviderCapabilityDTO.model_validate(c) for c in caps],
        meta={"total": len(caps)},
    )


# ── Embedded Signup & OAuth 2.0 Onboarding ────────────────────────────────────


@router.post(
    "/oauth/authorize",
    response_model=StandardResponseEnvelope[OAuthAuthorizeResponseDTO],
    status_code=status.HTTP_201_CREATED,
    summary="Initiate WhatsApp Embedded Signup or OAuth 2.0 Authorization",
)
async def initiate_whatsapp_oauth_endpoint(
    dto: WhatsAppOAuthAuthorizeRequestDTO,
    tenant_context: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[OAuthAuthorizeResponseDTO]:
    extra: dict[str, Any] = {"onboarding_method": dto.onboarding_method}
    if dto.config_id:
        extra["config_id"] = dto.config_id
    default_scopes = (
        WHATSAPP_EMBEDDED_SIGNUP_SCOPES
        if dto.onboarding_method == "EMBEDDED_SIGNUP"
        else WHATSAPP_DEFAULT_SCOPES
    )
    base_dto = OAuthAuthorizeRequestDTO(
        redirect_uri=dto.redirect_uri,
        scopes=dto.scopes or default_scopes,
        business_id=dto.business_id,
        extra_params=extra,
    )
    res = await int_services.initiate_oauth_authorization(
        db,
        provider_id_or_key=ProviderKey.WHATSAPP_BUSINESS.value,
        dto=base_dto,
        tenant_context=tenant_context,
    )
    return StandardResponseEnvelope(data=OAuthAuthorizeResponseDTO(**res))


@router.post(
    "/oauth/callback",
    response_model=StandardResponseEnvelope[OAuthCallbackResultDTO],
    summary="Complete WhatsApp OAuth Callback & Discover WABA Assets",
)
async def complete_whatsapp_oauth_callback_endpoint(
    dto: WhatsAppOAuthCallbackRequestDTO,
    tenant_context: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[OAuthCallbackResultDTO]:
    result = await int_services.handle_oauth_callback(
        db,
        provider_id_or_key=ProviderKey.WHATSAPP_BUSINESS.value,
        state=dto.state,
        code=dto.code,
        error=dto.error,
        error_description=dto.error_description,
        redirect_uri=dto.redirect_uri,
        tenant_context=tenant_context,
    )
    conn = result.get("connection")
    if conn is not None and result.get("status") == "connected":
        await service.discover_wabas(
            db,
            connection_id=conn.id,
            tenant_context=tenant_context,
            hint_waba_id=dto.waba_id,
        )
    return StandardResponseEnvelope(
        data=OAuthCallbackResultDTO(
            status=result["status"],
            connection=conn,
            provider_key=result["provider_key"],
            granted_scopes=result["granted_scopes"],
            missing_recommended_scopes=result["missing_recommended_scopes"],
            discovered_accounts_count=result["discovered_accounts_count"],
            message=result["message"],
        )
    )


@router.post(
    "/embedded-signup/complete",
    response_model=StandardResponseEnvelope[dict[str, Any]],
    status_code=status.HTTP_201_CREATED,
    summary="Complete Embedded Signup or System User Onboarding + Subscribed Apps & PIN Register",
)
async def complete_embedded_signup_endpoint(
    dto: WhatsAppEmbeddedSignupCompleteRequestDTO,
    tenant_context: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[dict[str, Any]]:
    res = await service.complete_embedded_signup(db, dto, tenant_context)
    return StandardResponseEnvelope(
        data={
            "connection_id": str(res["connection"].id),
            "status": res["connection"].status,
            "wabas": [
                WhatsAppAccountResponseDTO.model_validate(w).model_dump(mode="json")
                for w in res["wabas"]
            ],
            "phone_numbers": [
                WhatsAppPhoneNumberResponseDTO.model_validate(p).model_dump(mode="json")
                for p in res["phones"]
            ],
        }
    )


# ── WABAs, Phone Numbers & Business Mappings ──────────────────────────────────


@router.post(
    "/wabas/discover",
    response_model=StandardResponseEnvelope[list[WhatsAppAccountResponseDTO]],
    summary="Discover WABAs & Phone Numbers for Existing Connection",
)
async def discover_wabas_endpoint(
    dto: WhatsAppDiscoverRequestDTO,
    tenant_context: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[list[WhatsAppAccountResponseDTO]]:
    res = await service.discover_wabas(
        db,
        connection_id=dto.connection_id,
        tenant_context=tenant_context,
        hint_waba_id=dto.waba_id,
    )
    return StandardResponseEnvelope(
        data=[WhatsAppAccountResponseDTO.model_validate(w) for w in res["wabas"]],
        meta={"total": len(res["wabas"])},
    )


@router.get(
    "/wabas",
    response_model=StandardResponseEnvelope[list[WhatsAppAccountResponseDTO]],
    summary="List Connected WhatsApp Business Accounts",
)
async def list_wabas_endpoint(
    tenant_context: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[list[WhatsAppAccountResponseDTO]]:
    items = await service.list_wabas(db, tenant_context)
    return StandardResponseEnvelope(
        data=[WhatsAppAccountResponseDTO.model_validate(i) for i in items],
        meta={"total": len(items)},
    )


@router.get(
    "/phone-numbers",
    response_model=StandardResponseEnvelope[list[WhatsAppPhoneNumberResponseDTO]],
    summary="List Registered WhatsApp Business Phone Numbers",
)
async def list_phone_numbers_endpoint(
    tenant_context: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[list[WhatsAppPhoneNumberResponseDTO]]:
    items = await service.list_phone_numbers(db, tenant_context)
    return StandardResponseEnvelope(
        data=[WhatsAppPhoneNumberResponseDTO.model_validate(i) for i in items],
        meta={"total": len(items)},
    )


@router.post(
    "/phone-numbers/{phone_db_id}/register",
    response_model=StandardResponseEnvelope[WhatsAppPhoneNumberResponseDTO],
    summary="Register Cloud API Phone Number with 6-Digit PIN (Never Persisted)",
)
async def register_phone_number_endpoint(
    phone_db_id: uuid.UUID,
    dto: WhatsAppPhoneRegisterRequestDTO,
    tenant_context: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[WhatsAppPhoneNumberResponseDTO]:
    phone = await service.register_phone_number_pin(
        db, phone_db_id=phone_db_id, dto=dto, tenant_context=tenant_context
    )
    return StandardResponseEnvelope(data=WhatsAppPhoneNumberResponseDTO.model_validate(phone))


@router.patch(
    "/phone-numbers/{phone_db_id}/profile",
    response_model=StandardResponseEnvelope[WhatsAppPhoneNumberResponseDTO],
    summary="Update WhatsApp Business Profile Metadata",
)
async def update_phone_profile_endpoint(
    phone_db_id: uuid.UUID,
    dto: WhatsAppBusinessProfileUpdateRequestDTO,
    tenant_context: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[WhatsAppPhoneNumberResponseDTO]:
    phone = await service.update_phone_business_profile(
        db, phone_db_id=phone_db_id, dto=dto, tenant_context=tenant_context
    )
    return StandardResponseEnvelope(data=WhatsAppPhoneNumberResponseDTO.model_validate(phone))


@router.post(
    "/mappings",
    response_model=StandardResponseEnvelope[WhatsAppMappingResponseDTO],
    status_code=status.HTTP_201_CREATED,
    summary="Map WhatsApp Business Phone Number to SocionAI Business / Branch",
)
async def create_mapping_endpoint(
    dto: WhatsAppMappingCreateRequestDTO,
    tenant_context: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[WhatsAppMappingResponseDTO]:
    m = await service.create_mapping(db, dto, tenant_context)
    return StandardResponseEnvelope(data=WhatsAppMappingResponseDTO.model_validate(m))


@router.get(
    "/mappings",
    response_model=StandardResponseEnvelope[list[WhatsAppMappingResponseDTO]],
    summary="List WhatsApp Business / Branch Mappings",
)
async def list_mappings_endpoint(
    tenant_context: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
    business_id: uuid.UUID | None = Query(default=None),
) -> StandardResponseEnvelope[list[WhatsAppMappingResponseDTO]]:
    items = await service.list_mappings(db, tenant_context, business_id=business_id)
    return StandardResponseEnvelope(
        data=[WhatsAppMappingResponseDTO.model_validate(i) for i in items],
        meta={"total": len(items)},
    )


# ── Templates Lifecycle ───────────────────────────────────────────────────────


@router.post(
    "/templates/sync",
    response_model=StandardResponseEnvelope[list[WhatsAppTemplateResponseDTO]],
    summary="Sync Message Templates from Meta WABA",
)
async def sync_templates_endpoint(
    tenant_context: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
    waba_db_id: uuid.UUID = Query(...),
) -> StandardResponseEnvelope[list[WhatsAppTemplateResponseDTO]]:
    items = await service.sync_templates(db, waba_db_id=waba_db_id, tenant_context=tenant_context)
    return StandardResponseEnvelope(
        data=[WhatsAppTemplateResponseDTO.model_validate(i) for i in items],
        meta={"total": len(items)},
    )


@router.get(
    "/templates",
    response_model=StandardResponseEnvelope[list[WhatsAppTemplateResponseDTO]],
    summary="List WhatsApp Message Templates",
)
async def list_templates_endpoint(
    tenant_context: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
    waba_db_id: uuid.UUID | None = Query(default=None),
) -> StandardResponseEnvelope[list[WhatsAppTemplateResponseDTO]]:
    items = await service.list_templates(db, tenant_context, waba_db_id=waba_db_id)
    return StandardResponseEnvelope(
        data=[WhatsAppTemplateResponseDTO.model_validate(i) for i in items],
        meta={"total": len(items)},
    )


@router.post(
    "/templates",
    response_model=StandardResponseEnvelope[WhatsAppTemplateResponseDTO],
    status_code=status.HTTP_201_CREATED,
    summary="Create WhatsApp Message Template on WABA",
)
async def create_template_endpoint(
    dto: WhatsAppTemplateCreateRequestDTO,
    tenant_context: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[WhatsAppTemplateResponseDTO]:
    tpl = await service.create_template(db, dto, tenant_context)
    return StandardResponseEnvelope(data=WhatsAppTemplateResponseDTO.model_validate(tpl))


@router.delete(
    "/templates/{template_id}",
    response_model=StandardResponseEnvelope[dict[str, Any]],
    summary="Delete WhatsApp Message Template (Requires confirm=true)",
)
async def delete_template_endpoint(
    template_id: uuid.UUID,
    tenant_context: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
    confirm: bool = Query(default=False),
) -> StandardResponseEnvelope[dict[str, Any]]:
    res = await service.delete_template(
        db, template_id=template_id, confirm=confirm, tenant_context=tenant_context
    )
    return StandardResponseEnvelope(data=res)


# ── Phase 2: 24/7 RAG AI Agent, Multi-Day Drip Sequences & Lead Radar ────────


@router.get(
    "/phone-numbers/{phone_db_id}/ai-agent",
    response_model=StandardResponseEnvelope[WhatsAppPhoneAiConfigDTO],
    summary="Get 24/7 RAG AI Agent Configuration for WhatsApp Phone Number",
)
async def get_phone_ai_config_endpoint(
    phone_db_id: uuid.UUID,
    tenant_context: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[WhatsAppPhoneAiConfigDTO]:
    cfg = await phase2_service.get_phone_ai_config(
        db, phone_db_id=phone_db_id, tenant_context=tenant_context
    )
    return StandardResponseEnvelope(data=cfg)


@router.patch(
    "/phone-numbers/{phone_db_id}/ai-agent",
    response_model=StandardResponseEnvelope[WhatsAppPhoneAiConfigDTO],
    summary="Update 24/7 RAG AI Agent Binding, Mode & Handoff Thresholds",
)
async def update_phone_ai_config_endpoint(
    phone_db_id: uuid.UUID,
    dto: WhatsAppPhoneAiConfigUpdateDTO,
    tenant_context: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[WhatsAppPhoneAiConfigDTO]:
    cfg = await phase2_service.update_phone_ai_config(
        db, phone_db_id=phone_db_id, dto=dto, tenant_context=tenant_context
    )
    return StandardResponseEnvelope(data=cfg)


@router.post(
    "/phone-numbers/{phone_db_id}/ai-agent/test",
    response_model=StandardResponseEnvelope[WhatsAppPhoneAiTestResponseDTO],
    summary="Test 24/7 RAG AI Agent Reply & Human Handoff Decision",
)
async def test_phone_ai_reply_endpoint(
    phone_db_id: uuid.UUID,
    dto: WhatsAppPhoneAiTestRequestDTO,
    tenant_context: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[WhatsAppPhoneAiTestResponseDTO]:
    res = await phase2_service.test_phone_ai_reply(
        db, phone_db_id=phone_db_id, dto=dto, tenant_context=tenant_context
    )
    return StandardResponseEnvelope(data=res)


@router.post(
    "/drip-sequences",
    response_model=StandardResponseEnvelope[WhatsAppDripSequenceResponseDTO],
    status_code=status.HTTP_201_CREATED,
    summary="Create Multi-Day WhatsApp Drip Follow-Up Sequence",
)
async def create_drip_sequence_endpoint(
    dto: WhatsAppDripSequenceCreateDTO,
    tenant_context: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[WhatsAppDripSequenceResponseDTO]:
    seq = await phase2_service.create_drip_sequence(db, dto=dto, tenant_context=tenant_context)
    return StandardResponseEnvelope(data=WhatsAppDripSequenceResponseDTO.model_validate(seq))


@router.get(
    "/drip-sequences",
    response_model=StandardResponseEnvelope[list[WhatsAppDripSequenceResponseDTO]],
    summary="List Multi-Day WhatsApp Drip Follow-Up Sequences",
)
async def list_drip_sequences_endpoint(
    tenant_context: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[list[WhatsAppDripSequenceResponseDTO]]:
    rows = await phase2_service.list_drip_sequences(db, tenant_context=tenant_context)
    return StandardResponseEnvelope(
        data=[WhatsAppDripSequenceResponseDTO.model_validate(r) for r in rows],
        meta={"total": len(rows)},
    )


@router.patch(
    "/drip-sequences/{sequence_id}/status",
    response_model=StandardResponseEnvelope[WhatsAppDripSequenceResponseDTO],
    summary="Activate or Pause a Drip Follow-Up Sequence",
)
async def toggle_drip_sequence_endpoint(
    sequence_id: uuid.UUID,
    tenant_context: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
    is_active: bool = Query(...),
) -> StandardResponseEnvelope[WhatsAppDripSequenceResponseDTO]:
    seq = await phase2_service.toggle_drip_sequence(
        db, sequence_id=sequence_id, is_active=is_active, tenant_context=tenant_context
    )
    return StandardResponseEnvelope(data=WhatsAppDripSequenceResponseDTO.model_validate(seq))


@router.post(
    "/drip-sequences/{sequence_id}/enroll",
    response_model=StandardResponseEnvelope[list[WhatsAppDripEnrollmentResponseDTO]],
    summary="Enroll Contacts Into Multi-Day Drip Sequence",
)
async def enroll_drip_contacts_endpoint(
    sequence_id: uuid.UUID,
    dto: WhatsAppDripEnrollRequestDTO,
    tenant_context: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[list[WhatsAppDripEnrollmentResponseDTO]]:
    rows = await phase2_service.enroll_contacts_in_drip(
        db, sequence_id=sequence_id, dto=dto, tenant_context=tenant_context
    )
    return StandardResponseEnvelope(
        data=[WhatsAppDripEnrollmentResponseDTO.model_validate(r) for r in rows],
        meta={"total": len(rows)},
    )


@router.get(
    "/drip-sequences/{sequence_id}/enrollments",
    response_model=StandardResponseEnvelope[list[WhatsAppDripEnrollmentResponseDTO]],
    summary="List Contact Progression in a Drip Sequence",
)
async def list_drip_enrollments_endpoint(
    sequence_id: uuid.UUID,
    tenant_context: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[list[WhatsAppDripEnrollmentResponseDTO]]:
    rows = await phase2_service.list_drip_enrollments(
        db, sequence_id=sequence_id, tenant_context=tenant_context
    )
    return StandardResponseEnvelope(
        data=[WhatsAppDripEnrollmentResponseDTO.model_validate(r) for r in rows],
        meta={"total": len(rows)},
    )


@router.post(
    "/drip-sequences/{sequence_id}/run-due",
    response_model=StandardResponseEnvelope[WhatsAppDripExecuteSummaryDTO],
    summary="Execute Due Drip Follow-Up Steps Now",
)
async def run_due_drip_steps_endpoint(
    sequence_id: uuid.UUID,
    tenant_context: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[WhatsAppDripExecuteSummaryDTO]:
    summary = await phase2_service.execute_due_drip_steps(
        db, sequence_id=sequence_id, tenant_context=tenant_context
    )
    return StandardResponseEnvelope(data=summary)


@router.get(
    "/lead-radar",
    response_model=StandardResponseEnvelope[WhatsAppLeadRadarResponseDTO],
    summary="List Quiet / Cold WhatsApp Buyer Chats for Recovery Nudges",
)
async def get_lead_radar_endpoint(
    tenant_context: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
    idle_hours: int = Query(default=24, ge=1, le=720),
    limit: int = Query(default=50, ge=1, le=200),
) -> StandardResponseEnvelope[WhatsAppLeadRadarResponseDTO]:
    data = await phase2_service.get_lead_radar_candidates(
        db, tenant_context=tenant_context, idle_hours=idle_hours, limit=limit
    )
    return StandardResponseEnvelope(data=data)


@router.post(
    "/lead-radar/{conversation_id}/nudge",
    response_model=StandardResponseEnvelope[dict[str, Any]],
    summary="Send Lead Radar Recovery Nudge to Idle Chat",
)
async def send_lead_radar_nudge_endpoint(
    conversation_id: uuid.UUID,
    dto: WhatsAppLeadRadarNudgeRequestDTO,
    tenant_context: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[dict[str, Any]]:
    res = await phase2_service.send_lead_radar_nudge(
        db, conversation_id=conversation_id, dto=dto, tenant_context=tenant_context
    )
    return StandardResponseEnvelope(data=res)


# ── Contacts, Opt-In Consent & Unified Inbox ──────────────────────────────────


@router.post(
    "/contacts",
    response_model=StandardResponseEnvelope[WhatsAppContactResponseDTO],
    status_code=status.HTTP_201_CREATED,
    summary="Create or Update WhatsApp Contact & Opt-In Consent Status",
)
async def upsert_contact_endpoint(
    dto: WhatsAppContactUpsertRequestDTO,
    tenant_context: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[WhatsAppContactResponseDTO]:
    contact = await service.upsert_contact(db, dto, tenant_context)
    return StandardResponseEnvelope(data=WhatsAppContactResponseDTO.model_validate(contact))


@router.get(
    "/contacts",
    response_model=StandardResponseEnvelope[list[WhatsAppContactResponseDTO]],
    summary="List WhatsApp Contacts & Opt-In Registry",
)
async def list_contacts_endpoint(
    tenant_context: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
    opt_in_status: str | None = Query(default=None),
    q: str | None = Query(default=None),
) -> StandardResponseEnvelope[list[WhatsAppContactResponseDTO]]:
    items = await service.list_contacts(
        db, tenant_context, opt_in_status=opt_in_status, q=q
    )
    return StandardResponseEnvelope(
        data=[WhatsAppContactResponseDTO.model_validate(i) for i in items],
        meta={"total": len(items)},
    )


@router.patch(
    "/contacts/{contact_id}/opt-status",
    response_model=StandardResponseEnvelope[WhatsAppContactResponseDTO],
    summary="Update Contact Opt-In / Opt-Out Status With Audit Reason",
)
async def update_contact_opt_status_endpoint(
    contact_id: uuid.UUID,
    dto: WhatsAppContactOptStatusUpdateDTO,
    tenant_context: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[WhatsAppContactResponseDTO]:
    contact = await service.update_contact_opt_status(
        db, contact_id=contact_id, dto=dto, tenant_context=tenant_context
    )
    return StandardResponseEnvelope(data=WhatsAppContactResponseDTO.model_validate(contact))


@router.get(
    "/opt-outs/export",
    summary="Export Opted-Out / Unsubscribed WhatsApp Contacts as CSV",
)
async def export_opt_outs_endpoint(
    tenant_context: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> Response:
    csv_bytes = await service.export_opt_outs_csv(db, tenant_context=tenant_context)
    return Response(
        content=csv_bytes,
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": 'attachment; filename="whatsapp_opt_outs.csv"'},
    )


@router.get(
    "/groups/eligibility",
    response_model=StandardResponseEnvelope[WhatsAppGroupsEligibilityDTO],
    summary="Get Official Meta WhatsApp Groups API Eligibility & Feature Flag State",
)
async def get_groups_eligibility_endpoint(
    tenant_context: Annotated[TenantContext, Depends(get_current_tenant_context)],
) -> StandardResponseEnvelope[WhatsAppGroupsEligibilityDTO]:
    del tenant_context
    return StandardResponseEnvelope(data=service.get_official_groups_eligibility())


@router.get(
    "/conversations",
    response_model=StandardResponseEnvelope[list[WhatsAppConversationResponseDTO]],
    summary="List WhatsApp Inbox Conversations with 24h CSW & 72h FEP Timers",
)
async def list_conversations_endpoint(
    tenant_context: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
    status_filter: str | None = Query(default=None),
) -> StandardResponseEnvelope[list[WhatsAppConversationResponseDTO]]:
    items = await service.list_conversations(db, tenant_context, status_filter=status_filter)
    return StandardResponseEnvelope(
        data=[_serialize_conversation(c) for c in items],
        meta={"total": len(items)},
    )


@router.patch(
    "/conversations/{conversation_id}",
    response_model=StandardResponseEnvelope[WhatsAppConversationResponseDTO],
    summary="Update Conversation Assignment, Inbox Status, or Mark Read",
)
async def update_conversation_endpoint(
    conversation_id: uuid.UUID,
    dto: WhatsAppConversationStatusUpdateDTO,
    tenant_context: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[WhatsAppConversationResponseDTO]:
    conv = await service.update_conversation_status(
        db, conversation_id=conversation_id, dto=dto, tenant_context=tenant_context
    )
    return StandardResponseEnvelope(data=_serialize_conversation(conv))


@router.get(
    "/conversations/{conversation_id}/messages",
    response_model=StandardResponseEnvelope[list[WhatsAppMessageResponseDTO]],
    summary="List Conversation Message Timeline & Delivery Receipts",
)
async def list_conversation_messages_endpoint(
    conversation_id: uuid.UUID,
    tenant_context: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[list[WhatsAppMessageResponseDTO]]:
    items = await service.list_messages_for_conversation(
        db, conversation_id=conversation_id, tenant_context=tenant_context
    )
    return StandardResponseEnvelope(
        data=[WhatsAppMessageResponseDTO.model_validate(i) for i in items],
        meta={"total": len(items)},
    )


# ── S3 Media Staging & Cloud API Upload ───────────────────────────────────────


@router.post(
    "/media/presign",
    response_model=StandardResponseEnvelope[WhatsAppMediaPresignResponseDTO],
    status_code=status.HTTP_201_CREATED,
    summary="Presign S3 Media Staging URL with Official WhatsApp Size/MIME Checks",
)
async def presign_media_endpoint(
    dto: WhatsAppMediaPresignRequestDTO,
    tenant_context: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[WhatsAppMediaPresignResponseDTO]:
    res = await service.presign_media_upload(db, dto, tenant_context)
    return StandardResponseEnvelope(data=WhatsAppMediaPresignResponseDTO(**res))


@router.post(
    "/media/{media_asset_id}/complete",
    response_model=StandardResponseEnvelope[WhatsAppMediaAssetResponseDTO],
    summary="Finalize S3 Staging & Upload Media Asset to Meta Cloud API /{phone_number_id}/media",
)
async def complete_media_endpoint(
    media_asset_id: uuid.UUID,
    dto: WhatsAppMediaCompleteRequestDTO,
    tenant_context: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[WhatsAppMediaAssetResponseDTO]:
    asset = await service.complete_media_upload(
        db,
        media_asset_id=media_asset_id,
        tenant_context=tenant_context,
        content_base64=dto.content_base64,
        sha256_checksum=dto.sha256_checksum,
    )
    return StandardResponseEnvelope(data=WhatsAppMediaAssetResponseDTO.model_validate(asset))


# ── Messaging Dispatch ────────────────────────────────────────────────────────


@router.post(
    "/messages/send",
    response_model=StandardResponseEnvelope[WhatsAppMessageResponseDTO],
    status_code=status.HTTP_201_CREATED,
    summary="Send WhatsApp Cloud API Message (Template, Text, Media, Interactive, Location)",
)
async def send_message_endpoint(
    dto: WhatsAppSendMessageRequestDTO,
    tenant_context: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
    idempotency_key: str | None = Header(default=None, alias="Idempotency-Key"),
) -> StandardResponseEnvelope[WhatsAppMessageResponseDTO]:
    msg = await service.send_message(db, dto, tenant_context, idempotency_key=idempotency_key)
    return StandardResponseEnvelope(data=WhatsAppMessageResponseDTO.model_validate(msg))


# ── Consent-Gated Campaigns ───────────────────────────────────────────────────


@router.post(
    "/campaigns",
    response_model=StandardResponseEnvelope[WhatsAppCampaignResponseDTO],
    status_code=status.HTTP_201_CREATED,
    summary="Create or Launch Consent-Gated Template Broadcast Campaign",
)
async def create_campaign_endpoint(
    dto: WhatsAppCampaignCreateRequestDTO,
    tenant_context: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
    idempotency_key: str | None = Header(default=None, alias="Idempotency-Key"),
) -> StandardResponseEnvelope[WhatsAppCampaignResponseDTO]:
    camp = await service.create_campaign(db, dto, tenant_context, idempotency_key=idempotency_key)
    return StandardResponseEnvelope(data=WhatsAppCampaignResponseDTO.model_validate(camp))


@router.post(
    "/campaigns/{campaign_id}/dispatch",
    response_model=StandardResponseEnvelope[WhatsAppCampaignResponseDTO],
    summary="Execute Pending Recipients for WhatsApp Campaign",
)
async def dispatch_campaign_endpoint(
    campaign_id: uuid.UUID,
    tenant_context: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[WhatsAppCampaignResponseDTO]:
    camp = await service.dispatch_campaign(
        db, campaign_id=campaign_id, tenant_context=tenant_context
    )
    return StandardResponseEnvelope(data=WhatsAppCampaignResponseDTO.model_validate(camp))


@router.get(
    "/campaigns",
    response_model=StandardResponseEnvelope[list[WhatsAppCampaignResponseDTO]],
    summary="List WhatsApp Broadcast Campaigns",
)
async def list_campaigns_endpoint(
    tenant_context: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[list[WhatsAppCampaignResponseDTO]]:
    items = await service.list_campaigns(db, tenant_context)
    return StandardResponseEnvelope(
        data=[WhatsAppCampaignResponseDTO.model_validate(i) for i in items],
        meta={"total": len(items)},
    )


@router.post(
    "/campaigns/parse-recipients",
    response_model=StandardResponseEnvelope[WhatsAppCampaignParseRecipientsResponseDTO],
    summary="Parse CSV, XLSX (base64), or Pasted Recipients With Variable Mapping Preview",
)
async def parse_campaign_recipients_endpoint(
    dto: WhatsAppCampaignParseRecipientsRequestDTO,
    tenant_context: Annotated[TenantContext, Depends(get_current_tenant_context)],
) -> StandardResponseEnvelope[WhatsAppCampaignParseRecipientsResponseDTO]:
    del tenant_context
    return StandardResponseEnvelope(data=service.parse_bulk_campaign_recipients(dto))


@router.post(
    "/campaigns/{campaign_id}/pause",
    response_model=StandardResponseEnvelope[WhatsAppCampaignResponseDTO],
    summary="Pause Scheduled or Active WhatsApp Campaign",
)
async def pause_campaign_endpoint(
    campaign_id: uuid.UUID,
    dto: WhatsAppCampaignPauseRequestDTO,
    tenant_context: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[WhatsAppCampaignResponseDTO]:
    camp = await service.pause_campaign(
        db, campaign_id=campaign_id, dto=dto, tenant_context=tenant_context
    )
    return StandardResponseEnvelope(data=WhatsAppCampaignResponseDTO.model_validate(camp))


@router.post(
    "/campaigns/{campaign_id}/resume",
    response_model=StandardResponseEnvelope[WhatsAppCampaignResponseDTO],
    summary="Resume Paused WhatsApp Campaign",
)
async def resume_campaign_endpoint(
    campaign_id: uuid.UUID,
    tenant_context: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[WhatsAppCampaignResponseDTO]:
    camp = await service.resume_campaign(
        db, campaign_id=campaign_id, tenant_context=tenant_context
    )
    return StandardResponseEnvelope(data=WhatsAppCampaignResponseDTO.model_validate(camp))


@router.post(
    "/campaigns/{campaign_id}/cancel",
    response_model=StandardResponseEnvelope[WhatsAppCampaignResponseDTO],
    summary="Cancel WhatsApp Campaign",
)
async def cancel_campaign_endpoint(
    campaign_id: uuid.UUID,
    tenant_context: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[WhatsAppCampaignResponseDTO]:
    camp = await service.cancel_campaign(
        db, campaign_id=campaign_id, tenant_context=tenant_context
    )
    return StandardResponseEnvelope(data=WhatsAppCampaignResponseDTO.model_validate(camp))


@router.get(
    "/campaigns/{campaign_id}/funnel",
    response_model=StandardResponseEnvelope[WhatsAppCampaignFunnelDTO],
    summary="Get WhatsApp Campaign Delivery, Read, Reply & Suppression Funnel Metrics",
)
async def get_campaign_funnel_endpoint(
    campaign_id: uuid.UUID,
    tenant_context: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[WhatsAppCampaignFunnelDTO]:
    funnel = await service.get_campaign_funnel(
        db, campaign_id=campaign_id, tenant_context=tenant_context
    )
    return StandardResponseEnvelope(data=funnel)


@router.get(
    "/campaigns/{campaign_id}/recipients/export",
    summary="Export Campaign Per-Recipient Delivery Results as CSV",
)
async def export_campaign_recipients_endpoint(
    campaign_id: uuid.UUID,
    tenant_context: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> Response:
    csv_bytes = await service.export_campaign_recipients_csv(
        db, campaign_id=campaign_id, tenant_context=tenant_context
    )
    return Response(
        content=csv_bytes,
        media_type="text/csv; charset=utf-8",
        headers={
            "Content-Disposition": f'attachment; filename="whatsapp_campaign_{campaign_id}.csv"'
        },
    )


@router.get(
    "/campaigns/{campaign_id}/recipients",
    response_model=StandardResponseEnvelope[list[WhatsAppCampaignRecipientResponseDTO]],
    summary="List Per-Recipient Campaign Statuses (Delivered, Opt-Out Skipped, 131049 Suppressed)",
)
async def list_campaign_recipients_endpoint(
    campaign_id: uuid.UUID,
    tenant_context: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[list[WhatsAppCampaignRecipientResponseDTO]]:
    items = await service.list_campaign_recipients(
        db, campaign_id=campaign_id, tenant_context=tenant_context
    )
    return StandardResponseEnvelope(
        data=[WhatsAppCampaignRecipientResponseDTO.model_validate(i) for i in items],
        meta={"total": len(items)},
    )


# ── Prepaid Wallet & Per-Message Pricing Analytics ────────────────────────────


@router.get(
    "/wallet",
    response_model=StandardResponseEnvelope[dict[str, Any]],
    summary="Get Prepaid WhatsApp Messaging Wallet Balance & Ledger",
)
async def get_wallet_endpoint(
    tenant_context: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[dict[str, Any]]:
    wallet, txs = await service.get_wallet_summary(db, tenant_context)
    return StandardResponseEnvelope(
        data={
            "wallet": WhatsAppWalletAccountResponseDTO.model_validate(wallet).model_dump(
                mode="json"
            ),
            "transactions": [
                WhatsAppWalletTransactionResponseDTO.model_validate(t).model_dump(mode="json")
                for t in txs
            ],
        }
    )


@router.post(
    "/wallet/top-up",
    response_model=StandardResponseEnvelope[WhatsAppWalletAccountResponseDTO],
    status_code=status.HTTP_201_CREATED,
    summary="Top Up Prepaid WhatsApp Messaging Wallet",
)
async def top_up_wallet_endpoint(
    dto: WhatsAppWalletTopUpRequestDTO,
    tenant_context: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
    idempotency_key: str | None = Header(default=None, alias="Idempotency-Key"),
) -> StandardResponseEnvelope[WhatsAppWalletAccountResponseDTO]:
    wallet = await service.top_up_wallet(db, dto, tenant_context, idempotency_key=idempotency_key)
    return StandardResponseEnvelope(data=WhatsAppWalletAccountResponseDTO.model_validate(wallet))


@router.post(
    "/analytics/pricing/query",
    response_model=StandardResponseEnvelope[WhatsAppAnalyticsSummaryDTO],
    summary="Query Per-Message WhatsApp pricing_analytics (July 2025+ Model)",
)
async def query_pricing_analytics_endpoint(
    dto: WhatsAppAnalyticsQueryRequestDTO,
    tenant_context: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[WhatsAppAnalyticsSummaryDTO]:
    data = await service.query_pricing_analytics(db, dto, tenant_context)
    return StandardResponseEnvelope(data=WhatsAppAnalyticsSummaryDTO(**data))


# ── Operator Notifications, Sync Logs & Webhooks ──────────────────────────────


@router.get(
    "/notifications",
    response_model=StandardResponseEnvelope[list[WhatsAppNotificationResponseDTO]],
    summary="List WhatsApp Operator Alerts (Inbound, 131049, Rejections, Quality, Low Wallet)",
)
async def list_notifications_endpoint(
    tenant_context: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[list[WhatsAppNotificationResponseDTO]]:
    items = await service.list_notifications(db, tenant_context)
    return StandardResponseEnvelope(
        data=[WhatsAppNotificationResponseDTO.model_validate(i) for i in items],
        meta={"total": len(items)},
    )


@router.post(
    "/notifications/{notification_id}/read",
    response_model=StandardResponseEnvelope[WhatsAppNotificationResponseDTO],
    summary="Mark WhatsApp Operator Notification as Read",
)
async def mark_notification_read_endpoint(
    notification_id: uuid.UUID,
    tenant_context: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[WhatsAppNotificationResponseDTO]:
    notif = await service.mark_notification_read(
        db, notification_id=notification_id, tenant_context=tenant_context
    )
    return StandardResponseEnvelope(data=WhatsAppNotificationResponseDTO.model_validate(notif))


@router.get(
    "/sync-logs",
    response_model=StandardResponseEnvelope[list[WhatsAppSyncLogResponseDTO]],
    summary="List WhatsApp Webhook & Sync Audit Logs",
)
async def list_sync_logs_endpoint(
    tenant_context: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[list[WhatsAppSyncLogResponseDTO]]:
    items = await service.list_sync_logs(db, tenant_context)
    return StandardResponseEnvelope(
        data=[WhatsAppSyncLogResponseDTO.model_validate(i) for i in items],
        meta={"total": len(items)},
    )


@router.get(
    "/webhooks",
    response_class=PlainTextResponse,
    summary="WhatsApp Cloud API Webhook Challenge Verification (hub.challenge)",
)
async def whatsapp_webhook_challenge_endpoint(
    db: Annotated[AsyncSession, Depends(get_db_session)],
    hub_mode: str | None = Query(default=None, alias="hub.mode"),
    hub_verify_token: str | None = Query(default=None, alias="hub.verify_token"),
    hub_challenge: str | None = Query(default=None, alias="hub.challenge"),
) -> PlainTextResponse:
    challenge = await int_services.verify_webhook_challenge(
        db,
        provider_id_or_key=ProviderKey.WHATSAPP_BUSINESS.value,
        hub_mode=hub_mode,
        hub_verify_token=hub_verify_token,
        hub_challenge=hub_challenge,
    )
    return PlainTextResponse(content=challenge, status_code=status.HTTP_200_OK)


@router.post(
    "/webhooks",
    response_model=StandardResponseEnvelope[WebhookIngestResponseDTO],
    summary="Ingest Verified WhatsApp Cloud API Webhook (X-Hub-Signature-256)",
)
async def whatsapp_webhook_ingest_endpoint(
    request: Request,
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[WebhookIngestResponseDTO]:
    payload_bytes = await request.body()
    headers = {k.lower(): v for k, v in request.headers.items()}
    res = await int_services.ingest_provider_webhook(
        db,
        provider_id_or_key=ProviderKey.WHATSAPP_BUSINESS.value,
        payload_bytes=payload_bytes,
        headers=headers,
    )
    return StandardResponseEnvelope(data=WebhookIngestResponseDTO(**res))


@router.post(
    "/unsupported-actions",
    status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
    summary="Explicit Guard Rejecting Unsupported Cloud API Actions (HTTP 422)",
)
async def reject_unsupported_whatsapp_action_endpoint(
    dto: WhatsAppUnsupportedActionRequestDTO,
    tenant_context: Annotated[TenantContext, Depends(get_current_tenant_context)],
) -> dict[str, Any]:
    raise_unsupported_whatsapp_operation(dto.operation_key)
    return {"unsupported": True}
