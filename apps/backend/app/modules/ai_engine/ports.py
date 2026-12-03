"""
Unified Vendor-Independent AI Provider Port Interfaces & Normalized Data Transfer Types.
Decouples business & content workflows from Gemini, OpenAI, Anthropic, Stability, and Replicate.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from enum import Enum
from typing import Any

from fastapi import status

from app.core.exceptions import BasePlatformException


class AiProviderError(BasePlatformException):
    """Normalized exception raised across all AI vendor adapters."""

    def __init__(
        self,
        message: str,
        *,
        code: str = "AI_PROVIDER_ERROR",
        status_code: int = status.HTTP_502_BAD_GATEWAY,
        provider_key: str = "unknown",
        retryable: bool = False,
        retry_after_seconds: int | None = None,
        details: dict[str, Any] | None = None,
    ) -> None:
        super().__init__(
            message=message,
            code=code,
            status_code=status_code,
            details={
                "provider_key": provider_key,
                "retryable": retryable,
                "retry_after_seconds": retry_after_seconds,
                **(details or {}),
            },
        )
        self.provider_key = provider_key
        self.retryable = retryable
        self.retry_after_seconds = retry_after_seconds


@dataclass(slots=True)
class AiGenerationRequest:
    """Normalized input for text or structured JSON generation across AI providers."""

    model_key: str
    system_instructions: str
    user_prompt: str
    temperature: float = 0.7
    max_output_tokens: int = 1200
    response_format: str = "TEXT"  # TEXT | JSON | MARKDOWN
    timeout_seconds: float = 20.0
    metadata: dict[str, Any] = field(default_factory=dict)


@dataclass(slots=True)
class AiGenerationResponse:
    """Normalized text/JSON generation output with exact provider token telemetry."""

    text: str
    structured_json: dict[str, Any] | None
    prompt_tokens: int
    completion_tokens: int
    total_tokens: int
    provider_key: str
    model_key: str
    finish_reason: str = "STOP"
    is_sandbox: bool = False
    raw_metadata: dict[str, Any] = field(default_factory=dict)


@dataclass(slots=True)
class AiImageGenerationRequest:
    """Normalized text-to-image creative asset request."""

    model_key: str
    prompt: str
    aspect_ratio: str = "1:1"
    width: int = 1024
    height: int = 1024
    style_preset: str | None = None
    negative_prompt: str | None = None
    num_variations: int = 1
    timeout_seconds: float = 30.0
    metadata: dict[str, Any] = field(default_factory=dict)


@dataclass(slots=True)
class AiImageOutput:
    """Individual generated image payload returned by a vendor adapter."""

    image_bytes: bytes
    mime_type: str
    width: int
    height: int
    aspect_ratio: str
    revised_prompt: str | None = None
    seed: int | None = None


@dataclass(slots=True)
class AiImageGenerationResponse:
    """Normalized image generation output across image vendor adapters."""

    images: list[AiImageOutput]
    provider_key: str
    model_key: str
    is_sandbox: bool = False
    raw_metadata: dict[str, Any] = field(default_factory=dict)


class AiImageEditOperation(str, Enum):
    VARIATION = "VARIATION"
    EDIT = "EDIT"
    REMOVE_BACKGROUND = "REMOVE_BACKGROUND"
    ENHANCE_UPSCALE = "ENHANCE_UPSCALE"
    RESIZE = "RESIZE"
    EXPAND_OUTPAINT = "EXPAND_OUTPAINT"


OPERATION_CAPABILITY_MAP: dict[str, str] = {
    AiImageEditOperation.VARIATION.value: "image_variations",
    AiImageEditOperation.EDIT.value: "image_editing",
    AiImageEditOperation.REMOVE_BACKGROUND.value: "background_removal",
    AiImageEditOperation.ENHANCE_UPSCALE.value: "image_enhancement",
    AiImageEditOperation.RESIZE.value: "image_resizing",
    AiImageEditOperation.EXPAND_OUTPAINT.value: "image_expansion",
}


@dataclass(slots=True)
class AiImageOperationRequest:
    """Normalized image manipulation request routed strictly to capable providers/models."""

    operation: AiImageEditOperation
    model_key: str
    source_image_bytes: bytes
    source_mime_type: str = "image/png"
    mask_bytes: bytes | None = None
    prompt: str | None = None
    negative_prompt: str | None = None
    aspect_ratio: str = "1:1"
    target_width: int = 1024
    target_height: int = 1024
    expand_left: int = 0
    expand_right: int = 0
    expand_up: int = 0
    expand_down: int = 0
    num_variations: int = 1
    timeout_seconds: float = 45.0
    metadata: dict[str, Any] = field(default_factory=dict)


@dataclass(slots=True)
class AiVideoGenerationRequest:
    """Normalized async video-generation request (only dispatched if provider supports video)."""

    model_key: str
    prompt: str
    source_image_url: str | None = None
    aspect_ratio: str = "16:9"
    duration_seconds: int = 5
    timeout_seconds: float = 60.0
    metadata: dict[str, Any] = field(default_factory=dict)


@dataclass(slots=True)
class AiVideoGenerationResponse:
    """Normalized video-generation status/output payload."""

    external_job_id: str
    status: str  # QUEUED | RUNNING | SUCCEEDED | FAILED | UNAVAILABLE
    provider_key: str
    model_key: str
    video_bytes: bytes | None = None
    video_url: str | None = None
    duration_seconds: int = 0
    mime_type: str = "video/mp4"
    is_sandbox: bool = False
    raw_metadata: dict[str, Any] = field(default_factory=dict)


@dataclass(slots=True)
class AiHealthCheckResult:
    """Vendor connectivity and availability inspection result."""

    healthy: bool
    status: str
    sanitized_message: str
    latency_ms: int | None = None


class AiProviderAdapterPort(ABC):
    """Abstract port implemented by all AI vendor adapters."""

    provider_key: str

    @abstractmethod
    async def generate_text(
        self, req: AiGenerationRequest, *, api_key: str | None, base_url: str | None = None
    ) -> AiGenerationResponse:
        """Generates text or structured JSON according to model configuration."""

    @abstractmethod
    async def generate_image(
        self,
        req: AiImageGenerationRequest,
        *,
        api_key: str | None,
        base_url: str | None = None,
    ) -> AiImageGenerationResponse:
        """Generates one or more images when the provider supports image generation."""

    @abstractmethod
    async def generate_video(
        self,
        req: AiVideoGenerationRequest,
        *,
        api_key: str | None,
        base_url: str | None = None,
    ) -> AiVideoGenerationResponse:
        """Initiates video generation when explicitly supported by provider/model."""

    @abstractmethod
    async def check_health(
        self, *, api_key: str | None, base_url: str | None = None
    ) -> AiHealthCheckResult:
        """Validates provider endpoint reachability and key format cleanly."""

    async def operate_image(
        self,
        req: AiImageOperationRequest,
        *,
        api_key: str | None,
        base_url: str | None = None,
    ) -> AiImageGenerationResponse:
        """Performs capability-gated image editing/variations/bg-removal/upscale/expansion."""
        raise AiProviderError(
            f"Provider '{self.provider_key}' does not support image operation '{req.operation.value}'.",
            code="AI_CAPABILITY_UNSUPPORTED",
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            provider_key=self.provider_key,
        )
