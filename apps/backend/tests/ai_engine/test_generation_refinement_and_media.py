"""
Unit & Integration Tests: Multi-Platform Copy, Blog/SEO/WhatsApp/Script Generation,
Refinement Workflows, Immutable Content Versioning, S3 Image Studio & Video Capability Gate.
"""

from __future__ import annotations

import uuid
from datetime import datetime, timezone
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from app.core.entitlements import EntitlementDecision
from app.core.tenancy import TenantContext
from app.modules.ai_engine import service
from app.modules.ai_engine.brand_context import AssembledBrandContext
from app.modules.ai_engine.models import (
    AiContentVersion,
    AiGeneratedContent,
    AiPromptCategory,
)
from app.modules.ai_engine.ports import AiProviderError
from app.modules.ai_engine.schemas import (
    AiContentRefineRequestDTO,
    AiContentRestoreRequestDTO,
    AiGenerateCopyRequestDTO,
    AiImageGenerateRequestDTO,
    AiVideoGenerateRequestDTO,
)
from app.modules.billing.models import ReservationStatus, UsageReservation
from tests.tenancy_helpers import (
    create_mock_db_session,
    create_mock_organization,
    create_mock_result,
    create_mock_user,
)


def _brand_ctx(org_id: uuid.UUID, biz_id: uuid.UUID) -> AssembledBrandContext:
    return AssembledBrandContext(
        business_id=biz_id,
        organization_id=org_id,
        business_name="Sunrise Bakery",
        description="Artisan sourdough & espresso",
        category_or_type="Bakery Cafe",
        preferred_language="en",
        target_audience="Local morning commuters",
        voice_preset="FRIENDLY",
        brand_voice_description="Warm, welcoming, culinary craft",
        communication_style="Short & sensory",
        brand_guidelines="Keep tone inviting",
        brand_colors=["#B45309", "#FEF3C7"],
        restricted_terminology=["artificial"],
        preferred_ctas=["Order online for pickup"],
        approved_claims=["Baked fresh at 5 AM"],
    )


def _reservation(org_id: uuid.UUID, fkey: str, units: int) -> UsageReservation:
    return UsageReservation(
        id=uuid.uuid4(),
        organization_id=org_id,
        subscription_id=uuid.uuid4(),
        feature_key=fkey,
        reserved_units=units,
        status=ReservationStatus.PENDING.value,
        expires_at=datetime.now(timezone.utc),
    )


@pytest.mark.asyncio
async def test_multi_platform_and_video_script_generation_saves_draft_versions() -> None:
    org = create_mock_organization()
    user = create_mock_user()
    biz_id = uuid.uuid4()
    tc = TenantContext(user=user, organization=org, role="OWNER")

    mock_db = create_mock_db_session()
    added: list[object] = []

    def _capture_add(obj: object) -> None:
        if getattr(obj, "created_at", None) is None and hasattr(obj, "created_at"):
            obj.created_at = datetime.now(timezone.utc)
        if getattr(obj, "updated_at", None) is None and hasattr(obj, "updated_at"):
            obj.updated_at = datetime.now(timezone.utc)
        added.append(obj)

    mock_db.add.side_effect = _capture_add
    mock_db.execute.side_effect = [
        create_mock_result(scalar=0),  # active library items count
        create_mock_result(scalar=None),  # _resolve_prompt_instructions builtin
        create_mock_result(scalars=[]),  # execute_text_with_failover configs (instagram)
        create_mock_result(scalar=None),  # resolve_platform_api_key (instagram -> gemini)
        create_mock_result(scalar=None),  # _find_model_record (instagram)
        create_mock_result(scalars=[]),  # execute_text_with_failover configs (x)
        create_mock_result(scalar=None),  # resolve_platform_api_key (x -> gemini)
        create_mock_result(scalar=None),  # _find_model_record (x)
    ]

    with (
        patch("app.modules.ai_engine.service._enforce_tenant_rpm_limit", new=AsyncMock()),
        patch(
            "app.modules.ai_engine.service.biz_services.authorize_business_access", new=AsyncMock()
        ),
        patch("app.modules.ai_engine.service.seed_ai_catalog", new=AsyncMock()),
        patch(
            "app.modules.ai_engine.service.assemble_brand_context",
            new=AsyncMock(return_value=_brand_ctx(org.id, biz_id)),
        ),
        patch(
            "app.modules.ai_engine.service.check_entitlement",
            new=AsyncMock(
                return_value=EntitlementDecision(
                    is_allowed=True,
                    code="ALLOWED",
                    message="ok",
                    feature_key="ai.library_items.max",
                    allowance=100,
                    consumed=0,
                )
            ),
        ),
        patch(
            "app.modules.ai_engine.service._reserve_ai_units",
            new=AsyncMock(return_value=_reservation(org.id, "ai.tokens.monthly", 600)),
        ),
        patch("app.modules.ai_engine.service.confirm_usage", new=AsyncMock()) as mock_confirm,
    ):
        result = await service.generate_copy(
            mock_db,
            tenant_context=tc,
            dto=AiGenerateCopyRequestDTO(
                business_id=biz_id,
                content_type="SOCIAL_POST",
                category="SOCIAL_POST",
                target_platforms=["instagram", "x"],
                topic="Cardamom Croissant Weekend Release",
                num_variants=1,
            ),
        )

    assert len(result["items"]) == 2
    assert {item.platform for item in result["items"]} == {"instagram", "x"}
    assert all(item.status == "DRAFT" and item.human_review_required for item in result["items"])
    assert len([x for x in added if isinstance(x, AiContentVersion)]) == 2
    mock_confirm.assert_awaited_once()

    # Also test async Celery queue mode
    mock_db_async = create_mock_db_session()
    mock_db_async.add.side_effect = _capture_add
    mock_task = MagicMock(id="celery-ai-task-001")
    with (
        patch("app.modules.ai_engine.service._enforce_tenant_rpm_limit", new=AsyncMock()),
        patch(
            "app.modules.ai_engine.service.biz_services.authorize_business_access", new=AsyncMock()
        ),
        patch(
            "app.modules.ai_engine.tasks.run_ai_generation_job_task.delay", return_value=mock_task
        ) as mock_delay,
    ):
        async_res = await service.generate_copy(
            mock_db_async,
            tenant_context=tc,
            dto=AiGenerateCopyRequestDTO(
                business_id=biz_id,
                content_type="VIDEO_SCRIPT",
                category=AiPromptCategory.VIDEO_SCRIPT.value,
                platform="youtube",
                topic="Morning Espresso Extraction Walkthrough",
                async_mode=True,
            ),
        )
    assert async_res["job"].status == "PENDING"
    assert async_res["job"].celery_task_id == "celery-ai-task-001"
    mock_delay.assert_called_once()


@pytest.mark.asyncio
async def test_refinement_and_version_restore_preserve_immutable_history() -> None:
    org = create_mock_organization()
    user = create_mock_user()
    biz_id = uuid.uuid4()
    tc = TenantContext(user=user, organization=org, role="OWNER")

    content = AiGeneratedContent(
        id=uuid.uuid4(),
        organization_id=org.id,
        business_id=biz_id,
        title="Sourdough Release",
        content_type="SOCIAL_POST",
        category="SOCIAL_POST",
        platform="instagram",
        status="DRAFT",
        language="en",
        tone="FRIENDLY",
        body_text="Fresh country loaves pull from the hearth every Friday morning with crispy caramelized crust and tender crumb.",
        headline="Friday Hearth",
        hashtags_json=["#Sourdough"],
        seo_keywords_json=["bakery"],
        structured_payload_json={},
        claims_requiring_verification_json=[],
        guardrail_warnings_json=[],
        tags_json=[],
        is_favorite=False,
        current_version_number=1,
        provider_key="sandbox_deterministic",
        model_key="sandbox-creative-v1",
        is_sandbox_generated=True,
        human_review_required=True,
    )
    content.created_at = datetime.now(timezone.utc)
    content.updated_at = datetime.now(timezone.utc)
    content.is_deleted = False

    v1 = AiContentVersion(
        id=uuid.uuid4(),
        organization_id=org.id,
        content_id=content.id,
        version_number=1,
        edit_action="INITIAL",
        title=content.title,
        headline=content.headline,
        body_text=content.body_text,
        call_to_action=None,
        hashtags_json=content.hashtags_json,
        seo_keywords_json=content.seo_keywords_json,
        structured_payload_json={},
        claims_requiring_verification_json=[],
    )

    added: list[object] = []
    mock_db = create_mock_db_session()
    mock_db.add.side_effect = added.append
    mock_db.execute.side_effect = [
        create_mock_result(scalar=content),  # _get_owned_content
        create_mock_result(scalars=[]),  # gateway configs
        create_mock_result(scalar=None),  # resolve_platform_api_key
        create_mock_result(scalar=None),  # _find_model_record
        create_mock_result(scalars=[]),  # handle_content_mutated ai_instances (refine)
        create_mock_result(scalars=[]),  # handle_content_mutated linked_schedules (refine)
        create_mock_result(scalar=content),  # restore _get_owned_content
        create_mock_result(scalar=v1),  # restore target v1
        create_mock_result(scalars=[]),  # handle_content_mutated ai_instances (restore)
        create_mock_result(scalars=[]),  # handle_content_mutated linked_schedules (restore)
    ]

    with (
        patch("app.modules.ai_engine.service._enforce_tenant_rpm_limit", new=AsyncMock()),
        patch(
            "app.modules.ai_engine.service.assemble_brand_context",
            new=AsyncMock(return_value=_brand_ctx(org.id, biz_id)),
        ),
        patch(
            "app.modules.ai_engine.service._reserve_ai_units",
            new=AsyncMock(return_value=_reservation(org.id, "ai.tokens.monthly", 300)),
        ),
        patch("app.modules.ai_engine.service.confirm_usage", new=AsyncMock()),
    ):
        refined = await service.refine_content(
            mock_db,
            tenant_context=tc,
            content_id=content.id,
            dto=AiContentRefineRequestDTO(action="TRANSLATE", target_language="es"),
        )
        assert refined.current_version_number == 2
        assert "[ES Translation Draft]" in refined.body_text

        restored = await service.restore_content_version(
            mock_db,
            tenant_context=tc,
            content_id=content.id,
            dto=AiContentRestoreRequestDTO(version_number=1),
        )
        assert restored.current_version_number == 3
        assert restored.body_text == v1.body_text

    versions_added = [x for x in added if isinstance(x, AiContentVersion)]
    assert [v.edit_action for v in versions_added] == ["TRANSLATE", "RESTORE"]


@pytest.mark.asyncio
async def test_image_studio_uploads_to_s3_and_saves_to_brand_assets() -> None:
    org = create_mock_organization()
    user = create_mock_user()
    biz_id = uuid.uuid4()
    tc = TenantContext(user=user, organization=org, role="OWNER")

    mock_db = create_mock_db_session()
    added: list[object] = []

    def _add(obj: object) -> None:
        if getattr(obj, "created_at", None) is None and hasattr(obj, "created_at"):
            obj.created_at = datetime.now(timezone.utc)
        if getattr(obj, "updated_at", None) is None and hasattr(obj, "updated_at"):
            obj.updated_at = datetime.now(timezone.utc)
        added.append(obj)

    mock_db.add.side_effect = _add
    mock_db.execute.side_effect = [
        create_mock_result(scalars=[]),  # execute_image_with_failover configs
        create_mock_result(scalar=None),  # resolve_platform_api_key
        create_mock_result(),  # RLS set_config after create_brand_asset
        create_mock_result(scalar=None),  # _find_model_record
    ]
    mock_brand_asset = MagicMock(id=uuid.uuid4())

    with (
        patch("app.modules.ai_engine.service.seed_ai_catalog", new=AsyncMock()),
        patch("app.modules.ai_engine.service._enforce_tenant_rpm_limit", new=AsyncMock()),
        patch(
            "app.modules.ai_engine.service.assemble_brand_context",
            new=AsyncMock(return_value=_brand_ctx(org.id, biz_id)),
        ),
        patch(
            "app.modules.ai_engine.service._reserve_ai_units",
            new=AsyncMock(return_value=_reservation(org.id, "ai.images.monthly", 1)),
        ),
        patch("app.modules.ai_engine.service.confirm_usage", new=AsyncMock()),
        patch(
            "app.modules.ai_engine.service.put_and_get_object",
            new=AsyncMock(return_value=(128, b"png")),
        ) as mock_put,
        patch(
            "app.modules.ai_engine.service.biz_services.create_brand_asset",
            new=AsyncMock(return_value=mock_brand_asset),
        ) as mock_brand_create,
    ):
        assets = await service.generate_images(
            mock_db,
            tenant_context=tc,
            dto=AiImageGenerateRequestDTO(
                business_id=biz_id,
                prompt="Editorial morning espresso shot",
                format_preset="YOUTUBE_THUMBNAIL",
                save_to_brand_assets=True,
            ),
        )

    assert len(assets) == 1
    assert assets[0]["width"] == 1280
    assert assets[0]["height"] == 720
    assert assets[0]["brand_asset_id"] == mock_brand_asset.id
    assert assets[0]["c2pa_provenance_json"]["is_ai_generated"] is True
    mock_put.assert_called_once()
    assert mock_put.call_args[0][1].startswith(b"\x89PNG")
    mock_brand_create.assert_awaited_once()


@pytest.mark.asyncio
async def test_video_generation_never_fakes_video_and_refunds_quota_when_unavailable() -> None:
    org = create_mock_organization()
    user = create_mock_user()
    biz_id = uuid.uuid4()
    tc = TenantContext(user=user, organization=org, role="OWNER")
    res = _reservation(org.id, "ai.videos.monthly", 1)
    mock_db = create_mock_db_session()
    mock_db.execute.return_value = create_mock_result(scalars=[])

    with (
        patch(
            "app.modules.ai_engine.service.biz_services.authorize_business_access", new=AsyncMock()
        ),
        patch("app.modules.ai_engine.gateway.seed_ai_catalog", new=AsyncMock()),
        patch("app.modules.ai_engine.service._reserve_ai_units", new=AsyncMock(return_value=res)),
        patch("app.modules.ai_engine.service.release_reservation", new=AsyncMock()) as mock_release,
        patch("app.modules.ai_engine.service.confirm_usage", new=AsyncMock()) as mock_confirm,
    ):
        with pytest.raises(AiProviderError) as exc:
            await service.generate_video(
                mock_db,
                tenant_context=tc,
                dto=AiVideoGenerateRequestDTO(business_id=biz_id, prompt="Espresso pour reel"),
            )

    assert exc.value.code == "AI_VIDEO_CAPABILITY_UNAVAILABLE"
    assert exc.value.status_code == 422
    mock_release.assert_awaited_once()
    mock_confirm.assert_not_awaited()
