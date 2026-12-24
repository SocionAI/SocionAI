"""Phase 4 Engagement, Support, Directory, Partner, Availability & IVR Services."""

import uuid
from datetime import datetime, timezone

from sqlalchemy import desc, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import BasePlatformException
from app.core.tenancy import TenantContext
from app.modules.engagement.models import (
    BusinessDirectoryListing,
    CustomerHealthScore,
    CustomerLoyaltyLedger,
    IvrQueueConfig,
    KnowledgeBaseArticle,
    PartnerPayoutLedger,
    PartnerVerificationDoc,
    StaffAvailabilityRule,
    SupportTicket,
    SupportTicketMessage,
)
from app.modules.engagement.schemas import (
    CustomerHealthScoreUpsertDTO,
    DirectoryListingUpsertDTO,
    IvrQueueCreateDTO,
    KnowledgeBaseCreateDTO,
    LoyaltyEntryCreateDTO,
    PartnerVerificationDocCreateDTO,
    StaffAvailabilityCreateDTO,
    SupportTicketCreateDTO,
    SupportTicketMessageCreateDTO,
)


async def create_ticket(
    db: AsyncSession, ctx: TenantContext, dto: SupportTicketCreateDTO
) -> SupportTicket:
    row = SupportTicket(
        organization_id=ctx.organization.id,
        tenant_id=ctx.organization.id,
        created_by_user_id=ctx.user.id,
        subject=dto.subject.strip(),
        category=dto.category.upper(),
        priority=dto.priority.upper(),
        status="OPEN",
    )
    db.add(row)
    await db.flush()
    return row


async def list_tickets(db: AsyncSession, ctx: TenantContext) -> list[SupportTicket]:
    stmt = (
        select(SupportTicket)
        .where(SupportTicket.organization_id == ctx.organization.id)
        .order_by(desc(SupportTicket.created_at))
        .limit(100)
    )
    return list((await db.execute(stmt)).scalars().all())


async def add_ticket_message(
    db: AsyncSession,
    ctx: TenantContext,
    ticket_id: uuid.UUID,
    dto: SupportTicketMessageCreateDTO,
) -> SupportTicketMessage:
    ticket = (
        await db.execute(
            select(SupportTicket).where(
                SupportTicket.id == ticket_id,
                SupportTicket.organization_id == ctx.organization.id,
            )
        )
    ).scalar_one_or_none()
    if not ticket:
        raise BasePlatformException(message="Ticket not found.", code="NOT_FOUND", status_code=404)
    msg = SupportTicketMessage(
        organization_id=ctx.organization.id,
        tenant_id=ctx.organization.id,
        ticket_id=ticket.id,
        sender_user_id=ctx.user.id,
        body=dto.body.strip(),
        is_internal=dto.is_internal,
    )
    db.add(msg)
    await db.flush()
    return msg


async def create_kb_article(
    db: AsyncSession, ctx: TenantContext, dto: KnowledgeBaseCreateDTO
) -> KnowledgeBaseArticle:
    row = KnowledgeBaseArticle(
        organization_id=ctx.organization.id,
        tenant_id=ctx.organization.id,
        title=dto.title.strip(),
        slug=dto.slug.strip().lower(),
        category=dto.category.strip(),
        content=dto.content.strip(),
        is_published=dto.is_published,
    )
    db.add(row)
    await db.flush()
    return row


async def list_kb_articles(db: AsyncSession, ctx: TenantContext) -> list[KnowledgeBaseArticle]:
    stmt = (
        select(KnowledgeBaseArticle)
        .where(KnowledgeBaseArticle.organization_id == ctx.organization.id)
        .order_by(desc(KnowledgeBaseArticle.created_at))
        .limit(100)
    )
    return list((await db.execute(stmt)).scalars().all())


async def upsert_health_score(
    db: AsyncSession, ctx: TenantContext, dto: CustomerHealthScoreUpsertDTO
) -> CustomerHealthScore:
    email = dto.customer_email.strip().lower()
    row = (
        await db.execute(
            select(CustomerHealthScore).where(
                CustomerHealthScore.organization_id == ctx.organization.id,
                CustomerHealthScore.customer_email == email,
            )
        )
    ).scalar_one_or_none()
    now = datetime.now(timezone.utc)
    if row:
        row.score = dto.score
        row.risk_tier = dto.risk_tier
        row.signals_json = dto.signals_json
        row.evaluated_at = now
    else:
        row = CustomerHealthScore(
            organization_id=ctx.organization.id,
            tenant_id=ctx.organization.id,
            customer_email=email,
            score=dto.score,
            risk_tier=dto.risk_tier,
            signals_json=dto.signals_json,
            evaluated_at=now,
        )
        db.add(row)
    await db.flush()
    return row


async def list_health_scores(db: AsyncSession, ctx: TenantContext) -> list[CustomerHealthScore]:
    stmt = (
        select(CustomerHealthScore)
        .where(CustomerHealthScore.organization_id == ctx.organization.id)
        .order_by(desc(CustomerHealthScore.evaluated_at))
        .limit(100)
    )
    return list((await db.execute(stmt)).scalars().all())


async def record_loyalty_entry(
    db: AsyncSession, ctx: TenantContext, dto: LoyaltyEntryCreateDTO
) -> CustomerLoyaltyLedger:
    row = CustomerLoyaltyLedger(
        organization_id=ctx.organization.id,
        tenant_id=ctx.organization.id,
        customer_email=dto.customer_email.strip().lower(),
        points_delta=dto.points_delta,
        reason=dto.reason.strip(),
        reference_id=dto.reference_id,
    )
    db.add(row)
    await db.flush()
    return row


async def list_loyalty_entries(
    db: AsyncSession, ctx: TenantContext
) -> list[CustomerLoyaltyLedger]:
    stmt = (
        select(CustomerLoyaltyLedger)
        .where(CustomerLoyaltyLedger.organization_id == ctx.organization.id)
        .order_by(desc(CustomerLoyaltyLedger.created_at))
        .limit(100)
    )
    return list((await db.execute(stmt)).scalars().all())


async def upsert_directory_listing(
    db: AsyncSession, ctx: TenantContext, dto: DirectoryListingUpsertDTO
) -> BusinessDirectoryListing:
    row = (
        await db.execute(
            select(BusinessDirectoryListing).where(
                BusinessDirectoryListing.organization_id == ctx.organization.id,
                BusinessDirectoryListing.directory_key == dto.directory_key.lower(),
            )
        )
    ).scalar_one_or_none()
    if row:
        row.business_name = dto.business_name.strip()
        row.address_line = dto.address_line
        row.phone = dto.phone
        row.website_url = dto.website_url
        row.sync_status = "QUEUED"
    else:
        row = BusinessDirectoryListing(
            organization_id=ctx.organization.id,
            tenant_id=ctx.organization.id,
            directory_key=dto.directory_key.lower(),
            business_name=dto.business_name.strip(),
            address_line=dto.address_line,
            phone=dto.phone,
            website_url=dto.website_url,
            sync_status="QUEUED",
        )
        db.add(row)
    await db.flush()
    return row


async def list_directory_listings(
    db: AsyncSession, ctx: TenantContext
) -> list[BusinessDirectoryListing]:
    stmt = select(BusinessDirectoryListing).where(
        BusinessDirectoryListing.organization_id == ctx.organization.id
    )
    return list((await db.execute(stmt)).scalars().all())


async def submit_partner_doc(
    db: AsyncSession, ctx: TenantContext, dto: PartnerVerificationDocCreateDTO
) -> PartnerVerificationDoc:
    row = PartnerVerificationDoc(
        organization_id=ctx.organization.id,
        tenant_id=ctx.organization.id,
        doc_type=dto.doc_type.upper(),
        document_url=dto.document_url.strip(),
        verification_status="PENDING",
    )
    db.add(row)
    await db.flush()
    return row


async def list_partner_docs(
    db: AsyncSession, ctx: TenantContext
) -> list[PartnerVerificationDoc]:
    stmt = select(PartnerVerificationDoc).where(
        PartnerVerificationDoc.organization_id == ctx.organization.id
    )
    return list((await db.execute(stmt)).scalars().all())


async def list_partner_payouts(
    db: AsyncSession, ctx: TenantContext
) -> list[PartnerPayoutLedger]:
    stmt = select(PartnerPayoutLedger).where(
        PartnerPayoutLedger.organization_id == ctx.organization.id
    )
    return list((await db.execute(stmt)).scalars().all())


async def create_availability_rule(
    db: AsyncSession, ctx: TenantContext, dto: StaffAvailabilityCreateDTO
) -> StaffAvailabilityRule:
    row = StaffAvailabilityRule(
        organization_id=ctx.organization.id,
        tenant_id=ctx.organization.id,
        staff_name=dto.staff_name.strip(),
        day_of_week=dto.day_of_week,
        start_time_hhmm=dto.start_time_hhmm,
        end_time_hhmm=dto.end_time_hhmm,
        is_active=True,
    )
    db.add(row)
    await db.flush()
    return row


async def list_availability_rules(
    db: AsyncSession, ctx: TenantContext
) -> list[StaffAvailabilityRule]:
    stmt = select(StaffAvailabilityRule).where(
        StaffAvailabilityRule.organization_id == ctx.organization.id
    )
    return list((await db.execute(stmt)).scalars().all())


async def create_ivr_queue(
    db: AsyncSession, ctx: TenantContext, dto: IvrQueueCreateDTO
) -> IvrQueueConfig:
    if dto.voice_ai_enabled and not dto.require_recording_consent:
        raise BasePlatformException(
            message="Voice AI queues must require explicit call recording/AI disclosure consent.",
            code="CONSENT_REQUIRED",
            status_code=422,
        )
    row = IvrQueueConfig(
        organization_id=ctx.organization.id,
        tenant_id=ctx.organization.id,
        queue_name=dto.queue_name.strip(),
        greeting_prompt=dto.greeting_prompt.strip(),
        require_recording_consent=dto.require_recording_consent,
        voice_ai_enabled=dto.voice_ai_enabled,
        is_active=True,
    )
    db.add(row)
    await db.flush()
    return row


async def list_ivr_queues(db: AsyncSession, ctx: TenantContext) -> list[IvrQueueConfig]:
    stmt = select(IvrQueueConfig).where(IvrQueueConfig.organization_id == ctx.organization.id)
    return list((await db.execute(stmt)).scalars().all())
