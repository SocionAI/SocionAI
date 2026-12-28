"""
AI Provider Registry, System Prompt Seeding, Cost Calculation, Circuit Breaker & Failover Gateway.
Enforces ordered multi-provider fallback, exponential retries on transient errors, and strict
separation between verified pricing and unconfigured pricing.
"""

from __future__ import annotations

import asyncio
import random
import uuid
from decimal import Decimal
from typing import Any

from fastapi import status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.logging import get_logger
from app.core.redis import get_redis_client
from app.core.security import decrypt_aes_256_gcm, derive_aes_256_key
from app.modules.ai_engine.adapters import (
    AnthropicAiAdapter,
    FalAiAdapter,
    GeminiAiAdapter,
    OpenAiAdapter,
    ReplicateAiAdapter,
    SandboxDeterministicAiAdapter,
    StabilityAiAdapter,
)
from app.modules.ai_engine.models import (
    AiModality,
    AiModel,
    AiModelCapability,
    AiPromptCategory,
    AiProvider,
    AiProviderConfiguration,
    AiProviderHealthStatus,
    AiSystemPromptTemplate,
)
from app.modules.ai_engine.ports import (
    OPERATION_CAPABILITY_MAP,
    AiGenerationRequest,
    AiGenerationResponse,
    AiImageGenerationRequest,
    AiImageGenerationResponse,
    AiImageOperationRequest,
    AiProviderAdapterPort,
    AiProviderError,
    AiVideoGenerationRequest,
    AiVideoGenerationResponse,
)

logger = get_logger("SocionAI.ai_engine.gateway")

_ADAPTERS: dict[str, AiProviderAdapterPort] = {
    "gemini": GeminiAiAdapter(),
    "openai": OpenAiAdapter(),
    "anthropic": AnthropicAiAdapter(),
    "stability": StabilityAiAdapter(),
    "replicate": ReplicateAiAdapter(),
    "fal_ai": FalAiAdapter(),
    "sandbox_deterministic": SandboxDeterministicAiAdapter(),
}


def get_adapter_for_provider(provider_key: str) -> AiProviderAdapterPort | None:
    return _ADAPTERS.get(provider_key)


DEFAULT_PROVIDERS_SPEC: tuple[dict[str, Any], ...] = (
    {
        "provider_key": "gemini",
        "display_name": "Google Gemini AI",
        "vendor_name": "Google DeepMind / Vertex AI",
        "adapter_class": "GeminiAiAdapter",
        "description": "Primary high-context text, JSON structuring, summarization, and script synthesis.",
        "api_base_url": "https://generativelanguage.googleapis.com/v1beta",
        "auth_header_name": "x-goog-api-key",
        "requires_api_key": True,
        "supports_text": True,
        "supports_structured_json": True,
        "supports_image": False,
        "supports_video": False,
        "default_priority": 10,
        "models": [
            {
                "model_key": "gemini-2.5-pro",
                "display_name": "Gemini 2.5 Pro",
                "modality": AiModality.TEXT.value,
                "max_context_tokens": 1000000,
                "max_output_tokens": 8192,
                "is_default_for_modality": True,
                "caps": [
                    "text_generation",
                    "structured_json",
                    "summarization",
                    "translation",
                    "platform_adaptation",
                    "script_storyboard",
                    "design_generation",
                    "creative_recommendations",
                ],
            },
            {
                "model_key": "gemini-2.5-flash",
                "display_name": "Gemini 2.5 Flash",
                "modality": AiModality.TEXT.value,
                "max_context_tokens": 1000000,
                "max_output_tokens": 8192,
                "is_default_for_modality": False,
                "caps": [
                    "text_generation",
                    "structured_json",
                    "translation",
                    "platform_adaptation",
                    "design_generation",
                    "creative_recommendations",
                ],
            },
        ],
    },
    {
        "provider_key": "openai",
        "display_name": "OpenAI Platform",
        "vendor_name": "OpenAI",
        "adapter_class": "OpenAiAdapter",
        "description": "Secondary text fallback & optional GPT Image generation via official REST API.",
        "api_base_url": "https://api.openai.com/v1",
        "auth_header_name": "Authorization",
        "requires_api_key": True,
        "supports_text": True,
        "supports_structured_json": True,
        "supports_image": True,
        "supports_video": False,
        "default_priority": 20,
        "models": [
            {
                "model_key": "gpt-4o",
                "display_name": "OpenAI GPT-4o",
                "modality": AiModality.TEXT.value,
                "max_context_tokens": 128000,
                "max_output_tokens": 4096,
                "is_default_for_modality": False,
                "caps": [
                    "text_generation",
                    "structured_json",
                    "summarization",
                    "translation",
                    "platform_adaptation",
                    "design_generation",
                    "creative_recommendations",
                ],
            },
            {
                "model_key": "gpt-image-1",
                "display_name": "OpenAI GPT Image 1",
                "modality": AiModality.IMAGE.value,
                "max_context_tokens": 32000,
                "max_output_tokens": 0,
                "supported_aspect_ratios": ["1:1", "4:5", "16:9", "9:16"],
                "supported_resolutions": ["1024x1024", "1792x1024", "1024x1792"],
                "is_default_for_modality": False,
                "caps": ["image_generation", "image_variations", "image_editing"],
            },
        ],
    },
    {
        "provider_key": "anthropic",
        "display_name": "Anthropic Claude",
        "vendor_name": "Anthropic",
        "adapter_class": "AnthropicAiAdapter",
        "description": "Tertiary brand-nuanced long-form writing and editing fallback model.",
        "api_base_url": "https://api.anthropic.com/v1",
        "auth_header_name": "x-api-key",
        "requires_api_key": True,
        "supports_text": True,
        "supports_structured_json": True,
        "supports_image": False,
        "supports_video": False,
        "default_priority": 30,
        "models": [
            {
                "model_key": "claude-3-5-sonnet-latest",
                "display_name": "Claude 3.5 Sonnet",
                "modality": AiModality.TEXT.value,
                "max_context_tokens": 200000,
                "max_output_tokens": 8192,
                "is_default_for_modality": False,
                "caps": [
                    "text_generation",
                    "structured_json",
                    "summarization",
                    "translation",
                    "content_improvement",
                ],
            }
        ],
    },
    {
        "provider_key": "stability",
        "display_name": "Stability AI",
        "vendor_name": "Stability AI",
        "adapter_class": "StabilityAiAdapter",
        "description": "Photorealistic marketing imagery & multi-aspect-ratio visual generation.",
        "api_base_url": "https://api.stability.ai",
        "auth_header_name": "Authorization",
        "requires_api_key": True,
        "supports_text": False,
        "supports_structured_json": False,
        "supports_image": True,
        "supports_video": False,
        "default_priority": 15,
        "models": [
            {
                "model_key": "stable-image-core",
                "display_name": "Stable Image Core v2beta",
                "modality": AiModality.IMAGE.value,
                "max_context_tokens": 4096,
                "max_output_tokens": 0,
                "supported_aspect_ratios": ["1:1", "4:5", "2:3", "9:16", "16:9", "21:9"],
                "supported_resolutions": [
                    "1024x1024",
                    "896x1120",
                    "1344x768",
                    "768x1344",
                    "1280x720",
                    "1536x640",
                ],
                "is_default_for_modality": True,
                "caps": [
                    "image_generation",
                    "image_variations",
                    "brand_visuals",
                    "image_editing",
                    "background_removal",
                    "image_enhancement",
                    "image_expansion",
                ],
            }
        ],
    },
    {
        "provider_key": "replicate",
        "display_name": "Replicate",
        "vendor_name": "Replicate",
        "adapter_class": "ReplicateAiAdapter",
        "description": "FLUX image generation and optional external video prediction models when licensed.",
        "api_base_url": "https://api.replicate.com/v1",
        "auth_header_name": "Authorization",
        "requires_api_key": True,
        "supports_text": False,
        "supports_structured_json": False,
        "supports_image": True,
        "supports_video": False,  # Enabled only when tenant/admin explicitly configures & verifies video model
        "default_priority": 40,
        "models": [
            {
                "model_key": "black-forest-labs/flux-1.1-pro",
                "display_name": "FLUX 1.1 Pro",
                "modality": AiModality.IMAGE.value,
                "max_context_tokens": 4096,
                "max_output_tokens": 0,
                "supported_aspect_ratios": ["1:1", "4:5", "9:16", "16:9"],
                "supported_resolutions": ["1024x1024", "896x1120", "1344x768"],
                "is_default_for_modality": False,
                "caps": ["image_generation"],
            },
            {
                "model_key": "minimax/video-01",
                "display_name": "Replicate Video Generation (Requires Token)",
                "modality": AiModality.VIDEO.value,
                "max_context_tokens": 4096,
                "max_output_tokens": 0,
                "supported_aspect_ratios": ["16:9", "9:16"],
                "supported_resolutions": ["1280x720"],
                "is_default_for_modality": False,
                "is_active": False,  # Honest default: disabled until explicitly activated with valid credentials
                "caps": ["video_text_to_video", "video_image_to_video"],
            },
        ],
    },
    {
        "provider_key": "fal_ai",
        "display_name": "Fal AI (Seedance + Audio + FFmpeg)",
        "vendor_name": "Fal AI / ByteDance Seedance",
        "adapter_class": "FalAiAdapter",
        "description": "ByteDance Seedance video generation, Fal AI audio/SFX synthesis, and FFmpeg video+audio stitching.",
        "api_base_url": "https://fal.run",
        "auth_header_name": "Authorization",
        "requires_api_key": True,
        "supports_text": False,
        "supports_structured_json": False,
        "supports_image": False,
        "supports_video": True,
        "default_priority": 45,
        "models": [
            {
                "model_key": "fal-ai/bytedance/seedance/v1/lite/text-to-video",
                "display_name": "Seedance 1.0 Lite (Text-to-Video)",
                "modality": AiModality.VIDEO.value,
                "max_context_tokens": 4096,
                "max_output_tokens": 0,
                "supported_aspect_ratios": ["9:16", "16:9", "1:1"],
                "supported_resolutions": ["720x1280", "1280x720"],
                "is_default_for_modality": True,
                "is_active": True,
                "caps": ["video_text_to_video", "video_image_to_video"],
            },
        ],
    },
)


DEFAULT_SYSTEM_PROMPTS: tuple[dict[str, Any], ...] = tuple(
    {
        "template_key": f"default_{cat.value.lower()}",
        "name": f"Default {cat.value.replace('_', ' ').title()}",
        "category": cat.value,
        "description": f"Built-in SocionAI template for {cat.value.replace('_', ' ').lower()}.",
        "system_instructions": (
            "You are a brand-governed marketing copywriter assistant. Strictly adhere to verified customer "
            "business facts, highlight unverified factual claims clearly, never confuse SocionAI branding with the customer's "
            "brand, and never invent certifications, discounts, or prices."
        ),
        "user_prompt_template": "Create {category} content for platform {platform} about {topic} tailored to {audience}.",
        "variables_schema_json": ["topic", "platform", "audience", "tone", "language"],
        "output_format": "JSON"
        if cat
        in (
            AiPromptCategory.BLOG_ARTICLE,
            AiPromptCategory.VIDEO_SCRIPT,
            AiPromptCategory.VIDEO_STORYBOARD,
        )
        else "TEXT",
    }
    for cat in AiPromptCategory
)


async def seed_ai_catalog(db: AsyncSession) -> None:
    """Idempotently populates global AI providers, models, capabilities, and built-in prompts."""
    for p_spec in DEFAULT_PROVIDERS_SPEC:
        prov = (
            await db.execute(
                select(AiProvider).where(AiProvider.provider_key == p_spec["provider_key"])
            )
        ).scalar_one_or_none()
        if prov is None:
            prov = AiProvider(
                id=uuid.uuid4(),
                provider_key=p_spec["provider_key"],
                display_name=p_spec["display_name"],
                vendor_name=p_spec["vendor_name"],
                adapter_class=p_spec["adapter_class"],
                description=p_spec["description"],
                api_base_url=p_spec["api_base_url"],
                auth_header_name=p_spec["auth_header_name"],
                requires_api_key=p_spec["requires_api_key"],
                supports_text=p_spec["supports_text"],
                supports_structured_json=p_spec["supports_structured_json"],
                supports_image=p_spec["supports_image"],
                supports_video=p_spec["supports_video"],
                health_status=AiProviderHealthStatus.UNCONFIGURED.value,
                default_priority=p_spec["default_priority"],
            )
            db.add(prov)
            await db.flush()

        for m_spec in p_spec["models"]:
            model = (
                await db.execute(
                    select(AiModel).where(
                        AiModel.provider_key == p_spec["provider_key"],
                        AiModel.model_key == m_spec["model_key"],
                    )
                )
            ).scalar_one_or_none()
            if model is None:
                model = AiModel(
                    id=uuid.uuid4(),
                    provider_id=prov.id,
                    provider_key=p_spec["provider_key"],
                    model_key=m_spec["model_key"],
                    display_name=m_spec["display_name"],
                    modality=m_spec["modality"],
                    max_context_tokens=m_spec["max_context_tokens"],
                    max_output_tokens=m_spec["max_output_tokens"],
                    supported_aspect_ratios=m_spec.get("supported_aspect_ratios", []),
                    supported_resolutions=m_spec.get("supported_resolutions", []),
                    is_default_for_modality=bool(m_spec.get("is_default_for_modality", False)),
                    is_active=bool(m_spec.get("is_active", True)),
                    pricing_verified=False,
                )
                db.add(model)
                await db.flush()

            for cap in m_spec.get("caps", []):
                exists_cap = (
                    await db.execute(
                        select(AiModelCapability).where(
                            AiModelCapability.model_id == model.id,
                            AiModelCapability.capability_key == cap,
                        )
                    )
                ).scalar_one_or_none()
                if exists_cap is None:
                    db.add(
                        AiModelCapability(
                            id=uuid.uuid4(),
                            model_id=model.id,
                            capability_key=cap,
                            is_supported=True,
                        )
                    )

    for tpl in DEFAULT_SYSTEM_PROMPTS:
        existing_tpl = (
            await db.execute(
                select(AiSystemPromptTemplate).where(
                    AiSystemPromptTemplate.template_key == tpl["template_key"]
                )
            )
        ).scalar_one_or_none()
        if existing_tpl is None:
            db.add(
                AiSystemPromptTemplate(
                    id=uuid.uuid4(),
                    template_key=tpl["template_key"],
                    name=tpl["name"],
                    category=tpl["category"],
                    description=tpl["description"],
                    system_instructions=tpl["system_instructions"],
                    user_prompt_template=tpl["user_prompt_template"],
                    variables_schema_json=tpl["variables_schema_json"],
                    output_format=tpl["output_format"],
                )
            )
    await db.flush()


def resolve_env_api_key(provider_key: str) -> str | None:
    settings = get_settings()
    mapping = {
        "gemini": settings.GEMINI_API_KEY,
        "openai": settings.OPENAI_API_KEY,
        "anthropic": settings.ANTHROPIC_API_KEY,
        "stability": settings.STABILITY_API_KEY,
        "replicate": settings.REPLICATE_API_TOKEN,
        "fal_ai": settings.FAL_API_KEY,
    }
    raw = (mapping.get(provider_key) or "").strip()
    if not raw or raw.startswith("your_") or raw.startswith("mock_"):
        return None
    return raw


def decrypt_platform_api_key(provider: AiProvider | None) -> str | None:
    if provider is None or not getattr(provider, "platform_api_key_encrypted", None):
        return None
    settings = get_settings()
    keys_by_ver = {settings.AES_KEY_VERSION: derive_aes_256_key(settings.AES_SECRET_KEY)}
    for ver, raw in (settings.AES_ROTATION_KEYS or {}).items():
        keys_by_ver[ver] = derive_aes_256_key(raw)
    aad = f"platform:{provider.provider_key}:ai_key".encode("utf-8")
    plaintext, _ = decrypt_aes_256_gcm(provider.platform_api_key_encrypted, keys_by_ver, aad=aad)
    return plaintext


async def resolve_platform_api_key(db: AsyncSession, provider_key: str) -> str | None:
    env_key = resolve_env_api_key(provider_key)
    if env_key:
        return env_key
    prov = (
        await db.execute(select(AiProvider).where(AiProvider.provider_key == provider_key))
    ).scalar_one_or_none()
    return decrypt_platform_api_key(prov)


def decrypt_org_api_key(
    cfg: AiProviderConfiguration | None, *, organization_id: uuid.UUID
) -> str | None:
    if cfg is None or not cfg.api_key_encrypted:
        return None
    settings = get_settings()
    keys_by_ver = {settings.AES_KEY_VERSION: derive_aes_256_key(settings.AES_SECRET_KEY)}
    for ver, raw in (settings.AES_ROTATION_KEYS or {}).items():
        keys_by_ver[ver] = derive_aes_256_key(raw)
    aad = f"{organization_id}:{cfg.provider_key}".encode("utf-8")
    plaintext, _ = decrypt_aes_256_gcm(cfg.api_key_encrypted, keys_by_ver, aad=aad)
    return plaintext


def compute_verified_cost_usd(
    model: AiModel | None,
    *,
    prompt_tokens: int = 0,
    completion_tokens: int = 0,
    media_units: int = 0,
) -> tuple[Decimal | None, bool]:
    """Calculates estimated USD cost strictly when pricing_verified=True; returns None otherwise."""
    if model is None or not model.pricing_verified:
        return None, False
    total = Decimal("0.000000")
    if model.input_cost_per_1m_usd is not None and prompt_tokens > 0:
        total += (Decimal(prompt_tokens) / Decimal("1000000")) * Decimal(
            model.input_cost_per_1m_usd
        )
    if model.output_cost_per_1m_usd is not None and completion_tokens > 0:
        total += (Decimal(completion_tokens) / Decimal("1000000")) * Decimal(
            model.output_cost_per_1m_usd
        )
    if model.unit_cost_usd is not None and media_units > 0:
        total += Decimal(media_units) * Decimal(model.unit_cost_usd)
    return total.quantize(Decimal("0.000001")), True


async def _is_provider_circuit_open(provider_key: str) -> bool:
    try:
        redis_client = get_redis_client()
        val = await redis_client.get(f"SocionAI:ai:circuit:{provider_key}")
        return val == "OPEN"
    except Exception:
        return False


async def _record_provider_outcome(provider_key: str, *, success: bool) -> None:
    try:
        redis_client = get_redis_client()
        fail_key = f"SocionAI:ai:failures:{provider_key}"
        circ_key = f"SocionAI:ai:circuit:{provider_key}"
        if success:
            await redis_client.delete(fail_key, circ_key)
        else:
            cnt = await redis_client.incr(fail_key)
            if cnt == 1:
                await redis_client.expire(fail_key, 300)
            if cnt >= 5:
                await redis_client.set(circ_key, "OPEN", ex=120)
    except Exception:
        logger.debug(f"AI circuit telemetry fallback for {provider_key}")


async def _load_provider_configs_by_key(
    db: AsyncSession, *, organization_id: uuid.UUID
) -> dict[str, AiProviderConfiguration]:
    rows = list(
        (
            await db.execute(
                select(AiProviderConfiguration).where(
                    AiProviderConfiguration.organization_id == organization_id,
                    AiProviderConfiguration.is_deleted.is_(False),
                )
            )
        )
        .scalars()
        .all()
    )
    return {r.provider_key: r for r in rows}


async def execute_text_with_failover(
    db: AsyncSession,
    *,
    organization_id: uuid.UUID,
    request: AiGenerationRequest,
    preferred_provider_key: str | None = None,
) -> tuple[AiGenerationResponse, list[dict[str, Any]]]:
    """
    Executes text/JSON generation with priority order, retry backoff on transient errors,
    circuit-breaker awareness, and deterministic sandbox routing in sandbox/test mode.
    """
    settings = get_settings()
    configs = await _load_provider_configs_by_key(db, organization_id=organization_id)

    order: list[str] = []
    if preferred_provider_key:
        order.append(preferred_provider_key)
    for key in [settings.AI_PRIMARY_TEXT_PROVIDER, *settings.AI_FALLBACK_TEXT_PROVIDERS]:
        if key and key not in order:
            order.append(key)

    trail: list[dict[str, Any]] = []
    last_error: AiProviderError | None = None
    is_sandbox = bool(
        settings.ENABLE_SANDBOX_MODE
        or settings.ENVIRONMENT in ("development", "testing", "sandbox")
    )

    for pkey in order:
        cfg = configs.get(pkey)
        if cfg is not None and not cfg.is_enabled:
            trail.append({"provider_key": pkey, "status": "SKIPPED_DISABLED"})
            continue

        api_key = decrypt_org_api_key(
            cfg, organization_id=organization_id
        ) or await resolve_platform_api_key(db, pkey)
        if api_key:
            adapter = _ADAPTERS.get(pkey)
        elif is_sandbox:
            adapter = _ADAPTERS["sandbox_deterministic"]
        else:
            trail.append({"provider_key": pkey, "status": "UNCONFIGURED_NO_KEY"})
            continue

        if adapter is None:
            continue

        if await _is_provider_circuit_open(pkey) and not is_sandbox:
            trail.append({"provider_key": pkey, "status": "SKIPPED_CIRCUIT_OPEN"})
            continue

        model_key = (
            request.model_key
            or (cfg.preferred_model_key if cfg else None)
            or {
                "gemini": "gemini-2.5-pro",
                "openai": "gpt-4o",
                "anthropic": "claude-3-5-sonnet-latest",
            }.get(pkey, "gemini-2.5-pro")
        )

        timeout_s = cfg.timeout_seconds if cfg else settings.AI_DEFAULT_TIMEOUT_SECONDS
        max_retries = cfg.max_retries if cfg else settings.AI_MAX_RETRIES

        for attempt in range(1, max(1, max_retries) + 1):
            req_copy = AiGenerationRequest(
                model_key=model_key,
                system_instructions=request.system_instructions,
                user_prompt=request.user_prompt,
                temperature=request.temperature,
                max_output_tokens=request.max_output_tokens,
                response_format=request.response_format,
                timeout_seconds=timeout_s,
                metadata={
                    **request.metadata,
                    "routed_provider_key": pkey,
                    "sandbox_scenario": settings.AI_SANDBOX_SCENARIO,
                },
            )
            try:
                res = await adapter.generate_text(
                    req_copy,
                    api_key=api_key,
                    base_url=cfg.custom_base_url if cfg else None,
                )
                await _record_provider_outcome(pkey, success=True)
                trail.append(
                    {
                        "provider_key": pkey,
                        "model_key": res.model_key,
                        "status": "SUCCEEDED",
                        "attempt": attempt,
                        "sandbox": res.is_sandbox,
                    }
                )
                return res, trail
            except AiProviderError as exc:
                last_error = exc
                await _record_provider_outcome(pkey, success=False)
                trail.append(
                    {
                        "provider_key": pkey,
                        "model_key": model_key,
                        "status": exc.code,
                        "attempt": attempt,
                    }
                )
                if exc.retryable and attempt < max_retries:
                    await asyncio.sleep(
                        min(0.25, 0.05 * (2 ** (attempt - 1)) + random.uniform(0, 0.05))
                    )
                    continue
                break

    if last_error is not None:
        raise last_error
    raise AiProviderError(
        "No configured or healthy AI text provider available. Configure an API key in AI Settings.",
        code="AI_ALL_PROVIDERS_UNAVAILABLE",
        status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
        provider_key="gateway",
    )


async def execute_image_with_failover(
    db: AsyncSession,
    *,
    organization_id: uuid.UUID,
    request: AiImageGenerationRequest,
    preferred_provider_key: str | None = None,
) -> tuple[AiImageGenerationResponse, list[dict[str, Any]]]:
    settings = get_settings()
    configs = await _load_provider_configs_by_key(db, organization_id=organization_id)
    order: list[str] = []
    for k in (
        preferred_provider_key,
        settings.AI_PRIMARY_IMAGE_PROVIDER,
        "stability",
        "openai",
        "replicate",
    ):
        if k and k not in order:
            order.append(k)

    is_sandbox = bool(
        settings.ENABLE_SANDBOX_MODE
        or settings.ENVIRONMENT in ("development", "testing", "sandbox")
    )
    trail: list[dict[str, Any]] = []
    last_err: AiProviderError | None = None

    for pkey in order:
        cfg = configs.get(pkey)
        if cfg is not None and not cfg.is_enabled:
            trail.append({"provider_key": pkey, "status": "SKIPPED_DISABLED"})
            continue
        api_key = decrypt_org_api_key(
            cfg, organization_id=organization_id
        ) or await resolve_platform_api_key(db, pkey)
        if api_key:
            adapter = _ADAPTERS.get(pkey)
        elif is_sandbox:
            adapter = _ADAPTERS["sandbox_deterministic"]
        else:
            trail.append({"provider_key": pkey, "status": "UNCONFIGURED_NO_KEY"})
            continue

        if adapter is None:
            continue
        model_key = (
            request.model_key
            or (cfg.preferred_model_key if cfg else None)
            or {
                "stability": "stable-image-core",
                "openai": "gpt-image-1",
                "replicate": "black-forest-labs/flux-1.1-pro",
            }.get(pkey, "stable-image-core")
        )
        req_copy = AiImageGenerationRequest(
            model_key=model_key,
            prompt=request.prompt,
            aspect_ratio=request.aspect_ratio,
            width=request.width,
            height=request.height,
            style_preset=request.style_preset,
            negative_prompt=request.negative_prompt,
            num_variations=request.num_variations,
            timeout_seconds=request.timeout_seconds,
            metadata={
                **request.metadata,
                "routed_provider_key": pkey,
                "sandbox_scenario": settings.AI_SANDBOX_SCENARIO,
            },
        )
        try:
            res = await adapter.generate_image(
                req_copy, api_key=api_key, base_url=cfg.custom_base_url if cfg else None
            )
            trail.append({"provider_key": pkey, "model_key": res.model_key, "status": "SUCCEEDED"})
            return res, trail
        except AiProviderError as exc:
            last_err = exc
            trail.append({"provider_key": pkey, "model_key": model_key, "status": exc.code})

    if last_err is not None:
        raise last_err
    raise AiProviderError(
        "No configured AI image provider available. Configure Stability, OpenAI, or Replicate credentials.",
        code="AI_IMAGE_PROVIDER_UNAVAILABLE",
        status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
        provider_key="gateway",
    )


async def execute_video_with_provider(
    db: AsyncSession,
    *,
    organization_id: uuid.UUID,
    request: AiVideoGenerationRequest,
    preferred_provider_key: str | None = None,
) -> AiVideoGenerationResponse:
    """Executes video generation ONLY when an explicitly configured provider supports video."""
    await seed_ai_catalog(db)
    configs = await _load_provider_configs_by_key(db, organization_id=organization_id)
    target_key = preferred_provider_key or get_settings().AI_PRIMARY_VIDEO_PROVIDER
    if not target_key or target_key == "none":
        raise AiProviderError(
            "Video generation is currently unavailable: no video-capable AI provider is configured. "
            "Use Video Scripts & Storyboards or configure a licensed video provider.",
            code="AI_VIDEO_CAPABILITY_UNAVAILABLE",
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            provider_key="none",
        )

    prov = (
        await db.execute(select(AiProvider).where(AiProvider.provider_key == target_key))
    ).scalar_one_or_none()
    cfg = configs.get(target_key)
    api_key = decrypt_org_api_key(
        cfg, organization_id=organization_id
    ) or await resolve_platform_api_key(db, target_key)
    if prov is None or not prov.is_active or not prov.supports_video or not api_key:
        raise AiProviderError(
            f"Provider '{target_key}' does not currently support live video generation or lacks verified credentials. "
            "Video Scripts & Storyboards remain available.",
            code="AI_VIDEO_CAPABILITY_UNAVAILABLE",
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            provider_key=target_key,
        )

    adapter = _ADAPTERS.get(target_key)
    if adapter is None:
        raise AiProviderError(
            f"No adapter found for provider '{target_key}'.",
            code="AI_VIDEO_CAPABILITY_UNAVAILABLE",
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            provider_key=target_key,
        )
    return await adapter.generate_video(
        request, api_key=api_key, base_url=cfg.custom_base_url if cfg else None
    )


async def model_supports_capability(
    db: AsyncSession,
    *,
    provider_key: str,
    model_key: str,
    capability_key: str,
) -> bool:
    """Checks AiModel + AiModelCapability strictly so unsupported capabilities are never exposed or faked."""
    row = (
        await db.execute(
            select(AiModelCapability)
            .join(AiModel, AiModel.id == AiModelCapability.model_id)
            .where(
                AiModel.provider_key == provider_key,
                AiModel.model_key == model_key,
                AiModel.is_active.is_(True),
                AiModelCapability.capability_key == capability_key,
                AiModelCapability.is_supported.is_(True),
            )
        )
    ).scalar_one_or_none()
    return row is not None


async def list_capable_models(
    db: AsyncSession,
    *,
    organization_id: uuid.UUID,
    capability_key: str | None = None,
    modality: str | None = None,
) -> list[dict[str, Any]]:
    """Returns active models filtered by capability and organization provider enablement."""
    await seed_ai_catalog(db)
    configs = await _load_provider_configs_by_key(db, organization_id=organization_id)
    stmt = (
        select(AiModel, AiProvider)
        .join(AiProvider, AiProvider.id == AiModel.provider_id)
        .where(AiModel.is_active.is_(True), AiProvider.is_active.is_(True))
        .order_by(AiProvider.default_priority.asc(), AiModel.display_name.asc())
    )
    if modality:
        stmt = stmt.where(AiModel.modality == modality.upper())
    rows = list((await db.execute(stmt)).all())
    caps_rows = list(
        (
            await db.execute(
                select(AiModelCapability).where(AiModelCapability.is_supported.is_(True))
            )
        )
        .scalars()
        .all()
    )
    caps_by_model: dict[uuid.UUID, list[str]] = {}
    for c in caps_rows:
        caps_by_model.setdefault(c.model_id, []).append(c.capability_key)

    settings = get_settings()
    is_sandbox = bool(
        settings.ENABLE_SANDBOX_MODE
        or settings.ENVIRONMENT in ("development", "testing", "sandbox")
    )

    out: list[dict[str, Any]] = []
    for model, prov in rows:
        cfg = configs.get(prov.provider_key)
        if cfg is not None and not cfg.is_enabled:
            continue
        model_caps = caps_by_model.get(model.id, [])
        if capability_key and capability_key not in model_caps:
            continue
        has_key = bool(
            decrypt_org_api_key(cfg, organization_id=organization_id)
            or await resolve_platform_api_key(db, prov.provider_key)
        )
        out.append(
            {
                "provider_key": prov.provider_key,
                "provider_name": prov.display_name,
                "model_key": model.model_key,
                "display_name": model.display_name,
                "modality": model.modality,
                "supported_aspect_ratios": model.supported_aspect_ratios or [],
                "supported_resolutions": model.supported_resolutions or [],
                "capabilities": sorted(model_caps),
                "is_configured": has_key or is_sandbox,
                "is_sandbox_fallback": (not has_key) and is_sandbox,
            }
        )
    return out


async def execute_image_operation_with_failover(
    db: AsyncSession,
    *,
    organization_id: uuid.UUID,
    request: AiImageOperationRequest,
    preferred_provider_key: str | None = None,
) -> tuple[AiImageGenerationResponse, list[dict[str, Any]]]:
    """
    Executes capability-gated image editing/variations/bg-removal/upscale/outpainting.
    Only routes to providers & models explicitly supporting the requested capability.
    """
    await seed_ai_catalog(db)
    required_cap = OPERATION_CAPABILITY_MAP.get(request.operation.value)
    if not required_cap:
        raise AiProviderError(
            f"Unsupported image operation '{request.operation.value}'.",
            code="AI_CAPABILITY_UNSUPPORTED",
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            provider_key="gateway",
        )

    settings = get_settings()
    configs = await _load_provider_configs_by_key(db, organization_id=organization_id)
    is_sandbox = bool(
        settings.ENABLE_SANDBOX_MODE
        or settings.ENVIRONMENT in ("development", "testing", "sandbox")
    )

    order: list[str] = []
    if preferred_provider_key:
        order.append(preferred_provider_key)
    else:
        for k in (settings.AI_PRIMARY_IMAGE_PROVIDER, "stability", "openai", "replicate"):
            if k and k not in order:
                order.append(k)

    trail: list[dict[str, Any]] = []
    last_err: AiProviderError | None = None

    for pkey in order:
        cfg = configs.get(pkey)
        if cfg is not None and not cfg.is_enabled:
            trail.append({"provider_key": pkey, "status": "SKIPPED_DISABLED"})
            continue

        candidate_model_key = (
            request.model_key
            or (cfg.preferred_model_key if cfg else None)
            or {
                "stability": "stable-image-core",
                "openai": "gpt-image-1",
                "replicate": "black-forest-labs/flux-1.1-pro",
            }.get(pkey, "")
        )
        if not candidate_model_key:
            continue

        capable = await model_supports_capability(
            db, provider_key=pkey, model_key=candidate_model_key, capability_key=required_cap
        )
        if not capable:
            trail.append(
                {
                    "provider_key": pkey,
                    "model_key": candidate_model_key,
                    "status": "SKIPPED_CAPABILITY_UNSUPPORTED",
                    "required_capability": required_cap,
                }
            )
            continue

        api_key = decrypt_org_api_key(
            cfg, organization_id=organization_id
        ) or await resolve_platform_api_key(db, pkey)
        if api_key:
            adapter = _ADAPTERS.get(pkey)
        elif is_sandbox:
            adapter = _ADAPTERS["sandbox_deterministic"]
        else:
            trail.append({"provider_key": pkey, "status": "UNCONFIGURED_NO_KEY"})
            continue

        if adapter is None:
            continue

        req_copy = AiImageOperationRequest(
            operation=request.operation,
            model_key=candidate_model_key,
            source_image_bytes=request.source_image_bytes,
            source_mime_type=request.source_mime_type,
            mask_bytes=request.mask_bytes,
            prompt=request.prompt,
            negative_prompt=request.negative_prompt,
            aspect_ratio=request.aspect_ratio,
            target_width=request.target_width,
            target_height=request.target_height,
            expand_left=request.expand_left,
            expand_right=request.expand_right,
            expand_up=request.expand_up,
            expand_down=request.expand_down,
            num_variations=request.num_variations,
            timeout_seconds=request.timeout_seconds,
            metadata={
                **request.metadata,
                "routed_provider_key": pkey,
                "sandbox_scenario": settings.AI_SANDBOX_SCENARIO,
            },
        )
        try:
            res = await adapter.operate_image(
                req_copy, api_key=api_key, base_url=cfg.custom_base_url if cfg else None
            )
            trail.append(
                {
                    "provider_key": pkey,
                    "model_key": res.model_key,
                    "operation": request.operation.value,
                    "status": "SUCCEEDED",
                }
            )
            return res, trail
        except AiProviderError as exc:
            last_err = exc
            trail.append(
                {"provider_key": pkey, "model_key": candidate_model_key, "status": exc.code}
            )

    if last_err is not None:
        raise last_err
    raise AiProviderError(
        f"No configured provider/model supports capability '{required_cap}'.",
        code="AI_CAPABILITY_UNSUPPORTED",
        status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
        provider_key=preferred_provider_key or "gateway",
        details={"required_capability": required_cap, "trail": trail},
    )
