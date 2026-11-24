"""
Health & Readiness Evaluation Services.
"""

from datetime import datetime, timezone

from app.core.config import get_settings
from app.core.database import check_database_health
from app.core.redis import check_redis_health
from app.modules.health.schemas import DependencyHealthDTO, HealthResponseDTO, ProbeResponseDTO

settings = get_settings()


async def get_live_probe() -> ProbeResponseDTO:
    """Liveness probe: verifies process is alive and accepting traffic."""
    return ProbeResponseDTO(status="live")


async def get_readiness_probe() -> tuple[bool, HealthResponseDTO]:
    """Readiness probe: validates dependencies (PostgreSQL 16 & Redis 7.2)."""
    db_ok, db_msg = await check_database_health()
    redis_ok, redis_msg = await check_redis_health()

    overall_ready = db_ok and redis_ok

    dependencies = {
        "database": DependencyHealthDTO(
            healthy=db_ok,
            status="healthy" if db_ok else "unhealthy",
            details=db_msg,
        ),
        "redis": DependencyHealthDTO(
            healthy=redis_ok,
            status="healthy" if redis_ok else "unhealthy",
            details=redis_msg,
        ),
    }

    payload = HealthResponseDTO(
        status="ready" if overall_ready else "not_ready",
        environment=settings.ENVIRONMENT,
        version="0.1.0",
        timestamp=datetime.now(timezone.utc).isoformat(),
        dependencies=dependencies,
    )
    return overall_ready, payload
