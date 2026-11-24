"""
Sample Celery Background Worker Task for Infrastructure Validation.
"""

import time

from celery.result import AsyncResult

from app.core.celery_app import celery_app
from app.core.logging import get_logger

logger = get_logger("celery_tasks")


@celery_app.task(name="app.modules.sample_jobs.tasks.execute_sample_job", bind=True)
def execute_sample_job(self, job_id: str, job_name: str, payload_data: dict) -> dict:
    """
    Executes a sample compute task verifying:
    1. Celery worker is running.
    2. Connection to Redis broker is established.
    3. Job is dispatched, executed, and results persisted.
    """
    logger.info(f"Executing sample validation job: {job_id} ({job_name})")

    # Simulate fast deterministic compute
    start = time.perf_counter()
    time.sleep(0.1)
    duration_ms = round((time.perf_counter() - start) * 1000, 2)

    return {
        "job_id": job_id,
        "job_name": job_name,
        "status": "COMPLETED",
        "processed_keys": list(payload_data.keys()),
        "duration_ms": duration_ms,
    }


def get_job_result(job_id: str) -> dict:
    """Queries task state from Celery result backend (Redis)."""
    async_res = AsyncResult(job_id, app=celery_app)
    return {
        "job_id": job_id,
        "status": async_res.status,
        "ready": async_res.ready(),
        "result": async_res.result if async_res.ready() else None,
    }
