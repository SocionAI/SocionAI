"""Tenant-authorized Marketing Automation API; static paths precede identifiers."""

import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Header, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.common.pagination import ListQueryParams, get_list_query_params
from app.common.schemas import StandardResponseEnvelope
from app.core.database import get_db_session
from app.core.tenancy import TenantContext, require_permission, require_platform_permission
from app.modules.automation import (
    agent_orchestrator,
    lead_gen_agent,
    service,
    viral_video_pipeline,
)
from app.modules.automation.agent_orchestrator import AgentControlDTO, AgentModeUpdateDTO
from app.modules.automation.lead_gen_agent import (
    ApifyTokenUpdateDTO,
    LeadGenApproveOutreachDTO,
    LeadGenPresetRequestDTO,
    LeadGenRunRequestDTO,
)
from app.modules.automation.models import AutomationRun, AutomationWorkflow
from app.modules.automation.schemas import (
    AsmrYouTubeShortsPresetRequest,
    Graph,
    LandingPageCroPresetRequest,
    Lifecycle,
    LinkedInAutopilotPresetRequest,
    RunControl,
    RunRequest,
    WorkflowCreate,
    WorkflowUpdate,
)
from app.modules.automation.viral_video_pipeline import (
    ViralVideoRunRequestDTO,
    ViralVideoRunResponseDTO,
)
from app.modules.identity.models import User

router = APIRouter(prefix="/automations", tags=["Marketing Automation"])
Session = Annotated[AsyncSession, Depends(get_db_session)]
Viewer = Annotated[TenantContext, Depends(require_permission("automation:view"))]
Manager = Annotated[TenantContext, Depends(require_permission("automation:manage"))]
Executor = Annotated[TenantContext, Depends(require_permission("automation:execute"))]
Key = Annotated[uuid.UUID, Header(alias="Idempotency-Key")]
Params = Annotated[ListQueryParams, Depends(get_list_query_params)]


@router.get("/capabilities")
async def capabilities(ctx: Viewer) -> StandardResponseEnvelope[dict]:
    return StandardResponseEnvelope(data=service.capabilities(ctx))


@router.get("/admin/overview")
async def admin_overview(
    db: Session,
    _: Annotated[User, Depends(require_platform_permission("platform:monitoring_read"))],
) -> StandardResponseEnvelope[dict]:
    return StandardResponseEnvelope(data=await service.admin_overview(db))


@router.get("/dashboard")
async def dashboard(db: Session, ctx: Viewer) -> StandardResponseEnvelope[dict]:
    return StandardResponseEnvelope(data=await service.dashboard(db, ctx))


@router.get("/agent/state")
async def get_agent_state(db: Session, ctx: Viewer) -> StandardResponseEnvelope[dict]:
    return StandardResponseEnvelope(data=await agent_orchestrator.build_agent_state(db, ctx))


@router.post("/agent/mode")
async def update_agent_mode(
    dto: AgentModeUpdateDTO, db: Session, ctx: Manager
) -> StandardResponseEnvelope[dict]:
    return StandardResponseEnvelope(data=await agent_orchestrator.set_agent_mode(db, ctx, dto.mode))


@router.post("/agent/control")
async def control_agent_run(
    dto: AgentControlDTO, db: Session, ctx: Executor
) -> StandardResponseEnvelope[dict]:
    return StandardResponseEnvelope(
        data=await agent_orchestrator.control_agent(db, ctx, dto.action)
    )


@router.post("/validate")
async def validate(graph: Graph, ctx: Manager, key: Key) -> StandardResponseEnvelope[dict]:
    return StandardResponseEnvelope(data={"valid": True})


@router.get("/workflows")
async def list_workflows(
    db: Session, ctx: Viewer, params: Params, status: str | None = Query(None, max_length=24)
) -> StandardResponseEnvelope[list[dict]]:
    rows, meta = await service.list_rows(db, ctx, AutomationWorkflow, params, status=status)
    return StandardResponseEnvelope(data=rows, meta={"pagination": meta})


@router.post("/workflows", status_code=201)
async def create_workflow(
    dto: WorkflowCreate, db: Session, ctx: Manager, key: Key
) -> StandardResponseEnvelope[dict]:
    return StandardResponseEnvelope(data=await service.create_workflow(db, ctx, dto, key))


@router.post("/presets/linkedin-autopilot", status_code=201)
async def create_linkedin_autopilot_preset(
    dto: LinkedInAutopilotPresetRequest, db: Session, ctx: Manager, key: Key
) -> StandardResponseEnvelope[dict]:
    return StandardResponseEnvelope(
        data=await service.create_linkedin_autopilot_preset(db, ctx, dto, key)
    )


@router.post("/presets/landing-page-cro", status_code=201)
async def create_landing_page_cro_preset(
    dto: LandingPageCroPresetRequest, db: Session, ctx: Manager, key: Key
) -> StandardResponseEnvelope[dict]:
    return StandardResponseEnvelope(
        data=await service.create_landing_page_cro_preset(db, ctx, dto, key)
    )


@router.post("/presets/lead-generation-agent", status_code=201)
async def create_lead_generation_agent_preset(
    dto: LeadGenPresetRequestDTO, db: Session, ctx: Manager, key: Key
) -> StandardResponseEnvelope[dict]:
    return StandardResponseEnvelope(
        data=await service.create_lead_generation_agent_preset(db, ctx, dto, key)
    )


@router.post("/presets/asmr-youtube-shorts", status_code=201)
async def create_asmr_youtube_shorts_preset(
    dto: AsmrYouTubeShortsPresetRequest, db: Session, ctx: Manager, key: Key
) -> StandardResponseEnvelope[dict]:
    return StandardResponseEnvelope(
        data=await service.create_asmr_youtube_shorts_preset(db, ctx, dto, key)
    )


@router.post("/lead-gen/run", status_code=201)
async def run_lead_generation_agent(
    dto: LeadGenRunRequestDTO, db: Session, ctx: Executor
) -> StandardResponseEnvelope[dict]:
    return StandardResponseEnvelope(
        data=await lead_gen_agent.run_lead_generation_pipeline(db, tenant_context=ctx, dto=dto)
    )


@router.post("/lead-gen/approve-send")
async def approve_and_send_lead_gen_outreach(
    dto: LeadGenApproveOutreachDTO, db: Session, ctx: Executor
) -> StandardResponseEnvelope[dict]:
    return StandardResponseEnvelope(
        data=await lead_gen_agent.approve_and_send_lead_outreach(
            db, tenant_context=ctx, communication_log_ids=dto.communication_log_ids
        )
    )


@router.get("/lead-gen/apify-status")
async def get_lead_gen_apify_status(db: Session, ctx: Viewer) -> StandardResponseEnvelope[dict]:
    return StandardResponseEnvelope(
        data=await lead_gen_agent.get_apify_token_status(db, ctx.organization.id)
    )


@router.put("/lead-gen/apify-token")
async def update_lead_gen_apify_token(
    dto: ApifyTokenUpdateDTO, db: Session, ctx: Manager
) -> StandardResponseEnvelope[dict]:
    return StandardResponseEnvelope(
        data=await lead_gen_agent.save_apify_token(db, ctx, dto.apify_api_token)
    )


@router.post("/viral-videos/run", status_code=201)
async def run_viral_video_pipeline_endpoint(
    dto: ViralVideoRunRequestDTO,
    db: Session,
    ctx: Executor,
    idempotency_key: str | None = Header(default=None, alias="Idempotency-Key"),
) -> StandardResponseEnvelope[dict]:
    if dto.async_mode:
        from app.modules.automation.tasks import run_viral_video_pipeline_task

        run = await viral_video_pipeline.queue_viral_video_run(
            db, tenant_context=ctx, dto=dto, idempotency_key=idempotency_key
        )
        run_viral_video_pipeline_task.delay(
            str(ctx.organization.id),
            str(ctx.user.id),
            str(run.id),
            dto.model_dump(mode="json"),
        )
        return StandardResponseEnvelope(
            data=ViralVideoRunResponseDTO.model_validate(run).model_dump(mode="json")
        )
    run = await viral_video_pipeline.run_viral_video_pipeline(
        db, tenant_context=ctx, dto=dto, idempotency_key=idempotency_key
    )
    return StandardResponseEnvelope(
        data=ViralVideoRunResponseDTO.model_validate(run).model_dump(mode="json")
    )


@router.get("/viral-videos/runs")
async def list_viral_video_runs_endpoint(
    db: Session,
    ctx: Viewer,
    business_id: uuid.UUID | None = Query(default=None),
    limit: int = Query(default=20, ge=1, le=100),
) -> StandardResponseEnvelope[list[dict]]:
    rows = await viral_video_pipeline.list_viral_video_runs(
        db, ctx, business_id=business_id, limit=limit
    )
    return StandardResponseEnvelope(
        data=[ViralVideoRunResponseDTO.model_validate(r).model_dump(mode="json") for r in rows]
    )


@router.get("/viral-videos/runs/{run_id}")
async def get_viral_video_run_endpoint(
    run_id: uuid.UUID, db: Session, ctx: Viewer
) -> StandardResponseEnvelope[dict]:
    row = await viral_video_pipeline.get_viral_video_run(db, ctx, run_id=run_id)
    return StandardResponseEnvelope(
        data=ViralVideoRunResponseDTO.model_validate(row).model_dump(mode="json")
    )


@router.get("/runs")
async def list_runs(
    db: Session,
    ctx: Viewer,
    params: Params,
    workflow_id: uuid.UUID | None = None,
    status: str | None = Query(None, max_length=24),
) -> StandardResponseEnvelope[list[dict]]:
    rows, meta = await service.list_rows(
        db, ctx, AutomationRun, params, workflow_id=workflow_id, status=status
    )
    return StandardResponseEnvelope(data=rows, meta={"pagination": meta})


@router.get("/runs/{run_id}")
async def get_run(run_id: uuid.UUID, db: Session, ctx: Viewer) -> StandardResponseEnvelope[dict]:
    return StandardResponseEnvelope(data=await service.run_detail(db, ctx, run_id))


@router.post("/runs/{run_id}/control")
async def control_run(
    run_id: uuid.UUID, dto: RunControl, db: Session, ctx: Executor, key: Key
) -> StandardResponseEnvelope[dict]:
    return StandardResponseEnvelope(data=await service.control_run(db, ctx, run_id, dto, key))


@router.get("/workflows/{workflow_id}")
async def get_workflow(
    workflow_id: uuid.UUID, db: Session, ctx: Viewer
) -> StandardResponseEnvelope[dict]:
    return StandardResponseEnvelope(
        data=service.serialize(await service.get_workflow(db, ctx, workflow_id))
    )


@router.put("/workflows/{workflow_id}")
async def update_workflow(
    workflow_id: uuid.UUID, dto: WorkflowUpdate, db: Session, ctx: Manager, key: Key
) -> StandardResponseEnvelope[dict]:
    return StandardResponseEnvelope(
        data=await service.update_workflow(db, ctx, workflow_id, dto, key)
    )


@router.post("/workflows/{workflow_id}/lifecycle")
async def lifecycle(
    workflow_id: uuid.UUID, dto: Lifecycle, db: Session, ctx: Manager, key: Key
) -> StandardResponseEnvelope[dict]:
    return StandardResponseEnvelope(data=await service.lifecycle(db, ctx, workflow_id, dto, key))


@router.post("/workflows/{workflow_id}/runs", status_code=201)
async def create_run(
    workflow_id: uuid.UUID, dto: RunRequest, db: Session, ctx: Executor, key: Key
) -> StandardResponseEnvelope[dict]:
    return StandardResponseEnvelope(
        data=await service.create_run(db, ctx, workflow_id, dto.facts, key)
    )
