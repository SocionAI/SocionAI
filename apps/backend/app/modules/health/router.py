"""
Health, Liveness, Readiness, and Object Storage Endpoint Routes.
"""

from hmac import compare_digest

from fastapi import APIRouter, Request, Response, status
from fastapi.responses import PlainTextResponse

from app.core.config import get_settings
from app.core.metrics import render_prometheus_metrics
from app.core.storage import check_storage_health
from app.modules.health.schemas import DependencyHealthDTO, HealthResponseDTO, ProbeResponseDTO
from app.modules.health.services import get_live_probe, get_readiness_probe

router = APIRouter(tags=["Health"])


@router.get(
    "/metrics",
    response_class=PlainTextResponse,
    status_code=status.HTTP_200_OK,
    summary="Prometheus Metrics Exposition",
    include_in_schema=False,
)
async def get_metrics(request: Request) -> PlainTextResponse:
    """Exposes bounded-cardinality Prometheus metrics when enabled."""
    settings = get_settings()
    if not settings.METRICS_ENABLED:
        return PlainTextResponse("Metrics disabled\n", status_code=status.HTTP_404_NOT_FOUND)
    if settings.METRICS_TOKEN:
        auth_header = request.headers.get("authorization", "")
        expected = f"Bearer {settings.METRICS_TOKEN}"
        if not compare_digest(auth_header, expected):
            return PlainTextResponse("Unauthorized\n", status_code=status.HTTP_401_UNAUTHORIZED)
    return PlainTextResponse(
        content=render_prometheus_metrics(),
        media_type="text/plain; version=0.0.4; charset=utf-8",
    )


@router.get(
    "/health",
    response_model=HealthResponseDTO,
    status_code=status.HTTP_200_OK,
    summary="Aggregate System Health",
)
async def get_system_health(response: Response) -> HealthResponseDTO:
    """Returns high-level health status across application and dependencies."""
    is_ready, health_dto = await get_readiness_probe()
    if not is_ready:
        response.status_code = status.HTTP_503_SERVICE_UNAVAILABLE
    return health_dto


@router.get(
    "/health/live",
    response_model=ProbeResponseDTO,
    status_code=status.HTTP_200_OK,
    summary="Liveness Probe",
)
async def get_liveness_probe() -> ProbeResponseDTO:
    """Liveness probe for container orchestrators (Kubernetes / ECS)."""
    return await get_live_probe()


@router.get(
    "/health/ready",
    response_model=HealthResponseDTO,
    status_code=status.HTTP_200_OK,
    summary="Readiness Probe",
)
async def get_readiness(response: Response) -> HealthResponseDTO:
    """Readiness probe: validates DB & Redis connectivity before routing traffic."""
    is_ready, health_dto = await get_readiness_probe()
    if not is_ready:
        response.status_code = status.HTTP_503_SERVICE_UNAVAILABLE
    return health_dto


@router.get(
    "/health/storage",
    response_model=DependencyHealthDTO,
    status_code=status.HTTP_200_OK,
    summary="S3 Object Storage Health Probe",
)
async def get_storage_health(response: Response) -> DependencyHealthDTO:
    """Validates connectivity to Silo/MinIO S3-compatible object storage."""
    ok, detail = await check_storage_health()
    if not ok:
        response.status_code = status.HTTP_503_SERVICE_UNAVAILABLE
    return DependencyHealthDTO(
        healthy=ok,
        status="healthy" if ok else "unhealthy",
        details=detail,
    )
