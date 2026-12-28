"""RESTful Endpoints for Phase 4 Engagement, Support, Directory, Partner, Availability & IVR."""

import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.common.schemas import StandardResponseEnvelope
from app.core.database import get_db_session
from app.core.tenancy import TenantContext, get_current_tenant_context, require_partner_context
from app.modules.engagement import service
from app.modules.engagement.schemas import (
    CustomerHealthScoreResponseDTO,
    CustomerHealthScoreUpsertDTO,
    DirectoryListingResponseDTO,
    DirectoryListingUpsertDTO,
    IvrQueueCreateDTO,
    IvrQueueResponseDTO,
    KnowledgeBaseCreateDTO,
    KnowledgeBaseResponseDTO,
    LoyaltyEntryCreateDTO,
    LoyaltyEntryResponseDTO,
    PartnerPayoutResponseDTO,
    PartnerVerificationDocCreateDTO,
    PartnerVerificationDocResponseDTO,
    StaffAvailabilityCreateDTO,
    StaffAvailabilityResponseDTO,
    SupportTicketCreateDTO,
    SupportTicketMessageCreateDTO,
    SupportTicketMessageResponseDTO,
    SupportTicketResponseDTO,
)

router = APIRouter(prefix="/engagement", tags=["Engagement & Partner Ops"])


@router.post(
    "/tickets",
    response_model=StandardResponseEnvelope[SupportTicketResponseDTO],
    status_code=status.HTTP_201_CREATED,
)
async def create_ticket_endpoint(
    dto: SupportTicketCreateDTO,
    ctx: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[SupportTicketResponseDTO]:
    row = await service.create_ticket(db, ctx, dto)
    return StandardResponseEnvelope(data=SupportTicketResponseDTO.model_validate(row))


@router.get(
    "/tickets",
    response_model=StandardResponseEnvelope[list[SupportTicketResponseDTO]],
)
async def list_tickets_endpoint(
    ctx: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[list[SupportTicketResponseDTO]]:
    rows = await service.list_tickets(db, ctx)
    return StandardResponseEnvelope(data=[SupportTicketResponseDTO.model_validate(r) for r in rows])


@router.post(
    "/tickets/{ticket_id}/messages",
    response_model=StandardResponseEnvelope[SupportTicketMessageResponseDTO],
    status_code=status.HTTP_201_CREATED,
)
async def add_ticket_message_endpoint(
    ticket_id: uuid.UUID,
    dto: SupportTicketMessageCreateDTO,
    ctx: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[SupportTicketMessageResponseDTO]:
    row = await service.add_ticket_message(db, ctx, ticket_id, dto)
    return StandardResponseEnvelope(data=SupportTicketMessageResponseDTO.model_validate(row))


@router.post(
    "/kb",
    response_model=StandardResponseEnvelope[KnowledgeBaseResponseDTO],
    status_code=status.HTTP_201_CREATED,
)
async def create_kb_endpoint(
    dto: KnowledgeBaseCreateDTO,
    ctx: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[KnowledgeBaseResponseDTO]:
    row = await service.create_kb_article(db, ctx, dto)
    return StandardResponseEnvelope(data=KnowledgeBaseResponseDTO.model_validate(row))


@router.get(
    "/kb",
    response_model=StandardResponseEnvelope[list[KnowledgeBaseResponseDTO]],
)
async def list_kb_endpoint(
    ctx: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[list[KnowledgeBaseResponseDTO]]:
    rows = await service.list_kb_articles(db, ctx)
    return StandardResponseEnvelope(data=[KnowledgeBaseResponseDTO.model_validate(r) for r in rows])


@router.put(
    "/health-scores",
    response_model=StandardResponseEnvelope[CustomerHealthScoreResponseDTO],
)
async def upsert_health_score_endpoint(
    dto: CustomerHealthScoreUpsertDTO,
    ctx: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[CustomerHealthScoreResponseDTO]:
    row = await service.upsert_health_score(db, ctx, dto)
    return StandardResponseEnvelope(data=CustomerHealthScoreResponseDTO.model_validate(row))


@router.get(
    "/health-scores",
    response_model=StandardResponseEnvelope[list[CustomerHealthScoreResponseDTO]],
)
async def list_health_scores_endpoint(
    ctx: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[list[CustomerHealthScoreResponseDTO]]:
    rows = await service.list_health_scores(db, ctx)
    return StandardResponseEnvelope(
        data=[CustomerHealthScoreResponseDTO.model_validate(r) for r in rows]
    )


@router.post(
    "/loyalty",
    response_model=StandardResponseEnvelope[LoyaltyEntryResponseDTO],
    status_code=status.HTTP_201_CREATED,
)
async def record_loyalty_endpoint(
    dto: LoyaltyEntryCreateDTO,
    ctx: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[LoyaltyEntryResponseDTO]:
    row = await service.record_loyalty_entry(db, ctx, dto)
    return StandardResponseEnvelope(data=LoyaltyEntryResponseDTO.model_validate(row))


@router.get(
    "/loyalty",
    response_model=StandardResponseEnvelope[list[LoyaltyEntryResponseDTO]],
)
async def list_loyalty_endpoint(
    ctx: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[list[LoyaltyEntryResponseDTO]]:
    rows = await service.list_loyalty_entries(db, ctx)
    return StandardResponseEnvelope(data=[LoyaltyEntryResponseDTO.model_validate(r) for r in rows])


@router.put(
    "/directories",
    response_model=StandardResponseEnvelope[DirectoryListingResponseDTO],
)
async def upsert_directory_endpoint(
    dto: DirectoryListingUpsertDTO,
    ctx: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[DirectoryListingResponseDTO]:
    row = await service.upsert_directory_listing(db, ctx, dto)
    return StandardResponseEnvelope(data=DirectoryListingResponseDTO.model_validate(row))


@router.get(
    "/directories",
    response_model=StandardResponseEnvelope[list[DirectoryListingResponseDTO]],
)
async def list_directories_endpoint(
    ctx: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[list[DirectoryListingResponseDTO]]:
    rows = await service.list_directory_listings(db, ctx)
    return StandardResponseEnvelope(
        data=[DirectoryListingResponseDTO.model_validate(r) for r in rows]
    )


@router.post(
    "/partner/verification-docs",
    response_model=StandardResponseEnvelope[PartnerVerificationDocResponseDTO],
    status_code=status.HTTP_201_CREATED,
)
async def submit_partner_doc_endpoint(
    dto: PartnerVerificationDocCreateDTO,
    ctx: Annotated[TenantContext, Depends(require_partner_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[PartnerVerificationDocResponseDTO]:
    row = await service.submit_partner_doc(db, ctx, dto)
    return StandardResponseEnvelope(data=PartnerVerificationDocResponseDTO.model_validate(row))


@router.get(
    "/partner/verification-docs",
    response_model=StandardResponseEnvelope[list[PartnerVerificationDocResponseDTO]],
)
async def list_partner_docs_endpoint(
    ctx: Annotated[TenantContext, Depends(require_partner_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[list[PartnerVerificationDocResponseDTO]]:
    rows = await service.list_partner_docs(db, ctx)
    return StandardResponseEnvelope(
        data=[PartnerVerificationDocResponseDTO.model_validate(r) for r in rows]
    )


@router.get(
    "/partner/payouts",
    response_model=StandardResponseEnvelope[list[PartnerPayoutResponseDTO]],
)
async def list_partner_payouts_endpoint(
    ctx: Annotated[TenantContext, Depends(require_partner_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[list[PartnerPayoutResponseDTO]]:
    rows = await service.list_partner_payouts(db, ctx)
    return StandardResponseEnvelope(data=[PartnerPayoutResponseDTO.model_validate(r) for r in rows])


@router.post(
    "/availability",
    response_model=StandardResponseEnvelope[StaffAvailabilityResponseDTO],
    status_code=status.HTTP_201_CREATED,
)
async def create_availability_endpoint(
    dto: StaffAvailabilityCreateDTO,
    ctx: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[StaffAvailabilityResponseDTO]:
    row = await service.create_availability_rule(db, ctx, dto)
    return StandardResponseEnvelope(data=StaffAvailabilityResponseDTO.model_validate(row))


@router.get(
    "/availability",
    response_model=StandardResponseEnvelope[list[StaffAvailabilityResponseDTO]],
)
async def list_availability_endpoint(
    ctx: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[list[StaffAvailabilityResponseDTO]]:
    rows = await service.list_availability_rules(db, ctx)
    return StandardResponseEnvelope(
        data=[StaffAvailabilityResponseDTO.model_validate(r) for r in rows]
    )


@router.post(
    "/ivr-queues",
    response_model=StandardResponseEnvelope[IvrQueueResponseDTO],
    status_code=status.HTTP_201_CREATED,
)
async def create_ivr_queue_endpoint(
    dto: IvrQueueCreateDTO,
    ctx: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[IvrQueueResponseDTO]:
    row = await service.create_ivr_queue(db, ctx, dto)
    return StandardResponseEnvelope(data=IvrQueueResponseDTO.model_validate(row))


@router.get(
    "/ivr-queues",
    response_model=StandardResponseEnvelope[list[IvrQueueResponseDTO]],
)
async def list_ivr_queues_endpoint(
    ctx: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[list[IvrQueueResponseDTO]]:
    rows = await service.list_ivr_queues(db, ctx)
    return StandardResponseEnvelope(data=[IvrQueueResponseDTO.model_validate(r) for r in rows])
