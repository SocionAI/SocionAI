"""Tenant-authorized Marketing Automation API; static paths precede identifiers."""

import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Header, Query
from pydantic import BaseModel, Field
from sqlalchemy.ext.asyncio import AsyncSession

from app.common.pagination import ListQueryParams, get_list_query_params
from app.common.schemas import StandardResponseEnvelope
from app.core.database import get_db_session
from app.core.tenancy import TenantContext, require_permission, require_platform_permission
from app.modules.automation import (
    agent_orchestrator,
    lead_gen_agent,
    process_improvement,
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
    ProcessImprovementPresetRequest,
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


@router.post("/presets/process-improvement", status_code=201)
async def create_process_improvement_preset(
    dto: ProcessImprovementPresetRequest, db: Session, ctx: Manager, key: Key
) -> StandardResponseEnvelope[dict]:
    return StandardResponseEnvelope(
        data=await service.create_process_improvement_preset(db, ctx, dto, key)
    )


class SopStepInputDTO(BaseModel):
    step_order: int = Field(default=1, ge=1, le=500)
    title: str = Field(min_length=2, max_length=200)
    description: str = Field(default="", max_length=4000)


class SopProcedureCreateDTO(BaseModel):
    business_id: uuid.UUID
    name: str = Field(min_length=2, max_length=200)
    description: str = Field(default="", max_length=4000)
    category: str = Field(default="Operations", max_length=80)
    steps: list[SopStepInputDTO] = Field(default_factory=list)


class SopFeedbackCreateDTO(BaseModel):
    business_id: uuid.UUID
    procedure_id: uuid.UUID
    step_id: uuid.UUID | None = None
    feedback_text: str = Field(min_length=3, max_length=4000)
    employee_name: str | None = Field(default=None, max_length=120)


class SopSuggestionReviewDTO(BaseModel):
    decision: str = Field(pattern="^(APPROVED|REJECTED)$")
    apply_immediately: bool = True


class SopBaserowConnectDTO(BaseModel):
    business_id: uuid.UUID
    base_url: str = Field(default="https://api.baserow.io", min_length=8, max_length=500)
    api_token: str = Field(min_length=4, max_length=500)
    procedures_table_id: str | None = Field(default=None, max_length=64)
    steps_table_id: str | None = Field(default=None, max_length=64)
    tasks_table_id: str | None = Field(default=None, max_length=64)
    suggestions_table_id: str | None = Field(default=None, max_length=64)
    is_enabled: bool = True


@router.get("/sop/procedures")
async def list_sop_procedures(
    db: Session, ctx: Viewer, business_id: uuid.UUID = Query(...)
) -> StandardResponseEnvelope[list[dict]]:
    return StandardResponseEnvelope(
        data=await process_improvement.list_procedures(db, ctx, business_id)
    )


@router.post("/sop/procedures", status_code=201)
async def create_sop_procedure(
    dto: SopProcedureCreateDTO, db: Session, ctx: Manager
) -> StandardResponseEnvelope[dict]:
    data = await process_improvement.create_procedure(
        db,
        ctx,
        business_id=dto.business_id,
        name=dto.name,
        description=dto.description,
        category=dto.category,
        steps=[s.model_dump() for s in dto.steps],
    )
    await db.commit()
    return StandardResponseEnvelope(data=data)


@router.get("/sop/feedback")
async def list_sop_feedback(
    db: Session,
    ctx: Viewer,
    business_id: uuid.UUID = Query(...),
    processed: bool | None = Query(default=None),
) -> StandardResponseEnvelope[list[dict]]:
    return StandardResponseEnvelope(
        data=await process_improvement.list_feedback(db, ctx, business_id, processed=processed)
    )


@router.post("/sop/feedback", status_code=201)
async def submit_sop_feedback(
    dto: SopFeedbackCreateDTO, db: Session, ctx: Executor
) -> StandardResponseEnvelope[dict]:
    data = await process_improvement.submit_feedback(
        db,
        ctx,
        business_id=dto.business_id,
        procedure_id=dto.procedure_id,
        step_id=dto.step_id,
        feedback_text=dto.feedback_text,
        employee_name=dto.employee_name,
    )
    await db.commit()
    return StandardResponseEnvelope(data=data)


@router.get("/sop/suggestions")
async def list_sop_suggestions(
    db: Session,
    ctx: Viewer,
    business_id: uuid.UUID = Query(...),
    status: str | None = Query(default=None, max_length=24),
) -> StandardResponseEnvelope[list[dict]]:
    return StandardResponseEnvelope(
        data=await process_improvement.list_suggestions(db, ctx, business_id, status=status)
    )


@router.post("/sop/suggestions/{suggestion_id}/review")
async def review_sop_suggestion(
    suggestion_id: uuid.UUID, dto: SopSuggestionReviewDTO, db: Session, ctx: Manager
) -> StandardResponseEnvelope[dict]:
    data = await process_improvement.review_suggestion(
        db,
        ctx,
        suggestion_id=suggestion_id,
        decision=dto.decision,
        apply_immediately=dto.apply_immediately,
    )
    await db.commit()
    return StandardResponseEnvelope(data=data)


@router.get("/sop/baserow")
async def get_sop_baserow(
    db: Session, ctx: Viewer, business_id: uuid.UUID = Query(...)
) -> StandardResponseEnvelope[dict | None]:
    return StandardResponseEnvelope(
        data=await process_improvement.get_baserow_connection_status(db, ctx, business_id)
    )


@router.put("/sop/baserow")
async def upsert_sop_baserow(
    dto: SopBaserowConnectDTO, db: Session, ctx: Manager
) -> StandardResponseEnvelope[dict]:
    data = await process_improvement.upsert_baserow_connection(
        db,
        ctx,
        business_id=dto.business_id,
        base_url=dto.base_url,
        api_token=dto.api_token,
        procedures_table_id=dto.procedures_table_id,
        steps_table_id=dto.steps_table_id,
        tasks_table_id=dto.tasks_table_id,
        suggestions_table_id=dto.suggestions_table_id,
        is_enabled=dto.is_enabled,
    )
    await db.commit()
    return StandardResponseEnvelope(data=data)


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
