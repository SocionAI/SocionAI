"""Unit tests for TikTok Integration, Fal AI Seedance/FFmpeg Adapter, and Viral Video Pipeline."""

from __future__ import annotations

import uuid
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock

import pytest

from app.modules.ai_engine.adapters import FalAiAdapter
from app.modules.ai_engine.ports import AiProviderError, AiVideoGenerationRequest
from app.modules.automation.viral_video_pipeline import (
    ViralVideoRunRequestDTO,
    run_viral_video_pipeline,
)
from app.modules.integrations.adapters.factory import get_integration_adapter
from app.modules.integrations.models import ProviderKey
from app.modules.integrations.tiktok.adapter import TikTokAdapter
from app.modules.publishing.channel_adapters import PublishingAdapterRegistry


@pytest.mark.asyncio
async def test_tiktok_adapter_sandbox_oauth_and_publish() -> None:
    adapter = get_integration_adapter(ProviderKey.TIKTOK.value, force_mock=True)
    assert isinstance(adapter, TikTokAdapter)

    auth_url = adapter.get_authorization_url(
        provider_key="tiktok",
        authorize_url="https://www.tiktok.com/v2/auth/authorize/",
        client_id="tt_key_123",
        redirect_uri="https://app.example.com/callback/tiktok",
        state="state_abc",
        scopes=["user.info.basic", "video.publish"],
        code_challenge="challenge_xyz",
    )
    assert "client_key=tt_key_123" in auth_url
    assert "code_challenge=challenge_xyz" in auth_url

    bundle = await adapter.exchange_authorization_code(
        provider_key="tiktok",
        token_url="https://open.tiktokapis.com/v2/oauth/token/",
        code="auth_code_1",
        redirect_uri="https://app.example.com/callback/tiktok",
        client_id="tt_key_123",
        client_secret="secret",
    )
    assert bundle.access_token.startswith("mock_tt_access_")

    pub = await adapter.publish_video_by_url(
        access_token=bundle.access_token,
        title="Viral Test",
        video_url="https://sandbox.socionai.local/media/test.mp4",
    )
    assert pub["lifecycle_status"] == "PUBLISHED"
    assert pub["publish_id"].startswith("tt_pub_")


def test_tiktok_registered_in_publishing_adapter_registry() -> None:
    supported = PublishingAdapterRegistry.supported_providers()
    assert "tiktok" in supported
    assert "youtube" in supported
    assert "instagram" in supported


@pytest.mark.asyncio
async def test_fal_ai_adapter_audio_and_ffmpeg_stitch_sandbox() -> None:
    fal = FalAiAdapter()
    audio = await fal.generate_audio_sfx(
        prompt="cinematic whoosh", duration_seconds=10, sandbox_mode=True
    )
    assert audio["is_sandbox"] is True
    assert audio["audio_url"].endswith(".mp3")

    stitched = await fal.stitch_video_audio(
        video_urls=["https://sandbox.socionai.local/media/s1.mp4"],
        audio_url=audio["audio_url"],
        sandbox_mode=True,
    )
    assert stitched["is_sandbox"] is True
    assert stitched["video_url"].endswith(".mp4")

    with pytest.raises(AiProviderError) as exc_info:
        await fal.generate_video(
            AiVideoGenerationRequest(
                prompt="test",
                model_key="fal-ai/bytedance/seedance/v1/lite/text-to-video",
            ),
            api_key=None,
        )
    assert exc_info.value.code == "AI_VIDEO_CAPABILITY_UNAVAILABLE"


@pytest.mark.asyncio
async def test_run_viral_video_pipeline_sandbox_end_to_end(monkeypatch: pytest.MonkeyPatch) -> None:
    org_id = uuid.uuid4()
    user_id = uuid.uuid4()
    ctx = SimpleNamespace(
        organization=SimpleNamespace(id=org_id),
        user=SimpleNamespace(id=user_id),
    )

    added_rows: list[object] = []
    db = AsyncMock()
    db.add = MagicMock(side_effect=lambda obj: added_rows.append(obj))
    db.flush = AsyncMock()
    scalar_none = MagicMock()
    scalar_none.scalar_one_or_none.return_value = None
    db.execute = AsyncMock(return_value=scalar_none)

    monkeypatch.setattr(
        "app.modules.automation.viral_video_pipeline.resolve_platform_api_key",
        AsyncMock(return_value=None),
    )

    fake_adapter = MagicMock()
    fake_adapter.list_publishable_destinations = AsyncMock(return_value=[])
    monkeypatch.setattr(
        PublishingAdapterRegistry,
        "get_adapter",
        classmethod(lambda cls, pk: fake_adapter),
    )

    run = await run_viral_video_pipeline(
        db,
        tenant_context=ctx,  # type: ignore[arg-type]
        dto=ViralVideoRunRequestDTO(
            topic="3 morning habits for founders",
            niche="productivity",
            scene_count=3,
            target_platforms=["tiktok", "youtube", "instagram"],
            auto_publish=True,
        ),
    )
    assert run.status == "COMPLETED"
    assert run.is_sandbox is True
    assert len(run.scene_video_urls_json) == 3
    assert run.audio_url is not None
    assert run.final_video_url is not None
    assert set(run.publish_results_json.keys()) == {"tiktok", "youtube", "instagram"}


@pytest.mark.asyncio
async def test_tiktok_and_viral_video_http_e2e(monkeypatch: pytest.MonkeyPatch) -> None:
    """E2E HTTP test exercising FastAPI routers, dependency injection, DTO validation & response envelopes."""
    from fastapi import FastAPI
    from httpx import ASGITransport, AsyncClient

    from app.core.database import get_db_session
    from app.core.tenancy import get_current_tenant_context, require_permission
    from app.modules.automation.router import router as automation_router
    from app.modules.integrations.tiktok.router import router as tiktok_router

    org_id = uuid.uuid4()
    user_id = uuid.uuid4()
    ctx = SimpleNamespace(
        organization=SimpleNamespace(id=org_id),
        user=SimpleNamespace(id=user_id),
        permissions={"automation:view", "automation:execute", "automation:manage"},
        has_permission=lambda _p: True,
    )

    db = AsyncMock()
    db.add = MagicMock()
    db.flush = AsyncMock()
    scalar_result = MagicMock()
    scalar_result.scalar_one_or_none.return_value = None
    scalar_result.scalars.return_value.all.return_value = []
    db.execute = AsyncMock(return_value=scalar_result)

    monkeypatch.setattr(
        "app.modules.automation.viral_video_pipeline.resolve_platform_api_key",
        AsyncMock(return_value=None),
    )
    fake_adapter = MagicMock()
    fake_adapter.list_publishable_destinations = AsyncMock(return_value=[])
    monkeypatch.setattr(
        PublishingAdapterRegistry,
        "get_adapter",
        classmethod(lambda cls, pk: fake_adapter),
    )

    test_app = FastAPI()
    test_app.include_router(tiktok_router, prefix="/api/v1")
    test_app.include_router(automation_router, prefix="/api/v1")
    test_app.dependency_overrides[get_db_session] = lambda: db
    test_app.dependency_overrides[get_current_tenant_context] = lambda: ctx
    for perm in ("automation:view", "automation:execute", "automation:manage"):
        test_app.dependency_overrides[require_permission(perm)] = lambda: ctx

    async with AsyncClient(transport=ASGITransport(app=test_app), base_url="http://test") as client:
        # 1. Trigger viral video pipeline over HTTP
        resp = await client.post(
            "/api/v1/automations/viral-videos/run",
            headers={"Idempotency-Key": str(uuid.uuid4())},
            json={
                "topic": "3 AI hacks for creators",
                "niche": "tech",
                "aspect_ratio": "9:16",
                "scene_count": 2,
                "target_platforms": ["tiktok", "youtube", "instagram"],
                "auto_publish": True,
            },
        )
        assert resp.status_code == 201, resp.text
        body = resp.json()
        assert body["success"] is True
        assert body["data"]["status"] == "COMPLETED"
        assert len(body["data"]["scene_video_urls_json"]) == 2

        # 2. List TikTok accounts over HTTP
        tt_resp = await client.get("/api/v1/integrations/tiktok/accounts")
        assert tt_resp.status_code == 200, tt_resp.text
        assert tt_resp.json() == {"success": True, "data": []}
