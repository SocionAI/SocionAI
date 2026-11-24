"""
FastAPI Application Entry Point & Application Factory.
"""

from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.core.config import get_settings
from app.core.exceptions import register_exception_handlers
from app.core.logging import configure_logging
from app.core.middleware import CorrelationIdMiddleware
from app.core.redis import close_redis_pool
from app.modules.health.router import router as health_router
from app.modules.sample_jobs.router import router as sample_jobs_router

settings = get_settings()
logger = configure_logging(settings.LOG_LEVEL)


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncGenerator[None, None]:
    """Manages application startup and graceful shutdown lifecycle events."""
    logger.info(
        f"Starting {settings.APP_NAME} [Environment: {settings.ENVIRONMENT}, Debug: {settings.DEBUG}]"
    )
    yield
    logger.info(f"Shutting down {settings.APP_NAME}...")
    await close_redis_pool()
    logger.info("Application shutdown complete.")


def create_application() -> FastAPI:
    """Builds and configures the FastAPI application instance."""
    app = FastAPI(
        title=settings.APP_NAME,
        description=(
            "Enterprise AI Business Growth & Marketing Automation Platform API Gateway. "
            "Architecture: Option C (Dual Enterprise Internal + Multi-Tenant SaaS + Sandbox Mode)."
        ),
        version="0.1.0",
        docs_url="/docs",
        redoc_url="/redoc",
        openapi_url="/openapi.json",
        lifespan=lifespan,
    )

    # 1. Register Global CORS Middleware
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.CORS_ORIGINS,
        allow_credentials=True,
        allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
        allow_headers=["*"],
    )

    # 2. Register Request Correlation ID & Performance Middleware
    app.add_middleware(CorrelationIdMiddleware)

    # 3. Register Centralized RFC 7807 Exception Handlers
    register_exception_handlers(app)

    # 4. Mount System Health Probes at Root Level
    app.include_router(health_router)

    # 5. Mount API Version 1 Routers under /api/v1
    app.include_router(health_router, prefix=settings.API_V1_PREFIX)
    app.include_router(sample_jobs_router, prefix=settings.API_V1_PREFIX)

    return app


app = create_application()
