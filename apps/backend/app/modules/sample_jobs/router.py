"""
Sample Background Jobs Route Handlers.
"""

import uuid

from fastapi import APIRouter, status

from app.common.schemas import StandardResponseEnvelope
from app.modules.sample_jobs.schemas import (
    JobStatusResponseDTO,
    JobSubmissionRequestDTO,
    JobSubmissionResponseDTO,
)
from app.modules.sample_jobs.tasks import execute_sample_job, get_job_result

router = APIRouter(prefix="/jobs/sample", tags=["Background Jobs"])


@router.post(
    "",
    response_model=StandardResponseEnvelope[JobSubmissionResponseDTO],
    status_code=status.HTTP_202_ACCEPTED,
    summary="Submit Sample Background Job",
)
async def submit_sample_job(
    request: JobSubmissionRequestDTO,
) -> StandardResponseEnvelope[JobSubmissionResponseDTO]:
    """Submits a lightweight task to Celery to validate worker & broker connectivity."""
    job_id = str(uuid.uuid4())
    execute_sample_job.apply_async(
        args=[job_id, request.job_name, request.payload_data],
        task_id=job_id,
    )
    return StandardResponseEnvelope(
        data=JobSubmissionResponseDTO(
            job_id=job_id,
            status="PENDING",
            message="Job accepted for asynchronous processing by Celery worker.",
        ),
        meta={"job_id": job_id},
    )


@router.get(
    "/{job_id}",
    response_model=StandardResponseEnvelope[JobStatusResponseDTO],
    status_code=status.HTTP_200_OK,
    summary="Get Job Status & Result",
)
async def check_sample_job_status(
    job_id: str,
) -> StandardResponseEnvelope[JobStatusResponseDTO]:
    """Retrieves asynchronous job execution status from Redis backend."""
    info = get_job_result(job_id)
    return StandardResponseEnvelope(
        data=JobStatusResponseDTO(
            job_id=info["job_id"],
            status=info["status"],
            ready=info["ready"],
            result=info["result"],
        )
    )
