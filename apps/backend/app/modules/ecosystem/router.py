"""RESTful Endpoints for Phase 8A Ecosystem, Low-Code, Voice AI, Search & Sub-Models."""

import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.common.schemas import StandardResponseEnvelope
from app.core.authorization import Permission
from app.core.database import get_db_session
from app.core.tenancy import TenantContext, get_current_tenant_context, require_permission
from app.modules.ecosystem import service
from app.modules.ecosystem.parity_router import parity_router
from app.modules.ecosystem.schemas import (
    BookingWidgetCreateDTO,
    BookingWidgetResponseDTO,
    CallbackScheduleCreateDTO,
    CallbackScheduleResponseDTO,
    CollabMessageCreateDTO,
    CollabMessageResponseDTO,
    CollabTeamCreateDTO,
    CollabTeamResponseDTO,
    CrmRoutingRuleCreateDTO,
    CrmRoutingRuleResponseDTO,
    CustomerQuotationCreateDTO,
    CustomerQuotationResponseDTO,
    DeveloperAppCreatedDTO,
    DeveloperAppCreateDTO,
    DeveloperAppResponseDTO,
    PluginMarketplaceItemCreateDTO,
    PluginMarketplaceItemResponseDTO,
    SavedSearchCreateDTO,
    SavedSearchResponseDTO,
    SdkSpecResponseDTO,
    SearchDocumentCreateDTO,
    SearchDocumentResponseDTO,
    TaxRateCreateDTO,
    TaxRateResponseDTO,
    TenantPluginInstallationResponseDTO,
    TenantPluginInstallDTO,
    VisualWorkflowCreateDTO,
    VisualWorkflowExecuteDTO,
    VisualWorkflowExecutionResponseDTO,
    VisualWorkflowResponseDTO,
    VoiceAiInteractionCreateDTO,
    VoiceAiInteractionResponseDTO,
)

router = APIRouter(prefix="/ecosystem", tags=["Ecosystem, Low-Code & Sub-Models"])


@router.get(
    "/marketplace/plugins",
    response_model=StandardResponseEnvelope[list[PluginMarketplaceItemResponseDTO]],
)
async def list_marketplace_plugins_endpoint(
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[list[PluginMarketplaceItemResponseDTO]]:
    rows = await service.list_marketplace_plugins(db)
    return StandardResponseEnvelope(
        data=[PluginMarketplaceItemResponseDTO.model_validate(r) for r in rows]
    )


@router.post(
    "/marketplace/plugins",
    response_model=StandardResponseEnvelope[PluginMarketplaceItemResponseDTO],
    status_code=status.HTTP_201_CREATED,
)
async def create_marketplace_plugin_endpoint(
    dto: PluginMarketplaceItemCreateDTO,
    _ctx: Annotated[
        TenantContext, Depends(require_permission(Permission.INTEGRATIONS_MANAGE.value))
    ],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[PluginMarketplaceItemResponseDTO]:
    row = await service.create_marketplace_plugin(db, dto)
    return StandardResponseEnvelope(data=PluginMarketplaceItemResponseDTO.model_validate(row))


@router.post(
    "/marketplace/installations",
    response_model=StandardResponseEnvelope[TenantPluginInstallationResponseDTO],
    status_code=status.HTTP_201_CREATED,
)
async def install_plugin_endpoint(
    dto: TenantPluginInstallDTO,
    ctx: Annotated[
        TenantContext, Depends(require_permission(Permission.INTEGRATIONS_MANAGE.value))
    ],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[TenantPluginInstallationResponseDTO]:
    row = await service.install_tenant_plugin(db, ctx, dto)
    return StandardResponseEnvelope(data=TenantPluginInstallationResponseDTO.model_validate(row))


@router.get(
    "/marketplace/installations",
    response_model=StandardResponseEnvelope[list[TenantPluginInstallationResponseDTO]],
)
async def list_installations_endpoint(
    ctx: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[list[TenantPluginInstallationResponseDTO]]:
    rows = await service.list_tenant_plugins(db, ctx)
    return StandardResponseEnvelope(
        data=[TenantPluginInstallationResponseDTO.model_validate(r) for r in rows]
    )


@router.post(
    "/developer/apps",
    response_model=StandardResponseEnvelope[DeveloperAppCreatedDTO],
    status_code=status.HTTP_201_CREATED,
)
async def create_developer_app_endpoint(
    dto: DeveloperAppCreateDTO,
    ctx: Annotated[
        TenantContext, Depends(require_permission(Permission.INTEGRATIONS_MANAGE.value))
    ],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[DeveloperAppCreatedDTO]:
    row, secret = await service.create_developer_app(db, ctx, dto)
    payload = DeveloperAppResponseDTO.model_validate(row).model_dump()
    payload["client_secret"] = secret
    return StandardResponseEnvelope(data=DeveloperAppCreatedDTO(**payload))


@router.get(
    "/developer/apps", response_model=StandardResponseEnvelope[list[DeveloperAppResponseDTO]]
)
async def list_developer_apps_endpoint(
    ctx: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[list[DeveloperAppResponseDTO]]:
    rows = await service.list_developer_apps(db, ctx)
    return StandardResponseEnvelope(data=[DeveloperAppResponseDTO.model_validate(r) for r in rows])


@router.get("/developer/sdks", response_model=StandardResponseEnvelope[list[SdkSpecResponseDTO]])
async def list_sdks_endpoint(
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[list[SdkSpecResponseDTO]]:
    rows = await service.list_sdk_specs(db)
    return StandardResponseEnvelope(data=[SdkSpecResponseDTO.model_validate(r) for r in rows])


@router.post(
    "/workflows",
    response_model=StandardResponseEnvelope[VisualWorkflowResponseDTO],
    status_code=status.HTTP_201_CREATED,
)
async def create_workflow_endpoint(
    dto: VisualWorkflowCreateDTO,
    ctx: Annotated[
        TenantContext, Depends(require_permission(Permission.INTEGRATIONS_MANAGE.value))
    ],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[VisualWorkflowResponseDTO]:
    row = await service.create_visual_workflow(db, ctx, dto)
    return StandardResponseEnvelope(data=VisualWorkflowResponseDTO.model_validate(row))


@router.get("/workflows", response_model=StandardResponseEnvelope[list[VisualWorkflowResponseDTO]])
async def list_workflows_endpoint(
    ctx: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[list[VisualWorkflowResponseDTO]]:
    rows = await service.list_visual_workflows(db, ctx)
    return StandardResponseEnvelope(
        data=[VisualWorkflowResponseDTO.model_validate(r) for r in rows]
    )


@router.post(
    "/workflows/{workflow_id}/execute",
    response_model=StandardResponseEnvelope[VisualWorkflowExecutionResponseDTO],
)
async def execute_workflow_endpoint(
    workflow_id: uuid.UUID,
    dto: VisualWorkflowExecuteDTO,
    ctx: Annotated[TenantContext, Depends(require_permission(Permission.INBOX_REPLY.value))],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[VisualWorkflowExecutionResponseDTO]:
    row = await service.execute_visual_workflow(db, ctx, workflow_id, dto)
    return StandardResponseEnvelope(data=VisualWorkflowExecutionResponseDTO.model_validate(row))


@router.post(
    "/voice-ai/interactions",
    response_model=StandardResponseEnvelope[VoiceAiInteractionResponseDTO],
    status_code=status.HTTP_201_CREATED,
)
async def create_voice_interaction_endpoint(
    dto: VoiceAiInteractionCreateDTO,
    ctx: Annotated[TenantContext, Depends(require_permission(Permission.INBOX_REPLY.value))],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[VoiceAiInteractionResponseDTO]:
    row = await service.create_voice_interaction(db, ctx, dto)
    return StandardResponseEnvelope(data=VoiceAiInteractionResponseDTO.model_validate(row))


@router.get(
    "/voice-ai/interactions",
    response_model=StandardResponseEnvelope[list[VoiceAiInteractionResponseDTO]],
)
async def list_voice_interactions_endpoint(
    ctx: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[list[VoiceAiInteractionResponseDTO]]:
    rows = await service.list_voice_interactions(db, ctx)
    return StandardResponseEnvelope(
        data=[VoiceAiInteractionResponseDTO.model_validate(r) for r in rows]
    )


@router.post(
    "/search/documents",
    response_model=StandardResponseEnvelope[SearchDocumentResponseDTO],
    status_code=status.HTTP_201_CREATED,
)
async def index_search_doc_endpoint(
    dto: SearchDocumentCreateDTO,
    ctx: Annotated[TenantContext, Depends(require_permission(Permission.INBOX_REPLY.value))],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[SearchDocumentResponseDTO]:
    row = await service.index_search_document(db, ctx, dto)
    return StandardResponseEnvelope(data=SearchDocumentResponseDTO.model_validate(row))


@router.get(
    "/search/documents", response_model=StandardResponseEnvelope[list[SearchDocumentResponseDTO]]
)
async def query_search_docs_endpoint(
    ctx: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
    q: str = Query(default=""),
) -> StandardResponseEnvelope[list[SearchDocumentResponseDTO]]:
    rows = await service.query_search_documents(db, ctx, q)
    return StandardResponseEnvelope(
        data=[SearchDocumentResponseDTO.model_validate(r) for r in rows]
    )


@router.post(
    "/search/saved",
    response_model=StandardResponseEnvelope[SavedSearchResponseDTO],
    status_code=status.HTTP_201_CREATED,
)
async def create_saved_search_endpoint(
    dto: SavedSearchCreateDTO,
    ctx: Annotated[TenantContext, Depends(require_permission(Permission.INBOX_REPLY.value))],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[SavedSearchResponseDTO]:
    row = await service.create_saved_search(db, ctx, dto)
    return StandardResponseEnvelope(data=SavedSearchResponseDTO.model_validate(row))


@router.get("/search/saved", response_model=StandardResponseEnvelope[list[SavedSearchResponseDTO]])
async def list_saved_searches_endpoint(
    ctx: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[list[SavedSearchResponseDTO]]:
    rows = await service.list_saved_searches(db, ctx)
    return StandardResponseEnvelope(data=[SavedSearchResponseDTO.model_validate(r) for r in rows])


@router.post(
    "/collaboration/teams",
    response_model=StandardResponseEnvelope[CollabTeamResponseDTO],
    status_code=status.HTTP_201_CREATED,
)
async def create_collab_team_endpoint(
    dto: CollabTeamCreateDTO,
    ctx: Annotated[TenantContext, Depends(require_permission(Permission.INBOX_REPLY.value))],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[CollabTeamResponseDTO]:
    row = await service.create_collab_team(db, ctx, dto)
    return StandardResponseEnvelope(data=CollabTeamResponseDTO.model_validate(row))


@router.get(
    "/collaboration/teams", response_model=StandardResponseEnvelope[list[CollabTeamResponseDTO]]
)
async def list_collab_teams_endpoint(
    ctx: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[list[CollabTeamResponseDTO]]:
    rows = await service.list_collab_teams(db, ctx)
    return StandardResponseEnvelope(data=[CollabTeamResponseDTO.model_validate(r) for r in rows])


@router.post(
    "/collaboration/teams/{team_id}/messages",
    response_model=StandardResponseEnvelope[CollabMessageResponseDTO],
    status_code=status.HTTP_201_CREATED,
)
async def create_collab_message_endpoint(
    team_id: uuid.UUID,
    dto: CollabMessageCreateDTO,
    ctx: Annotated[TenantContext, Depends(require_permission(Permission.INBOX_REPLY.value))],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[CollabMessageResponseDTO]:
    row = await service.create_collab_message(db, ctx, team_id, dto)
    return StandardResponseEnvelope(data=CollabMessageResponseDTO.model_validate(row))


@router.get(
    "/collaboration/teams/{team_id}/messages",
    response_model=StandardResponseEnvelope[list[CollabMessageResponseDTO]],
)
async def list_collab_messages_endpoint(
    team_id: uuid.UUID,
    ctx: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[list[CollabMessageResponseDTO]]:
    rows = await service.list_collab_messages(db, ctx, team_id)
    return StandardResponseEnvelope(data=[CollabMessageResponseDTO.model_validate(r) for r in rows])


@router.post(
    "/crm/routing-rules",
    response_model=StandardResponseEnvelope[CrmRoutingRuleResponseDTO],
    status_code=status.HTTP_201_CREATED,
)
async def create_routing_rule_endpoint(
    dto: CrmRoutingRuleCreateDTO,
    ctx: Annotated[
        TenantContext, Depends(require_permission(Permission.INTEGRATIONS_MANAGE.value))
    ],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[CrmRoutingRuleResponseDTO]:
    row = await service.create_crm_routing_rule(db, ctx, dto)
    return StandardResponseEnvelope(data=CrmRoutingRuleResponseDTO.model_validate(row))


@router.get(
    "/crm/routing-rules", response_model=StandardResponseEnvelope[list[CrmRoutingRuleResponseDTO]]
)
async def list_routing_rules_endpoint(
    ctx: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[list[CrmRoutingRuleResponseDTO]]:
    rows = await service.list_crm_routing_rules(db, ctx)
    return StandardResponseEnvelope(
        data=[CrmRoutingRuleResponseDTO.model_validate(r) for r in rows]
    )


@router.post(
    "/crm/quotations",
    response_model=StandardResponseEnvelope[CustomerQuotationResponseDTO],
    status_code=status.HTTP_201_CREATED,
)
async def create_quotation_endpoint(
    dto: CustomerQuotationCreateDTO,
    ctx: Annotated[TenantContext, Depends(require_permission(Permission.INBOX_REPLY.value))],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[CustomerQuotationResponseDTO]:
    row = await service.create_quotation(db, ctx, dto)
    return StandardResponseEnvelope(data=CustomerQuotationResponseDTO.model_validate(row))


@router.get(
    "/crm/quotations", response_model=StandardResponseEnvelope[list[CustomerQuotationResponseDTO]]
)
async def list_quotations_endpoint(
    ctx: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[list[CustomerQuotationResponseDTO]]:
    rows = await service.list_quotations(db, ctx)
    return StandardResponseEnvelope(
        data=[CustomerQuotationResponseDTO.model_validate(r) for r in rows]
    )


@router.post(
    "/bookings/widgets",
    response_model=StandardResponseEnvelope[BookingWidgetResponseDTO],
    status_code=status.HTTP_201_CREATED,
)
async def create_booking_widget_endpoint(
    dto: BookingWidgetCreateDTO,
    ctx: Annotated[TenantContext, Depends(require_permission(Permission.INBOX_REPLY.value))],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[BookingWidgetResponseDTO]:
    row = await service.create_booking_widget(db, ctx, dto)
    return StandardResponseEnvelope(data=BookingWidgetResponseDTO.model_validate(row))


@router.get(
    "/bookings/widgets", response_model=StandardResponseEnvelope[list[BookingWidgetResponseDTO]]
)
async def list_booking_widgets_endpoint(
    ctx: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[list[BookingWidgetResponseDTO]]:
    rows = await service.list_booking_widgets(db, ctx)
    return StandardResponseEnvelope(data=[BookingWidgetResponseDTO.model_validate(r) for r in rows])


@router.post(
    "/callbacks",
    response_model=StandardResponseEnvelope[CallbackScheduleResponseDTO],
    status_code=status.HTTP_201_CREATED,
)
async def create_callback_endpoint(
    dto: CallbackScheduleCreateDTO,
    ctx: Annotated[TenantContext, Depends(require_permission(Permission.INBOX_REPLY.value))],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[CallbackScheduleResponseDTO]:
    row = await service.create_callback_schedule(db, ctx, dto)
    return StandardResponseEnvelope(data=CallbackScheduleResponseDTO.model_validate(row))


@router.get(
    "/callbacks", response_model=StandardResponseEnvelope[list[CallbackScheduleResponseDTO]]
)
async def list_callbacks_endpoint(
    ctx: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[list[CallbackScheduleResponseDTO]]:
    rows = await service.list_callback_schedules(db, ctx)
    return StandardResponseEnvelope(
        data=[CallbackScheduleResponseDTO.model_validate(r) for r in rows]
    )


@router.post(
    "/billing/tax-rates",
    response_model=StandardResponseEnvelope[TaxRateResponseDTO],
    status_code=status.HTTP_201_CREATED,
)
async def create_tax_rate_endpoint(
    dto: TaxRateCreateDTO,
    ctx: Annotated[TenantContext, Depends(require_permission(Permission.BILLING_MANAGE.value))],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[TaxRateResponseDTO]:
    row = await service.create_tax_rate(db, ctx, dto)
    return StandardResponseEnvelope(data=TaxRateResponseDTO.model_validate(row))


@router.get("/billing/tax-rates", response_model=StandardResponseEnvelope[list[TaxRateResponseDTO]])
async def list_tax_rates_endpoint(
    ctx: Annotated[TenantContext, Depends(get_current_tenant_context)],
    db: Annotated[AsyncSession, Depends(get_db_session)],
) -> StandardResponseEnvelope[list[TaxRateResponseDTO]]:
    rows = await service.list_tax_rates(db, ctx)
    return StandardResponseEnvelope(data=[TaxRateResponseDTO.model_validate(r) for r in rows])


router.include_router(parity_router)
