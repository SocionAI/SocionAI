"""
Health Check Schemas & DTOs.
"""

from pydantic import BaseModel, ConfigDict, Field


class DependencyHealthDTO(BaseModel):
    """Single dependency health status."""

    model_config = ConfigDict(strict=True)
    healthy: bool
    status: str
    details: str = ""


class HealthResponseDTO(BaseModel):
    """Comprehensive health check payload."""

    model_config = ConfigDict(strict=True)
    status: str
    environment: str
    version: str
    timestamp: str
    dependencies: dict[str, DependencyHealthDTO] = Field(default_factory=dict)


class ProbeResponseDTO(BaseModel):
    """Lightweight Kubernetes / Container probe response."""

    model_config = ConfigDict(strict=True)
    status: str
