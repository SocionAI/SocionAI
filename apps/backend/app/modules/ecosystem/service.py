"""Business logic for Phase 8A Ecosystem, Low-Code, Voice AI, Search & Sub-Models."""

import hashlib
import secrets
import uuid
from datetime import datetime, timezone
from typing import TypeVar

from sqlalchemy import or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import ResourceNotFoundException, ValidationException
from app.core.tenancy import TenantContext
from app.modules.ecosystem.models import (
    BookingWidgetConfig,
    CallbackSchedule,
    CrmLeadRoutingRule,
    CustomerQuotation,
    DeveloperApp,
    EnterpriseCollaborationMessage,
    EnterpriseCollaborationTeam,
    EnterpriseSearchDocumentIndex,
    PluginMarketplaceItem,
    SavedSearch,
    SdkDistributionSpec,
    TaxRate,
    TenantPluginInstallation,
    VisualWorkflowDefinition,
    VisualWorkflowExecution,
    VoiceAiInteraction,
)
from app.modules.ecosystem.schemas import (
    BookingWidgetCreateDTO,
    CallbackScheduleCreateDTO,
    CollabMessageCreateDTO,
    CollabTeamCreateDTO,
    CrmRoutingRuleCreateDTO,
    CustomerQuotationCreateDTO,
    DeveloperAppCreateDTO,
    PluginMarketplaceItemCreateDTO,
    SavedSearchCreateDTO,
    SearchDocumentCreateDTO,
    TaxRateCreateDTO,
    TenantPluginInstallDTO,
    VisualWorkflowCreateDTO,
    VisualWorkflowExecuteDTO,
    VoiceAiInteractionCreateDTO,
)

_T = TypeVar("_T")


async def _persist(db: AsyncSession, row: _T) -> _T:
    now = datetime.now(timezone.utc)
    if getattr(row, "id", None) is None:
        row.id = uuid.uuid4()
    if getattr(row, "created_at", None) is None:
        row.created_at = now
    if getattr(row, "updated_at", None) is None:
        row.updated_at = now
    db.add(row)
    await db.flush()
    return row


async def list_marketplace_plugins(db: AsyncSession) -> list[PluginMarketplaceItem]:
    stmt = (
        select(PluginMarketplaceItem)
        .where(PluginMarketplaceItem.is_published.is_(True))
        .order_by(PluginMarketplaceItem.name)
    )
    return list((await db.execute(stmt)).scalars().all())


async def create_marketplace_plugin(
    db: AsyncSession, dto: PluginMarketplaceItemCreateDTO
) -> PluginMarketplaceItem:
    item = PluginMarketplaceItem(**dto.model_dump(), is_verified=True, is_published=True)
    return await _persist(db, item)


async def install_tenant_plugin(
    db: AsyncSession, ctx: TenantContext, dto: TenantPluginInstallDTO
) -> TenantPluginInstallation:
    plugin = await db.get(PluginMarketplaceItem, dto.plugin_id)
    if not plugin:
        raise ResourceNotFoundException("Plugin not found in marketplace.")
    row = TenantPluginInstallation(
        organization_id=ctx.organization.id,
        tenant_id=ctx.organization.id,
        plugin_id=dto.plugin_id,
        status="INSTALLED",
        config_json=dto.config_json,
    )
    return await _persist(db, row)


async def list_tenant_plugins(
    db: AsyncSession, ctx: TenantContext
) -> list[TenantPluginInstallation]:
    stmt = (
        select(TenantPluginInstallation)
        .where(TenantPluginInstallation.organization_id == ctx.organization.id)
        .order_by(TenantPluginInstallation.created_at.desc())
    )
    return list((await db.execute(stmt)).scalars().all())


async def create_developer_app(
    db: AsyncSession, ctx: TenantContext, dto: DeveloperAppCreateDTO
) -> tuple[DeveloperApp, str]:
    client_id = f"socionai_app_{secrets.token_hex(12)}"
    client_secret = f"socionai_sec_{secrets.token_urlsafe(24)}"
    secret_hash = hashlib.sha256(client_secret.encode("utf-8")).hexdigest()
    row = DeveloperApp(
        organization_id=ctx.organization.id,
        tenant_id=ctx.organization.id,
        name=dto.name,
        client_id=client_id,
        client_secret_hash=secret_hash,
        redirect_uris=dto.redirect_uris,
        scopes=dto.scopes,
        status="ACTIVE",
    )
    await _persist(db, row)
    return row, client_secret


async def list_developer_apps(db: AsyncSession, ctx: TenantContext) -> list[DeveloperApp]:
    stmt = (
        select(DeveloperApp)
        .where(DeveloperApp.organization_id == ctx.organization.id)
        .order_by(DeveloperApp.created_at.desc())
    )
    return list((await db.execute(stmt)).scalars().all())


async def list_sdk_specs(db: AsyncSession) -> list[SdkDistributionSpec]:
    stmt = select(SdkDistributionSpec).order_by(SdkDistributionSpec.language)
    return list((await db.execute(stmt)).scalars().all())


async def create_visual_workflow(
    db: AsyncSession, ctx: TenantContext, dto: VisualWorkflowCreateDTO
) -> VisualWorkflowDefinition:
    row = VisualWorkflowDefinition(
        organization_id=ctx.organization.id,
        tenant_id=ctx.organization.id,
        is_active=True,
        **dto.model_dump(),
    )
    return await _persist(db, row)


async def list_visual_workflows(
    db: AsyncSession, ctx: TenantContext
) -> list[VisualWorkflowDefinition]:
    stmt = (
        select(VisualWorkflowDefinition)
        .where(VisualWorkflowDefinition.organization_id == ctx.organization.id)
        .order_by(VisualWorkflowDefinition.created_at.desc())
    )
    return list((await db.execute(stmt)).scalars().all())


async def execute_visual_workflow(
    db: AsyncSession, ctx: TenantContext, workflow_id: uuid.UUID, dto: VisualWorkflowExecuteDTO
) -> VisualWorkflowExecution:
    wf = await db.get(VisualWorkflowDefinition, workflow_id)
    if not wf or wf.organization_id != ctx.organization.id:
        raise ResourceNotFoundException("Visual workflow not found.")
    exec_row = VisualWorkflowExecution(
        organization_id=ctx.organization.id,
        tenant_id=ctx.organization.id,
        workflow_id=wf.id,
        status="COMPLETED",
        input_json=dto.input_json,
        output_json={"nodes_executed": len(wf.nodes_json), "workflow_name": wf.name},
    )
    return await _persist(db, exec_row)


async def create_voice_interaction(
    db: AsyncSession, ctx: TenantContext, dto: VoiceAiInteractionCreateDTO
) -> VoiceAiInteraction:
    if not dto.recording_consent_granted and dto.transcript.strip():
        raise ValidationException(
            "Voice AI transcript storage is blocked until recording_consent_granted=true."
        )
    reference = (dto.consent_reference or "").strip()
    if dto.recording_consent_granted and len(reference) < 3:
        raise ValidationException("Add a documented consent reference before storing a transcript.")
    evidence = (
        {
            "reference": reference,
            "recorded_by_user_id": str(ctx.user.id),
            "recorded_at": datetime.now(timezone.utc).isoformat(),
            "verification_status": "USER_DECLARED",
        }
        if dto.recording_consent_granted
        else {}
    )
    row = VoiceAiInteraction(
        organization_id=ctx.organization.id,
        tenant_id=ctx.organization.id,
        status="COMPLETED",
        **dto.model_dump(exclude={"consent_reference"}),
        consent_evidence_json=evidence,
    )
    return await _persist(db, row)


async def list_voice_interactions(db: AsyncSession, ctx: TenantContext) -> list[VoiceAiInteraction]:
    stmt = (
        select(VoiceAiInteraction)
        .where(VoiceAiInteraction.organization_id == ctx.organization.id)
        .order_by(VoiceAiInteraction.created_at.desc())
    )
    return list((await db.execute(stmt)).scalars().all())


async def index_search_document(
    db: AsyncSession, ctx: TenantContext, dto: SearchDocumentCreateDTO
) -> EnterpriseSearchDocumentIndex:
    row = EnterpriseSearchDocumentIndex(
        organization_id=ctx.organization.id,
        tenant_id=ctx.organization.id,
        **dto.model_dump(),
    )
    return await _persist(db, row)


async def query_search_documents(
    db: AsyncSession, ctx: TenantContext, q: str = ""
) -> list[EnterpriseSearchDocumentIndex]:
    stmt = select(EnterpriseSearchDocumentIndex).where(
        EnterpriseSearchDocumentIndex.organization_id == ctx.organization.id
    )
    if q.strip():
        pattern = f"%{q.strip()}%"
        stmt = stmt.where(
            or_(
                EnterpriseSearchDocumentIndex.title.ilike(pattern),
                EnterpriseSearchDocumentIndex.snippet.ilike(pattern),
            )
        )
    stmt = stmt.order_by(EnterpriseSearchDocumentIndex.created_at.desc())
    return list((await db.execute(stmt)).scalars().all())


async def create_saved_search(
    db: AsyncSession, ctx: TenantContext, dto: SavedSearchCreateDTO
) -> SavedSearch:
    row = SavedSearch(
        organization_id=ctx.organization.id,
        tenant_id=ctx.organization.id,
        **dto.model_dump(),
    )
    return await _persist(db, row)


async def list_saved_searches(db: AsyncSession, ctx: TenantContext) -> list[SavedSearch]:
    stmt = (
        select(SavedSearch)
        .where(SavedSearch.organization_id == ctx.organization.id)
        .order_by(SavedSearch.created_at.desc())
    )
    return list((await db.execute(stmt)).scalars().all())


async def create_collab_team(
    db: AsyncSession, ctx: TenantContext, dto: CollabTeamCreateDTO
) -> EnterpriseCollaborationTeam:
    row = EnterpriseCollaborationTeam(
        organization_id=ctx.organization.id,
        tenant_id=ctx.organization.id,
        **dto.model_dump(),
    )
    return await _persist(db, row)


async def list_collab_teams(
    db: AsyncSession, ctx: TenantContext
) -> list[EnterpriseCollaborationTeam]:
    stmt = (
        select(EnterpriseCollaborationTeam)
        .where(EnterpriseCollaborationTeam.organization_id == ctx.organization.id)
        .order_by(EnterpriseCollaborationTeam.created_at.desc())
    )
    return list((await db.execute(stmt)).scalars().all())


async def create_collab_message(
    db: AsyncSession, ctx: TenantContext, team_id: uuid.UUID, dto: CollabMessageCreateDTO
) -> EnterpriseCollaborationMessage:
    team = await db.get(EnterpriseCollaborationTeam, team_id)
    if not team or team.organization_id != ctx.organization.id:
        raise ResourceNotFoundException("Collaboration team not found.")
    row = EnterpriseCollaborationMessage(
        organization_id=ctx.organization.id,
        tenant_id=ctx.organization.id,
        team_id=team_id,
        sender_user_id=ctx.user.id,
        body=dto.body,
    )
    return await _persist(db, row)


async def list_collab_messages(
    db: AsyncSession, ctx: TenantContext, team_id: uuid.UUID
) -> list[EnterpriseCollaborationMessage]:
    stmt = (
        select(EnterpriseCollaborationMessage)
        .where(
            EnterpriseCollaborationMessage.organization_id == ctx.organization.id,
            EnterpriseCollaborationMessage.team_id == team_id,
        )
        .order_by(EnterpriseCollaborationMessage.created_at.asc())
    )
    return list((await db.execute(stmt)).scalars().all())


async def create_crm_routing_rule(
    db: AsyncSession, ctx: TenantContext, dto: CrmRoutingRuleCreateDTO
) -> CrmLeadRoutingRule:
    row = CrmLeadRoutingRule(
        organization_id=ctx.organization.id,
        tenant_id=ctx.organization.id,
        is_active=True,
        **dto.model_dump(),
    )
    return await _persist(db, row)


async def list_crm_routing_rules(db: AsyncSession, ctx: TenantContext) -> list[CrmLeadRoutingRule]:
    stmt = (
        select(CrmLeadRoutingRule)
        .where(CrmLeadRoutingRule.organization_id == ctx.organization.id)
        .order_by(CrmLeadRoutingRule.priority_order.asc())
    )
    return list((await db.execute(stmt)).scalars().all())


async def create_quotation(
    db: AsyncSession, ctx: TenantContext, dto: CustomerQuotationCreateDTO
) -> CustomerQuotation:
    row = CustomerQuotation(
        organization_id=ctx.organization.id,
        tenant_id=ctx.organization.id,
        status="DRAFT",
        **dto.model_dump(),
    )
    return await _persist(db, row)


async def list_quotations(db: AsyncSession, ctx: TenantContext) -> list[CustomerQuotation]:
    stmt = (
        select(CustomerQuotation)
        .where(CustomerQuotation.organization_id == ctx.organization.id)
        .order_by(CustomerQuotation.created_at.desc())
    )
    return list((await db.execute(stmt)).scalars().all())


async def create_booking_widget(
    db: AsyncSession, ctx: TenantContext, dto: BookingWidgetCreateDTO
) -> BookingWidgetConfig:
    row = BookingWidgetConfig(
        organization_id=ctx.organization.id,
        tenant_id=ctx.organization.id,
        is_active=True,
        **dto.model_dump(),
    )
    return await _persist(db, row)


async def list_booking_widgets(db: AsyncSession, ctx: TenantContext) -> list[BookingWidgetConfig]:
    stmt = (
        select(BookingWidgetConfig)
        .where(BookingWidgetConfig.organization_id == ctx.organization.id)
        .order_by(BookingWidgetConfig.created_at.desc())
    )
    return list((await db.execute(stmt)).scalars().all())


async def create_callback_schedule(
    db: AsyncSession, ctx: TenantContext, dto: CallbackScheduleCreateDTO
) -> CallbackSchedule:
    row = CallbackSchedule(
        organization_id=ctx.organization.id,
        tenant_id=ctx.organization.id,
        status="SCHEDULED",
        **dto.model_dump(),
    )
    return await _persist(db, row)


async def list_callback_schedules(db: AsyncSession, ctx: TenantContext) -> list[CallbackSchedule]:
    stmt = (
        select(CallbackSchedule)
        .where(CallbackSchedule.organization_id == ctx.organization.id)
        .order_by(CallbackSchedule.scheduled_for.asc())
    )
    return list((await db.execute(stmt)).scalars().all())


async def create_tax_rate(db: AsyncSession, ctx: TenantContext, dto: TaxRateCreateDTO) -> TaxRate:
    row = TaxRate(
        organization_id=ctx.organization.id,
        tenant_id=ctx.organization.id,
        is_active=True,
        **dto.model_dump(),
    )
    return await _persist(db, row)


async def list_tax_rates(db: AsyncSession, ctx: TenantContext) -> list[TaxRate]:
    stmt = (
        select(TaxRate)
        .where(TaxRate.organization_id == ctx.organization.id)
        .order_by(TaxRate.region_code.asc())
    )
    return list((await db.execute(stmt)).scalars().all())
