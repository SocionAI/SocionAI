"""
Standardized Pydantic v2 Request / Response Envelopes & DTOs.
"""

from typing import Any, Generic, TypeVar

from pydantic import BaseModel, ConfigDict, Field

T = TypeVar("T")


class BaseSchema(BaseModel):
    """Base schema enforcing strict type validation."""

    model_config = ConfigDict(strict=True, from_attributes=True)


class StandardResponseEnvelope(BaseSchema, Generic[T]):
    """Standardized API response wrapper."""

    success: bool = True
    data: T
    meta: dict[str, Any] = Field(default_factory=dict)


class ErrorDetail(BaseSchema):
    """RFC 7807 problem details descriptor."""

    code: str
    message: str
    details: dict[str, Any] = Field(default_factory=dict)
    request_id: str | None = None


class StandardErrorEnvelope(BaseSchema):
    """Standardized API error response wrapper."""

    success: bool = False
    error: ErrorDetail


class HealthStatusDTO(BaseSchema):
    """Service health inspection descriptor."""

    status: str
    environment: str
    version: str
    timestamp: str
    dependencies: dict[str, Any] = Field(default_factory=dict)
