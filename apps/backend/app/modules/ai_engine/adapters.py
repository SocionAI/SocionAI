"""
AI Vendor Adapters (Gemini, OpenAI, Anthropic, Stability AI, Replicate, & Deterministic Sandbox).
Live vendor calls use httpx.AsyncClient with verified HTTP contracts and masked errors.
Sandbox adapter operates exclusively in sandbox/testing mode and never fakes live video renders.
"""

from __future__ import annotations

import base64
import hashlib
import json
import re
import struct
import time
import zlib
from typing import Any

import httpx
from fastapi import status

from app.modules.ai_engine.ports import (
    AiGenerationRequest,
    AiGenerationResponse,
    AiHealthCheckResult,
    AiImageEditOperation,
    AiImageGenerationRequest,
    AiImageGenerationResponse,
    AiImageOperationRequest,
    AiImageOutput,
    AiProviderAdapterPort,
    AiProviderError,
    AiVideoGenerationRequest,
    AiVideoGenerationResponse,
)


def _generate_valid_png_bytes(
    width: int = 256, height: int = 256, *, rgb: tuple[int, int, int] = (34, 48, 72)
) -> bytes:
    """Constructs a minimal standards-compliant RGB PNG image without heavy imaging dependencies."""
    w = max(8, min(512, width))
    h = max(8, min(512, height))
    row = bytes([0]) + bytes(rgb) * w
    raw = row * h

    def chunk(tag: bytes, data: bytes) -> bytes:
        return (
            struct.pack("!I", len(data))
            + tag
            + data
            + struct.pack("!I", zlib.crc32(tag + data) & 0xFFFFFFFF)
        )

    ihdr = struct.pack("!IIBBBBB", w, h, 8, 2, 0, 0, 0)
    idat = zlib.compress(raw, level=6)
    return b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr) + chunk(b"IDAT", idat) + chunk(b"IEND", b"")


def _translate_http_error(provider_key: str, resp: httpx.Response) -> AiProviderError:
    try:
        payload = resp.json()
    except Exception:
        payload = {}
    err_obj = payload.get("error", {}) if isinstance(payload, dict) else {}
    msg = (
        err_obj.get("message")
        if isinstance(err_obj, dict)
        else payload.get("message", resp.text[:250])
    ) or f"{provider_key} upstream HTTP {resp.status_code}"
    retry_after: int | None = None
    if "retry-after" in resp.headers:
        try:
            retry_after = int(resp.headers["retry-after"])
        except ValueError:
            retry_after = None

    if resp.status_code in (401, 403):
        return AiProviderError(
            f"{provider_key} authentication failed or key lacks permission.",
            code="AI_INVALID_CREDENTIALS",
            status_code=status.HTTP_401_UNAUTHORIZED,
            provider_key=provider_key,
            retryable=False,
        )
    if resp.status_code == 429:
        return AiProviderError(
            f"{provider_key} rate limit exceeded.",
            code="AI_RATE_LIMITED",
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            provider_key=provider_key,
            retryable=True,
            retry_after_seconds=retry_after or 30,
        )
    if resp.status_code >= 500:
        return AiProviderError(
            f"{provider_key} upstream service error ({resp.status_code}).",
            code="AI_PROVIDER_UNAVAILABLE",
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            provider_key=provider_key,
            retryable=True,
        )
    return AiProviderError(
        str(msg)[:250],
        code="AI_BAD_REQUEST",
        status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
        provider_key=provider_key,
        retryable=False,
    )


def _try_parse_json(text: str) -> dict[str, Any] | None:
    stripped = text.strip()
    if stripped.startswith("```"):
        stripped = re.sub(r"^```(?:json)?\s*|\s*```$", "", stripped, flags=re.IGNORECASE).strip()
    try:
        parsed = json.loads(stripped)
        return parsed if isinstance(parsed, dict) else {"items": parsed}
    except Exception:
        return None


class GeminiAiAdapter(AiProviderAdapterPort):
    """Google Gemini API adapter (generativelanguage.googleapis.com/v1beta)."""

    provider_key = "gemini"

    def __init__(self, *, transport: httpx.AsyncBaseTransport | None = None) -> None:
        self._transport = transport

    def _client(self, timeout: float) -> httpx.AsyncClient:
        kw: dict[str, Any] = {"timeout": timeout}
        if self._transport is not None:
            kw["transport"] = self._transport
        return httpx.AsyncClient(**kw)

    async def generate_text(
        self, req: AiGenerationRequest, *, api_key: str | None, base_url: str | None = None
    ) -> AiGenerationResponse:
        if not api_key:
            raise AiProviderError(
                "Gemini API key is not configured.",
                code="AI_PROVIDER_UNCONFIGURED",
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                provider_key=self.provider_key,
            )
        root = (base_url or "https://generativelanguage.googleapis.com/v1beta").rstrip("/")
        url = f"{root}/models/{req.model_key}:generateContent"
        body: dict[str, Any] = {
            "system_instruction": {"parts": [{"text": req.system_instructions}]},
            "contents": [{"role": "user", "parts": [{"text": req.user_prompt}]}],
            "generationConfig": {
                "temperature": req.temperature,
                "maxOutputTokens": req.max_output_tokens,
                **(
                    {"responseMimeType": "application/json"}
                    if req.response_format == "JSON"
                    else {}
                ),
            },
        }
        try:
            async with self._client(req.timeout_seconds) as client:
                resp = await client.post(
                    url,
                    headers={"x-goog-api-key": api_key, "Content-Type": "application/json"},
                    json=body,
                )
        except httpx.TimeoutException as exc:
            raise AiProviderError(
                "Gemini API request timed out.",
                code="AI_TIMEOUT",
                status_code=status.HTTP_504_GATEWAY_TIMEOUT,
                provider_key=self.provider_key,
                retryable=True,
            ) from exc
        if resp.status_code >= 400:
            raise _translate_http_error(self.provider_key, resp)
        data = resp.json()
        candidates = data.get("candidates") or []
        parts = candidates[0].get("content", {}).get("parts", []) if candidates else []
        text = "\n".join(str(p.get("text", "")) for p in parts if p.get("text")).strip()
        usage = data.get("usageMetadata", {})
        p_tok = int(usage.get("promptTokenCount") or 0)
        c_tok = int(usage.get("candidatesTokenCount") or 0)
        t_tok = int(usage.get("totalTokenCount") or (p_tok + c_tok))
        return AiGenerationResponse(
            text=text,
            structured_json=_try_parse_json(text) if req.response_format == "JSON" else None,
            prompt_tokens=p_tok,
            completion_tokens=c_tok,
            total_tokens=t_tok,
            provider_key=self.provider_key,
            model_key=req.model_key,
            finish_reason=str(candidates[0].get("finishReason", "STOP")) if candidates else "STOP",
            is_sandbox=False,
        )

    async def generate_image(
        self,
        req: AiImageGenerationRequest,
        *,
        api_key: str | None,
        base_url: str | None = None,
    ) -> AiImageGenerationResponse:
        raise AiProviderError(
            "Selected Gemini text adapter model does not support raster image generation; route via image provider.",
            code="AI_CAPABILITY_UNSUPPORTED",
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            provider_key=self.provider_key,
        )

    async def generate_video(
        self,
        req: AiVideoGenerationRequest,
        *,
        api_key: str | None,
        base_url: str | None = None,
    ) -> AiVideoGenerationResponse:
        raise AiProviderError(
            "Video rendering is not configured on Gemini generative language v1beta endpoint; generate Video Scripts & Storyboards instead.",
            code="AI_VIDEO_CAPABILITY_UNAVAILABLE",
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            provider_key=self.provider_key,
        )

    async def check_health(
        self, *, api_key: str | None, base_url: str | None = None
    ) -> AiHealthCheckResult:
        if not api_key or api_key.startswith("your_"):
            return AiHealthCheckResult(
                healthy=False,
                status="UNCONFIGURED",
                sanitized_message="GEMINI_API_KEY not configured.",
            )
        t0 = time.monotonic()
        root = (base_url or "https://generativelanguage.googleapis.com/v1beta").rstrip("/")
        try:
            async with self._client(8.0) as client:
                resp = await client.get(f"{root}/models", headers={"x-goog-api-key": api_key})
            ms = int((time.monotonic() - t0) * 1000)
            if resp.status_code == 200:
                return AiHealthCheckResult(
                    healthy=True,
                    status="HEALTHY",
                    sanitized_message="Gemini API connectivity verified.",
                    latency_ms=ms,
                )
            err = _translate_http_error(self.provider_key, resp)
            return AiHealthCheckResult(
                healthy=False, status=err.code, sanitized_message=err.message, latency_ms=ms
            )
        except httpx.TimeoutException:
            return AiHealthCheckResult(
                healthy=False, status="TIMEOUT", sanitized_message="Gemini health check timed out."
            )


class OpenAiAdapter(AiProviderAdapterPort):
    """OpenAI Platform Chat & Images API adapter (api.openai.com/v1)."""

    provider_key = "openai"

    def __init__(self, *, transport: httpx.AsyncBaseTransport | None = None) -> None:
        self._transport = transport

    def _client(self, timeout: float) -> httpx.AsyncClient:
        kw: dict[str, Any] = {"timeout": timeout}
        if self._transport is not None:
            kw["transport"] = self._transport
        return httpx.AsyncClient(**kw)

    async def generate_text(
        self, req: AiGenerationRequest, *, api_key: str | None, base_url: str | None = None
    ) -> AiGenerationResponse:
        if not api_key:
            raise AiProviderError(
                "OpenAI API key is not configured.",
                code="AI_PROVIDER_UNCONFIGURED",
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                provider_key=self.provider_key,
            )
        root = (base_url or "https://api.openai.com/v1").rstrip("/")
        body: dict[str, Any] = {
            "model": req.model_key,
            "temperature": req.temperature,
            "max_tokens": req.max_output_tokens,
            "messages": [
                {"role": "system", "content": req.system_instructions},
                {"role": "user", "content": req.user_prompt},
            ],
        }
        if req.response_format == "JSON":
            body["response_format"] = {"type": "json_object"}
        try:
            async with self._client(req.timeout_seconds) as client:
                resp = await client.post(
                    f"{root}/chat/completions",
                    headers={
                        "Authorization": f"Bearer {api_key}",
                        "Content-Type": "application/json",
                    },
                    json=body,
                )
        except httpx.TimeoutException as exc:
            raise AiProviderError(
                "OpenAI API request timed out.",
                code="AI_TIMEOUT",
                status_code=status.HTTP_504_GATEWAY_TIMEOUT,
                provider_key=self.provider_key,
                retryable=True,
            ) from exc
        if resp.status_code >= 400:
            raise _translate_http_error(self.provider_key, resp)
        data = resp.json()
        choice = (data.get("choices") or [{}])[0]
        text = str(choice.get("message", {}).get("content", "")).strip()
        usage = data.get("usage", {})
        p_tok = int(usage.get("prompt_tokens") or 0)
        c_tok = int(usage.get("completion_tokens") or 0)
        t_tok = int(usage.get("total_tokens") or (p_tok + c_tok))
        return AiGenerationResponse(
            text=text,
            structured_json=_try_parse_json(text) if req.response_format == "JSON" else None,
            prompt_tokens=p_tok,
            completion_tokens=c_tok,
            total_tokens=t_tok,
            provider_key=self.provider_key,
            model_key=str(data.get("model") or req.model_key),
            finish_reason=str(choice.get("finish_reason") or "stop"),
            is_sandbox=False,
        )

    async def generate_image(
        self,
        req: AiImageGenerationRequest,
        *,
        api_key: str | None,
        base_url: str | None = None,
    ) -> AiImageGenerationResponse:
        if not api_key:
            raise AiProviderError(
                "OpenAI API key is not configured.",
                code="AI_PROVIDER_UNCONFIGURED",
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                provider_key=self.provider_key,
            )
        root = (base_url or "https://api.openai.com/v1").rstrip("/")
        size = "1024x1024"
        if req.width > req.height:
            size = "1792x1024"
        elif req.height > req.width:
            size = "1024x1792"
        body = {
            "model": req.model_key or "gpt-image-1",
            "prompt": req.prompt,
            "n": max(1, min(4, req.num_variations)),
            "size": size,
            "response_format": "b64_json",
        }
        try:
            async with self._client(req.timeout_seconds) as client:
                resp = await client.post(
                    f"{root}/images/generations",
                    headers={
                        "Authorization": f"Bearer {api_key}",
                        "Content-Type": "application/json",
                    },
                    json=body,
                )
        except httpx.TimeoutException as exc:
            raise AiProviderError(
                "OpenAI image request timed out.",
                code="AI_TIMEOUT",
                status_code=status.HTTP_504_GATEWAY_TIMEOUT,
                provider_key=self.provider_key,
                retryable=True,
            ) from exc
        if resp.status_code >= 400:
            raise _translate_http_error(self.provider_key, resp)
        data = resp.json()
        w, h = (int(x) for x in size.split("x"))
        outputs: list[AiImageOutput] = []
        for item in data.get("data", []):
            raw_bytes = base64.b64decode(item["b64_json"]) if item.get("b64_json") else b""
            if raw_bytes:
                outputs.append(
                    AiImageOutput(
                        image_bytes=raw_bytes,
                        mime_type="image/png",
                        width=w,
                        height=h,
                        aspect_ratio=req.aspect_ratio,
                        revised_prompt=item.get("revised_prompt"),
                    )
                )
        return AiImageGenerationResponse(
            images=outputs, provider_key=self.provider_key, model_key=body["model"]
        )

    async def operate_image(
        self,
        req: AiImageOperationRequest,
        *,
        api_key: str | None,
        base_url: str | None = None,
    ) -> AiImageGenerationResponse:
        if req.operation not in (AiImageEditOperation.EDIT, AiImageEditOperation.VARIATION):
            raise AiProviderError(
                f"OpenAI adapter does not support '{req.operation.value}'.",
                code="AI_CAPABILITY_UNSUPPORTED",
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                provider_key=self.provider_key,
            )
        if not api_key:
            raise AiProviderError(
                "OpenAI API key is not configured.",
                code="AI_PROVIDER_UNCONFIGURED",
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                provider_key=self.provider_key,
            )
        root = (base_url or "https://api.openai.com/v1").rstrip("/")
        model = req.model_key or "gpt-image-1"
        size = "1024x1024"
        if req.aspect_ratio in ("16:9", "21:9"):
            size = "1536x1024"
        elif req.aspect_ratio in ("9:16", "4:5", "2:3"):
            size = "1024x1536"
        endpoint = f"{root}/images/edits"
        files: dict[str, Any] = {
            "image": ("source.png", req.source_image_bytes, req.source_mime_type),
        }
        if req.mask_bytes and req.operation == AiImageEditOperation.EDIT:
            files["mask"] = ("mask.png", req.mask_bytes, "image/png")
        data_fields: dict[str, str] = {
            "model": model,
            "prompt": req.prompt or "Create a refined brand-consistent variation of this creative.",
            "n": str(max(1, min(4, req.num_variations))),
            "size": size,
        }
        if req.operation == AiImageEditOperation.VARIATION and model == "dall-e-2":
            endpoint = f"{root}/images/variations"
            data_fields.pop("prompt", None)
        try:
            async with self._client(req.timeout_seconds) as client:
                resp = await client.post(
                    endpoint,
                    headers={"Authorization": f"Bearer {api_key}"},
                    files=files,
                    data=data_fields,
                )
        except httpx.TimeoutException as exc:
            raise AiProviderError(
                "OpenAI image edit request timed out.",
                code="AI_TIMEOUT",
                status_code=status.HTTP_504_GATEWAY_TIMEOUT,
                provider_key=self.provider_key,
                retryable=True,
            ) from exc
        if resp.status_code >= 400:
            raise _translate_http_error(self.provider_key, resp)
        payload = resp.json()
        w, h = (int(x) for x in size.split("x"))
        outputs: list[AiImageOutput] = []
        for item in payload.get("data", []):
            raw_bytes = base64.b64decode(item["b64_json"]) if item.get("b64_json") else b""
            if raw_bytes:
                outputs.append(
                    AiImageOutput(
                        image_bytes=raw_bytes,
                        mime_type="image/png",
                        width=w,
                        height=h,
                        aspect_ratio=req.aspect_ratio,
                        revised_prompt=item.get("revised_prompt") or req.prompt,
                    )
                )
        return AiImageGenerationResponse(
            images=outputs, provider_key=self.provider_key, model_key=model, is_sandbox=False
        )

    async def generate_video(
        self,
        req: AiVideoGenerationRequest,
        *,
        api_key: str | None,
        base_url: str | None = None,
    ) -> AiVideoGenerationResponse:
        raise AiProviderError(
            "Video generation is not available on standard OpenAI adapter.",
            code="AI_VIDEO_CAPABILITY_UNAVAILABLE",
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            provider_key=self.provider_key,
        )

    async def check_health(
        self, *, api_key: str | None, base_url: str | None = None
    ) -> AiHealthCheckResult:
        if not api_key or api_key.startswith("your_"):
            return AiHealthCheckResult(
                healthy=False,
                status="UNCONFIGURED",
                sanitized_message="OPENAI_API_KEY not configured.",
            )
        t0 = time.monotonic()
        root = (base_url or "https://api.openai.com/v1").rstrip("/")
        try:
            async with self._client(8.0) as client:
                resp = await client.get(
                    f"{root}/models", headers={"Authorization": f"Bearer {api_key}"}
                )
            ms = int((time.monotonic() - t0) * 1000)
            if resp.status_code == 200:
                return AiHealthCheckResult(
                    healthy=True,
                    status="HEALTHY",
                    sanitized_message="OpenAI API connectivity verified.",
                    latency_ms=ms,
                )
            err = _translate_http_error(self.provider_key, resp)
            return AiHealthCheckResult(
                healthy=False, status=err.code, sanitized_message=err.message, latency_ms=ms
            )
        except httpx.TimeoutException:
            return AiHealthCheckResult(
                healthy=False, status="TIMEOUT", sanitized_message="OpenAI health check timed out."
            )


class AnthropicAiAdapter(AiProviderAdapterPort):
    """Anthropic Messages API adapter (api.anthropic.com/v1/messages)."""

    provider_key = "anthropic"

    def __init__(self, *, transport: httpx.AsyncBaseTransport | None = None) -> None:
        self._transport = transport

    def _client(self, timeout: float) -> httpx.AsyncClient:
        kw: dict[str, Any] = {"timeout": timeout}
        if self._transport is not None:
            kw["transport"] = self._transport
        return httpx.AsyncClient(**kw)

    async def generate_text(
        self, req: AiGenerationRequest, *, api_key: str | None, base_url: str | None = None
    ) -> AiGenerationResponse:
        if not api_key:
            raise AiProviderError(
                "Anthropic API key is not configured.",
                code="AI_PROVIDER_UNCONFIGURED",
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                provider_key=self.provider_key,
            )
        root = (base_url or "https://api.anthropic.com/v1").rstrip("/")
        body = {
            "model": req.model_key,
            "max_tokens": req.max_output_tokens,
            "temperature": req.temperature,
            "system": req.system_instructions,
            "messages": [{"role": "user", "content": req.user_prompt}],
        }
        try:
            async with self._client(req.timeout_seconds) as client:
                resp = await client.post(
                    f"{root}/messages",
                    headers={
                        "x-api-key": api_key,
                        "anthropic-version": "2023-06-01",
                        "Content-Type": "application/json",
                    },
                    json=body,
                )
        except httpx.TimeoutException as exc:
            raise AiProviderError(
                "Anthropic API request timed out.",
                code="AI_TIMEOUT",
                status_code=status.HTTP_504_GATEWAY_TIMEOUT,
                provider_key=self.provider_key,
                retryable=True,
            ) from exc
        if resp.status_code >= 400:
            raise _translate_http_error(self.provider_key, resp)
        data = resp.json()
        blocks = data.get("content") or []
        text = "\n".join(
            str(b.get("text", "")) for b in blocks if isinstance(b, dict) and b.get("text")
        ).strip()
        usage = data.get("usage", {})
        p_tok = int(usage.get("input_tokens") or 0)
        c_tok = int(usage.get("output_tokens") or 0)
        return AiGenerationResponse(
            text=text,
            structured_json=_try_parse_json(text) if req.response_format == "JSON" else None,
            prompt_tokens=p_tok,
            completion_tokens=c_tok,
            total_tokens=p_tok + c_tok,
            provider_key=self.provider_key,
            model_key=str(data.get("model") or req.model_key),
            finish_reason=str(data.get("stop_reason") or "end_turn"),
            is_sandbox=False,
        )

    async def generate_image(
        self,
        req: AiImageGenerationRequest,
        *,
        api_key: str | None,
        base_url: str | None = None,
    ) -> AiImageGenerationResponse:
        raise AiProviderError(
            "Anthropic adapter does not support image generation.",
            code="AI_CAPABILITY_UNSUPPORTED",
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            provider_key=self.provider_key,
        )

    async def generate_video(
        self,
        req: AiVideoGenerationRequest,
        *,
        api_key: str | None,
        base_url: str | None = None,
    ) -> AiVideoGenerationResponse:
        raise AiProviderError(
            "Anthropic adapter does not support video generation.",
            code="AI_VIDEO_CAPABILITY_UNAVAILABLE",
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            provider_key=self.provider_key,
        )

    async def check_health(
        self, *, api_key: str | None, base_url: str | None = None
    ) -> AiHealthCheckResult:
        if not api_key or api_key.startswith("your_"):
            return AiHealthCheckResult(
                healthy=False,
                status="UNCONFIGURED",
                sanitized_message="ANTHROPIC_API_KEY not configured.",
            )
        return AiHealthCheckResult(
            healthy=True,
            status="CONFIGURED",
            sanitized_message="Anthropic API key verified in configuration.",
        )


class StabilityAiAdapter(AiProviderAdapterPort):
    """Stability AI v2beta Image Generation adapter (api.stability.ai)."""

    provider_key = "stability"

    def __init__(self, *, transport: httpx.AsyncBaseTransport | None = None) -> None:
        self._transport = transport

    def _client(self, timeout: float) -> httpx.AsyncClient:
        kw: dict[str, Any] = {"timeout": timeout}
        if self._transport is not None:
            kw["transport"] = self._transport
        return httpx.AsyncClient(**kw)

    async def generate_text(
        self, req: AiGenerationRequest, *, api_key: str | None, base_url: str | None = None
    ) -> AiGenerationResponse:
        raise AiProviderError(
            "Stability AI adapter supports raster image generation only.",
            code="AI_CAPABILITY_UNSUPPORTED",
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            provider_key=self.provider_key,
        )

    async def generate_image(
        self,
        req: AiImageGenerationRequest,
        *,
        api_key: str | None,
        base_url: str | None = None,
    ) -> AiImageGenerationResponse:
        if not api_key:
            raise AiProviderError(
                "Stability AI API key is not configured.",
                code="AI_PROVIDER_UNCONFIGURED",
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                provider_key=self.provider_key,
            )
        root = (base_url or "https://api.stability.ai").rstrip("/")
        data_fields = {
            "prompt": req.prompt,
            "aspect_ratio": req.aspect_ratio,
            "output_format": "png",
        }
        if req.negative_prompt:
            data_fields["negative_prompt"] = req.negative_prompt
        if req.style_preset:
            data_fields["style_preset"] = req.style_preset
        try:
            async with self._client(req.timeout_seconds) as client:
                resp = await client.post(
                    f"{root}/v2beta/stable-image/generate/core",
                    headers={"Authorization": f"Bearer {api_key}", "Accept": "image/*"},
                    files={"none": ("", b"")},
                    data=data_fields,
                )
        except httpx.TimeoutException as exc:
            raise AiProviderError(
                "Stability AI request timed out.",
                code="AI_TIMEOUT",
                status_code=status.HTTP_504_GATEWAY_TIMEOUT,
                provider_key=self.provider_key,
                retryable=True,
            ) from exc
        if resp.status_code >= 400:
            raise _translate_http_error(self.provider_key, resp)
        return AiImageGenerationResponse(
            images=[
                AiImageOutput(
                    image_bytes=resp.content,
                    mime_type="image/png",
                    width=req.width,
                    height=req.height,
                    aspect_ratio=req.aspect_ratio,
                    revised_prompt=req.prompt,
                )
            ],
            provider_key=self.provider_key,
            model_key=req.model_key or "stable-image-core",
            is_sandbox=False,
        )

    async def operate_image(
        self,
        req: AiImageOperationRequest,
        *,
        api_key: str | None,
        base_url: str | None = None,
    ) -> AiImageGenerationResponse:
        if req.operation == AiImageEditOperation.RESIZE:
            raise AiProviderError(
                "Stability AI does not expose a dedicated resize endpoint; use local media resizing.",
                code="AI_CAPABILITY_UNSUPPORTED",
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                provider_key=self.provider_key,
            )
        if not api_key:
            raise AiProviderError(
                "Stability AI API key is not configured.",
                code="AI_PROVIDER_UNCONFIGURED",
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                provider_key=self.provider_key,
            )
        root = (base_url or "https://api.stability.ai").rstrip("/")
        files: dict[str, Any] = {
            "image": ("source.png", req.source_image_bytes, req.source_mime_type),
        }
        data_fields: dict[str, str] = {"output_format": "png"}
        if req.operation == AiImageEditOperation.REMOVE_BACKGROUND:
            endpoint = f"{root}/v2beta/stable-image/edit/remove-background"
        elif req.operation == AiImageEditOperation.ENHANCE_UPSCALE:
            endpoint = f"{root}/v2beta/stable-image/upscale/fast"
        elif req.operation == AiImageEditOperation.EXPAND_OUTPAINT:
            endpoint = f"{root}/v2beta/stable-image/edit/outpaint"
            data_fields.update(
                {
                    "left": str(max(0, req.expand_left)),
                    "right": str(max(0, req.expand_right)),
                    "up": str(max(0, req.expand_up)),
                    "down": str(max(0, req.expand_down)),
                }
            )
            if req.prompt:
                data_fields["prompt"] = req.prompt
        elif req.operation == AiImageEditOperation.EDIT:
            endpoint = f"{root}/v2beta/stable-image/edit/inpaint"
            data_fields["prompt"] = req.prompt or "Enhance creative composition"
            if req.mask_bytes:
                files["mask"] = ("mask.png", req.mask_bytes, "image/png")
            if req.negative_prompt:
                data_fields["negative_prompt"] = req.negative_prompt
        elif req.operation == AiImageEditOperation.VARIATION:
            endpoint = f"{root}/v2beta/stable-image/generate/sd3"
            data_fields["mode"] = "image-to-image"
            data_fields["strength"] = "0.65"
            data_fields["prompt"] = req.prompt or "Creative brand variation"
        else:
            raise AiProviderError(
                f"Stability AI does not support '{req.operation.value}'.",
                code="AI_CAPABILITY_UNSUPPORTED",
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                provider_key=self.provider_key,
            )
        try:
            async with self._client(req.timeout_seconds) as client:
                resp = await client.post(
                    endpoint,
                    headers={"Authorization": f"Bearer {api_key}", "Accept": "image/*"},
                    files=files,
                    data=data_fields,
                )
        except httpx.TimeoutException as exc:
            raise AiProviderError(
                "Stability AI operation timed out.",
                code="AI_TIMEOUT",
                status_code=status.HTTP_504_GATEWAY_TIMEOUT,
                provider_key=self.provider_key,
                retryable=True,
            ) from exc
        if resp.status_code >= 400:
            raise _translate_http_error(self.provider_key, resp)
        return AiImageGenerationResponse(
            images=[
                AiImageOutput(
                    image_bytes=resp.content,
                    mime_type="image/png",
                    width=req.target_width,
                    height=req.target_height,
                    aspect_ratio=req.aspect_ratio,
                    revised_prompt=req.prompt,
                )
            ],
            provider_key=self.provider_key,
            model_key=req.model_key or "stable-image-core",
            is_sandbox=False,
        )

    async def generate_video(
        self,
        req: AiVideoGenerationRequest,
        *,
        api_key: str | None,
        base_url: str | None = None,
    ) -> AiVideoGenerationResponse:
        raise AiProviderError(
            "Video generation is unavailable on the configured Stability image endpoint.",
            code="AI_VIDEO_CAPABILITY_UNAVAILABLE",
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            provider_key=self.provider_key,
        )

    async def check_health(
        self, *, api_key: str | None, base_url: str | None = None
    ) -> AiHealthCheckResult:
        if not api_key or api_key.startswith("your_"):
            return AiHealthCheckResult(
                healthy=False,
                status="UNCONFIGURED",
                sanitized_message="STABILITY_API_KEY not configured.",
            )
        return AiHealthCheckResult(
            healthy=True,
            status="CONFIGURED",
            sanitized_message="Stability AI key verified in configuration.",
        )


class ReplicateAiAdapter(AiProviderAdapterPort):
    """Replicate API adapter (api.replicate.com/v1/predictions) supporting FLUX/video when configured."""

    provider_key = "replicate"

    def __init__(self, *, transport: httpx.AsyncBaseTransport | None = None) -> None:
        self._transport = transport

    def _client(self, timeout: float) -> httpx.AsyncClient:
        kw: dict[str, Any] = {"timeout": timeout}
        if self._transport is not None:
            kw["transport"] = self._transport
        return httpx.AsyncClient(**kw)

    async def generate_text(
        self, req: AiGenerationRequest, *, api_key: str | None, base_url: str | None = None
    ) -> AiGenerationResponse:
        raise AiProviderError(
            "Replicate adapter is configured for visual media models only.",
            code="AI_CAPABILITY_UNSUPPORTED",
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            provider_key=self.provider_key,
        )

    async def generate_image(
        self,
        req: AiImageGenerationRequest,
        *,
        api_key: str | None,
        base_url: str | None = None,
    ) -> AiImageGenerationResponse:
        if not api_key:
            raise AiProviderError(
                "Replicate API token is not configured.",
                code="AI_PROVIDER_UNCONFIGURED",
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                provider_key=self.provider_key,
            )
        root = (base_url or "https://api.replicate.com/v1").rstrip("/")
        model = req.model_key or "black-forest-labs/flux-1.1-pro"
        try:
            async with self._client(req.timeout_seconds) as client:
                resp = await client.post(
                    f"{root}/models/{model}/predictions",
                    headers={
                        "Authorization": f"Bearer {api_key}",
                        "Content-Type": "application/json",
                        "Prefer": "wait=25",
                    },
                    json={"input": {"prompt": req.prompt, "aspect_ratio": req.aspect_ratio}},
                )
        except httpx.TimeoutException as exc:
            raise AiProviderError(
                "Replicate image request timed out.",
                code="AI_TIMEOUT",
                status_code=status.HTTP_504_GATEWAY_TIMEOUT,
                provider_key=self.provider_key,
                retryable=True,
            ) from exc
        if resp.status_code >= 400:
            raise _translate_http_error(self.provider_key, resp)
        data = resp.json()
        output = data.get("output")
        out_url = output[0] if isinstance(output, list) and output else output
        if not out_url:
            raise AiProviderError(
                "Replicate did not return a synchronous image artifact.",
                code="AI_ASYNC_PENDING",
                status_code=status.HTTP_502_BAD_GATEWAY,
                provider_key=self.provider_key,
                retryable=True,
            )
        return AiImageGenerationResponse(
            images=[
                AiImageOutput(
                    image_bytes=b"",
                    mime_type="image/png",
                    width=req.width,
                    height=req.height,
                    aspect_ratio=req.aspect_ratio,
                    revised_prompt=req.prompt,
                )
            ],
            provider_key=self.provider_key,
            model_key=model,
            raw_metadata={"prediction_id": data.get("id"), "external_output_url": out_url},
        )

    async def generate_video(
        self,
        req: AiVideoGenerationRequest,
        *,
        api_key: str | None,
        base_url: str | None = None,
    ) -> AiVideoGenerationResponse:
        if not api_key or api_key.startswith("your_"):
            raise AiProviderError(
                "Replicate API token not configured for video generation.",
                code="AI_VIDEO_CAPABILITY_UNAVAILABLE",
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                provider_key=self.provider_key,
            )
        root = (base_url or "https://api.replicate.com/v1").rstrip("/")
        model = req.model_key or "minimax/video-01"
        try:
            async with self._client(req.timeout_seconds) as client:
                resp = await client.post(
                    f"{root}/models/{model}/predictions",
                    headers={
                        "Authorization": f"Bearer {api_key}",
                        "Content-Type": "application/json",
                    },
                    json={"input": {"prompt": req.prompt}},
                )
        except httpx.TimeoutException as exc:
            raise AiProviderError(
                "Replicate video request timed out.",
                code="AI_TIMEOUT",
                status_code=status.HTTP_504_GATEWAY_TIMEOUT,
                provider_key=self.provider_key,
                retryable=True,
            ) from exc
        if resp.status_code >= 400:
            raise _translate_http_error(self.provider_key, resp)
        data = resp.json()
        return AiVideoGenerationResponse(
            external_job_id=str(data.get("id") or "pending"),
            status="QUEUED",
            provider_key=self.provider_key,
            model_key=model,
            duration_seconds=req.duration_seconds,
            is_sandbox=False,
        )

    async def check_health(
        self, *, api_key: str | None, base_url: str | None = None
    ) -> AiHealthCheckResult:
        if not api_key or api_key.startswith("your_"):
            return AiHealthCheckResult(
                healthy=False,
                status="UNCONFIGURED",
                sanitized_message="REPLICATE_API_TOKEN not configured.",
            )
        return AiHealthCheckResult(
            healthy=True,
            status="CONFIGURED",
            sanitized_message="Replicate token verified in configuration.",
        )


class FalAiAdapter(AiProviderAdapterPort):
    """Fal AI Adapter supporting ByteDance Seedance video, Audio SFX, and FFmpeg stitching."""

    provider_key = "fal_ai"

    async def generate_text(
        self,
        req: AiGenerationRequest,
        *,
        api_key: str | None,
        base_url: str | None = None,
    ) -> AiGenerationResponse:
        raise AiProviderError(
            "Fal AI does not provide text generation; use Gemini/OpenAI/Anthropic.",
            code="AI_CAPABILITY_UNSUPPORTED",
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            provider_key=self.provider_key,
        )

    async def generate_image(
        self,
        req: AiImageGenerationRequest,
        *,
        api_key: str | None,
        base_url: str | None = None,
    ) -> AiImageGenerationResponse:
        raise AiProviderError(
            "Fal AI image generation is not enabled on this adapter.",
            code="AI_CAPABILITY_UNSUPPORTED",
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            provider_key=self.provider_key,
        )

    async def _run_fal_endpoint(
        self,
        endpoint: str,
        payload: dict[str, Any],
        *,
        api_key: str,
        base_url: str | None = None,
        timeout_seconds: float = 60.0,
    ) -> dict[str, Any]:
        root = (base_url or "https://fal.run").rstrip("/")
        try:
            async with self._client(timeout_seconds) as client:
                resp = await client.post(
                    f"{root}/{endpoint.lstrip('/')}",
                    headers={
                        "Authorization": f"Key {api_key}",
                        "Content-Type": "application/json",
                    },
                    json=payload,
                )
        except httpx.TimeoutException as exc:
            raise AiProviderError(
                f"Fal AI request timed out for {endpoint}.",
                code="AI_TIMEOUT",
                status_code=status.HTTP_504_GATEWAY_TIMEOUT,
                provider_key=self.provider_key,
                retryable=True,
            ) from exc
        if resp.status_code >= 400:
            raise _translate_http_error(self.provider_key, resp)
        return resp.json()

    async def generate_video(
        self,
        req: AiVideoGenerationRequest,
        *,
        api_key: str | None,
        base_url: str | None = None,
    ) -> AiVideoGenerationResponse:
        if not api_key or api_key.startswith("your_"):
            raise AiProviderError(
                "Fal AI API key not configured for Seedance video generation.",
                code="AI_VIDEO_CAPABILITY_UNAVAILABLE",
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                provider_key=self.provider_key,
            )
        model = req.model_key or "fal-ai/bytedance/seedance/v1/lite/text-to-video"
        data = await self._run_fal_endpoint(
            model,
            {
                "prompt": req.prompt,
                "aspect_ratio": req.aspect_ratio or "9:16",
                "duration": str(req.duration_seconds or 5),
            },
            api_key=api_key,
            base_url=base_url,
            timeout_seconds=req.timeout_seconds,
        )
        video_obj = data.get("video") or {}
        video_url = video_obj.get("url") if isinstance(video_obj, dict) else None
        return AiVideoGenerationResponse(
            external_job_id=str(data.get("request_id") or data.get("seed") or "completed"),
            status="COMPLETED" if video_url else "QUEUED",
            video_url=video_url,
            provider_key=self.provider_key,
            model_key=model,
            duration_seconds=req.duration_seconds,
            is_sandbox=False,
        )

    async def generate_audio_sfx(
        self,
        *,
        prompt: str,
        duration_seconds: int = 10,
        model_key: str = "fal-ai/stable-audio",
        video_url: str | None = None,
        api_key: str | None = None,
        base_url: str | None = None,
        sandbox_mode: bool = False,
    ) -> dict[str, Any]:
        resolved_model = model_key or "fal-ai/stable-audio"
        if sandbox_mode or not api_key:
            digest = hashlib.sha256(
                f"sfx:{resolved_model}:{prompt}:{duration_seconds}".encode()
            ).hexdigest()[:12]
            return {
                "audio_url": f"https://sandbox.socionai.local/media/fal-sfx-{digest}.mp3",
                "model_key": resolved_model,
                "duration_seconds": duration_seconds,
                "is_sandbox": True,
            }
        payload: dict[str, Any] = {"prompt": prompt}
        if "mmaudio" in resolved_model and video_url:
            payload["video_url"] = video_url
            payload["duration"] = duration_seconds
        else:
            payload["seconds_total"] = duration_seconds
        data = await self._run_fal_endpoint(
            resolved_model,
            payload,
            api_key=api_key,
            base_url=base_url,
        )
        audio_file = data.get("audio_file") or data.get("audio") or data.get("video") or {}
        return {
            "audio_url": audio_file.get("url") if isinstance(audio_file, dict) else None,
            "model_key": resolved_model,
            "duration_seconds": duration_seconds,
            "is_sandbox": False,
        }

    async def stitch_video_audio(
        self,
        *,
        video_urls: list[str],
        audio_url: str | None = None,
        api_key: str | None = None,
        base_url: str | None = None,
        sandbox_mode: bool = False,
    ) -> dict[str, Any]:
        if sandbox_mode or not api_key:
            digest = hashlib.sha256(
                f"stitch:{'|'.join(video_urls)}:{audio_url or ''}".encode()
            ).hexdigest()[:12]
            return {
                "video_url": f"https://sandbox.socionai.local/media/seedance-final-{digest}.mp4",
                "model_key": "fal-ai/ffmpeg-api/compose",
                "is_sandbox": True,
            }
        tracks: list[dict[str, Any]] = [
            {
                "id": "video_track",
                "type": "video",
                "keyframes": [
                    {"url": u, "timestamp": i * 5, "duration": 5} for i, u in enumerate(video_urls)
                ],
            }
        ]
        if audio_url:
            tracks.append(
                {
                    "id": "audio_track",
                    "type": "audio",
                    "keyframes": [
                        {"url": audio_url, "timestamp": 0, "duration": len(video_urls) * 5}
                    ],
                }
            )
        data = await self._run_fal_endpoint(
            "fal-ai/ffmpeg-api/compose",
            {"tracks": tracks},
            api_key=api_key,
            base_url=base_url,
            timeout_seconds=120.0,
        )
        return {
            "video_url": data.get("video_url") or (data.get("video") or {}).get("url"),
            "model_key": "fal-ai/ffmpeg-api/compose",
            "is_sandbox": False,
        }

    async def check_health(
        self, *, api_key: str | None, base_url: str | None = None
    ) -> AiHealthCheckResult:
        if not api_key or api_key.startswith("your_"):
            return AiHealthCheckResult(
                healthy=False,
                status="UNCONFIGURED",
                sanitized_message="FAL_API_KEY not configured.",
            )
        return AiHealthCheckResult(
            healthy=True,
            status="CONFIGURED",
            sanitized_message="Fal AI key verified in configuration.",
        )


class SandboxDeterministicAiAdapter(AiProviderAdapterPort):
    """
    Deterministic Sandbox / Test Adapter enabled ONLY in development/testing/sandbox mode.
    Refuses fake video renders honestly unless sandbox explicitly tests video-unavailable gates.
    """

    provider_key = "sandbox_deterministic"

    def _check_fault(self, req_meta: dict[str, Any], scenario: str) -> None:
        forced = str(req_meta.get("sandbox_fault") or scenario or "healthy").lower()
        if forced in ("timeout", "simulate_timeout"):
            raise AiProviderError(
                "Simulated upstream AI provider timeout.",
                code="AI_TIMEOUT",
                status_code=status.HTTP_504_GATEWAY_TIMEOUT,
                provider_key=self.provider_key,
                retryable=True,
            )
        if forced in ("rate_limit", "simulate_rate_limit", "429"):
            raise AiProviderError(
                "Simulated upstream AI provider rate limit.",
                code="AI_RATE_LIMITED",
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                provider_key=self.provider_key,
                retryable=True,
                retry_after_seconds=30,
            )
        if forced in ("unavailable", "simulate_down", "503"):
            raise AiProviderError(
                "Simulated AI provider unavailability.",
                code="AI_PROVIDER_UNAVAILABLE",
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                provider_key=self.provider_key,
                retryable=True,
            )

    async def generate_text(
        self, req: AiGenerationRequest, *, api_key: str | None, base_url: str | None = None
    ) -> AiGenerationResponse:
        self._check_fault(req.metadata, str(req.metadata.get("sandbox_scenario", "healthy")))
        business_name = str(req.metadata.get("business_name") or "Verified Business")
        platform = str(req.metadata.get("platform") or "general")
        topic = str(req.metadata.get("topic") or "Customer Growth Campaign")
        cta = str(req.metadata.get("cta") or "Learn more on our website")
        language = str(req.metadata.get("language") or "en")
        mode = str(req.metadata.get("operation_type") or "TEXT_GENERATION")

        if mode == "DESIGN_GENERATION":
            payload = {
                "headline": f"{business_name}: {topic}",
                "subheadline": f"Tailored visual concept for {platform.upper()}",
                "cta": cta,
                "style_notes": f"Clean hierarchy with strong focal zone and brand-safe contrast for {business_name}.",
                "suggested_palette": ["#100D08", "#FBEEDB", "#E32200"],
                "layout_blocks": [
                    {"role": "background", "description": "Full-bleed brand surface"},
                    {"role": "headline", "text": f"{topic}"[:60]},
                    {"role": "cta", "text": cta[:32]},
                ],
            }
            text = json.dumps(payload)
        elif mode == "CREATIVE_RECOMMENDATIONS":
            payload = {
                "improved_brief": f"Highlight {topic} for {business_name} using clean brand framing and a single decisive CTA ({cta}).",
                "visual_concepts": [
                    f"Hero product/service showcase on neutral surface with {business_name} badge",
                    f"Split editorial layout pairing bold headline with {topic} visual focal point",
                ],
                "headlines": [
                    f"{topic} — Built by {business_name}",
                    f"Experience {topic} Today",
                    f"Why Customers Choose {business_name}",
                ],
                "ctas": [cta, "Explore More", "Book Your Session"],
                "color_recommendations": [
                    {
                        "role": "primary_accent",
                        "rationale": "Use your customer brand primary color strictly for CTA and key focal badges.",
                    },
                    {
                        "role": "surface_contrast",
                        "rationale": "Maintain >= 4.5:1 WCAG AA contrast between headline text and background overlay.",
                    },
                ],
                "improved_image_prompt": f"Editorial commercial photography of {topic} styled for {business_name}, balanced negative space for headline overlay, crisp natural studio lighting",
                "platform_recommendations": [
                    f"Keep key headline and brand logo inside the center 80% safe zone for {platform}.",
                ],
                "quality_checks": [
                    "Verify customer brand logo clear space and contrast before publishing.",
                    "Confirm promotional claims match verified catalogue pricing.",
                ],
                "explanation": f"Recommendations grounded in {business_name}'s brand profile, restrictions, and {platform} layout constraints.",
            }
            text = json.dumps(payload)
        elif mode == "LANDING_PAGE_CRO_AUDIT":
            target_url = str(req.metadata.get("url") or "https://example.com")
            payload = {
                "overall_score": 68,
                "dimension_scores": {
                    "value_proposition": 72,
                    "messaging_clarity": 66,
                    "cta_effectiveness": 61,
                    "trust_and_social_proof": 64,
                    "friction_and_ux": 75,
                },
                "roast_summary": (
                    f"The landing page ({target_url}) for {business_name} communicates a broad promise "
                    "above the fold, but buries the concrete outcome and relies on generic CTA wording. "
                    "Visitors have to scroll before seeing proof of results or why they should act now."
                ),
                "strengths": [
                    "Clean page structure with identifiable primary heading hierarchy.",
                    "Readable copy length without overwhelming walls of text.",
                    "Mobile viewport configuration is present.",
                ],
                "critical_blockers": [
                    "Hero headline focuses on features rather than a specific customer outcome.",
                    "Primary CTA lacks urgency and value-driven framing.",
                    "Social proof (logos, metrics, or testimonials) is missing near the primary conversion point.",
                ],
                "optimization_tips": [
                    {
                        "rank": 1,
                        "category": "Hero & Value Proposition",
                        "impact": "HIGH",
                        "title": "Lead with a measurable customer outcome in the H1",
                        "current_issue": "Current headline is generic and does not quantify who it is for or the core benefit.",
                        "recommended_fix": "Rewrite the H1 to state the target audience, core outcome, and time-to-value in under 12 words.",
                        "copy_rewrite": f"Grow Qualified Pipeline 2x Faster with {business_name}",
                    },
                    {
                        "rank": 2,
                        "category": "Call-to-Action",
                        "impact": "HIGH",
                        "title": "Replace generic button copy with value-oriented CTA",
                        "current_issue": "Generic CTAs like 'Submit' or 'Learn More' create uncertainty about what happens next.",
                        "recommended_fix": "Use specific, low-friction action text paired with a micro-reassurance line.",
                        "copy_rewrite": "Get My Free Audit — Takes 30 Seconds",
                    },
                    {
                        "rank": 3,
                        "category": "Social Proof",
                        "impact": "HIGH",
                        "title": "Place customer logos and 1 quantified testimonial above the fold",
                        "current_issue": "Visitors must scroll too far before seeing third-party validation.",
                        "recommended_fix": "Add a compact logo strip + 1 outcome metric directly beneath the hero CTA.",
                        "copy_rewrite": "Trusted by 400+ marketing teams · Avg. +34% conversion lift in 60 days",
                    },
                    {
                        "rank": 4,
                        "category": "Subheadline Clarity",
                        "impact": "MEDIUM",
                        "title": "Clarify how the product works in one scannable sentence",
                        "current_issue": "Subheadline uses abstract buzzwords instead of concrete mechanics.",
                        "recommended_fix": "Explain the mechanism and remove jargon.",
                        "copy_rewrite": "Connect your channels in 5 minutes and automate daily conversion insights.",
                    },
                    {
                        "rank": 5,
                        "category": "Form Friction",
                        "impact": "MEDIUM",
                        "title": "Reduce initial form fields to email + name only",
                        "current_issue": "Asking for phone/company size upfront increases abandonment.",
                        "recommended_fix": "Use progressive profiling after initial signup.",
                        "copy_rewrite": "Work Email * → Continue",
                    },
                    {
                        "rank": 6,
                        "category": "Visual Hierarchy",
                        "impact": "MEDIUM",
                        "title": "Consolidate competing hero links into one primary CTA",
                        "current_issue": "Multiple equal-weight links dilute click-through focus.",
                        "recommended_fix": "Make one high-contrast primary button and demote secondary actions to text links.",
                        "copy_rewrite": "Primary: Start Free Trial | Secondary text link: Watch 2-min demo",
                    },
                    {
                        "rank": 7,
                        "category": "Objection Handling",
                        "impact": "MEDIUM",
                        "title": "Add risk-reversal microcopy under the CTA",
                        "current_issue": "No mention of pricing transparency, cancellation, or setup effort.",
                        "recommended_fix": "Add a short reassurance line below the main button.",
                        "copy_rewrite": "No credit card required · Cancel anytime",
                    },
                    {
                        "rank": 8,
                        "category": "Scannability",
                        "impact": "LOW",
                        "title": "Convert dense benefit paragraphs into 3-bullet benefit cards",
                        "current_issue": "Mid-page copy blocks exceed 3 lines, reducing mobile scannability.",
                        "recommended_fix": "Break each benefit into a bold 4-word title + 1-line proof.",
                        "copy_rewrite": "Instant Audits: Spot conversion leaks in seconds.",
                    },
                    {
                        "rank": 9,
                        "category": "Accessibility & SEO",
                        "impact": "LOW",
                        "title": "Add descriptive alt text to all hero and feature images",
                        "current_issue": "Missing alt attributes hurt accessibility and image search indexing.",
                        "recommended_fix": "Describe the UI outcome shown in each screenshot.",
                        "copy_rewrite": "alt='Dashboard showing 34% landing page conversion lift'",
                    },
                    {
                        "rank": 10,
                        "category": "Closing Conversion",
                        "impact": "MEDIUM",
                        "title": "Repeat the primary CTA in a dedicated footer conversion band",
                        "current_issue": "Users who scroll to the bottom have to scroll back up to convert.",
                        "recommended_fix": "Add a closing CTA banner summarizing the core offer.",
                        "copy_rewrite": "Ready to lift conversions? Start your free audit today.",
                    },
                ],
            }
            text = json.dumps(payload)
        elif mode == "VIDEO_SCRIPT":
            payload: dict[str, Any] = {
                "title": f"{business_name} — {topic} Video Script",
                "duration_seconds": 30,
                "hook": f"Looking to elevate your experience with {business_name}?",
                "voiceover_script": (
                    f"Discover how {business_name} helps customers achieve reliable results around {topic}. "
                    f"Visit our team today — {cta}."
                ),
                "thumbnail_concept": f"Clean close-up of {business_name} flagship offering with bold headline text.",
                "scenes": [
                    {
                        "scene_number": 1,
                        "duration_sec": 5,
                        "visual": f"Opening wide shot introducing {business_name}",
                        "on_screen_text": topic[:48],
                        "voiceover": f"Meet {business_name}: crafted around {topic}.",
                    },
                    {
                        "scene_number": 2,
                        "duration_sec": 15,
                        "visual": "Close-up showcase of core service/product workflow",
                        "on_screen_text": "Built For Everyday Quality",
                        "voiceover": "Practical craftsmanship designed for modern customers.",
                    },
                    {
                        "scene_number": 3,
                        "duration_sec": 10,
                        "visual": "End-card featuring business logo and verified CTA",
                        "on_screen_text": cta,
                        "voiceover": f"{cta} with {business_name}.",
                    },
                ],
            }
            text = payload["voiceover_script"]
        elif mode == "BLOG_ARTICLE":
            payload = {
                "title": f"{topic}: A Practical Guide from {business_name}",
                "meta_title": f"{topic} | {business_name}"[:60],
                "meta_description": f"Explore actionable guidance on {topic} by {business_name}. {cta}."[
                    :155
                ],
                "outline": [
                    "Introduction",
                    f"Why {topic} Matters",
                    "Actionable Steps",
                    "Frequently Asked Questions",
                ],
                "seo_keywords": [topic.lower(), business_name.lower(), "customer experience"],
                "internal_links": ["/products", "/locations", "/contact"],
                "faqs": [
                    {
                        "question": f"How does {business_name} approach {topic}?",
                        "answer": "Our team focuses on verified specifications and customer clarity.",
                    }
                ],
                "body": (
                    f"# {topic}: Practical Guidance by {business_name}\n\n"
                    f"## Why {topic} Matters Today\n"
                    f"Customers evaluating {business_name} seek clear information about {topic}.\n\n"
                    f"## Key Steps Forward\n"
                    f"Review verified product specifications directly with our specialists before ordering. {cta}."
                ),
            }
            text = payload["body"]
        else:
            payload = {
                "headline": f"{business_name}: {topic}",
                "body": (
                    f"[{language.upper()} · {platform.upper()} Draft] Discover {topic} with {business_name}. "
                    f"Crafted strictly around your verified brand identity and guidelines. {cta}."
                ),
                "call_to_action": cta,
                "hashtags": ["#LocalBusiness", "#BrandStory", "#Growth"]
                if platform
                not in ("google_business_profile", "pinterest", "whatsapp", "blog", "seo")
                else [],
                "seo_keywords": [topic.lower(), business_name.lower()],
            }
            text = payload["body"]

        if mode == "REFINEMENT" and req.metadata.get("refine_action"):
            act = str(req.metadata["refine_action"])
            base_body = str(req.metadata.get("source_body") or text)
            if act == "SHORTEN":
                text = f"{base_body[:140].rstrip()}."
            elif act == "TRANSLATE":
                target_lang = str(req.metadata.get("target_language") or language).upper()
                text = f"[{target_lang} Translation Draft] {base_body}"
            else:
                text = f"[{act.replace('_', ' ').title()}] {base_body}"
            payload["body"] = text

        prompt_toks = max(24, len(req.user_prompt.split()) * 2)
        comp_toks = max(32, len(text.split()) * 2)
        return AiGenerationResponse(
            text=text,
            structured_json=payload,
            prompt_tokens=prompt_toks,
            completion_tokens=comp_toks,
            total_tokens=prompt_toks + comp_toks,
            provider_key=str(req.metadata.get("routed_provider_key") or self.provider_key),
            model_key=req.model_key or "sandbox-creative-v1",
            finish_reason="STOP",
            is_sandbox=True,
        )

    async def generate_image(
        self,
        req: AiImageGenerationRequest,
        *,
        api_key: str | None,
        base_url: str | None = None,
    ) -> AiImageGenerationResponse:
        self._check_fault(req.metadata, str(req.metadata.get("sandbox_scenario", "healthy")))
        digest = hashlib.sha256(req.prompt.encode("utf-8")).digest()
        outputs: list[AiImageOutput] = []
        count = max(1, min(3, req.num_variations))
        for idx in range(count):
            rgb = (
                40 + (digest[idx] % 160),
                50 + (digest[idx + 3] % 150),
                60 + (digest[idx + 6] % 140),
            )
            png_bytes = _generate_valid_png_bytes(req.width // 8, req.height // 8, rgb=rgb)
            outputs.append(
                AiImageOutput(
                    image_bytes=png_bytes,
                    mime_type="image/png",
                    width=req.width,
                    height=req.height,
                    aspect_ratio=req.aspect_ratio,
                    revised_prompt=f"{req.prompt} [Sandbox Preview #{idx + 1}]",
                    seed=1000 + idx,
                )
            )
        return AiImageGenerationResponse(
            images=outputs,
            provider_key=str(req.metadata.get("routed_provider_key") or self.provider_key),
            model_key=req.model_key or "sandbox-image-v1",
            is_sandbox=True,
        )

    async def generate_video(
        self,
        req: AiVideoGenerationRequest,
        *,
        api_key: str | None,
        base_url: str | None = None,
    ) -> AiVideoGenerationResponse:
        raise AiProviderError(
            "Video generation is not configured by default. Use Video Scripts & Storyboards or configure a supported video provider.",
            code="AI_VIDEO_CAPABILITY_UNAVAILABLE",
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            provider_key=self.provider_key,
            retryable=False,
        )

    async def check_health(
        self, *, api_key: str | None, base_url: str | None = None
    ) -> AiHealthCheckResult:
        return AiHealthCheckResult(
            healthy=True,
            status="HEALTHY",
            sanitized_message="Deterministic AI Sandbox Gateway operational.",
            latency_ms=2,
        )

    async def operate_image(
        self,
        req: AiImageOperationRequest,
        *,
        api_key: str | None,
        base_url: str | None = None,
    ) -> AiImageGenerationResponse:
        self._check_fault(req.metadata, str(req.metadata.get("sandbox_scenario", "healthy")))
        routed_provider = str(req.metadata.get("routed_provider_key") or "stability")
        supported_by_provider: dict[str, set[AiImageEditOperation]] = {
            "stability": {
                AiImageEditOperation.VARIATION,
                AiImageEditOperation.EDIT,
                AiImageEditOperation.REMOVE_BACKGROUND,
                AiImageEditOperation.ENHANCE_UPSCALE,
                AiImageEditOperation.EXPAND_OUTPAINT,
            },
            "openai": {
                AiImageEditOperation.VARIATION,
                AiImageEditOperation.EDIT,
            },
            "replicate": set(),
            "sandbox_deterministic": {
                AiImageEditOperation.VARIATION,
                AiImageEditOperation.EDIT,
                AiImageEditOperation.REMOVE_BACKGROUND,
                AiImageEditOperation.ENHANCE_UPSCALE,
                AiImageEditOperation.EXPAND_OUTPAINT,
            },
        }
        allowed_ops = supported_by_provider.get(routed_provider, set())
        if req.operation not in allowed_ops:
            raise AiProviderError(
                f"Provider '{routed_provider}' does not support '{req.operation.value}'.",
                code="AI_CAPABILITY_UNSUPPORTED",
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                provider_key=routed_provider,
            )
        seed_input = (
            f"{req.operation.value}:{req.prompt or ''}:{len(req.source_image_bytes)}".encode(
                "utf-8"
            )
        )
        digest = hashlib.sha256(seed_input).digest()
        outputs: list[AiImageOutput] = []
        count = max(1, min(3, req.num_variations))
        for idx in range(count):
            rgb = (
                50 + (digest[idx] % 150),
                60 + (digest[idx + 2] % 140),
                70 + (digest[idx + 4] % 130),
            )
            w = max(64, req.target_width)
            h = max(64, req.target_height)
            png_bytes = _generate_valid_png_bytes(max(16, w // 8), max(16, h // 8), rgb=rgb)
            outputs.append(
                AiImageOutput(
                    image_bytes=png_bytes,
                    mime_type="image/png",
                    width=w,
                    height=h,
                    aspect_ratio=req.aspect_ratio,
                    revised_prompt=f"[{req.operation.value}] {req.prompt or 'Brand visual'}",
                    seed=2000 + idx,
                )
            )
        return AiImageGenerationResponse(
            images=outputs,
            provider_key=routed_provider,
            model_key=req.model_key or "sandbox-image-edit-v1",
            is_sandbox=True,
        )
