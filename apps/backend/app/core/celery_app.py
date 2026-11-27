"""
Celery Distributed Background Task Application Configuration.
"""

from celery import Celery

from app.core.config import get_settings

settings = get_settings()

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
    ],
)

# Celery Configuration Optimization
celery_app.conf.update(
    task_serializer="json",
    accept_content=["json"],
    result_serializer="json",
    timezone="UTC",
    enable_utc=True,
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
        "publishing.*": {"queue": "publishing"},
        "ai_gen.*": {"queue": "ai_gen"},
        "sync.*": {"queue": "sync"},
    },
    beat_schedule={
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
    },
)
