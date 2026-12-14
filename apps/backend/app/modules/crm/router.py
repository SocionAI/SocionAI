"""FastAPI Router for Enterprise CRM, Leads, Pipelines, Activities, Segments & BI (/api/v1/crm/*)."""

from __future__ import annotations

import uuid
from datetime import date, datetime, timezone
from typing import Annotated, Any

from fastapi import APIRouter, Depends, Header, Query, Response, status
from sqlalchemy import desc, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.common.pagination import ListQueryParams, get_list_query_params
from app.common.schemas import StandardResponseEnvelope
from app.core.authorization import Permission, PermissionDeniedException, PlatformPermission
from app.core.database import get_db_session
from app.core.exceptions import ResourceNotFoundException, ValidationException
from app.core.tenancy import TenantContext, require_permission, require_platform_permission
from app.modules.crm import (
    ai_assist,
    analytics_service,
    comms_service,
    import_export,
    pipeline_service,
    scoring,
    segmentation_service,
    service,
    timeline_service,
)
from app.modules.crm.models import (
    CrmAuditLog,
    CrmCommunicationLog,
    CrmConsentRecord,
    CrmContact,
    CrmExportJob,
    CrmImportJob,
    CrmLead,
    CrmLeadAssignmentRule,
    CrmOpportunity,
    CrmOpportunityStageHistory,
    CrmSegmentMembershipHistory,
)
from app.modules.crm.schemas import (
    CrmActivityCreateDTO,
    CrmActivityDTO,
    CrmActivityUpdateDTO,
    CrmAdminOverviewDTO,
    CrmAiAssistRequestDTO,
    CrmAiAssistResponseDTO,
    CrmAssignmentRuleCreateDTO,
    CrmAssignmentRuleDTO,
    CrmCommunicationLogDTO,
    CrmCommunicationSendDTO,
    CrmCompanyCreateDTO,
    CrmCompanyDTO,
    CrmCompanyUpdateDTO,
    CrmConsentRecordCreateDTO,
    CrmConsentRecordDTO,
    CrmContactCreateDTO,
    CrmContactDTO,
    CrmContactMergeRequestDTO,
    CrmContactUpdateDTO,
    CrmCustomFieldCreateDTO,
    CrmCustomFieldDTO,
    CrmDuplicateCandidateDTO,
    CrmExportJobDTO,
    CrmExportRequestDTO,
    CrmImportJobDTO,
    CrmImportPreviewRequestDTO,
    CrmInboxLinkRequestDTO,
    CrmLeadConvertRequestDTO,
    CrmLeadCreateDTO,
    CrmLeadDTO,
    CrmLeadSourceCreateDTO,
    CrmLeadSourceDTO,
    CrmLeadUpdateDTO,
    CrmLifecycleStageDTO,
    CrmLifecycleStageUpsertDTO,
    CrmOpportunityCreateDTO,
    CrmOpportunityDTO,
    CrmOpportunityHistoryDTO,
    CrmOpportunityMoveStageDTO,
    CrmOpportunityUpdateDTO,
    CrmPipelineCreateDTO,
    CrmPipelineDTO,
    CrmScoringRuleCreateDTO,
    CrmScoringRuleDTO,
    CrmSegmentCreateDTO,
    CrmSegmentDTO,
    CrmSettingsDTO,
    CrmSettingsUpdateDTO,
    CrmTagCreateDTO,
    CrmTagDTO,
    CrmTimelineItemDTO,
)
from app.modules.inbox.models import InboxContact, InboxConversation

router = APIRouter(prefix="/crm", tags=["Enterprise CRM"])


# ── Settings, Lifecycle Stages, Tags & Custom Fields ─────────────────────────


@router.get("/settings", response_model=StandardResponseEnvelope[CrmSettingsDTO])
async def get_crm_settings_endpoint(
    ctx: Annotated[TenantContext, Depends(require_permission(Permission.CRM_VIEW.value))],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[CrmSettingsDTO]:
    row = await service.get_or_create_crm_settings(db, organization_id=ctx.organization.id)
    await db.commit()
    return StandardResponseEnvelope(data=CrmSettingsDTO.model_validate(row))


@router.patch("/settings", response_model=StandardResponseEnvelope[CrmSettingsDTO])
async def update_crm_settings_endpoint(
    payload: CrmSettingsUpdateDTO,
    ctx: Annotated[
        TenantContext, Depends(require_permission(Permission.CRM_SETTINGS_MANAGE.value))
    ],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[CrmSettingsDTO]:
    row = await service.update_crm_settings(db, ctx=ctx, dto=payload)
    return StandardResponseEnvelope(data=CrmSettingsDTO.model_validate(row))


@router.get(
    "/lifecycle-stages", response_model=StandardResponseEnvelope[list[CrmLifecycleStageDTO]]
)
async def list_lifecycle_stages_endpoint(
    ctx: Annotated[TenantContext, Depends(require_permission(Permission.CRM_VIEW.value))],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[list[CrmLifecycleStageDTO]]:
    rows = await service.ensure_default_lifecycle_stages(db, organization_id=ctx.organization.id)
    await db.commit()
    return StandardResponseEnvelope(data=[CrmLifecycleStageDTO.model_validate(r) for r in rows])


@router.post("/lifecycle-stages", response_model=StandardResponseEnvelope[CrmLifecycleStageDTO])
async def upsert_lifecycle_stage_endpoint(
    payload: CrmLifecycleStageUpsertDTO,
    ctx: Annotated[
        TenantContext, Depends(require_permission(Permission.CRM_SETTINGS_MANAGE.value))
    ],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[CrmLifecycleStageDTO]:
    row = await service.upsert_lifecycle_stage(db, ctx=ctx, dto=payload)
    return StandardResponseEnvelope(data=CrmLifecycleStageDTO.model_validate(row))


@router.get("/tags", response_model=StandardResponseEnvelope[list[CrmTagDTO]])
async def list_tags_endpoint(
    ctx: Annotated[TenantContext, Depends(require_permission(Permission.CRM_VIEW.value))],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[list[CrmTagDTO]]:
    rows = await service.list_tags(db, ctx=ctx)
    return StandardResponseEnvelope(data=[CrmTagDTO.model_validate(r) for r in rows])


@router.post(
    "/tags", status_code=status.HTTP_201_CREATED, response_model=StandardResponseEnvelope[CrmTagDTO]
)
async def create_tag_endpoint(
    payload: CrmTagCreateDTO,
    ctx: Annotated[
        TenantContext, Depends(require_permission(Permission.CRM_CONTACTS_MANAGE.value))
    ],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[CrmTagDTO]:
    row = await service.create_tag(db, ctx=ctx, dto=payload)
    return StandardResponseEnvelope(data=CrmTagDTO.model_validate(row))


@router.get("/custom-fields", response_model=StandardResponseEnvelope[list[CrmCustomFieldDTO]])
async def list_custom_fields_endpoint(
    ctx: Annotated[TenantContext, Depends(require_permission(Permission.CRM_VIEW.value))],
    db: Annotated[AsyncSession, Depends(get_db_session)],
    entity_type: str | None = Query(default=None),
) -> StandardResponseEnvelope[list[CrmCustomFieldDTO]]:
    rows = await service.list_custom_fields(db, ctx=ctx, entity_type=entity_type)
    return StandardResponseEnvelope(data=[CrmCustomFieldDTO.model_validate(r) for r in rows])


@router.post(
    "/custom-fields",
    status_code=status.HTTP_201_CREATED,
    response_model=StandardResponseEnvelope[CrmCustomFieldDTO],
)
async def create_custom_field_endpoint(
    payload: CrmCustomFieldCreateDTO,
    ctx: Annotated[
        TenantContext, Depends(require_permission(Permission.CRM_SETTINGS_MANAGE.value))
    ],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[CrmCustomFieldDTO]:
    row = await service.create_custom_field(db, ctx=ctx, dto=payload)
    return StandardResponseEnvelope(data=CrmCustomFieldDTO.model_validate(row))


# ── Companies ─────────────────────────────────────────────────────────────────


@router.get("/companies", response_model=StandardResponseEnvelope[list[CrmCompanyDTO]])
async def list_companies_endpoint(
    ctx: Annotated[TenantContext, Depends(require_permission(Permission.CRM_VIEW.value))],
    db: Annotated[AsyncSession, Depends(get_db_session)],
    query: Annotated[ListQueryParams, Depends(get_list_query_params)],
    business_id: uuid.UUID | None = Query(default=None),
    status_filter: str | None = Query(default=None, alias="status"),
) -> StandardResponseEnvelope[list[CrmCompanyDTO]]:
    rows, meta = await service.list_companies(
        db, ctx=ctx, query=query, business_id=business_id, status=status_filter
    )
    return StandardResponseEnvelope(data=rows, meta=meta.model_dump())


@router.post(
    "/companies",
    status_code=status.HTTP_201_CREATED,
    response_model=StandardResponseEnvelope[CrmCompanyDTO],
)
async def create_company_endpoint(
    payload: CrmCompanyCreateDTO,
    ctx: Annotated[
        TenantContext, Depends(require_permission(Permission.CRM_CONTACTS_MANAGE.value))
    ],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[CrmCompanyDTO]:
    row = await service.create_company(db, ctx=ctx, dto=payload)
    return StandardResponseEnvelope(data=CrmCompanyDTO.model_validate(row))


@router.patch("/companies/{company_id}", response_model=StandardResponseEnvelope[CrmCompanyDTO])
async def update_company_endpoint(
    company_id: uuid.UUID,
    payload: CrmCompanyUpdateDTO,
    ctx: Annotated[
        TenantContext, Depends(require_permission(Permission.CRM_CONTACTS_MANAGE.value))
    ],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[CrmCompanyDTO]:
    row = await service.update_company(db, ctx=ctx, company_id=company_id, dto=payload)
    return StandardResponseEnvelope(data=CrmCompanyDTO.model_validate(row))


# ── Contacts, Duplicates, Merging, Consent & Timeline ─────────────────────────


@router.get("/contacts", response_model=StandardResponseEnvelope[list[CrmContactDTO]])
async def list_contacts_endpoint(
    ctx: Annotated[TenantContext, Depends(require_permission(Permission.CRM_VIEW.value))],
    db: Annotated[AsyncSession, Depends(get_db_session)],
    query: Annotated[ListQueryParams, Depends(get_list_query_params)],
    business_id: uuid.UUID | None = Query(default=None),
    lifecycle_stage_key: str | None = Query(default=None),
    customer_status: str | None = Query(default=None),
    owner_user_id: uuid.UUID | None = Query(default=None),
    tag: str | None = Query(default=None),
    include_archived: bool = Query(default=False),
) -> StandardResponseEnvelope[list[CrmContactDTO]]:
    rows, meta = await service.list_contacts(
        db,
        ctx=ctx,
        query=query,
        business_id=business_id,
        lifecycle_stage_key=lifecycle_stage_key,
        customer_status=customer_status,
        owner_user_id=owner_user_id,
        tag=tag,
        include_archived=include_archived,
    )
    return StandardResponseEnvelope(data=rows, meta=meta.model_dump())


@router.post(
    "/contacts",
    status_code=status.HTTP_201_CREATED,
    response_model=StandardResponseEnvelope[CrmContactDTO],
)
async def create_contact_endpoint(
    payload: CrmContactCreateDTO,
    ctx: Annotated[
        TenantContext, Depends(require_permission(Permission.CRM_CONTACTS_MANAGE.value))
    ],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[CrmContactDTO]:
    row = await service.create_contact(db, ctx=ctx, dto=payload)
    return StandardResponseEnvelope(data=service.serialize_contact(row, ctx=ctx))


@router.get(
    "/contacts/duplicates", response_model=StandardResponseEnvelope[list[CrmDuplicateCandidateDTO]]
)
async def detect_duplicates_endpoint(
    ctx: Annotated[TenantContext, Depends(require_permission(Permission.CRM_VIEW.value))],
    db: Annotated[AsyncSession, Depends(get_db_session)],
    contact_id: uuid.UUID | None = Query(default=None),
) -> StandardResponseEnvelope[list[CrmDuplicateCandidateDTO]]:
    rows = await service.detect_duplicate_contacts(db, ctx=ctx, contact_id=contact_id)
    return StandardResponseEnvelope(data=rows)


@router.get("/contacts/{contact_id}", response_model=StandardResponseEnvelope[CrmContactDTO])
async def get_contact_endpoint(
    contact_id: uuid.UUID,
    ctx: Annotated[TenantContext, Depends(require_permission(Permission.CRM_VIEW.value))],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[CrmContactDTO]:
    row = await service._get_contact_or_404(db, ctx=ctx, contact_id=contact_id)
    return StandardResponseEnvelope(data=service.serialize_contact(row, ctx=ctx))


@router.patch("/contacts/{contact_id}", response_model=StandardResponseEnvelope[CrmContactDTO])
async def update_contact_endpoint(
    contact_id: uuid.UUID,
    payload: CrmContactUpdateDTO,
    ctx: Annotated[
        TenantContext, Depends(require_permission(Permission.CRM_CONTACTS_MANAGE.value))
    ],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[CrmContactDTO]:
    row = await service.update_contact(db, ctx=ctx, contact_id=contact_id, dto=payload)
    return StandardResponseEnvelope(data=service.serialize_contact(row, ctx=ctx))


@router.post("/contacts/{contact_id}/merge", response_model=StandardResponseEnvelope[CrmContactDTO])
async def merge_contacts_endpoint(
    contact_id: uuid.UUID,
    payload: CrmContactMergeRequestDTO,
    ctx: Annotated[TenantContext, Depends(require_permission(Permission.CRM_CONTACTS_MERGE.value))],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[CrmContactDTO]:
    row = await service.merge_contacts(db, ctx=ctx, primary_contact_id=contact_id, dto=payload)
    return StandardResponseEnvelope(data=service.serialize_contact(row, ctx=ctx))


@router.get(
    "/contacts/{contact_id}/consent",
    response_model=StandardResponseEnvelope[list[CrmConsentRecordDTO]],
)
async def list_contact_consent_endpoint(
    contact_id: uuid.UUID,
    ctx: Annotated[TenantContext, Depends(require_permission(Permission.CRM_VIEW.value))],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[list[CrmConsentRecordDTO]]:
    rows = list(
        (
            await db.execute(
                select(CrmConsentRecord)
                .where(
                    CrmConsentRecord.organization_id == ctx.organization.id,
                    CrmConsentRecord.contact_id == contact_id,
                )
                .order_by(desc(CrmConsentRecord.occurred_at))
            )
        )
        .scalars()
        .all()
    )
    return StandardResponseEnvelope(data=[CrmConsentRecordDTO.model_validate(r) for r in rows])


@router.post(
    "/contacts/{contact_id}/consent",
    status_code=status.HTTP_201_CREATED,
    response_model=StandardResponseEnvelope[CrmConsentRecordDTO],
)
async def record_contact_consent_endpoint(
    contact_id: uuid.UUID,
    payload: CrmConsentRecordCreateDTO,
    ctx: Annotated[
        TenantContext, Depends(require_permission(Permission.CRM_CONTACTS_MANAGE.value))
    ],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[CrmConsentRecordDTO]:
    row = await service.record_consent(db, ctx=ctx, contact_id=contact_id, dto=payload)
    return StandardResponseEnvelope(data=CrmConsentRecordDTO.model_validate(row))


@router.get(
    "/contacts/{contact_id}/timeline",
    response_model=StandardResponseEnvelope[list[CrmTimelineItemDTO]],
)
async def get_contact_timeline_endpoint(
    contact_id: uuid.UUID,
    ctx: Annotated[TenantContext, Depends(require_permission(Permission.CRM_VIEW.value))],
    db: Annotated[AsyncSession, Depends(get_db_session)],
    limit: int = Query(default=100, ge=1, le=250),
) -> StandardResponseEnvelope[list[CrmTimelineItemDTO]]:
    items = await timeline_service.get_customer_timeline(
        db, ctx=ctx, contact_id=contact_id, limit=limit
    )
    return StandardResponseEnvelope(data=items)


# ── Leads, Sources, Assignment & Scoring ──────────────────────────────────────


@router.get("/lead-sources", response_model=StandardResponseEnvelope[list[CrmLeadSourceDTO]])
async def list_lead_sources_endpoint(
    ctx: Annotated[TenantContext, Depends(require_permission(Permission.CRM_VIEW.value))],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[list[CrmLeadSourceDTO]]:
    rows = await service.list_lead_sources(db, ctx=ctx)
    return StandardResponseEnvelope(data=[CrmLeadSourceDTO.model_validate(r) for r in rows])


@router.post(
    "/lead-sources",
    status_code=status.HTTP_201_CREATED,
    response_model=StandardResponseEnvelope[CrmLeadSourceDTO],
)
async def create_lead_source_endpoint(
    payload: CrmLeadSourceCreateDTO,
    ctx: Annotated[TenantContext, Depends(require_permission(Permission.CRM_LEADS_MANAGE.value))],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[CrmLeadSourceDTO]:
    row = await service.create_lead_source(db, ctx=ctx, dto=payload)
    return StandardResponseEnvelope(data=CrmLeadSourceDTO.model_validate(row))


@router.get(
    "/assignment-rules", response_model=StandardResponseEnvelope[list[CrmAssignmentRuleDTO]]
)
async def list_assignment_rules_endpoint(
    ctx: Annotated[TenantContext, Depends(require_permission(Permission.CRM_VIEW.value))],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[list[CrmAssignmentRuleDTO]]:
    rows = list(
        (
            await db.execute(
                select(CrmLeadAssignmentRule)
                .where(
                    CrmLeadAssignmentRule.organization_id == ctx.organization.id,
                    CrmLeadAssignmentRule.is_deleted.is_(False),
                )
                .order_by(CrmLeadAssignmentRule.priority.asc())
            )
        )
        .scalars()
        .all()
    )
    return StandardResponseEnvelope(data=[CrmAssignmentRuleDTO.model_validate(r) for r in rows])


@router.post(
    "/assignment-rules",
    status_code=status.HTTP_201_CREATED,
    response_model=StandardResponseEnvelope[CrmAssignmentRuleDTO],
)
async def create_assignment_rule_endpoint(
    payload: CrmAssignmentRuleCreateDTO,
    ctx: Annotated[
        TenantContext, Depends(require_permission(Permission.CRM_SETTINGS_MANAGE.value))
    ],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[CrmAssignmentRuleDTO]:
    row = await service.create_assignment_rule(db, ctx=ctx, dto=payload)
    return StandardResponseEnvelope(data=CrmAssignmentRuleDTO.model_validate(row))


@router.get("/scoring-rules", response_model=StandardResponseEnvelope[list[CrmScoringRuleDTO]])
async def list_scoring_rules_endpoint(
    ctx: Annotated[TenantContext, Depends(require_permission(Permission.CRM_VIEW.value))],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[list[CrmScoringRuleDTO]]:
    rows = await service.list_scoring_rules(db, ctx=ctx)
    return StandardResponseEnvelope(data=[CrmScoringRuleDTO.model_validate(r) for r in rows])


@router.post(
    "/scoring-rules",
    status_code=status.HTTP_201_CREATED,
    response_model=StandardResponseEnvelope[CrmScoringRuleDTO],
)
async def create_scoring_rule_endpoint(
    payload: CrmScoringRuleCreateDTO,
    ctx: Annotated[
        TenantContext, Depends(require_permission(Permission.CRM_SETTINGS_MANAGE.value))
    ],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[CrmScoringRuleDTO]:
    row = await service.create_scoring_rule(db, ctx=ctx, dto=payload)
    return StandardResponseEnvelope(data=CrmScoringRuleDTO.model_validate(row))


@router.get("/leads", response_model=StandardResponseEnvelope[list[CrmLeadDTO]])
async def list_leads_endpoint(
    ctx: Annotated[TenantContext, Depends(require_permission(Permission.CRM_VIEW.value))],
    db: Annotated[AsyncSession, Depends(get_db_session)],
    query: Annotated[ListQueryParams, Depends(get_list_query_params)],
    business_id: uuid.UUID | None = Query(default=None),
    status_filter: str | None = Query(default=None, alias="status"),
    source_key: str | None = Query(default=None),
    owner_user_id: uuid.UUID | None = Query(default=None),
    min_score: int | None = Query(default=None),
) -> StandardResponseEnvelope[list[CrmLeadDTO]]:
    rows, meta = await service.list_leads(
        db,
        ctx=ctx,
        query=query,
        business_id=business_id,
        status=status_filter,
        source_key=source_key,
        owner_user_id=owner_user_id,
        min_score=min_score,
    )
    return StandardResponseEnvelope(data=rows, meta=meta.model_dump())


@router.post(
    "/leads",
    status_code=status.HTTP_201_CREATED,
    response_model=StandardResponseEnvelope[CrmLeadDTO],
)
async def create_lead_endpoint(
    payload: CrmLeadCreateDTO,
    ctx: Annotated[TenantContext, Depends(require_permission(Permission.CRM_LEADS_MANAGE.value))],
    db: Annotated[AsyncSession, Depends(get_db_session)],
    idempotency_key: Annotated[str | None, Header(alias="Idempotency-Key")] = None,
) -> StandardResponseEnvelope[CrmLeadDTO]:
    row = await service.create_lead(db, ctx=ctx, dto=payload, idempotency_key=idempotency_key)
    return StandardResponseEnvelope(data=service.serialize_lead(row, ctx=ctx))


@router.get("/leads/{lead_id}", response_model=StandardResponseEnvelope[CrmLeadDTO])
async def get_lead_endpoint(
    lead_id: uuid.UUID,
    ctx: Annotated[TenantContext, Depends(require_permission(Permission.CRM_VIEW.value))],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[CrmLeadDTO]:
    lead = await db.get(CrmLead, lead_id)
    if lead is None or lead.organization_id != ctx.organization.id or lead.is_deleted:
        raise ResourceNotFoundException("CrmLead", str(lead_id))
    return StandardResponseEnvelope(data=service.serialize_lead(lead, ctx=ctx))


@router.patch("/leads/{lead_id}", response_model=StandardResponseEnvelope[CrmLeadDTO])
async def update_lead_endpoint(
    lead_id: uuid.UUID,
    payload: CrmLeadUpdateDTO,
    ctx: Annotated[TenantContext, Depends(require_permission(Permission.CRM_LEADS_MANAGE.value))],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[CrmLeadDTO]:
    row = await service.update_lead(db, ctx=ctx, lead_id=lead_id, dto=payload)
    return StandardResponseEnvelope(data=service.serialize_lead(row, ctx=ctx))


@router.post("/leads/{lead_id}/ai-score", response_model=StandardResponseEnvelope[CrmLeadDTO])
async def ai_score_lead_endpoint(
    lead_id: uuid.UUID,
    ctx: Annotated[TenantContext, Depends(require_permission(Permission.CRM_LEADS_SCORE.value))],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[CrmLeadDTO]:
    lead = await db.get(CrmLead, lead_id)
    if lead is None or lead.organization_id != ctx.organization.id or lead.is_deleted:
        raise ResourceNotFoundException("CrmLead", str(lead_id))
    settings_row = await service.get_or_create_crm_settings(db, organization_id=ctx.organization.id)
    await scoring.run_ai_lead_scoring(db, ctx=ctx, lead=lead, settings_row=settings_row)
    await db.commit()
    await db.refresh(lead)
    return StandardResponseEnvelope(data=service.serialize_lead(lead, ctx=ctx))


@router.post("/leads/{lead_id}/ai-review", response_model=StandardResponseEnvelope[CrmLeadDTO])
async def confirm_ai_lead_review_endpoint(
    lead_id: uuid.UUID,
    ctx: Annotated[TenantContext, Depends(require_permission(Permission.CRM_LEADS_SCORE.value))],
    db: Annotated[AsyncSession, Depends(get_db_session)],
    apply_ai_score: bool = Query(default=False),
) -> StandardResponseEnvelope[CrmLeadDTO]:
    lead = await db.get(CrmLead, lead_id)
    if lead is None or lead.organization_id != ctx.organization.id or lead.is_deleted:
        raise ResourceNotFoundException("CrmLead", str(lead_id))
    lead.ai_reviewed_by_user_id = ctx.user.id
    lead.ai_reviewed_at = datetime.now(timezone.utc)
    if apply_ai_score and lead.ai_score is not None:
        lead.lead_score = lead.ai_score
    await db.commit()
    await db.refresh(lead)
    return StandardResponseEnvelope(data=service.serialize_lead(lead, ctx=ctx))


@router.post("/leads/{lead_id}/convert", response_model=StandardResponseEnvelope[dict[str, Any]])
async def convert_lead_endpoint(
    lead_id: uuid.UUID,
    payload: CrmLeadConvertRequestDTO,
    ctx: Annotated[TenantContext, Depends(require_permission(Permission.CRM_LEADS_MANAGE.value))],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[dict[str, Any]]:
    res = await service.convert_lead(db, ctx=ctx, lead_id=lead_id, dto=payload)
    return StandardResponseEnvelope(
        data={"lead": res["lead"].model_dump(), "opportunity_id": res["opportunity_id"]}
    )


# ── Pipelines & Opportunities ─────────────────────────────────────────────────


@router.get("/pipelines", response_model=StandardResponseEnvelope[list[CrmPipelineDTO]])
async def list_pipelines_endpoint(
    ctx: Annotated[TenantContext, Depends(require_permission(Permission.CRM_VIEW.value))],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[list[CrmPipelineDTO]]:
    rows = await pipeline_service.list_pipelines(db, ctx=ctx)
    return StandardResponseEnvelope(data=[CrmPipelineDTO.model_validate(r) for r in rows])


@router.post(
    "/pipelines",
    status_code=status.HTTP_201_CREATED,
    response_model=StandardResponseEnvelope[CrmPipelineDTO],
)
async def create_pipeline_endpoint(
    payload: CrmPipelineCreateDTO,
    ctx: Annotated[
        TenantContext, Depends(require_permission(Permission.CRM_PIPELINES_MANAGE.value))
    ],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[CrmPipelineDTO]:
    row = await pipeline_service.create_pipeline(db, ctx=ctx, dto=payload)
    return StandardResponseEnvelope(data=CrmPipelineDTO.model_validate(row))


@router.get("/pipelines/summary", response_model=StandardResponseEnvelope[dict[str, Any]])
async def get_pipeline_summary_endpoint(
    ctx: Annotated[TenantContext, Depends(require_permission(Permission.CRM_VIEW.value))],
    db: Annotated[AsyncSession, Depends(get_db_session)],
    pipeline_id: uuid.UUID | None = Query(default=None),
) -> StandardResponseEnvelope[dict[str, Any]]:
    data = await pipeline_service.get_pipeline_summary(db, ctx=ctx, pipeline_id=pipeline_id)
    return StandardResponseEnvelope(data=data)


@router.get("/opportunities", response_model=StandardResponseEnvelope[list[CrmOpportunityDTO]])
async def list_opportunities_endpoint(
    ctx: Annotated[TenantContext, Depends(require_permission(Permission.CRM_VIEW.value))],
    db: Annotated[AsyncSession, Depends(get_db_session)],
    query: Annotated[ListQueryParams, Depends(get_list_query_params)],
    pipeline_id: uuid.UUID | None = Query(default=None),
    stage_id: uuid.UUID | None = Query(default=None),
    status_filter: str | None = Query(default=None, alias="status"),
    owner_user_id: uuid.UUID | None = Query(default=None),
    business_id: uuid.UUID | None = Query(default=None),
) -> StandardResponseEnvelope[list[CrmOpportunityDTO]]:
    rows, meta = await pipeline_service.list_opportunities(
        db,
        ctx=ctx,
        query=query,
        pipeline_id=pipeline_id,
        stage_id=stage_id,
        status=status_filter,
        owner_user_id=owner_user_id,
        business_id=business_id,
    )
    return StandardResponseEnvelope(data=rows, meta=meta.model_dump())


@router.post(
    "/opportunities",
    status_code=status.HTTP_201_CREATED,
    response_model=StandardResponseEnvelope[CrmOpportunityDTO],
)
async def create_opportunity_endpoint(
    payload: CrmOpportunityCreateDTO,
    ctx: Annotated[
        TenantContext, Depends(require_permission(Permission.CRM_OPPORTUNITIES_MANAGE.value))
    ],
    db: Annotated[AsyncSession, Depends(get_db_session)],
    idempotency_key: Annotated[str | None, Header(alias="Idempotency-Key")] = None,
) -> StandardResponseEnvelope[CrmOpportunityDTO]:
    row = await pipeline_service.create_opportunity(
        db, ctx=ctx, dto=payload, idempotency_key=idempotency_key
    )
    return StandardResponseEnvelope(data=CrmOpportunityDTO.model_validate(row))


@router.patch(
    "/opportunities/{opportunity_id}", response_model=StandardResponseEnvelope[CrmOpportunityDTO]
)
async def update_opportunity_endpoint(
    opportunity_id: uuid.UUID,
    payload: CrmOpportunityUpdateDTO,
    ctx: Annotated[
        TenantContext, Depends(require_permission(Permission.CRM_OPPORTUNITIES_MANAGE.value))
    ],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[CrmOpportunityDTO]:
    row = await pipeline_service.update_opportunity(
        db, ctx=ctx, opportunity_id=opportunity_id, dto=payload
    )
    return StandardResponseEnvelope(data=CrmOpportunityDTO.model_validate(row))


@router.post(
    "/opportunities/{opportunity_id}/move-stage",
    response_model=StandardResponseEnvelope[CrmOpportunityDTO],
)
async def move_opportunity_stage_endpoint(
    opportunity_id: uuid.UUID,
    payload: CrmOpportunityMoveStageDTO,
    ctx: Annotated[
        TenantContext, Depends(require_permission(Permission.CRM_OPPORTUNITIES_MANAGE.value))
    ],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[CrmOpportunityDTO]:
    row = await pipeline_service.move_opportunity_stage(
        db, ctx=ctx, opportunity_id=opportunity_id, dto=payload
    )
    return StandardResponseEnvelope(data=CrmOpportunityDTO.model_validate(row))


@router.get(
    "/opportunities/{opportunity_id}/history",
    response_model=StandardResponseEnvelope[list[CrmOpportunityHistoryDTO]],
)
async def get_opportunity_history_endpoint(
    opportunity_id: uuid.UUID,
    ctx: Annotated[TenantContext, Depends(require_permission(Permission.CRM_VIEW.value))],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[list[CrmOpportunityHistoryDTO]]:
    rows = list(
        (
            await db.execute(
                select(CrmOpportunityStageHistory)
                .where(
                    CrmOpportunityStageHistory.organization_id == ctx.organization.id,
                    CrmOpportunityStageHistory.opportunity_id == opportunity_id,
                )
                .order_by(desc(CrmOpportunityStageHistory.occurred_at))
            )
        )
        .scalars()
        .all()
    )
    return StandardResponseEnvelope(data=[CrmOpportunityHistoryDTO.model_validate(r) for r in rows])


# ── Activities, Segments, Comms & AI Assist ───────────────────────────────────


@router.get("/activities", response_model=StandardResponseEnvelope[list[CrmActivityDTO]])
async def list_activities_endpoint(
    ctx: Annotated[TenantContext, Depends(require_permission(Permission.CRM_VIEW.value))],
    db: Annotated[AsyncSession, Depends(get_db_session)],
    query: Annotated[ListQueryParams, Depends(get_list_query_params)],
    assigned_user_id: uuid.UUID | None = Query(default=None),
    status_filter: str | None = Query(default=None, alias="status"),
    activity_type: str | None = Query(default=None),
    contact_id: uuid.UUID | None = Query(default=None),
    lead_id: uuid.UUID | None = Query(default=None),
    opportunity_id: uuid.UUID | None = Query(default=None),
    overdue_only: bool = Query(default=False),
) -> StandardResponseEnvelope[list[CrmActivityDTO]]:
    rows, meta = await timeline_service.list_activities(
        db,
        ctx=ctx,
        query=query,
        assigned_user_id=assigned_user_id,
        status=status_filter,
        activity_type=activity_type,
        contact_id=contact_id,
        lead_id=lead_id,
        opportunity_id=opportunity_id,
        overdue_only=overdue_only,
    )
    return StandardResponseEnvelope(data=rows, meta=meta.model_dump())


@router.post(
    "/activities",
    status_code=status.HTTP_201_CREATED,
    response_model=StandardResponseEnvelope[CrmActivityDTO],
)
async def create_activity_endpoint(
    payload: CrmActivityCreateDTO,
    ctx: Annotated[
        TenantContext, Depends(require_permission(Permission.CRM_ACTIVITIES_MANAGE.value))
    ],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[CrmActivityDTO]:
    row = await timeline_service.create_activity(db, ctx=ctx, dto=payload)
    return StandardResponseEnvelope(data=CrmActivityDTO.model_validate(row))


@router.patch("/activities/{activity_id}", response_model=StandardResponseEnvelope[CrmActivityDTO])
async def update_activity_endpoint(
    activity_id: uuid.UUID,
    payload: CrmActivityUpdateDTO,
    ctx: Annotated[
        TenantContext, Depends(require_permission(Permission.CRM_ACTIVITIES_MANAGE.value))
    ],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[CrmActivityDTO]:
    row = await timeline_service.update_activity(db, ctx=ctx, activity_id=activity_id, dto=payload)
    return StandardResponseEnvelope(data=CrmActivityDTO.model_validate(row))


@router.get("/segments", response_model=StandardResponseEnvelope[list[CrmSegmentDTO]])
async def list_segments_endpoint(
    ctx: Annotated[TenantContext, Depends(require_permission(Permission.CRM_VIEW.value))],
    db: Annotated[AsyncSession, Depends(get_db_session)],
    query: Annotated[ListQueryParams, Depends(get_list_query_params)],
) -> StandardResponseEnvelope[list[CrmSegmentDTO]]:
    rows, meta = await segmentation_service.list_segments(db, ctx=ctx, query=query)
    return StandardResponseEnvelope(data=rows, meta=meta.model_dump())


@router.post(
    "/segments",
    status_code=status.HTTP_201_CREATED,
    response_model=StandardResponseEnvelope[CrmSegmentDTO],
)
async def create_segment_endpoint(
    payload: CrmSegmentCreateDTO,
    ctx: Annotated[
        TenantContext, Depends(require_permission(Permission.CRM_SEGMENTS_MANAGE.value))
    ],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[CrmSegmentDTO]:
    row = await segmentation_service.create_segment(db, ctx=ctx, dto=payload)
    return StandardResponseEnvelope(data=CrmSegmentDTO.model_validate(row))


@router.post(
    "/segments/{segment_id}/recalculate", response_model=StandardResponseEnvelope[dict[str, Any]]
)
async def recalculate_segment_endpoint(
    segment_id: uuid.UUID,
    ctx: Annotated[
        TenantContext, Depends(require_permission(Permission.CRM_SEGMENTS_MANAGE.value))
    ],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[dict[str, Any]]:
    seg, members = await segmentation_service.recalculate_segment(
        db, ctx=ctx, segment_id=segment_id
    )
    return StandardResponseEnvelope(
        data={
            "segment": CrmSegmentDTO.model_validate(seg).model_dump(),
            "members_preview": [m.model_dump() for m in members],
        }
    )


@router.get(
    "/segments/{segment_id}/history", response_model=StandardResponseEnvelope[list[dict[str, Any]]]
)
async def get_segment_history_endpoint(
    segment_id: uuid.UUID,
    ctx: Annotated[TenantContext, Depends(require_permission(Permission.CRM_VIEW.value))],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[list[dict[str, Any]]]:
    rows = list(
        (
            await db.execute(
                select(CrmSegmentMembershipHistory)
                .where(
                    CrmSegmentMembershipHistory.organization_id == ctx.organization.id,
                    CrmSegmentMembershipHistory.segment_id == segment_id,
                )
                .order_by(desc(CrmSegmentMembershipHistory.occurred_at))
                .limit(100)
            )
        )
        .scalars()
        .all()
    )
    return StandardResponseEnvelope(
        data=[
            {
                "id": str(r.id),
                "contact_id": str(r.contact_id),
                "action": r.action,
                "reason": r.reason,
                "occurred_at": r.occurred_at.isoformat(),
            }
            for r in rows
        ]
    )


@router.get(
    "/communications", response_model=StandardResponseEnvelope[list[CrmCommunicationLogDTO]]
)
async def list_communications_endpoint(
    ctx: Annotated[TenantContext, Depends(require_permission(Permission.CRM_VIEW.value))],
    db: Annotated[AsyncSession, Depends(get_db_session)],
    contact_id: uuid.UUID | None = Query(default=None),
    lead_id: uuid.UUID | None = Query(default=None),
) -> StandardResponseEnvelope[list[CrmCommunicationLogDTO]]:
    stmt = select(CrmCommunicationLog).where(
        CrmCommunicationLog.organization_id == ctx.organization.id
    )
    if contact_id:
        stmt = stmt.where(CrmCommunicationLog.contact_id == contact_id)
    if lead_id:
        stmt = stmt.where(CrmCommunicationLog.lead_id == lead_id)
    rows = list(
        (await db.execute(stmt.order_by(desc(CrmCommunicationLog.occurred_at)).limit(100)))
        .scalars()
        .all()
    )
    return StandardResponseEnvelope(data=[CrmCommunicationLogDTO.model_validate(r) for r in rows])


@router.post(
    "/communications/send", response_model=StandardResponseEnvelope[CrmCommunicationLogDTO]
)
async def send_communication_endpoint(
    payload: CrmCommunicationSendDTO,
    ctx: Annotated[TenantContext, Depends(require_permission(Permission.CRM_COMMUNICATE.value))],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[CrmCommunicationLogDTO]:
    row = await comms_service.send_crm_communication(db, ctx=ctx, dto=payload)
    return StandardResponseEnvelope(data=CrmCommunicationLogDTO.model_validate(row))


@router.post("/ai-assist", response_model=StandardResponseEnvelope[CrmAiAssistResponseDTO])
async def crm_ai_assist_endpoint(
    payload: CrmAiAssistRequestDTO,
    ctx: Annotated[TenantContext, Depends(require_permission(Permission.CRM_AI_ASSIST.value))],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[CrmAiAssistResponseDTO]:
    res = await ai_assist.generate_crm_ai_assistance(db, ctx=ctx, dto=payload)
    return StandardResponseEnvelope(data=res)


# ── Unified Inbox Integration ─────────────────────────────────────────────────


@router.get(
    "/inbox/conversations/{conversation_id}/context",
    response_model=StandardResponseEnvelope[dict[str, Any]],
)
async def get_inbox_crm_context_endpoint(
    conversation_id: uuid.UUID,
    ctx: Annotated[TenantContext, Depends(require_permission(Permission.CRM_VIEW.value))],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[dict[str, Any]]:
    conv = await db.get(InboxConversation, conversation_id)
    if conv is None or conv.organization_id != ctx.organization.id or conv.is_deleted:
        raise ResourceNotFoundException("InboxConversation", str(conversation_id))
    inbox_ct = (
        await db.get(InboxContact, conv.primary_contact_id) if conv.primary_contact_id else None
    )

    linked_contact: CrmContact | None = None
    candidates: list[CrmContact] = []
    if inbox_ct is not None:
        linked_contact = (
            await db.execute(
                select(CrmContact).where(
                    CrmContact.organization_id == ctx.organization.id,
                    CrmContact.inbox_contact_id == inbox_ct.id,
                    CrmContact.is_deleted.is_(False),
                )
            )
        ).scalar_one_or_none()
        if linked_contact is None:
            match_conds = []
            if inbox_ct.email:
                match_conds.append(CrmContact.email == inbox_ct.email.lower())
            if inbox_ct.phone_e164:
                match_conds.append(CrmContact.phone_e164 == inbox_ct.phone_e164)
            if inbox_ct.display_name:
                match_conds.append(CrmContact.full_name.ilike(inbox_ct.display_name.strip()))
            if match_conds:
                candidates = list(
                    (
                        await db.execute(
                            select(CrmContact)
                            .where(
                                CrmContact.organization_id == ctx.organization.id,
                                CrmContact.is_deleted.is_(False),
                                or_(*match_conds),
                            )
                            .limit(10)
                        )
                    )
                    .scalars()
                    .all()
                )

    leads: list[CrmLeadDTO] = []
    opps: list[CrmOpportunityDTO] = []
    if linked_contact is not None:
        lead_rows = list(
            (
                await db.execute(
                    select(CrmLead)
                    .where(
                        CrmLead.organization_id == ctx.organization.id,
                        or_(
                            CrmLead.contact_id == linked_contact.id,
                            CrmLead.inbox_conversation_id == conv.id,
                        ),
                        CrmLead.is_deleted.is_(False),
                    )
                    .order_by(desc(CrmLead.created_at))
                )
            )
            .scalars()
            .all()
        )
        leads = [service.serialize_lead(r, ctx=ctx) for r in lead_rows]
        opp_rows = list(
            (
                await db.execute(
                    select(CrmOpportunity)
                    .where(
                        CrmOpportunity.organization_id == ctx.organization.id,
                        CrmOpportunity.contact_id == linked_contact.id,
                        CrmOpportunity.is_deleted.is_(False),
                    )
                    .order_by(desc(CrmOpportunity.created_at))
                )
            )
            .scalars()
            .all()
        )
        opps = [CrmOpportunityDTO.model_validate(o) for o in opp_rows]

    return StandardResponseEnvelope(
        data={
            "conversation_id": str(conv.id),
            "linked_contact": service.serialize_contact(linked_contact, ctx=ctx).model_dump()
            if linked_contact
            else None,
            "uncertain_candidates": [
                {
                    **service.serialize_contact(c, ctx=ctx).model_dump(),
                    "requires_manual_confirmation": True,
                }
                for c in candidates
            ],
            "leads": [ld.model_dump() for ld in leads],
            "opportunities": [o.model_dump() for o in opps],
        }
    )


@router.post("/inbox/link", response_model=StandardResponseEnvelope[dict[str, Any]])
async def link_inbox_conversation_to_crm_endpoint(
    payload: CrmInboxLinkRequestDTO,
    ctx: Annotated[
        TenantContext, Depends(require_permission(Permission.CRM_CONTACTS_MANAGE.value))
    ],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[dict[str, Any]]:
    conv = await db.get(InboxConversation, payload.conversation_id)
    if conv is None or conv.organization_id != ctx.organization.id or conv.is_deleted:
        raise ResourceNotFoundException("InboxConversation", str(payload.conversation_id))
    inbox_ct = (
        await db.get(InboxContact, conv.primary_contact_id) if conv.primary_contact_id else None
    )
    if inbox_ct is None:
        raise ValidationException("Conversation has no associated inbox contact profile.")

    if payload.contact_id:
        if not payload.confirmed_match:
            raise ValidationException(
                "Manual operator confirmation (confirmed_match=true) is required to link contacts."
            )
        crm_ct = await service._get_contact_or_404(db, ctx=ctx, contact_id=payload.contact_id)
        crm_ct.inbox_contact_id = inbox_ct.id
    else:
        crm_ct = await service.create_contact(
            db,
            ctx=ctx,
            dto=CrmContactCreateDTO(
                business_id=conv.business_id,
                location_id=conv.location_id,
                inbox_contact_id=inbox_ct.id,
                whatsapp_contact_id=inbox_ct.whatsapp_contact_id,
                full_name=inbox_ct.display_name or inbox_ct.handle or "Inbox Contact",
                email=inbox_ct.email,
                phone_e164=inbox_ct.phone_e164,
                contact_source=f"INBOX_{conv.platform.upper()}",
            ),
            commit=False,
        )

    lead_dto = None
    if payload.create_lead:
        if not ctx.has_permission(Permission.CRM_LEADS_MANAGE.value):
            raise PermissionDeniedException(Permission.CRM_LEADS_MANAGE.value)
        lead = await service.create_lead(
            db,
            ctx=ctx,
            dto=CrmLeadCreateDTO(
                business_id=conv.business_id,
                location_id=conv.location_id,
                contact_id=crm_ct.id,
                inbox_conversation_id=conv.id,
                full_name=crm_ct.full_name,
                email=crm_ct.email,
                phone_e164=crm_ct.phone_e164,
                source_key=payload.lead_source_key,
                platform=conv.platform,
                create_contact_if_missing=False,
            ),
            commit=False,
        )
        lead_dto = service.serialize_lead(lead, ctx=ctx).model_dump()

    await db.commit()
    await db.refresh(crm_ct)
    return StandardResponseEnvelope(
        data={
            "contact": service.serialize_contact(crm_ct, ctx=ctx).model_dump(),
            "lead": lead_dto,
        }
    )


# ── Analytics, Import / Export & Audit Logs ───────────────────────────────────


@router.get("/analytics", response_model=StandardResponseEnvelope[dict[str, Any]])
async def get_crm_analytics_endpoint(
    ctx: Annotated[TenantContext, Depends(require_permission(Permission.CRM_VIEW.value))],
    db: Annotated[AsyncSession, Depends(get_db_session)],
    start_date: date | None = Query(default=None),
    end_date: date | None = Query(default=None),
    owner_user_id: uuid.UUID | None = Query(default=None),
    source_key: str | None = Query(default=None),
    campaign_id: uuid.UUID | None = Query(default=None),
    location_id: uuid.UUID | None = Query(default=None),
    pipeline_id: uuid.UUID | None = Query(default=None),
) -> StandardResponseEnvelope[dict[str, Any]]:
    data = await analytics_service.get_crm_analytics(
        db,
        ctx=ctx,
        start_date=start_date,
        end_date=end_date,
        owner_user_id=owner_user_id,
        source_key=source_key,
        campaign_id=campaign_id,
        location_id=location_id,
        pipeline_id=pipeline_id,
    )
    return StandardResponseEnvelope(data=data)


@router.get("/imports", response_model=StandardResponseEnvelope[list[CrmImportJobDTO]])
async def list_imports_endpoint(
    ctx: Annotated[TenantContext, Depends(require_permission(Permission.CRM_IMPORT.value))],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[list[CrmImportJobDTO]]:
    rows = list(
        (
            await db.execute(
                select(CrmImportJob)
                .where(CrmImportJob.organization_id == ctx.organization.id)
                .order_by(desc(CrmImportJob.created_at))
                .limit(50)
            )
        )
        .scalars()
        .all()
    )
    return StandardResponseEnvelope(data=[CrmImportJobDTO.model_validate(r) for r in rows])


@router.post("/imports/preview", response_model=StandardResponseEnvelope[CrmImportJobDTO])
async def preview_import_endpoint(
    payload: CrmImportPreviewRequestDTO,
    ctx: Annotated[TenantContext, Depends(require_permission(Permission.CRM_IMPORT.value))],
    db: Annotated[AsyncSession, Depends(get_db_session)],
    idempotency_key: Annotated[str | None, Header(alias="Idempotency-Key")] = None,
) -> StandardResponseEnvelope[CrmImportJobDTO]:
    job = await import_export.preview_import(
        db, ctx=ctx, dto=payload, idempotency_key=idempotency_key
    )
    return StandardResponseEnvelope(data=CrmImportJobDTO.model_validate(job))


@router.post(
    "/imports/{import_job_id}/execute", response_model=StandardResponseEnvelope[CrmImportJobDTO]
)
async def execute_import_endpoint(
    import_job_id: uuid.UUID,
    ctx: Annotated[TenantContext, Depends(require_permission(Permission.CRM_IMPORT.value))],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[CrmImportJobDTO]:
    job = await import_export.execute_import_job(db, ctx=ctx, import_job_id=import_job_id)
    return StandardResponseEnvelope(data=CrmImportJobDTO.model_validate(job))


@router.get("/exports", response_model=StandardResponseEnvelope[list[CrmExportJobDTO]])
async def list_exports_endpoint(
    ctx: Annotated[TenantContext, Depends(require_permission(Permission.CRM_EXPORT.value))],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[list[CrmExportJobDTO]]:
    rows = list(
        (
            await db.execute(
                select(CrmExportJob)
                .where(CrmExportJob.organization_id == ctx.organization.id)
                .order_by(desc(CrmExportJob.created_at))
                .limit(50)
            )
        )
        .scalars()
        .all()
    )
    return StandardResponseEnvelope(data=[CrmExportJobDTO.model_validate(r) for r in rows])


@router.post(
    "/exports",
    status_code=status.HTTP_201_CREATED,
    response_model=StandardResponseEnvelope[CrmExportJobDTO],
)
async def create_export_endpoint(
    payload: CrmExportRequestDTO,
    ctx: Annotated[TenantContext, Depends(require_permission(Permission.CRM_EXPORT.value))],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[CrmExportJobDTO]:
    job = await import_export.create_export_job(db, ctx=ctx, dto=payload)
    return StandardResponseEnvelope(data=CrmExportJobDTO.model_validate(job))


@router.get("/exports/{export_job_id}/download")
async def download_export_endpoint(
    export_job_id: uuid.UUID,
    ctx: Annotated[TenantContext, Depends(require_permission(Permission.CRM_EXPORT.value))],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> Response:
    job, content = await import_export.download_export_job(db, ctx=ctx, export_job_id=export_job_id)
    media_type = (
        "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
        if job.export_format == "XLSX"
        else "text/csv; charset=utf-8"
    )
    return Response(
        content=content,
        media_type=media_type,
        headers={"Content-Disposition": f'attachment; filename="{job.filename}"'},
    )


@router.get("/audit-logs", response_model=StandardResponseEnvelope[list[dict[str, Any]]])
async def list_crm_audit_logs_endpoint(
    ctx: Annotated[TenantContext, Depends(require_permission(Permission.CRM_AUDIT_READ.value))],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[list[dict[str, Any]]]:
    rows = list(
        (
            await db.execute(
                select(CrmAuditLog)
                .where(CrmAuditLog.organization_id == ctx.organization.id)
                .order_by(desc(CrmAuditLog.created_at))
                .limit(100)
            )
        )
        .scalars()
        .all()
    )
    return StandardResponseEnvelope(
        data=[
            {
                "id": str(r.id),
                "actor_user_id": str(r.actor_user_id) if r.actor_user_id else None,
                "action": r.action,
                "resource_type": r.resource_type,
                "resource_id": r.resource_id,
                "details": r.details_json,
                "created_at": r.created_at.isoformat(),
            }
            for r in rows
        ]
    )


@router.get("/admin/overview", response_model=StandardResponseEnvelope[CrmAdminOverviewDTO])
async def get_crm_admin_overview_endpoint(
    _: Annotated[
        TenantContext,
        Depends(require_platform_permission(PlatformPermission.ANALYTICS_PLATFORM_VIEW.value)),
    ],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[CrmAdminOverviewDTO]:
    data = await analytics_service.get_admin_crm_overview(db)
    return StandardResponseEnvelope(data=CrmAdminOverviewDTO(**data))
