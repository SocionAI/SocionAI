"""Tenant-authorized Marketing Automation API; static paths precede identifiers."""

import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Header, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.common.pagination import ListQueryParams, get_list_query_params
from app.common.schemas import StandardResponseEnvelope
from app.core.database import get_db_session
from app.core.tenancy import TenantContext, require_permission, require_platform_permission
from app.modules.automation import agent_orchestrator, service
from app.modules.automation.agent_orchestrator import AgentControlDTO, AgentModeUpdateDTO
from app.modules.automation.models import AutomationRun, AutomationWorkflow
from app.modules.automation.schemas import (
    Graph,
    Lifecycle,
    RunControl,
    RunRequest,
    WorkflowCreate,
    WorkflowUpdate,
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
    return StandardResponseEnvelope(
        data=await agent_orchestrator.set_agent_mode(db, ctx, dto.mode)
    )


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
