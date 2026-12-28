"""Unit tests for the ASMR YouTube Shorts / Viral Video pipeline (n8n #5110)."""

from __future__ import annotations

import types
import uuid
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from app.modules.ai_engine.adapters import FalAiAdapter
from app.modules.ai_engine.ports import AiGenerationResponse
from app.modules.automation.schemas import AsmrYouTubeShortsPresetRequest
from app.modules.automation.service import build_asmr_youtube_shorts_graph
from app.modules.automation.viral_video_pipeline import (
    ViralVideoRunRequestDTO,
    _build_viral_concept,
    _plan_viral_concept_with_llm,
    run_viral_video_pipeline,
)


def test_build_asmr_concept_auto_topic() -> None:
    concept = _build_viral_concept(
        "auto",
        "asmr",
        3,
        preset_mode="asmr_youtube_shorts",
    )
    assert "#Shorts" in concept["concept_title"]
    assert len(concept["scene_prompts"]) == 3
    assert "9:16" in concept["scene_prompts"][0]
    assert "ASMR" in concept["audio_prompt"]
    assert "Shorts" in concept["hashtags"]


def test_build_asmr_youtube_shorts_graph() -> None:
    biz_id = uuid.uuid4()
    dto = AsmrYouTubeShortsPresetRequest(
        business_id=biz_id,
        topic="auto",
        scene_count=3,
        cadence="daily",
        hour=10,
        minute=30,
    )
    graph = build_asmr_youtube_shorts_graph(dto)
    assert graph.trigger == "schedule"
    assert len(graph.nodes) == 3
    action_node = graph.nodes[1]
    assert action_node.config["action"] == "generate_viral_video"
    payload = action_node.config["payload"]
    assert payload["preset_mode"] == "asmr_youtube_shorts"
    assert payload["target_platforms"] == ["youtube"]
    assert payload["aspect_ratio"] == "9:16"


@pytest.mark.asyncio
async def test_plan_viral_concept_with_llm_two_stage() -> None:
    stage1 = AiGenerationResponse(
        text="Crystal glass mango slicing on oak board",
        structured_json=None,
        prompt_tokens=10,
        completion_tokens=12,
        total_tokens=22,
        provider_key="openai",
        model_key="gpt-4o",
        is_sandbox=False,
    )
    stage2 = AiGenerationResponse(
        text=(
            '{"concept_title": "Glass Mango Slicing ASMR #Shorts", '
            '"caption": "Crisp glass mango ASMR #ASMR #Shorts", '
            '"hashtags": ["ASMR", "Shorts", "GlassFruit"], '
            '"scene_prompts": ["Macro shot 1", "Macro shot 2"], '
            '"audio_prompt": "Crisp glass knife slice ASMR"}'
        ),
        structured_json=None,
        prompt_tokens=40,
        completion_tokens=60,
        total_tokens=100,
        provider_key="openai",
        model_key="gpt-4o",
        is_sandbox=False,
    )
    mock_db = AsyncMock()
    with patch(
        "app.modules.automation.viral_video_pipeline.execute_text_with_failover",
        new=AsyncMock(side_effect=[(stage1, []), (stage2, [])]),
    ) as mock_llm:
        plan = await _plan_viral_concept_with_llm(
            mock_db,
            organization_id=uuid.uuid4(),
            topic="auto",
            niche="asmr",
            scene_count=2,
            preset_mode="asmr_youtube_shorts",
            use_sandbox=False,
        )
    assert mock_llm.await_count == 2
    assert plan["resolved_topic"] == "Crystal glass mango slicing on oak board"
    assert plan["concept_title"] == "Glass Mango Slicing ASMR #Shorts"
    assert len(plan["scene_prompts"]) == 2
    assert plan["audio_prompt"] == "Crisp glass knife slice ASMR"


@pytest.mark.asyncio
async def test_fal_audio_sfx_mmaudio_sandbox() -> None:
    adapter = FalAiAdapter()
    res = await adapter.generate_audio_sfx(
        prompt="Crisp glass slicing",
        duration_seconds=10,
        model_key="fal-ai/mmaudio-v2",
        video_url="https://sandbox.socionai.local/media/clip.mp4",
        sandbox_mode=True,
    )
    assert res["is_sandbox"] is True
    assert res["model_key"] == "fal-ai/mmaudio-v2"
    assert res["audio_url"].endswith(".mp3")


@pytest.mark.asyncio
async def test_run_viral_video_pipeline_stages_s3_and_publishes_youtube() -> None:
    org_id = uuid.uuid4()
    user_id = uuid.uuid4()
    tenant_ctx = types.SimpleNamespace(
        organization=types.SimpleNamespace(id=org_id),
        user=types.SimpleNamespace(id=user_id),
    )
    mock_db = AsyncMock()
    mock_db.add = MagicMock()
    mock_db.execute = AsyncMock(
        return_value=MagicMock(scalar_one_or_none=MagicMock(return_value=None))
    )

    dest = types.SimpleNamespace(
        is_eligible_to_publish=True,
        business_id=uuid.uuid4(),
        location_id=None,
        integration_connection_id=uuid.uuid4(),
        external_account_ref_id=str(uuid.uuid4()),
    )
    mock_adapter = MagicMock()
    mock_adapter.list_publishable_destinations = AsyncMock(return_value=[dest])
    captured_reqs = []

    async def _fake_publish(db, *, tenant_context, req):
        captured_reqs.append(req)
        return types.SimpleNamespace(
            status="PUBLISHED",
            external_post_id="yt_short_123",
            external_post_url="https://youtube.com/shorts/yt_short_123",
            error_message=None,
        )

    mock_adapter.publish = AsyncMock(side_effect=_fake_publish)

    with (
        patch(
            "app.modules.automation.viral_video_pipeline.resolve_platform_api_key",
            new=AsyncMock(return_value=None),
        ),
        patch(
            "app.modules.automation.viral_video_pipeline.PublishingAdapterRegistry.get_adapter",
            return_value=mock_adapter,
        ),
        patch(
            "app.modules.automation.viral_video_pipeline.emit_publishing_notification",
            new=AsyncMock(),
        ) as mock_notify,
    ):
        run = await run_viral_video_pipeline(
            mock_db,
            tenant_context=tenant_ctx,
            dto=ViralVideoRunRequestDTO(
                topic="auto",
                niche="asmr",
                preset_mode="asmr_youtube_shorts",
                scene_count=2,
                target_platforms=["youtube"],
                auto_publish=True,
            ),
        )

    assert run.status == "COMPLETED"
    assert run.is_sandbox is True
    assert len(run.scene_video_urls_json) == 2
    assert run.final_video_url is not None
    assert run.publish_results_json["youtube"]["status"] == "PUBLISHED"
    assert len(captured_reqs) == 1
    media = captured_reqs[0].media_assets[0]
    assert media["s3_key"].startswith(f"org/{org_id}/viral-videos/")
    assert captured_reqs[0].variant_payload["privacy_status"] == "public"
    mock_notify.assert_awaited_once()
