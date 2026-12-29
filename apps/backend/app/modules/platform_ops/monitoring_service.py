"""
Monitoring, APM, Centralized Logging, Background Job Ops, Integration Health,
Infrastructure Telemetry & Usage Governance for Prompt 38.
"""

from __future__ import annotations

import csv
import io
import os
import shutil
import time
import uuid
from datetime import datetime, timedelta, timezone
from typing import Any

import httpx
from sqlalchemy import desc, func, select, text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.celery_app import celery_app
from app.core.config import get_settings
from app.core.database import check_database_health
from app.core.exceptions import ResourceNotFoundException, ValidationException
from app.core.logging import get_logger
from app.core.redis import check_redis_health, get_redis_client
from app.core.storage import check_storage_health
from app.modules.ai_engine import service as ai_service
from app.modules.billing import services as billing_service
from app.modules.campaigns.models import Campaign, CampaignStatus
from app.modules.identity.models import EmailDeliveryLog, User
from app.modules.integrations import services as integrations_service
from app.modules.platform_ops.models import (
    IncidentStatus,
    LogSeverity,
    PlatformApmMetric,
    PlatformBackupRecord,
    PlatformDeployment,
    PlatformIncident,
    PlatformJobExecution,
    PlatformOperationalConfig,
    PlatformOperationalLog,
    PlatformOpsAuditLog,
    PlatformSecurityEvent,
    PlatformServiceHealthHistory,
    PlatformSupportTicket,
    ServiceHealthStatus,
    SupportTicketStatus,
)
from app.modules.platform_ops.telemetry_collector import (
    compute_error_group_key,
    get_apm_samples,
    get_job_events,
    get_log_entries,
    record_apm_sample,
    redact_sensitive_dict,
    redact_sensitive_text,
)
from app.modules.publishing import service as publishing_service
from app.modules.tenancy import services as tenancy_service

logger = get_logger("socionai.platform_ops.monitoring")

# Minimum interval guard to avoid excessive active HTTP health-check traffic
_LAST_SERVICE_PROBE_AT: float = 0.0
_CACHED_SERVICE_PROBES: list[dict[str, Any]] = []

_ALLOWED_RETRY_TASKS = frozenset(
    {
        "app.modules.sample_jobs.tasks.execute_sample_job",
        "app.modules.publishing.tasks.run_publishing_scheduler_sweep_task",
        "app.modules.inbox.tasks.run_inbox_sla_sweep_task",
        "app.modules.campaigns.tasks.run_campaigns_lifecycle_sweep_task",
        "app.modules.automation.tasks.run_automation_sweep_task",
    }
)


async def _get_probe_interval_seconds(db: AsyncSession, env_key: str) -> int:
    row = (
        await db.execute(
            select(PlatformOperationalConfig).where(
                PlatformOperationalConfig.config_key == "monitoring.health_check_interval_seconds",
                PlatformOperationalConfig.environment_key == env_key,
            )
        )
    ).scalar_one_or_none()
    if row and isinstance(row.value_json, dict):
        val = row.value_json.get("seconds")
        if isinstance(val, int) and 5 <= val <= 3600:
            return val
    return 30


async def _probe_http_endpoint(url: str, timeout: float = 2.0) -> tuple[bool, float | None, str]:
    t0 = time.monotonic()
    try:
        async with httpx.AsyncClient(timeout=timeout, follow_redirects=False) as client:
            resp = await client.get(url)
            ms = round((time.monotonic() - t0) * 1000, 2)
            if resp.status_code < 400:
                return True, ms, f"HTTP {resp.status_code}"
            return False, ms, f"HTTP {resp.status_code}"
    except Exception as exc:
        return False, None, redact_sensitive_text(f"Unreachable: {type(exc).__name__}")


async def discover_and_check_services(
    db: AsyncSession,
    *,
    force_refresh: bool = False,
    persist_history: bool = True,
) -> dict[str, Any]:
    """Discovers actual repository services and runs rate-guarded health probes."""
    global _LAST_SERVICE_PROBE_AT, _CACHED_SERVICE_PROBES
    settings = get_settings()
    env_key = settings.normalized_env_tier
    interval_sec = await _get_probe_interval_seconds(db, env_key)
    now_mono = time.monotonic()
    now_dt = datetime.now(timezone.utc)

    if (
        not force_refresh
        and _CACHED_SERVICE_PROBES
        and (now_mono - _LAST_SERVICE_PROBE_AT) < interval_sec
    ):
        return {
            "environment_key": env_key,
            "probe_interval_seconds": interval_sec,
            "cached": True,
            "services": _CACHED_SERVICE_PROBES,
        }

    # Compute error rate from recent APM buffer
    apm_samples = get_apm_samples()
    backend_total = sum(1 for s in apm_samples if s["service_key"] == "backend-api")
    backend_err = sum(
        1
        for s in apm_samples
        if s["service_key"] == "backend-api" and (s.get("status_code") or 200) >= 500
    )
    backend_err_rate = round((backend_err / backend_total) * 100, 2) if backend_total else 0.0

    # 1. Backend API (in-process)
    probes: list[dict[str, Any]] = [
        {
            "service_key": "backend-api",
            "service_name": "FastAPI Backend API",
            "environment_key": env_key,
            "status": ServiceHealthStatus.HEALTHY.value,
            "available": True,
            "response_time_ms": 1.0,
            "error_rate_pct": backend_err_rate,
            "restart_count": None,
            "cpu_pct": None,
            "memory_mb": None,
            "queue_depth": None,
            "details": "In-process ASGI gateway active",
            "checked_at": now_dt,
        }
    ]

    # 2. PostgreSQL
    t0 = time.monotonic()
    db_ok, db_msg = await check_database_health()
    db_ms = round((time.monotonic() - t0) * 1000, 2)
    probes.append(
        {
            "service_key": "postgresql",
            "service_name": "PostgreSQL 16 + pgvector",
            "environment_key": env_key,
            "status": ServiceHealthStatus.HEALTHY.value
            if db_ok
            else ServiceHealthStatus.UNHEALTHY.value,
            "available": db_ok,
            "response_time_ms": db_ms,
            "error_rate_pct": None,
            "restart_count": None,
            "cpu_pct": None,
            "memory_mb": None,
            "queue_depth": None,
            "details": db_msg,
            "checked_at": now_dt,
        }
    )

    # 3. Redis + Queue depths
    t0 = time.monotonic()
    redis_ok, redis_msg = await check_redis_health()
    redis_ms = round((time.monotonic() - t0) * 1000, 2)
    total_q = 0
    if redis_ok:
        try:
            rc = get_redis_client()
            for q in ("default", "publishing", "ai_gen", "sync"):
                total_q += int(await rc.llen(q))
        except Exception:
            pass
    probes.append(
        {
            "service_key": "redis",
            "service_name": "Redis 7.2 Broker & Cache",
            "environment_key": env_key,
            "status": ServiceHealthStatus.HEALTHY.value
            if redis_ok
            else ServiceHealthStatus.UNHEALTHY.value,
            "available": redis_ok,
            "response_time_ms": redis_ms,
            "error_rate_pct": None,
            "restart_count": None,
            "cpu_pct": None,
            "memory_mb": None,
            "queue_depth": total_q if redis_ok else None,
            "details": redis_msg,
            "checked_at": now_dt,
        }
    )

    # 4. Object Storage (Silo / MinIO)
    t0 = time.monotonic()
    s3_ok, s3_msg = await check_storage_health()
    s3_ms = round((time.monotonic() - t0) * 1000, 2)
    probes.append(
        {
            "service_key": "object-storage",
            "service_name": "Silo / MinIO Object Storage",
            "environment_key": env_key,
            "status": ServiceHealthStatus.HEALTHY.value
            if s3_ok
            else ServiceHealthStatus.UNAVAILABLE.value,
            "available": s3_ok,
            "response_time_ms": s3_ms if s3_ok else None,
            "error_rate_pct": None,
            "restart_count": None,
            "cpu_pct": None,
            "memory_mb": None,
            "queue_depth": None,
            "details": s3_msg,
            "checked_at": now_dt,
        }
    )

    # 5. Web Admin & Web Customer (non-blocking short probe only if localhost/http configured)
    for key, label, url in (
        ("web-admin", "Admin Control Center (Next.js)", settings.NEXT_PUBLIC_ADMIN_URL),
        ("web-customer", "Customer & Agency Portal (Next.js)", settings.NEXT_PUBLIC_CUSTOMER_URL),
    ):
        if settings.ENVIRONMENT == "testing":
            ok, ms, detail = False, None, "External frontend probe skipped in unit test mode"
        else:
            ok, ms, detail = await _probe_http_endpoint(url, timeout=1.0)
        probes.append(
            {
                "service_key": key,
                "service_name": label,
                "environment_key": env_key,
                "status": ServiceHealthStatus.HEALTHY.value
                if ok
                else ServiceHealthStatus.UNAVAILABLE.value,
                "available": ok,
                "response_time_ms": ms,
                "error_rate_pct": None,
                "restart_count": None,
                "cpu_pct": None,
                "memory_mb": None,
                "queue_depth": None,
                "details": detail,
                "checked_at": now_dt,
            }
        )

    # 6. Celery Worker & Beat Scheduler (derived honestly from Redis/Beat lease/recent events)
    recent_jobs = get_job_events()
    beat_active = False
    if redis_ok:
        try:
            rc = get_redis_client()
            beat_active = bool(await rc.get("celery:beat:leader"))
        except Exception:
            beat_active = False
    worker_status = (
        ServiceHealthStatus.HEALTHY.value
        if (redis_ok and recent_jobs)
        else (
            ServiceHealthStatus.DEGRADED.value
            if redis_ok
            else ServiceHealthStatus.UNAVAILABLE.value
        )
    )
    probes.append(
        {
            "service_key": "celery-worker",
            "service_name": "Celery Distributed Workers",
            "environment_key": env_key,
            "status": worker_status,
            "available": redis_ok,
            "response_time_ms": None,
            "error_rate_pct": None,
            "restart_count": None,
            "cpu_pct": None,
            "memory_mb": None,
            "queue_depth": total_q if redis_ok else None,
            "details": (
                f"Broker reachable; {len(recent_jobs)} recent tracked tasks"
                if redis_ok
                else "Broker unavailable"
            ),
            "checked_at": now_dt,
        }
    )
    probes.append(
        {
            "service_key": "celery-beat",
            "service_name": "Celery Beat Scheduler",
            "environment_key": env_key,
            "status": ServiceHealthStatus.HEALTHY.value
            if beat_active
            else ServiceHealthStatus.UNAVAILABLE.value,
            "available": beat_active,
            "response_time_ms": None,
            "error_rate_pct": None,
            "restart_count": None,
            "cpu_pct": None,
            "memory_mb": None,
            "queue_depth": None,
            "details": "Active Redlock leader lease verified"
            if beat_active
            else "No active Beat leader lease detected in Redis",
            "checked_at": now_dt,
        }
    )

    # 7. Email Service
    email_ok = settings.EMAIL_PROVIDER in ("local_capture", "sandbox_noop")
    if settings.EMAIL_PROVIDER == "local_capture" and settings.ENVIRONMENT != "testing":
        if settings.MAILPIT_WEB_URL:
            email_ok, e_ms, e_detail = await _probe_http_endpoint(
                f"{settings.MAILPIT_WEB_URL.rstrip('/')}/livez", timeout=1.0
            )
        else:
            e_ms, e_detail = None, "MAILPIT_WEB_URL not configured"
    else:
        e_ms = None
        e_detail = f"Provider mode: {settings.EMAIL_PROVIDER}"
    probes.append(
        {
            "service_key": "email-service",
            "service_name": "Unified Email & OTP Transport",
            "environment_key": env_key,
            "status": ServiceHealthStatus.HEALTHY.value
            if email_ok
            else ServiceHealthStatus.UNAVAILABLE.value,
            "available": email_ok,
            "response_time_ms": e_ms,
            "error_rate_pct": None,
            "restart_count": None,
            "cpu_pct": None,
            "memory_mb": None,
            "queue_depth": None,
            "details": e_detail,
            "checked_at": now_dt,
        }
    )

    # 8. NGINX & Mobile Backend (honestly flagged when not deployed/configured in topology)
    probes.append(
        {
            "service_key": "nginx",
            "service_name": "NGINX Reverse Proxy",
            "environment_key": env_key,
            "status": ServiceHealthStatus.UNAVAILABLE.value,
            "available": False,
            "response_time_ms": None,
            "error_rate_pct": None,
            "restart_count": None,
            "cpu_pct": None,
            "memory_mb": None,
            "queue_depth": None,
            "details": "Not configured in local repository Compose topology",
            "checked_at": now_dt,
        }
    )

    if persist_history and db_ok:
        for item in probes:
            db.add(
                PlatformServiceHealthHistory(
                    id=uuid.uuid4(),
                    environment_key=env_key,
                    service_key=item["service_key"],
                    service_name=item["service_name"],
                    status=item["status"],
                    response_time_ms=item["response_time_ms"],
                    error_rate_pct=item["error_rate_pct"],
                    details_json={"details": item["details"], "available": item["available"]},
                    checked_at=now_dt,
                )
            )
        await db.flush()

    _LAST_SERVICE_PROBE_AT = now_mono
    _CACHED_SERVICE_PROBES = probes
    return {
        "environment_key": env_key,
        "probe_interval_seconds": interval_sec,
        "cached": False,
        "services": probes,
    }


async def get_service_health_history(
    db: AsyncSession,
    *,
    service_key: str | None = None,
    environment_key: str | None = None,
    limit: int = 100,
) -> list[PlatformServiceHealthHistory]:
    stmt = (
        select(PlatformServiceHealthHistory)
        .order_by(desc(PlatformServiceHealthHistory.checked_at))
        .limit(limit)
    )
    if service_key:
        stmt = stmt.where(PlatformServiceHealthHistory.service_key == service_key)
    if environment_key:
        stmt = stmt.where(PlatformServiceHealthHistory.environment_key == environment_key.upper())
    return list((await db.execute(stmt)).scalars().all())


async def get_enterprise_control_center_overview(db: AsyncSession) -> dict[str, Any]:
    """Consolidates Platform Overview, Live Service Health & Operational Activity."""
    settings = get_settings()
    env_key = settings.normalized_env_tier

    # Reuse existing overview aggregations
    from app.modules.platform_ops.service import get_admin_platform_overview

    base = await get_admin_platform_overview(db)
    services_snapshot = await discover_and_check_services(db, persist_history=False)

    # Count active campaigns across orgs (RLS-safe)
    active_campaigns = 0
    orgs = await tenancy_service.list_all_organizations(db)
    open_tickets = 0
    for org in orgs:
        await db.execute(
            text("SELECT set_config('app.current_organization_id', :org_id, true);"),
            {"org_id": str(org.id)},
        )
        active_campaigns += int(
            (
                await db.execute(
                    select(func.count(Campaign.id)).where(
                        Campaign.organization_id == org.id,
                        Campaign.status == CampaignStatus.ACTIVE.value,
                        Campaign.is_deleted.is_(False),
                    )
                )
            ).scalar()
            or 0
        )
        open_tickets += int(
            (
                await db.execute(
                    select(func.count(PlatformSupportTicket.id)).where(
                        PlatformSupportTicket.organization_id == org.id,
                        PlatformSupportTicket.is_deleted.is_(False),
                        PlatformSupportTicket.status.notin_(
                            [SupportTicketStatus.RESOLVED.value, SupportTicketStatus.CLOSED.value]
                        ),
                    )
                )
            ).scalar()
            or 0
        )

    open_incidents = int(
        (
            await db.execute(
                select(func.count(PlatformIncident.id)).where(
                    PlatformIncident.is_deleted.is_(False),
                    PlatformIncident.status.notin_(
                        [IncidentStatus.RESOLVED.value, IncidentStatus.CLOSED.value]
                    ),
                )
            )
        ).scalar()
        or 0
    )
    security_alerts = int(
        (
            await db.execute(
                select(func.count(PlatformSecurityEvent.id)).where(
                    PlatformSecurityEvent.severity.in_(["HIGH", "CRITICAL"])
                )
            )
        ).scalar()
        or 0
    )
    recent_deployments = list(
        (
            await db.execute(
                select(PlatformDeployment).order_by(desc(PlatformDeployment.created_at)).limit(5)
            )
        )
        .scalars()
        .all()
    )
    latest_backup = (
        await db.execute(
            select(PlatformBackupRecord).order_by(desc(PlatformBackupRecord.created_at)).limit(1)
        )
    ).scalar_one_or_none()
    failed_jobs = int(
        (
            await db.execute(
                select(func.count(PlatformJobExecution.id)).where(
                    PlatformJobExecution.status == "FAILED"
                )
            )
        ).scalar()
        or 0
    ) + sum(1 for j in get_job_events() if j["status"] == "FAILED")

    recent_errors = sum(
        1 for entry in get_log_entries() if entry["severity"] in ("ERROR", "CRITICAL")
    )

    return {
        **base,
        "platform_overview": {
            "total_organizations": base["tenancy"]["total_organizations"],
            "active_organizations": base["tenancy"]["active_organizations"],
            "registered_agencies": base["tenancy"]["agency_organizations"],
            "active_users": base["users"]["active_users"],
            "active_subscriptions": base["billing"]["subscriptions_active"],
            "connected_social_accounts": base["integrations"]["connected_connections"],
            "active_campaigns": active_campaigns,
            "active_integrations": base["integrations"]["total_providers"],
            "ai_usage_tokens": base["ai_totals"]["total_tokens"],
            "storage_consumption": {
                "available": False,
                "bytes": None,
                "reason": "S3 bucket size aggregation not exposed by local Silo/MinIO health probe",
            },
        },
        "system_health": services_snapshot["services"],
        "operational_activity": {
            "environment_key": env_key,
            "recent_deployments": [
                {
                    "id": str(d.id),
                    "environment_key": d.environment_key,
                    "status": d.status,
                    "commit_sha": d.commit_sha,
                    "started_at": d.started_at.isoformat(),
                }
                for d in recent_deployments
            ],
            "failed_background_jobs": failed_jobs,
            "failed_integrations": base["integrations"]["attention_connections"]
            + base["integrations"]["failed_webhook_events"],
            "security_alerts": security_alerts,
            "open_incidents": open_incidents,
            "open_support_tickets": open_tickets,
            "latest_backup": {
                "id": str(latest_backup.id),
                "status": latest_backup.status,
                "environment_key": latest_backup.environment_key,
                "created_at": latest_backup.created_at.isoformat(),
            }
            if latest_backup
            else None,
            "system_errors_in_buffer": recent_errors,
        },
    }


async def get_infrastructure_metrics(db: AsyncSession) -> dict[str, Any]:
    """Collects honest real-time infrastructure & resource metrics, flagging unavailable items."""
    settings = get_settings()
    env_key = settings.normalized_env_tier

    # Disk usage via stdlib shutil
    disk_metric: dict[str, Any]
    try:
        du = shutil.disk_usage(os.getcwd())
        disk_metric = {
            "available": True,
            "total_gb": round(du.total / (1024**3), 2),
            "used_gb": round(du.used / (1024**3), 2),
            "free_gb": round(du.free / (1024**3), 2),
            "used_pct": round((du.used / du.total) * 100, 2) if du.total else 0.0,
        }
    except Exception as exc:
        disk_metric = {"available": False, "reason": str(exc)}

    # PostgreSQL connections & size
    db_metrics: dict[str, Any] = {"available": False, "reason": "Not queried"}
    try:
        row = (
            await db.execute(
                text(
                    "SELECT count(*) AS conns, pg_database_size(current_database()) AS db_bytes "
                    "FROM pg_stat_activity WHERE datname = current_database()"
                )
            )
        ).first()
        if row is not None:
            db_metrics = {
                "available": True,
                "active_connections": int(row[0] or 0),
                "database_size_mb": round(float(row[1] or 0) / (1024 * 1024), 2),
            }
    except Exception:
        db_metrics = {
            "available": False,
            "reason": "PostgreSQL stats unavailable in current database dialect or permissions",
        }

    # Redis memory & queue depths
    redis_metrics: dict[str, Any] = {"available": False, "reason": "Redis unreachable"}
    queue_depths: dict[str, int] = {"default": 0, "publishing": 0, "ai_gen": 0, "sync": 0}
    try:
        rc = get_redis_client()
        if await rc.ping():
            info = await rc.info("memory")
            for q in queue_depths:
                queue_depths[q] = int(await rc.llen(q))
            redis_metrics = {
                "available": True,
                "used_memory_mb": round(float(info.get("used_memory", 0)) / (1024 * 1024), 2),
                "used_memory_human": info.get("used_memory_human"),
                "queue_depths": queue_depths,
            }
    except Exception:
        redis_metrics = {"available": False, "reason": "Redis INFO unavailable"}

    return {
        "environment_key": env_key,
        "collected_at": datetime.now(timezone.utc).isoformat(),
        "cpu": {
            "available": False,
            "reason": "Host-level CPU sampling requires OS agent/container metrics outside API process",
        },
        "memory": {
            "available": False,
            "reason": "Host-level RAM sampling requires OS agent/container metrics outside API process",
        },
        "disk": disk_metric,
        "database": db_metrics,
        "redis": redis_metrics,
        "worker_utilization": {
            "available": False,
            "reason": "Celery worker utilization requires Flower or remote inspect broadcast",
            "tracked_recent_jobs": len(get_job_events()),
        },
    }


async def query_apm_metrics(
    db: AsyncSession,
    *,
    environment_key: str | None = None,
    application: str | None = None,
    service_key: str | None = None,
    endpoint: str | None = None,
    error_category: str | None = None,
    minutes: int = 60,
) -> dict[str, Any]:
    """Aggregates real APM metrics from bounded in-process samples + persisted frontend/DB rows."""
    cutoff = datetime.now(timezone.utc) - timedelta(minutes=minutes)
    samples = [
        s
        for s in get_apm_samples()
        if s["recorded_at"] >= cutoff
        and (not environment_key or s["environment_key"] == environment_key.upper())
        and (not application or s["application"] == application)
        and (not service_key or s["service_key"] == service_key)
        and (not endpoint or endpoint.lower() in s["endpoint"].lower())
        and (not error_category or s.get("error_category") == error_category)
    ]

    db_stmt = (
        select(PlatformApmMetric)
        .where(PlatformApmMetric.recorded_at >= cutoff)
        .order_by(desc(PlatformApmMetric.recorded_at))
        .limit(500)
    )
    if environment_key:
        db_stmt = db_stmt.where(PlatformApmMetric.environment_key == environment_key.upper())
    if application:
        db_stmt = db_stmt.where(PlatformApmMetric.application == application)
    if service_key:
        db_stmt = db_stmt.where(PlatformApmMetric.service_key == service_key)
    if endpoint:
        db_stmt = db_stmt.where(PlatformApmMetric.endpoint.ilike(f"%{endpoint}%"))
    if error_category:
        db_stmt = db_stmt.where(PlatformApmMetric.error_category == error_category)
    db_rows = list((await db.execute(db_stmt)).scalars().all())
    for r in db_rows:
        samples.append(
            {
                "environment_key": r.environment_key,
                "application": r.application,
                "service_key": r.service_key,
                "endpoint": r.endpoint,
                "http_method": r.http_method,
                "status_code": r.status_code,
                "error_category": r.error_category,
                "duration_ms": r.duration_ms,
                "recorded_at": r.recorded_at,
                "metadata_json": r.metadata_json,
            }
        )

    total = len(samples)
    errors = sum(
        1 for s in samples if s.get("error_category") or (s.get("status_code") or 200) >= 500
    )
    avg_ms = round(sum(float(s["duration_ms"]) for s in samples) / total, 2) if total else 0.0
    durations = sorted(float(s["duration_ms"]) for s in samples)
    p95_ms = durations[int(0.95 * (total - 1))] if total else 0.0

    by_endpoint: dict[str, dict[str, Any]] = {}
    for s in samples:
        ep = s["endpoint"]
        b = by_endpoint.setdefault(
            ep, {"endpoint": ep, "count": 0, "errors": 0, "total_ms": 0.0, "max_ms": 0.0}
        )
        b["count"] += 1
        d = float(s["duration_ms"])
        b["total_ms"] += d
        b["max_ms"] = max(b["max_ms"], d)
        if s.get("error_category") or (s.get("status_code") or 200) >= 500:
            b["errors"] += 1

    slow_endpoints = sorted(
        [
            {
                "endpoint": v["endpoint"],
                "requests": v["count"],
                "errors": v["errors"],
                "avg_ms": round(v["total_ms"] / v["count"], 2),
                "max_ms": round(v["max_ms"], 2),
            }
            for v in by_endpoint.values()
        ],
        key=lambda x: x["avg_ms"],
        reverse=True,
    )[:15]

    return {
        "window_minutes": minutes,
        "request_volume": total,
        "error_count": errors,
        "error_rate_pct": round((errors / total) * 100, 2) if total else 0.0,
        "avg_latency_ms": avg_ms,
        "p95_latency_ms": round(p95_ms, 2),
        "slow_endpoints": slow_endpoints,
        "recent_samples": [
            {
                **{k: v for k, v in s.items() if k != "recorded_at"},
                "recorded_at": s["recorded_at"].isoformat(),
            }
            for s in sorted(samples, key=lambda x: x["recorded_at"], reverse=True)[:50]
        ],
    }


async def record_frontend_apm_error(
    db: AsyncSession, *, dto_data: dict[str, Any]
) -> PlatformApmMetric:
    settings = get_settings()
    now = datetime.now(timezone.utc)
    clean_meta = redact_sensitive_dict(
        {**dto_data.get("metadata_json", {}), "message": dto_data.get("message", "")}
    )
    row = PlatformApmMetric(
        id=uuid.uuid4(),
        environment_key=settings.normalized_env_tier,
        application=dto_data["application"],
        service_key=dto_data["application"],
        endpoint=dto_data["endpoint"][:255],
        http_method="CLIENT",
        status_code=500,
        error_category=dto_data.get("error_category", "FRONTEND_ERROR"),
        duration_ms=float(dto_data.get("duration_ms", 0.0)),
        recorded_at=now,
        metadata_json=clean_meta,
    )
    db.add(row)
    record_apm_sample(
        environment_key=settings.normalized_env_tier,
        application=dto_data["application"],
        service_key=dto_data["application"],
        endpoint=dto_data["endpoint"],
        http_method="CLIENT",
        status_code=500,
        duration_ms=float(dto_data.get("duration_ms", 0.0)),
        error_category=dto_data.get("error_category", "FRONTEND_ERROR"),
        metadata=clean_meta,
    )
    await db.flush()
    return row


async def create_operational_log(
    db: AsyncSession, *, dto_data: dict[str, Any]
) -> PlatformOperationalLog:
    now = datetime.now(timezone.utc)
    clean_msg = redact_sensitive_text(dto_data["message"])
    severity = dto_data.get("severity", LogSeverity.INFO.value)
    err_group = (
        compute_error_group_key(dto_data["service_key"], clean_msg)
        if severity in ("ERROR", "CRITICAL")
        else None
    )
    row = PlatformOperationalLog(
        id=uuid.uuid4(),
        environment_key=dto_data.get("environment_key", "DEV"),
        log_category=dto_data.get("log_category", "APP"),
        severity=severity,
        service_key=dto_data["service_key"],
        correlation_id=dto_data.get("correlation_id"),
        request_id=dto_data.get("correlation_id"),
        error_group_key=err_group,
        message=clean_msg,
        context_json=redact_sensitive_dict(dto_data.get("context_json", {})),
        recorded_at=now,
    )
    db.add(row)
    await db.flush()
    return row


async def query_operational_logs(
    db: AsyncSession,
    *,
    environment_key: str | None = None,
    log_category: str | None = None,
    severity: str | None = None,
    service_key: str | None = None,
    correlation_id: str | None = None,
    search: str | None = None,
    limit: int = 100,
) -> dict[str, Any]:
    stmt = (
        select(PlatformOperationalLog)
        .order_by(desc(PlatformOperationalLog.recorded_at))
        .limit(limit)
    )
    if environment_key:
        stmt = stmt.where(PlatformOperationalLog.environment_key == environment_key.upper())
    if log_category:
        stmt = stmt.where(PlatformOperationalLog.log_category == log_category.upper())
    if severity:
        stmt = stmt.where(PlatformOperationalLog.severity == severity.upper())
    if service_key:
        stmt = stmt.where(PlatformOperationalLog.service_key.ilike(f"%{service_key}%"))
    if correlation_id:
        stmt = stmt.where(PlatformOperationalLog.correlation_id == correlation_id)
    if search:
        stmt = stmt.where(PlatformOperationalLog.message.ilike(f"%{search.strip()}%"))

    db_rows = list((await db.execute(stmt)).scalars().all())
    items: list[dict[str, Any]] = [
        {
            "id": str(r.id),
            "environment_key": r.environment_key,
            "log_category": r.log_category,
            "severity": r.severity,
            "service_key": r.service_key,
            "correlation_id": r.correlation_id,
            "request_id": r.request_id,
            "error_group_key": r.error_group_key,
            "message": redact_sensitive_text(r.message),
            "context_json": redact_sensitive_dict(r.context_json),
            "recorded_at": r.recorded_at.isoformat(),
        }
        for r in db_rows
    ]

    # Merge bounded in-memory buffer logs cleanly
    for entry in reversed(get_log_entries()):
        if len(items) >= limit:
            break
        if environment_key and entry["environment_key"] != environment_key.upper():
            continue
        if log_category and entry["log_category"] != log_category.upper():
            continue
        if severity and entry["severity"] != severity.upper():
            continue
        if service_key and service_key.lower() not in entry["service_key"].lower():
            continue
        if correlation_id and entry.get("correlation_id") != correlation_id:
            continue
        if search and search.lower() not in entry["message"].lower():
            continue
        items.append(
            {
                "id": None,
                **{k: v for k, v in entry.items() if k != "recorded_at"},
                "recorded_at": entry["recorded_at"].isoformat(),
            }
        )

    error_groups: dict[str, dict[str, Any]] = {}
    for item in items:
        gk = item.get("error_group_key")
        if gk:
            grp = error_groups.setdefault(
                gk,
                {
                    "error_group_key": gk,
                    "service_key": item["service_key"],
                    "sample_message": item["message"][:160],
                    "count": 0,
                },
            )
            grp["count"] += 1

    return {"items": items[:limit], "error_groups": list(error_groups.values())}


def export_operational_logs_csv(items: list[dict[str, Any]]) -> str:
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(
        [
            "recorded_at",
            "environment",
            "category",
            "severity",
            "service",
            "correlation_id",
            "message",
        ]
    )
    for item in items:
        msg = str(item.get("message", "")).replace("\n", " ")
        if msg and msg[0] in ("=", "+", "-", "@"):
            msg = "'" + msg
        writer.writerow(
            [
                item.get("recorded_at", ""),
                item.get("environment_key", ""),
                item.get("log_category", ""),
                item.get("severity", ""),
                item.get("service_key", ""),
                item.get("correlation_id", "") or "",
                msg,
            ]
        )
    return buf.getvalue()


async def list_background_jobs(
    db: AsyncSession,
    *,
    status: str | None = None,
    queue_name: str | None = None,
    limit: int = 100,
) -> dict[str, Any]:
    stmt = select(PlatformJobExecution).order_by(desc(PlatformJobExecution.queued_at)).limit(limit)
    if status:
        stmt = stmt.where(PlatformJobExecution.status == status.upper())
    if queue_name:
        stmt = stmt.where(PlatformJobExecution.queue_name == queue_name)
    rows = list((await db.execute(stmt)).scalars().all())
    seen_ids = {r.task_id for r in rows}

    jobs: list[dict[str, Any]] = [
        {
            "id": str(r.id),
            "task_id": r.task_id,
            "task_name": r.task_name,
            "queue_name": r.queue_name,
            "environment_key": r.environment_key,
            "status": r.status,
            "organization_id": str(r.organization_id) if r.organization_id else None,
            "module_name": r.module_name,
            "retry_count": r.retry_count,
            "duration_ms": r.duration_ms,
            "error_summary": r.error_summary,
            "queued_at": r.queued_at.isoformat(),
            "started_at": r.started_at.isoformat() if r.started_at else None,
            "completed_at": r.completed_at.isoformat() if r.completed_at else None,
        }
        for r in rows
    ]

    for ev in reversed(get_job_events()):
        if ev["task_id"] in seen_ids:
            continue
        if status and ev["status"] != status.upper():
            continue
        if queue_name and ev["queue_name"] != queue_name:
            continue
        jobs.append(
            {
                "id": None,
                "task_id": ev["task_id"],
                "task_name": ev["task_name"],
                "queue_name": ev["queue_name"],
                "environment_key": get_settings().normalized_env_tier,
                "status": ev["status"],
                "organization_id": None,
                "module_name": ev["module_name"],
                "retry_count": ev["retry_count"],
                "duration_ms": ev["duration_ms"],
                "error_summary": ev["error_summary"],
                "queued_at": ev["queued_at"].isoformat(),
                "started_at": ev["started_at"].isoformat() if ev["started_at"] else None,
                "completed_at": ev["completed_at"].isoformat() if ev["completed_at"] else None,
            }
        )

    scheduled_jobs = [
        {
            "schedule_key": key,
            "task_name": cfg.get("task"),
            "interval_seconds": cfg.get("schedule"),
        }
        for key, cfg in (celery_app.conf.beat_schedule or {}).items()
    ]
    return {"jobs": jobs[:limit], "scheduled_jobs": scheduled_jobs}


async def retry_or_cancel_job(
    db: AsyncSession,
    *,
    task_id: str,
    action: str,
    reason: str,
    actor: User,
) -> dict[str, Any]:
    job = (
        await db.execute(
            select(PlatformJobExecution).where(PlatformJobExecution.task_id == task_id)
        )
    ).scalar_one_or_none()
    ev = next((e for e in get_job_events() if e["task_id"] == task_id), None)
    if job is None and ev is None:
        raise ResourceNotFoundException("PlatformJobExecution", task_id)

    task_name = job.task_name if job else ev["task_name"]  # type: ignore[index]
    settings = get_settings()
    env_key = settings.normalized_env_tier

    if action == "retry":
        if task_name not in _ALLOWED_RETRY_TASKS:
            raise ValidationException(
                f"Task '{task_name}' is not allowlisted for administrative manual retry."
            )
        new_id = str(uuid.uuid4())
        celery_app.send_task(task_name, task_id=new_id)
        if job:
            job.status = "RETRIED"
            job.retry_count += 1
        db.add(
            PlatformOpsAuditLog(
                id=uuid.uuid4(),
                environment_key=env_key,
                actor_user_id=actor.id,
                actor_role=getattr(actor, "platform_role", None) or "OPS_ADMIN",
                action="platform.job.retried",
                resource_type="PlatformJobExecution",
                resource_id=task_id,
                details_json={"task_name": task_name, "new_task_id": new_id, "reason": reason},
            )
        )
        await db.flush()
        return {"task_id": task_id, "action": "retried", "new_task_id": new_id}

    if action == "cancel":
        celery_app.control.revoke(task_id, terminate=False)
        if job:
            job.status = "CANCELLED"
            job.completed_at = datetime.now(timezone.utc)
        db.add(
            PlatformOpsAuditLog(
                id=uuid.uuid4(),
                environment_key=env_key,
                actor_user_id=actor.id,
                actor_role=getattr(actor, "platform_role", None) or "OPS_ADMIN",
                action="platform.job.cancelled",
                resource_type="PlatformJobExecution",
                resource_id=task_id,
                details_json={"task_name": task_name, "reason": reason},
            )
        )
        await db.flush()
        return {"task_id": task_id, "action": "cancelled"}

    raise ValidationException(f"Unsupported job action '{action}'.")


async def get_integration_health_dashboard(db: AsyncSession) -> dict[str, Any]:
    """Centralized integration health across social, ads, analytics, AI, and email providers."""
    integrations_summary = await integrations_service.get_admin_integrations_summary(db)
    ai_overview = await ai_service.get_admin_ai_overview(db)
    settings = get_settings()

    email_total = int((await db.execute(select(func.count(EmailDeliveryLog.id)))).scalar() or 0)
    email_failed = int(
        (
            await db.execute(
                select(func.count(EmailDeliveryLog.id)).where(EmailDeliveryLog.status == "FAILED")
            )
        ).scalar()
        or 0
    )

    return {
        "social_and_marketing_providers": integrations_summary,
        "ai_providers": ai_overview["providers"],
        "email_provider": {
            "provider": settings.EMAIL_PROVIDER,
            "total_deliveries": email_total,
            "failed_deliveries": email_failed,
            "quota_status": "UNAVAILABLE (provider-dependent)",
        },
        "quota_disclaimer": (
            "External provider uptime and remaining API quota are marked UNAVAILABLE unless "
            "explicitly returned by a live verified provider endpoint."
        ),
    }


async def get_usage_and_resource_governance(db: AsyncSession) -> dict[str, Any]:
    """Reuses billing, AI, and tenancy summaries for platform usage & threshold governance."""
    billing = await billing_service.get_admin_billing_summary(db)
    ai = await ai_service.get_admin_ai_overview(db)
    integrations = await integrations_service.get_admin_integrations_summary(db)
    publishing = await publishing_service.get_admin_publishing_summary(db)

    return {
        "billing_summary": billing,
        "ai_usage": ai["platform_usage_totals"],
        "connected_accounts": integrations["connected_connections"],
        "publishing_summary": publishing,
        "storage_usage": {
            "available": False,
            "reason": "Per-tenant S3 storage byte aggregation not exposed by local Silo probe",
        },
        "note": "All subscription pricing and quota math remains owned by app.modules.billing.",
    }
