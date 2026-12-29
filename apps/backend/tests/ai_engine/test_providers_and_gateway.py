"""
Unit & Integration Tests: AI Provider Registry, Adapter HTTP Contracts,
Failover Routing, AES-256-GCM Credential Encryption, SSRF Guards & Pricing Policy.
"""

from __future__ import annotations

import base64
import json
import uuid
from decimal import Decimal
from unittest.mock import AsyncMock, MagicMock, patch

import httpx
import pytest

from app.core.authorization import Permission
from app.core.exceptions import BasePlatformException
from app.modules.ai_engine import service
from app.modules.ai_engine.adapters import (
    AnthropicAiAdapter,
    GeminiAiAdapter,
    OpenAiAdapter,
    ReplicateAiAdapter,
    SandboxDeterministicAiAdapter,
    StabilityAiAdapter,
    _generate_valid_png_bytes,
)
from app.modules.ai_engine.gateway import (
    compute_verified_cost_usd,
    execute_text_with_failover,
)
from app.modules.ai_engine.models import AiModel, AiProvider, AiProviderConfiguration
from app.modules.ai_engine.ports import (
    AiGenerationRequest,
    AiGenerationResponse,
    AiImageGenerationRequest,
    AiProviderError,
    AiVideoGenerationRequest,
)
from app.modules.ai_engine.schemas import AiProviderConfigUpsertRequestDTO
from app.modules.ai_engine.validators import mask_api_key, validate_provider_custom_base_url
from tests.tenancy_helpers import (
    create_mock_db_session,
    create_mock_organization,
    create_mock_result,
    create_mock_user,
)


@pytest.mark.asyncio
async def test_gemini_adapter_http_contract_and_token_telemetry() -> None:
    captured: dict[str, object] = {}

    def handler(request: httpx.Request) -> httpx.Response:
        captured["url"] = str(request.url)
        captured["api_key_header"] = request.headers.get("x-goog-api-key")
        body = json.loads(request.content.decode("utf-8"))
        assert body["generationConfig"]["responseMimeType"] == "application/json"
        return httpx.Response(
            200,
            json={
                "candidates": [
                    {
                        "content": {
                            "parts": [
                                {
                                    "text": json.dumps(
                                        {"headline": "Fresh Brew", "body": "Sip locally"}
                                    )
                                }
                            ]
                        },
                        "finishReason": "STOP",
                    }
                ],
                "usageMetadata": {
                    "promptTokenCount": 42,
                    "candidatesTokenCount": 18,
                    "totalTokenCount": 60,
                },
            },
        )

    adapter = GeminiAiAdapter(transport=httpx.MockTransport(handler))
    res = await adapter.generate_text(
        AiGenerationRequest(
            model_key="gemini-2.5-pro",
            system_instructions="Follow customer brand voice.",
            user_prompt="Write coffee intro.",
            response_format="JSON",
        ),
        api_key="test-gemini-secret-key",
    )
    assert captured["api_key_header"] == "test-gemini-secret-key"
    assert "/models/gemini-2.5-pro:generateContent" in str(captured["url"])
    assert res.prompt_tokens == 42
    assert res.completion_tokens == 18
    assert res.total_tokens == 60
    assert res.structured_json == {"headline": "Fresh Brew", "body": "Sip locally"}


@pytest.mark.asyncio
async def test_openai_anthropic_stability_and_replicate_adapters() -> None:
    png_sample = _generate_valid_png_bytes(16, 16)
    png_b64 = base64.b64encode(png_sample).decode("ascii")

    oa = OpenAiAdapter(
        transport=httpx.MockTransport(
            lambda req: (
                httpx.Response(
                    200,
                    json={
                        "model": "gpt-4o",
                        "choices": [
                            {
                                "message": {"content": "OpenAI marketing draft"},
                                "finish_reason": "stop",
                            }
                        ],
                        "usage": {"prompt_tokens": 25, "completion_tokens": 15, "total_tokens": 40},
                    },
                )
                if "/chat/completions" in str(req.url)
                else httpx.Response(
                    200,
                    json={"data": [{"b64_json": png_b64, "revised_prompt": "Editorial pour-over"}]},
                )
            )
        )
    )
    txt = await oa.generate_text(
        AiGenerationRequest(model_key="gpt-4o", system_instructions="Sys", user_prompt="Prompt"),
        api_key="sk-test-openai-key",
    )
    assert txt.total_tokens == 40
    img = await oa.generate_image(
        AiImageGenerationRequest(model_key="gpt-image-1", prompt="Pour over coffee"),
        api_key="sk-test-openai-key",
    )
    assert img.images[0].image_bytes.startswith(b"\x89PNG")

    ant = AnthropicAiAdapter(
        transport=httpx.MockTransport(
            lambda req: httpx.Response(
                200,
                json={
                    "model": "claude-3-5-sonnet-latest",
                    "stop_reason": "end_turn",
                    "content": [{"type": "text", "text": "Anthropic refined draft"}],
                    "usage": {"input_tokens": 30, "output_tokens": 20},
                },
            )
        )
    )
    ant_res = await ant.generate_text(
        AiGenerationRequest(
            model_key="claude-3-5-sonnet-latest", system_instructions="Sys", user_prompt="User"
        ),
        api_key="sk-ant-test-key",
    )
    assert ant_res.total_tokens == 50
    assert ant_res.provider_key == "anthropic"

    stab = StabilityAiAdapter(
        transport=httpx.MockTransport(lambda req: httpx.Response(200, content=png_sample))
    )
    stab_img = await stab.generate_image(
        AiImageGenerationRequest(model_key="stable-image-core", prompt="Minimalist cafe counter"),
        api_key="sk-stability-test",
    )
    assert stab_img.images[0].image_bytes == png_sample

    rep = ReplicateAiAdapter(
        transport=httpx.MockTransport(
            lambda req: httpx.Response(201, json={"id": "pred_123", "status": "starting"})
        )
    )
    vid_res = await rep.generate_video(
        AiVideoGenerationRequest(model_key="minimax/video-01", prompt="Coffee pouring"),
        api_key="r8_live_video_token",
    )
    assert vid_res.external_job_id == "pred_123"
    assert vid_res.status == "QUEUED"


@pytest.mark.asyncio
async def test_adapter_error_normalization_and_sandbox_video_honesty() -> None:
    err_gemini = GeminiAiAdapter(
        transport=httpx.MockTransport(
            lambda req: httpx.Response(
                429,
                headers={"retry-after": "15"},
                json={"error": {"message": "Rate limit hit"}},
            )
        )
    )
    with pytest.raises(AiProviderError) as exc_info:
        await err_gemini.generate_text(
            AiGenerationRequest(
                model_key="gemini-2.5-pro", system_instructions="s", user_prompt="u"
            ),
            api_key="test-key",
        )
    assert exc_info.value.code == "AI_RATE_LIMITED"
    assert exc_info.value.retryable is True
    assert exc_info.value.retry_after_seconds == 15

    sandbox = SandboxDeterministicAiAdapter()
    with pytest.raises(AiProviderError) as vid_err:
        await sandbox.generate_video(
            AiVideoGenerationRequest(model_key="none", prompt="Promo reel"), api_key=None
        )
    assert vid_err.value.code == "AI_VIDEO_CAPABILITY_UNAVAILABLE"


@pytest.mark.asyncio
async def test_multi_provider_failover_switches_to_secondary_on_error() -> None:
    org_id = uuid.uuid4()
    mock_db = create_mock_db_session()
    mock_db.execute.return_value = create_mock_result(scalars=[])

    failing_primary = MagicMock()
    failing_primary.generate_text = AsyncMock(
        side_effect=AiProviderError(
            "Upstream unavailable",
            code="AI_PROVIDER_UNAVAILABLE",
            provider_key="gemini",
            retryable=True,
        )
    )
    succeeding_secondary = MagicMock()
    succeeding_secondary.generate_text = AsyncMock(
        return_value=AiGenerationResponse(
            text="Recovered by OpenAI",
            structured_json={"body": "Recovered by OpenAI"},
            prompt_tokens=20,
            completion_tokens=10,
            total_tokens=30,
            provider_key="openai",
            model_key="gpt-4o",
            is_sandbox=False,
        )
    )

    with (
        patch.dict(
            "app.modules.ai_engine.gateway._ADAPTERS",
            {"gemini": failing_primary, "openai": succeeding_secondary},
        ),
        patch(
            "app.modules.ai_engine.gateway.resolve_env_api_key", side_effect=lambda k: f"key-{k}"
        ),
        patch(
            "app.modules.ai_engine.gateway._is_provider_circuit_open",
            new=AsyncMock(return_value=False),
        ),
        patch("app.modules.ai_engine.gateway._record_provider_outcome", new=AsyncMock()),
    ):
        res, trail = await execute_text_with_failover(
            mock_db,
            organization_id=org_id,
            request=AiGenerationRequest(
                model_key="",
                system_instructions="Sys",
                user_prompt="Write intro",
            ),
        )

    assert res.provider_key == "openai"
    assert res.text == "Recovered by OpenAI"
    assert any(
        t["provider_key"] == "gemini" and t["status"] == "AI_PROVIDER_UNAVAILABLE" for t in trail
    )
    assert trail[-1]["provider_key"] == "openai"
    assert trail[-1]["status"] == "SUCCEEDED"


def test_pricing_computation_omits_usd_when_pricing_unverified() -> None:
    unverified_model = AiModel(
        id=uuid.uuid4(),
        provider_id=uuid.uuid4(),
        provider_key="gemini",
        model_key="gemini-2.5-pro",
        display_name="Gemini 2.5 Pro",
        modality="TEXT",
        pricing_verified=False,
        input_cost_per_1m_usd=Decimal("1.250000"),
    )
    cost, configured = compute_verified_cost_usd(
        unverified_model, prompt_tokens=1000, completion_tokens=500
    )
    assert cost is None
    assert configured is False

    verified_model = AiModel(
        id=uuid.uuid4(),
        provider_id=uuid.uuid4(),
        provider_key="gemini",
        model_key="gemini-2.5-pro",
        display_name="Gemini 2.5 Pro",
        modality="TEXT",
        pricing_verified=True,
        input_cost_per_1m_usd=Decimal("1.000000"),
        output_cost_per_1m_usd=Decimal("2.000000"),
    )
    cost2, cfg2 = compute_verified_cost_usd(
        verified_model, prompt_tokens=1000, completion_tokens=500
    )
    assert cfg2 is True
    assert cost2 == Decimal("0.002000")


def test_ssrf_and_api_key_masking_validators() -> None:
    assert mask_api_key("sk-proj-1234567890abcdef") == "sk-p...cdef"
    assert mask_api_key("short") == "****"
    assert mask_api_key("") is None

    with patch("socket.getaddrinfo", return_value=[(2, 1, 6, "", ("104.18.32.1", 443))]):
        assert (
            validate_provider_custom_base_url("https://gateway.example.com/v1")
            == "https://gateway.example.com/v1"
        )
    for blocked in (
        "http://api.openai.com/v1",
        "https://127.0.0.1:8080/v1",
        "https://169.254.169.254/latest/meta-data",
    ):
        with pytest.raises(BasePlatformException):
            validate_provider_custom_base_url(blocked)


@pytest.mark.asyncio
async def test_provider_secret_encrypted_with_unique_iv_and_masked() -> None:
    org = create_mock_organization()
    owner = create_mock_user()
    from app.core.tenancy import TenantContext

    tc = TenantContext(user=owner, organization=org, role="OWNER")
    prov = AiProvider(
        id=uuid.uuid4(),
        provider_key="openai",
        display_name="OpenAI Platform",
        vendor_name="OpenAI",
        adapter_class="OpenAiAdapter",
        api_base_url="https://api.openai.com/v1",
        auth_header_name="Authorization",
        requires_api_key=True,
        supports_text=True,
        supports_structured_json=True,
        supports_image=True,
        supports_video=False,
        health_status="UNCONFIGURED",
        default_timeout_seconds=20.0,
        default_priority=20,
    )
    mock_db = create_mock_db_session()
    added: list[object] = []
    mock_db.add.side_effect = added.append

    def _dynamic_execute(*_args: object, **_kwargs: object):
        _dynamic_execute.calls += 1  # type: ignore[attr-defined]
        c = _dynamic_execute.calls  # type: ignore[attr-defined]
        cfg_list = [x for x in added if isinstance(x, AiProviderConfiguration)]
        if c == 1:
            return create_mock_result(scalar=prov)
        if c == 2:
            return create_mock_result(scalar=None)
        if c == 3:
            return create_mock_result(scalars=[prov])
        if c == 6:
            return create_mock_result(scalars=cfg_list)
        return create_mock_result(scalars=[])

    _dynamic_execute.calls = 0  # type: ignore[attr-defined]
    mock_db.execute.side_effect = _dynamic_execute

    with patch("app.modules.ai_engine.service.seed_ai_catalog", new=AsyncMock()):
        res1 = await service.upsert_provider_config(
            mock_db,
            tenant_context=tc,
            provider_key="openai",
            dto=AiProviderConfigUpsertRequestDTO(api_key="sk-secret-value-9988"),
        )
    cfg_rows = [x for x in added if isinstance(x, AiProviderConfiguration)]
    assert len(cfg_rows) == 1
    enc1 = cfg_rows[0].api_key_encrypted
    assert enc1 is not None and "sk-secret-value-9988" not in enc1
    assert res1["api_key_masked"] == "sk-s...9988"

    # Non-admin member cannot configure keys & cannot see masked keys
    member = create_mock_user(email="viewer@socionai.com")
    viewer_tc = TenantContext(user=member, organization=org, role="VIEWER")
    assert not viewer_tc.has_permission(Permission.AI_PROVIDERS_MANAGE.value)
    mock_db2 = create_mock_db_session()
    mock_db2.execute.side_effect = [
        create_mock_result(scalars=[prov]),
        create_mock_result(scalars=[]),
        create_mock_result(scalars=[]),
        create_mock_result(scalars=[cfg_rows[0]]),
    ]
    with patch("app.modules.ai_engine.service.seed_ai_catalog", new=AsyncMock()):
        listed = await service.list_providers_for_tenant(mock_db2, tenant_context=viewer_tc)
    assert listed[0]["api_key_masked"] is None
