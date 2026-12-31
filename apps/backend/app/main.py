"""
FastAPI Application Entry Point & Application Factory.
"""

from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.core.config import get_settings
from app.core.database import assert_application_database_role
from app.core.exceptions import register_exception_handlers
from app.core.logging import configure_logging
from app.core.middleware import (
    CorrelationIdMiddleware,
    RateLimitMiddleware,
    RequestSizeLimitMiddleware,
)
from app.core.redis import close_redis_pool
from app.modules.ai_engine.router import router as ai_engine_router
from app.modules.analytics.router import (
    admin_bi_router,
    analytics_router,
    reports_router,
)
from app.modules.approvals.router import router as approvals_router
from app.modules.automation.router import router as automation_router
from app.modules.billing.router import router as billing_router
from app.modules.branding.router import router as branding_router
from app.modules.branding.service_registry import registry_router as service_registry_router
from app.modules.business.router import router as business_router
from app.modules.business_ops.router import router as business_ops_router
from app.modules.campaigns.router import router as campaigns_router
from app.modules.cms.router import router as cms_router
from app.modules.creative_studio.router import (
    admin_creative_router,
)
from app.modules.creative_studio.router import (
    router as creative_studio_router,
)
from app.modules.crm.router import router as crm_router
from app.modules.ecosystem.router import router as ecosystem_router
from app.modules.engagement.router import router as engagement_router
from app.modules.health.router import router as health_router
from app.modules.identity.approval_router import router as approval_router
from app.modules.identity.router import router as identity_router
from app.modules.inbox.router import router as inbox_router
from app.modules.integrations.gbp.router import router as gbp_router
from app.modules.integrations.google_ads.router import router as google_ads_router
from app.modules.integrations.google_analytics.router import router as google_analytics_router
from app.modules.integrations.linkedin.router import router as linkedin_router
from app.modules.integrations.meta.router import router as meta_router
from app.modules.integrations.pinterest.router import router as pinterest_router
from app.modules.integrations.router import router as integrations_router
from app.modules.integrations.tiktok.router import router as tiktok_router
from app.modules.integrations.whatsapp.router import router as whatsapp_router
from app.modules.integrations.x.router import router as x_router
from app.modules.integrations.youtube.router import router as youtube_router
from app.modules.platform_ops.router import router as platform_ops_router
from app.modules.platform_ops.router import support_router as support_ops_router
from app.modules.publishing.router import router as publishing_router
from app.modules.realtime.router import router as realtime_router
from app.modules.sample_jobs.router import router as sample_jobs_router
from app.modules.seo.router import admin_seo_router, seo_router
from app.modules.telephony.router import router as telephony_router
from app.modules.tenancy.router import router as tenancy_router

settings = get_settings()
logger = configure_logging(settings.LOG_LEVEL, log_format=settings.LOG_FORMAT)


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncGenerator[None, None]:
    """Manages application startup and graceful shutdown lifecycle events."""
    logger.info(
        f"Starting {settings.APP_NAME} [Environment: {settings.ENVIRONMENT}, Debug: {settings.DEBUG}]"
    )
    await assert_application_database_role()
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
            "Architecture: Multi-Tenancy Architecture (Dual Enterprise Internal + Multi-Tenant SaaS + Sandbox Mode)."
        ),
        version="0.1.0",
        docs_url="/docs",
        redoc_url="/redoc",
        openapi_url="/openapi.json",
        lifespan=lifespan,
    )

    # 1. Register Security & Trusted Host Middleware (when restricted)
    if settings.ALLOWED_HOSTS and "*" not in settings.ALLOWED_HOSTS:
        from fastapi.middleware.trustedhost import TrustedHostMiddleware

        app.add_middleware(TrustedHostMiddleware, allowed_hosts=settings.ALLOWED_HOSTS)

    # 2. Register Request Size Limit Defense Middleware (10MB default)
    app.add_middleware(RequestSizeLimitMiddleware, max_bytes=settings.MAX_REQUEST_SIZE_BYTES)

    # 3. Register Redis Rate Limiting Middleware (5 req/min auth, 120 req/min API)
    if settings.RATE_LIMIT_ENABLED:
        app.add_middleware(RateLimitMiddleware)

    # 4. Register Request Correlation ID & Performance Middleware
    app.add_middleware(CorrelationIdMiddleware)

    # 5. Register Global CORS Middleware LAST so it runs OUTERMOST (Starlette LIFO)
    # and attaches Access-Control-Allow-Origin even on 429/4xx/error responses.
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.CORS_ORIGINS,
        allow_credentials=True,
        allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
        allow_headers=[
            "Accept",
            "Authorization",
            "Content-Type",
            "Idempotency-Key",
            "Origin",
            "X-Organization-ID",
            "X-Bootstrap-Token",
            "X-Request-ID",
        ],
    )

    # 6. Register Centralized RFC 7807 Exception Handlers
    register_exception_handlers(app)

    # 6. Mount System Health Probes at Root Level
    app.include_router(health_router)

    # 7. Mount API Version 1 Routers under /api/v1
    app.include_router(health_router, prefix=settings.API_V1_PREFIX)
    app.include_router(identity_router, prefix=settings.API_V1_PREFIX)
    app.include_router(approval_router, prefix=settings.API_V1_PREFIX)
    app.include_router(sample_jobs_router, prefix=settings.API_V1_PREFIX)
    app.include_router(tenancy_router, prefix=settings.API_V1_PREFIX)
    app.include_router(billing_router, prefix=settings.API_V1_PREFIX)
    app.include_router(branding_router, prefix=settings.API_V1_PREFIX)
    app.include_router(service_registry_router, prefix=settings.API_V1_PREFIX)
    app.include_router(business_router, prefix=settings.API_V1_PREFIX)
    app.include_router(business_ops_router, prefix=settings.API_V1_PREFIX)
    app.include_router(integrations_router, prefix=settings.API_V1_PREFIX)
    app.include_router(gbp_router, prefix=settings.API_V1_PREFIX)
    app.include_router(meta_router, prefix=settings.API_V1_PREFIX)
    app.include_router(linkedin_router, prefix=settings.API_V1_PREFIX)
    app.include_router(x_router, prefix=settings.API_V1_PREFIX)
    app.include_router(youtube_router, prefix=settings.API_V1_PREFIX)
    app.include_router(pinterest_router, prefix=settings.API_V1_PREFIX)
    app.include_router(tiktok_router, prefix=settings.API_V1_PREFIX)
    app.include_router(whatsapp_router, prefix=settings.API_V1_PREFIX)
    app.include_router(google_ads_router, prefix=settings.API_V1_PREFIX)
    app.include_router(google_analytics_router, prefix=settings.API_V1_PREFIX)
    app.include_router(ai_engine_router, prefix=settings.API_V1_PREFIX)
    app.include_router(creative_studio_router, prefix=settings.API_V1_PREFIX)
    app.include_router(admin_creative_router, prefix=settings.API_V1_PREFIX)
    app.include_router(publishing_router, prefix=settings.API_V1_PREFIX)
    app.include_router(approvals_router, prefix=settings.API_V1_PREFIX)
    app.include_router(inbox_router, prefix=settings.API_V1_PREFIX)
    app.include_router(campaigns_router, prefix=settings.API_V1_PREFIX)
    app.include_router(cms_router, prefix=settings.API_V1_PREFIX)
    app.include_router(crm_router, prefix=settings.API_V1_PREFIX)
    app.include_router(automation_router, prefix=settings.API_V1_PREFIX)
    app.include_router(analytics_router, prefix=settings.API_V1_PREFIX)
    app.include_router(reports_router, prefix=settings.API_V1_PREFIX)
    app.include_router(admin_bi_router, prefix=settings.API_V1_PREFIX)
    app.include_router(seo_router, prefix=settings.API_V1_PREFIX)
    app.include_router(admin_seo_router, prefix=settings.API_V1_PREFIX)
    app.include_router(telephony_router, prefix=settings.API_V1_PREFIX)
    app.include_router(platform_ops_router, prefix=settings.API_V1_PREFIX)
    app.include_router(support_ops_router, prefix=settings.API_V1_PREFIX)
    app.include_router(engagement_router, prefix=settings.API_V1_PREFIX)
    app.include_router(ecosystem_router, prefix=settings.API_V1_PREFIX)
    app.include_router(realtime_router, prefix=settings.API_V1_PREFIX)

    return app


app = create_application()
