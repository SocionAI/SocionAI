"""
Sample Job DTOs & Schemas.
"""

from typing import Any

from pydantic import BaseModel, ConfigDict, Field


class JobSubmissionRequestDTO(BaseModel):
    """Payload to submit a sample validation job."""

    model_config = ConfigDict(strict=True)
    job_name: str = Field(min_length=1, max_length=100, default="infrastructure_check")
    payload_data: dict[str, Any] = Field(default_factory=dict)


class JobSubmissionResponseDTO(BaseModel):
    """Response returned upon job dispatch."""

    model_config = ConfigDict(strict=True)
    job_id: str
    status: str
    message: str


class JobStatusResponseDTO(BaseModel):
    """Response returned when polling job state."""

    model_config = ConfigDict(strict=True)
    job_id: str
    status: str
    result: Any = None
    ready: bool
