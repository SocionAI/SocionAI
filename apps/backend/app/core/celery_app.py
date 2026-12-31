"""
Celery Distributed Background Task Application Configuration.
"""

import asyncio

from celery import Celery, signals

from app.core.config import get_settings
from app.core.database import assert_application_database_role
from app.core.logging import get_logger

settings = get_settings()
logger = get_logger("worker_startup")


@signals.worker_init.connect(weak=False)
@signals.beat_init.connect(weak=False)
def enforce_worker_database_role(**kwargs: object) -> None:
    """Stop startup on unsafe/unknown roles; ordinary exceptions are swallowed by signals."""
    try:
        asyncio.run(assert_application_database_role())
    except Exception:
        logger.critical(
            "Worker startup refused: application database role could not be verified as safe."
        )
        raise SystemExit(78) from None


_TASK_START_TIMES: dict[str, float] = {}


@signals.task_prerun.connect(weak=False)
def _on_task_prerun(task_id: str | None = None, task: object = None, **kwargs: object) -> None:
    if not task_id or task is None:
        return
    import time

    _TASK_START_TIMES[task_id] = time.perf_counter()
    try:
        from app.modules.platform_ops.telemetry_collector import record_job_event

        req = getattr(task, "request", None)
        delivery = getattr(req, "delivery_info", {}) or {}
        queue_name = delivery.get("routing_key") or "default"
        retries = int(getattr(req, "retries", 0) or 0)
        record_job_event(
            task_id=task_id,
            task_name=getattr(task, "name", "unknown"),
            queue_name=str(queue_name),
            status="RUNNING",
            retry_count=retries,
        )
    except Exception:
        pass


@signals.task_postrun.connect(weak=False)
def _on_task_postrun(
    task_id: str | None = None,
    task: object = None,
    state: str | None = None,
    **kwargs: object,
) -> None:
    if not task_id or task is None:
        return
    import time

    start = _TASK_START_TIMES.pop(task_id, None)
    duration_ms = round((time.perf_counter() - start) * 1000, 2) if start is not None else None
    try:
        from app.modules.platform_ops.telemetry_collector import record_job_event

        req = getattr(task, "request", None)
        delivery = getattr(req, "delivery_info", {}) or {}
        queue_name = delivery.get("routing_key") or "default"
        retries = int(getattr(req, "retries", 0) or 0)
        mapped_status = "COMPLETED" if state == "SUCCESS" else (state or "COMPLETED")
        if mapped_status == "FAILURE":
            mapped_status = "FAILED"
        elif mapped_status == "RETRY":
            mapped_status = "RETRIED"
        elif mapped_status == "REVOKED":
            mapped_status = "CANCELLED"
        record_job_event(
            task_id=task_id,
            task_name=getattr(task, "name", "unknown"),
            queue_name=str(queue_name),
            status=mapped_status,
            duration_ms=duration_ms,
            retry_count=retries,
        )
    except Exception:
        pass


@signals.task_failure.connect(weak=False)
def _on_task_failure(
    task_id: str | None = None,
    exception: BaseException | None = None,
    sender: object = None,
    **kwargs: object,
) -> None:
    if not task_id:
        return
    try:
        from app.modules.platform_ops.telemetry_collector import record_job_event

        record_job_event(
            task_id=task_id,
            task_name=getattr(sender, "name", "unknown") if sender else "unknown",
            status="FAILED",
            error_summary=f"{type(exception).__name__}: {exception}"
            if exception
            else "Task failed",
        )
    except Exception:
        pass


celery_app = Celery(
    "marketing_platform_worker",
    broker=settings.CELERY_BROKER_URL,
    backend=settings.CELERY_RESULT_BACKEND,
    include=[
        "app.modules.sample_jobs.tasks",
        "app.modules.integrations.tasks",
        "app.modules.integrations.gbp.tasks",
        "app.modules.integrations.meta.tasks",
        "app.modules.integrations.linkedin.tasks",
        "app.modules.integrations.x.tasks",
        "app.modules.integrations.youtube.tasks",
        "app.modules.integrations.pinterest.tasks",
        "app.modules.integrations.whatsapp.tasks",
        "app.modules.integrations.google_ads.tasks",
        "app.modules.integrations.google_analytics.tasks",
        "app.modules.ai_engine.tasks",
        "app.modules.creative_studio.tasks",
        "app.modules.publishing.tasks",
        "app.modules.approvals.tasks",
        "app.modules.inbox.tasks",
        "app.modules.campaigns.tasks",
        "app.modules.automation.tasks",
        "app.modules.analytics.tasks",
        "app.modules.crm.tasks",
        "app.modules.seo.tasks",
        "app.modules.billing.tasks",
    ],
)

# Celery Configuration Optimization
celery_app.conf.update(
    task_serializer="json",
    accept_content=["json"],
    result_serializer="json",
    timezone="UTC",
    enable_utc=True,
    beat_scheduler="app.core.scheduler:LeaseScheduler",
    beat_max_loop_interval=5.0,
    task_track_started=True,
    task_time_limit=3600,  # 1 hour hard cap
    task_soft_time_limit=3000,
    worker_prefetch_multiplier=1,
    task_acks_late=True,
    task_reject_on_worker_lost=True,
    task_routes={
        "app.modules.sample_jobs.tasks.*": {"queue": "default"},
        "app.modules.integrations.tasks.*": {"queue": "sync"},
        "app.modules.integrations.gbp.tasks.dispatch_*": {"queue": "publishing"},
        "app.modules.integrations.gbp.tasks.run_gbp_scheduled_posts_sweep_task": {
            "queue": "publishing"
        },
        "app.modules.integrations.gbp.tasks.run_gbp_connection_*": {"queue": "sync"},
        "app.modules.integrations.meta.tasks.dispatch_*": {"queue": "publishing"},
        "app.modules.integrations.meta.tasks.run_meta_scheduled_posts_sweep_task": {
            "queue": "publishing"
        },
        "app.modules.integrations.meta.tasks.run_meta_connection_*": {"queue": "sync"},
        "app.modules.integrations.linkedin.tasks.dispatch_*": {"queue": "publishing"},
        "app.modules.integrations.linkedin.tasks.run_linkedin_scheduled_posts_sweep_task": {
            "queue": "publishing"
        },
        "app.modules.integrations.linkedin.tasks.run_linkedin_connection_*": {"queue": "sync"},
        "app.modules.integrations.x.tasks.dispatch_*": {"queue": "publishing"},
        "app.modules.integrations.x.tasks.run_x_scheduled_posts_sweep_task": {
            "queue": "publishing"
        },
        "app.modules.integrations.x.tasks.run_x_adaptive_sync_*": {"queue": "sync"},
        "app.modules.integrations.youtube.tasks.run_youtube_publishing_*": {"queue": "publishing"},
        "app.modules.integrations.youtube.tasks.dispatch_org_youtube_*": {"queue": "publishing"},
        "app.modules.integrations.youtube.tasks.run_youtube_sync_*": {"queue": "sync"},
        "app.modules.integrations.youtube.tasks.sync_org_youtube_*": {"queue": "sync"},
        "app.modules.integrations.pinterest.tasks.run_pinterest_publishing_*": {
            "queue": "publishing"
        },
        "app.modules.integrations.pinterest.tasks.dispatch_org_pinterest_*": {
            "queue": "publishing"
        },
        "app.modules.integrations.pinterest.tasks.run_pinterest_sync_*": {"queue": "sync"},
        "app.modules.integrations.pinterest.tasks.sync_org_pinterest_*": {"queue": "sync"},
        "app.modules.integrations.whatsapp.tasks.run_whatsapp_campaigns_*": {"queue": "publishing"},
        "app.modules.integrations.whatsapp.tasks.dispatch_org_whatsapp_*": {"queue": "publishing"},
        "app.modules.integrations.whatsapp.tasks.run_whatsapp_sync_*": {"queue": "sync"},
        "app.modules.integrations.whatsapp.tasks.sync_org_whatsapp_*": {"queue": "sync"},
        "app.modules.integrations.google_ads.tasks.run_google_ads_sync_*": {"queue": "sync"},
        "app.modules.integrations.google_ads.tasks.sync_org_google_ads_*": {"queue": "sync"},
        "app.modules.integrations.google_analytics.tasks.run_google_analytics_sync_*": {
            "queue": "sync"
        },
        "app.modules.integrations.google_analytics.tasks.sync_org_google_analytics_*": {
            "queue": "sync"
        },
        "app.modules.ai_engine.tasks.*": {"queue": "ai_gen"},
        "app.modules.creative_studio.tasks.*": {"queue": "ai_gen"},
        "app.modules.publishing.tasks.*": {"queue": "publishing"},
        "app.modules.approvals.tasks.*": {"queue": "publishing"},
        "app.modules.inbox.tasks.*": {"queue": "sync"},
        "app.modules.campaigns.tasks.*": {"queue": "publishing"},
        "app.modules.automation.tasks.*": {"queue": "default"},
        "app.modules.analytics.tasks.*": {"queue": "sync"},
        "app.modules.crm.tasks.*": {"queue": "default"},
        "app.modules.seo.tasks.*": {"queue": "sync"},
        "app.modules.platform_ops.tasks.*": {"queue": "webhooks"},
        "publishing.*": {"queue": "publishing"},
        "ai_gen.*": {"queue": "ai_gen"},
        "sync.*": {"queue": "sync"},
    },
    beat_schedule={
        "automation-sweep": {
            "task": "app.modules.automation.tasks.run_automation_sweep_task",
            "schedule": 15.0,
        },
        "publishing-scheduler-sweep": {
            "task": "app.modules.publishing.tasks.run_publishing_scheduler_sweep_task",
            "schedule": 60.0,
        },
        "approvals-reminders-sweep": {
            "task": "app.modules.approvals.tasks.run_approval_reminders_and_expirations_sweep_task",
            "schedule": 300.0,
        },
        "inbox-sla-escalation-sweep": {
            "task": "app.modules.inbox.tasks.run_inbox_sla_sweep_task",
            "schedule": 180.0,
        },
        "campaigns-lifecycle-sweep": {
            "task": "app.modules.campaigns.tasks.run_campaigns_lifecycle_sweep_task",
            "schedule": 120.0,
        },
        "gbp-scheduled-posts-dispatch": {
            "task": "app.modules.integrations.gbp.tasks.run_gbp_scheduled_posts_sweep_task",
            "schedule": 60.0,
        },
        "meta-scheduled-posts-dispatch": {
            "task": "app.modules.integrations.meta.tasks.run_meta_scheduled_posts_sweep_task",
            "schedule": 60.0,
        },
        "linkedin-scheduled-posts-dispatch": {
            "task": "app.modules.integrations.linkedin.tasks.run_linkedin_scheduled_posts_sweep_task",
            "schedule": 60.0,
        },
        "x-scheduled-posts-dispatch": {
            "task": "app.modules.integrations.x.tasks.run_x_scheduled_posts_sweep_task",
            "schedule": 60.0,
        },
        "x-adaptive-sync-sweep": {
            "task": "app.modules.integrations.x.tasks.run_x_adaptive_sync_sweep_task",
            "schedule": 300.0,
        },
        "youtube-publishing-sweep": {
            "task": "app.modules.integrations.youtube.tasks.run_youtube_publishing_sweep_task",
            "schedule": 60.0,
        },
        "youtube-sync-sweep": {
            "task": "app.modules.integrations.youtube.tasks.run_youtube_sync_sweep_task",
            "schedule": 900.0,
        },
        "pinterest-publishing-sweep": {
            "task": "app.modules.integrations.pinterest.tasks.run_pinterest_publishing_sweep_task",
            "schedule": 60.0,
        },
        "pinterest-sync-sweep": {
            "task": "app.modules.integrations.pinterest.tasks.run_pinterest_sync_sweep_task",
            "schedule": 600.0,
        },
        "whatsapp-campaigns-dispatch": {
            "task": "app.modules.integrations.whatsapp.tasks.run_whatsapp_campaigns_sweep_task",
            "schedule": 60.0,
        },
        "whatsapp-sync-sweep": {
            "task": "app.modules.integrations.whatsapp.tasks.run_whatsapp_sync_sweep_task",
            "schedule": 300.0,
        },
        "google-ads-sync-sweep": {
            "task": "app.modules.integrations.google_ads.tasks.run_google_ads_sync_sweep_task",
            "schedule": 3600.0,
        },
        "google-analytics-sync-sweep": {
            "task": "app.modules.integrations.google_analytics.tasks.run_google_analytics_sync_sweep_task",
            "schedule": 3600.0,
        },
        "analytics-rollup-sync-sweep": {
            "task": "app.modules.analytics.tasks.run_analytics_rollup_sync_sweep_task",
            "schedule": 900.0,
        },
        "bi-scheduled-reports-sweep": {
            "task": "app.modules.analytics.tasks.run_bi_scheduled_reports_sweep_task",
            "schedule": 60.0,
        },
        "crm-overdue-and-retention-sweep": {
            "task": "app.modules.crm.tasks.run_crm_overdue_and_retention_sweep_task",
            "schedule": 300.0,
        },
        "seo-scheduled-audits-sweep": {
            "task": "app.modules.seo.tasks.run_scheduled_seo_audits_sweep_task",
            "schedule": 300.0,
        },
        "billing-expire-completed-trials": {
            "task": "billing.expire_completed_trials",
            "schedule": 3600.0,
        },
        "billing-process-due-renewals": {
            "task": "billing.process_due_renewals",
            "schedule": 3600.0,
        },
        "billing-expire-stale-mandates": {
            "task": "billing.expire_stale_mandates",
            "schedule": 86400.0,
        },
    },
)
