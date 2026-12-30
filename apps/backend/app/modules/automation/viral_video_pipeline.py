"""
AI Viral & ASMR YouTube Shorts Pipeline (GPT-4 Ideation + Seedance + Fal AI Audio/FFmpeg -> YouTube Shorts, TikTok, Reels).
Mirrors n8n Workflows #5110 (ASMR YouTube Shorts) and #5338 natively inside SocionAI with
PostgreSQL RLS, FinOps metering, SSRF-safe S3 staging, notifications, and deterministic sandbox execution.
"""

from __future__ import annotations

import hashlib
import json
import uuid
from datetime import datetime, timezone
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import (
    JSON,
    Boolean,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    Uuid,
    desc,
    select,
)
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import Mapped, mapped_column

from app.common.models import Base, SoftDeleteMixin, TimestampMixin, UUIDPrimaryKeyMixin
from app.core.config import get_settings
from app.core.exceptions import ResourceNotFoundException
from app.core.safe_http import create_safe_async_client
from app.core.ssrf import validate_external_url
from app.core.storage import put_object
from app.core.tenancy import TenantContext
from app.modules.ai_engine.adapters import FalAiAdapter
from app.modules.ai_engine.gateway import execute_text_with_failover, resolve_platform_api_key
from app.modules.ai_engine.ports import AiGenerationRequest, AiVideoGenerationRequest
from app.modules.publishing.channel_adapters import PublishingAdapterRegistry
from app.modules.publishing.notifications import emit_publishing_notification
from app.modules.publishing.ports import PublishingDispatchRequest

ViralTargetPlatform = Literal["tiktok", "youtube", "instagram"]


class ViralVideoRun(Base, UUIDPrimaryKeyMixin, TimestampMixin, SoftDeleteMixin):
    """Execution ledger for AI Viral Video Pipeline runs (replaces external Google Sheets log)."""

    __tablename__ = "viral_video_runs"
    __table_args__ = (
        Index("ix_viral_video_runs_org_created", "organization_id", desc("created_at")),
        Index("ix_viral_video_runs_biz", "business_id"),
    )

    organization_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("organizations.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    business_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("businesses.id", ondelete="SET NULL"),
        nullable=True,
    )
    created_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    topic: Mapped[str] = mapped_column(String(300), nullable=False)
    niche: Mapped[str] = mapped_column(String(120), default="general", nullable=False)
    aspect_ratio: Mapped[str] = mapped_column(String(16), default="9:16", nullable=False)
    scene_count: Mapped[int] = mapped_column(Integer, default=3, nullable=False)
    status: Mapped[str] = mapped_column(String(32), default="QUEUED", nullable=False)
    concept_title: Mapped[str | None] = mapped_column(String(300), nullable=True)
    caption: Mapped[str | None] = mapped_column(Text, nullable=True)
    hashtags_json: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    scene_prompts_json: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    scene_video_urls_json: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    audio_prompt: Mapped[str | None] = mapped_column(Text, nullable=True)
    audio_url: Mapped[str | None] = mapped_column(Text, nullable=True)
    final_video_url: Mapped[str | None] = mapped_column(Text, nullable=True)
    target_platforms_json: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    publish_results_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    auto_publish: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    is_sandbox: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    idempotency_key: Mapped[str | None] = mapped_column(String(128), nullable=True, index=True)
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class ViralVideoRunRequestDTO(BaseModel):
    business_id: uuid.UUID | None = None
    topic: str = Field(default="auto", min_length=1, max_length=300)
    niche: str = Field(default="asmr", max_length=120)
    preset_mode: Literal["general", "asmr_youtube_shorts"] = "asmr_youtube_shorts"
    aspect_ratio: Literal["9:16", "16:9", "1:1"] = "9:16"
    scene_count: int = Field(default=3, ge=1, le=6)
    duration_per_scene_seconds: int = Field(default=5, ge=3, le=10)
    target_platforms: list[ViralTargetPlatform] = Field(default_factory=lambda: ["youtube"])
    auto_publish: bool = True
    privacy_status: Literal["public", "unlisted", "private"] = "public"
    use_llm_planner: bool = True
    async_mode: bool = False
    seedance_model: str = Field(
        default="fal-ai/bytedance/seedance/v1/lite/text-to-video", max_length=120
    )
    audio_model: str = Field(default="fal-ai/stable-audio", max_length=120)


class ViralVideoRunResponseDTO(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    organization_id: uuid.UUID
    business_id: uuid.UUID | None = None
    topic: str
    niche: str
    aspect_ratio: str
    scene_count: int
    status: str
    concept_title: str | None = None
    caption: str | None = None
    hashtags_json: list[str] = Field(default_factory=list)
    scene_prompts_json: list[str] = Field(default_factory=list)
    scene_video_urls_json: list[str] = Field(default_factory=list)
    audio_prompt: str | None = None
    audio_url: str | None = None
    final_video_url: str | None = None
    target_platforms_json: list[str] = Field(default_factory=list)
    publish_results_json: dict[str, Any] = Field(default_factory=dict)
    auto_publish: bool
    is_sandbox: bool
    error_message: str | None = None
    created_at: datetime
    completed_at: datetime | None = None


_ASMR_AUTO_TOPICS = (
    "Crystal glass fruit slicing on a wooden cutting board",
    "Kinetic sand geometric slicing with crisp macro textures",
    "Molten gold pouring over obsidian stone with gentle crackle",
    "Translucent jelly cube cutting in soft studio lighting",
)


def _build_viral_concept(
    topic: str,
    niche: str,
    scene_count: int,
    *,
    preset_mode: str = "general",
) -> dict[str, Any]:
    resolved_topic = topic.strip()
    if resolved_topic.lower() in {"", "auto", "trending", "asmr"}:
        idx = int(hashlib.sha256(f"{niche}:{scene_count}".encode()).hexdigest(), 16) % len(
            _ASMR_AUTO_TOPICS
        )
        resolved_topic = _ASMR_AUTO_TOPICS[idx]
    clean_tag = "".join(c for c in niche.title() if c.isalnum()) or "Viral"
    is_asmr = preset_mode == "asmr_youtube_shorts" or "asmr" in niche.lower()
    if is_asmr:
        prompts = [
            (
                f"Ultra-sharp macro 9:16 vertical ASMR shot, scene {idx + 1}/{scene_count}: "
                f"{resolved_topic}, slow hypnotic motion, studio rim lighting, shallow depth of field"
            )
            for idx in range(scene_count)
        ]
        return {
            "resolved_topic": resolved_topic,
            "concept_title": f"{resolved_topic[:82]} #Shorts",
            "caption": (
                f"{resolved_topic} — Relaxing AI ASMR. Headphones recommended! "
                f"#ASMR #{clean_tag} #Shorts #Satisfying"
            ),
            "hashtags": ["ASMR", "Shorts", "Satisfying", clean_tag, "Seedance", "AIVideo"],
            "scene_prompts": prompts,
            "audio_prompt": (
                f"Crisp binaural ASMR sound design, tactile micro-textures, gentle tapping and "
                f"slicing ambience for {resolved_topic}, zero background music"
            ),
        }
    prompts = [
        f"Cinematic 9:16 vertical shot, scene {idx + 1}/{scene_count}: {resolved_topic} in {niche} style, dynamic camera movement, high contrast lighting"
        for idx in range(scene_count)
    ]
    return {
        "resolved_topic": resolved_topic,
        "concept_title": f"{resolved_topic[:80]} — Viral {niche.title()} Short",
        "caption": f"{resolved_topic} | Watch till the end! #{clean_tag} #AI #Shorts #Reels",
        "hashtags": [clean_tag, "AIVideo", "Seedance", "Shorts", "Reels", "TikTok"],
        "scene_prompts": prompts,
        "audio_prompt": f"Upbeat cinematic sound design & subtle riser matching {resolved_topic} ({niche})",
    }


def _extract_json_block(raw: str) -> dict[str, Any] | None:
    text = raw.strip()
    if text.startswith("```"):
        lines = text.splitlines()
        text = "\n".join(lines[1:-1] if lines[-1].strip().startswith("```") else lines[1:]).strip()
    try:
        parsed = json.loads(text)
        return parsed if isinstance(parsed, dict) else None
    except Exception:
        start = text.find("{")
        end = text.rfind("}")
        if start != -1 and end > start:
            try:
                parsed = json.loads(text[start : end + 1])
                return parsed if isinstance(parsed, dict) else None
            except Exception:
                return None
    return None


async def _plan_viral_concept_with_llm(
    db: AsyncSession,
    *,
    organization_id: uuid.UUID,
    topic: str,
    niche: str,
    scene_count: int,
    preset_mode: str,
    use_sandbox: bool,
) -> dict[str, Any]:
    """Two-stage GPT-4 ideation & production planning (n8n #5110) with deterministic fallback."""
    fallback = _build_viral_concept(topic, niche, scene_count, preset_mode=preset_mode)
    if use_sandbox:
        return fallback

    resolved_topic = topic.strip()
    try:
        if resolved_topic.lower() in {"", "auto", "trending", "asmr"}:
            idea_res, _ = await execute_text_with_failover(
                db,
                organization_id=organization_id,
                preferred_provider_key="openai",
                request=AiGenerationRequest(
                    model_key="gpt-4o",
                    system_instructions=(
                        "You are Stage 1 (Viral Idea Agent) for an autonomous ASMR YouTube Shorts factory. "
                        "Return ONE specific, visually mesmerizing, tactile ASMR video concept in 1 sentence."
                    ),
                    user_prompt=f"Generate a trending {niche} ASMR YouTube Shorts concept.",
                    temperature=0.8,
                    max_output_tokens=120,
                    response_format="TEXT",
                ),
            )
            if idea_res.text and not idea_res.is_sandbox:
                resolved_topic = idea_res.text.strip().splitlines()[0][:280]

        plan_res, _ = await execute_text_with_failover(
            db,
            organization_id=organization_id,
            preferred_provider_key="openai",
            request=AiGenerationRequest(
                model_key="gpt-4o",
                system_instructions=(
                    "You are Stage 2 (Production Planner Agent). Return ONLY valid JSON with keys: "
                    "concept_title (<=100 chars, include #Shorts), caption, hashtags (array of 4-8 strings), "
                    f"scene_prompts (array of exactly {scene_count} detailed 9:16 visual prompts), "
                    "and audio_prompt (crisp ASMR/sound-design prompt)."
                ),
                user_prompt=(
                    f"Concept: {resolved_topic}\nNiche: {niche}\nMode: {preset_mode}\n"
                    f"Scene count: {scene_count}\nAspect ratio: 9:16"
                ),
                temperature=0.7,
                max_output_tokens=900,
                response_format="JSON",
            ),
        )
        parsed = _extract_json_block(plan_res.text or "")
        if parsed and isinstance(parsed.get("scene_prompts"), list) and parsed["scene_prompts"]:
            prompts = [str(p).strip() for p in parsed["scene_prompts"] if str(p).strip()][
                :scene_count
            ]
            while len(prompts) < scene_count:
                prompts.append(fallback["scene_prompts"][len(prompts)])
            title = str(parsed.get("concept_title") or fallback["concept_title"]).strip()[:100]
            if "#shorts" not in title.lower():
                title = f"{title[:92]} #Shorts"
            hashtags = [
                str(h).lstrip("#").strip()
                for h in (parsed.get("hashtags") or fallback["hashtags"])
                if str(h).strip()
            ][:15]
            return {
                "resolved_topic": resolved_topic or fallback["resolved_topic"],
                "concept_title": title,
                "caption": str(parsed.get("caption") or fallback["caption"]).strip()[:4900],
                "hashtags": hashtags or fallback["hashtags"],
                "scene_prompts": prompts,
                "audio_prompt": str(parsed.get("audio_prompt") or fallback["audio_prompt"]).strip(),
            }
    except Exception:
        pass
    return fallback


async def _stage_final_video_to_s3(
    *,
    org_id: uuid.UUID,
    run_id: uuid.UUID,
    final_video_url: str,
    use_sandbox: bool,
) -> tuple[str, int]:
    """Download stitched MP4 safely (SSRF-checked) and stage it to S3/MinIO for YouTube upload."""
    s3_key = f"org/{org_id}/viral-videos/{run_id}/final.mp4"
    if use_sandbox:
        return s3_key, 1024
    await validate_external_url(final_video_url)
    async with create_safe_async_client(timeout=120.0, require_https=True) as client:
        resp = await client.get(final_video_url)
        resp.raise_for_status()
        video_bytes = resp.content
    if not video_bytes:
        raise RuntimeError("Stitched video URL returned empty body.")
    status_code = await put_object(s3_key, video_bytes, content_type="video/mp4")
    if status_code not in (200, 201):
        raise RuntimeError(f"Failed to stage stitched video to S3 (HTTP {status_code}).")
    return s3_key, len(video_bytes)


async def queue_viral_video_run(
    db: AsyncSession,
    *,
    tenant_context: TenantContext,
    dto: ViralVideoRunRequestDTO,
    idempotency_key: str | None = None,
) -> ViralVideoRun:
    """Create a QUEUED ViralVideoRun for asynchronous Celery execution."""
    org_id = tenant_context.organization.id
    if idempotency_key:
        existing = (
            await db.execute(
                select(ViralVideoRun).where(
                    ViralVideoRun.organization_id == org_id,
                    ViralVideoRun.idempotency_key == idempotency_key,
                    ViralVideoRun.deleted_at.is_(None),
                )
            )
        ).scalar_one_or_none()
        if existing is not None:
            return existing
    settings = get_settings()
    is_sandbox = settings.ENABLE_SANDBOX_MODE or settings.ENVIRONMENT in (
        "development",
        "testing",
        "sandbox",
    )
    fal_key = await resolve_platform_api_key(db, "fal_ai")
    now = datetime.now(timezone.utc)
    run = ViralVideoRun(
        id=uuid.uuid4(),
        organization_id=org_id,
        business_id=dto.business_id,
        created_by_user_id=tenant_context.user.id,
        topic=dto.topic,
        niche=dto.niche,
        aspect_ratio=dto.aspect_ratio,
        scene_count=dto.scene_count,
        status="QUEUED",
        target_platforms_json=list(dto.target_platforms),
        auto_publish=dto.auto_publish,
        is_sandbox=is_sandbox or not fal_key,
        idempotency_key=idempotency_key,
        created_at=now,
        updated_at=now,
    )
    db.add(run)
    await db.flush()
    return run


async def execute_queued_viral_video_run(
    db: AsyncSession,
    *,
    tenant_context: TenantContext,
    run_id: uuid.UUID,
    dto: ViralVideoRunRequestDTO,
) -> ViralVideoRun:
    """Execute a previously queued ViralVideoRun inside a Celery worker."""
    run = await get_viral_video_run(db, tenant_context, run_id=run_id)
    return await _execute_viral_video_run(db, run=run, tenant_context=tenant_context, dto=dto)


async def run_viral_video_pipeline(
    db: AsyncSession,
    *,
    tenant_context: TenantContext,
    dto: ViralVideoRunRequestDTO,
    idempotency_key: str | None = None,
) -> ViralVideoRun:
    org_id = tenant_context.organization.id
    if idempotency_key:
        existing = (
            await db.execute(
                select(ViralVideoRun).where(
                    ViralVideoRun.organization_id == org_id,
                    ViralVideoRun.idempotency_key == idempotency_key,
                    ViralVideoRun.deleted_at.is_(None),
                )
            )
        ).scalar_one_or_none()
        if existing is not None:
            return existing

    run = await queue_viral_video_run(
        db, tenant_context=tenant_context, dto=dto, idempotency_key=idempotency_key
    )
    return await _execute_viral_video_run(db, run=run, tenant_context=tenant_context, dto=dto)


async def _execute_viral_video_run(
    db: AsyncSession,
    *,
    run: ViralVideoRun,
    tenant_context: TenantContext,
    dto: ViralVideoRunRequestDTO,
) -> ViralVideoRun:
    org_id = tenant_context.organization.id
    settings = get_settings()
    is_sandbox = settings.ENABLE_SANDBOX_MODE or settings.ENVIRONMENT in (
        "development",
        "testing",
        "sandbox",
    )
    fal_key = await resolve_platform_api_key(db, "fal_ai")
    use_sandbox = is_sandbox or not fal_key
    run.status = "IDEATING"
    run.is_sandbox = use_sandbox
    await db.flush()

    try:
        # Step 1: Two-Stage GPT-4 Ideation & Multi-Scene Prompts (n8n #5110)
        if dto.use_llm_planner:
            concept = await _plan_viral_concept_with_llm(
                db,
                organization_id=org_id,
                topic=dto.topic,
                niche=dto.niche,
                scene_count=dto.scene_count,
                preset_mode=dto.preset_mode,
                use_sandbox=use_sandbox,
            )
        else:
            concept = _build_viral_concept(
                dto.topic, dto.niche, dto.scene_count, preset_mode=dto.preset_mode
            )
        if concept.get("resolved_topic"):
            run.topic = str(concept["resolved_topic"])[:300]
        run.concept_title = concept["concept_title"]
        run.caption = concept["caption"]
        run.hashtags_json = concept["hashtags"]
        run.scene_prompts_json = concept["scene_prompts"]
        run.audio_prompt = concept["audio_prompt"]
        run.status = "RENDERING_SCENES"
        await db.flush()

        # Step 2: Seedance video clip generation
        fal_adapter = FalAiAdapter()
        scene_urls: list[str] = []
        for idx, prompt in enumerate(run.scene_prompts_json):
            if use_sandbox:
                digest = hashlib.sha256(f"{run.id}:scene:{idx}:{prompt}".encode()).hexdigest()[:12]
                scene_urls.append(
                    f"https://sandbox.socionai.local/media/seedance-scene-{idx + 1}-{digest}.mp4"
                )
            else:
                res = await fal_adapter.generate_video(
                    AiVideoGenerationRequest(
                        prompt=prompt,
                        aspect_ratio=dto.aspect_ratio,
                        duration_seconds=dto.duration_per_scene_seconds,
                        model_key=dto.seedance_model,
                    ),
                    api_key=fal_key,
                )
                if res.video_url:
                    scene_urls.append(res.video_url)
        run.scene_video_urls_json = scene_urls
        run.status = "GENERATING_AUDIO"
        await db.flush()

        # Step 3: Fal AI audio / ASMR SFX synthesis
        audio_res = await fal_adapter.generate_audio_sfx(
            prompt=run.audio_prompt or run.topic,
            duration_seconds=dto.scene_count * dto.duration_per_scene_seconds,
            model_key=dto.audio_model,
            video_url=scene_urls[0] if scene_urls else None,
            api_key=fal_key,
            sandbox_mode=use_sandbox,
        )
        run.audio_url = audio_res.get("audio_url")
        run.status = "STITCHING"
        await db.flush()

        # Step 4: Fal AI FFmpeg compose / stitch
        stitch_res = await fal_adapter.stitch_video_audio(
            video_urls=scene_urls,
            audio_url=run.audio_url,
            api_key=fal_key,
            sandbox_mode=use_sandbox,
        )
        run.final_video_url = stitch_res.get("video_url")

        # Step 5: Stage MP4 to S3/MinIO + Multi-platform publishing (YouTube Shorts, TikTok, Reels)
        publish_results: dict[str, Any] = {}
        if dto.auto_publish and run.final_video_url:
            run.status = "PUBLISHING"
            await db.flush()
            s3_key, byte_length = await _stage_final_video_to_s3(
                org_id=org_id,
                run_id=run.id,
                final_video_url=run.final_video_url,
                use_sandbox=use_sandbox,
            )
            total_duration = dto.scene_count * dto.duration_per_scene_seconds
            media_asset = {
                "media_kind": "VIDEO",
                "s3_key": s3_key,
                "byte_length": byte_length,
                "url": run.final_video_url,
                "public_url": run.final_video_url,
                "filename": f"viral-{run.id}.mp4",
                "mime_type": "video/mp4",
                "duration_seconds": total_duration,
            }
            for platform in dto.target_platforms:
                try:
                    adapter = PublishingAdapterRegistry.get_adapter(platform)
                    destinations = await adapter.list_publishable_destinations(
                        db, tenant_context=tenant_context, business_id=dto.business_id
                    )
                    eligible = next((d for d in destinations if d.is_eligible_to_publish), None)
                    if eligible is None:
                        publish_results[platform] = {
                            "status": "SKIPPED_NO_DESTINATION",
                            "message": f"No connected {platform} destination account found.",
                        }
                        continue
                    dispatch = await adapter.publish(
                        db,
                        tenant_context=tenant_context,
                        req=PublishingDispatchRequest(
                            organization_id=org_id,
                            schedule_id=run.id,
                            target_id=uuid.uuid5(run.id, platform),
                            business_id=dto.business_id
                            or getattr(eligible, "business_id", None)
                            or org_id,
                            location_id=eligible.location_id,
                            provider_key=platform,
                            external_account_ref_id=eligible.external_account_ref_id,
                            integration_connection_id=getattr(
                                eligible, "integration_connection_id", None
                            ),
                            title=(run.concept_title or run.topic)[:250],
                            body_text=run.caption or run.topic,
                            link_url=None,
                            hashtags=run.hashtags_json,
                            content_type="SHORT_VIDEO",
                            variant_payload={
                                "title": (run.concept_title or run.topic)[:100],
                                "aspect_ratio": dto.aspect_ratio,
                                "privacy_status": dto.privacy_status,
                                "category_id": "22",
                                "made_for_kids": False,
                            },
                            media_assets=[media_asset],
                            idempotency_key=f"viral:{run.id}:{platform}",
                        ),
                    )
                    publish_results[platform] = {
                        "status": dispatch.status,
                        "external_post_id": dispatch.external_post_id,
                        "external_post_url": dispatch.external_post_url,
                        "error_message": dispatch.error_message,
                    }
                except Exception as exc:
                    publish_results[platform] = {
                        "status": "FAILED",
                        "error_message": str(exc)[:300],
                    }

        run.publish_results_json = publish_results
        run.status = "COMPLETED"
        run.completed_at = datetime.now(timezone.utc)
        await db.flush()
        await emit_publishing_notification(
            db,
            organization_id=org_id,
            business_id=dto.business_id,
            recipient_user_id=tenant_context.user.id,
            notification_type="AUTOMATION",
            title=f"AI Short Ready: {(run.concept_title or run.topic)[:80]}",
            message=f"Pipeline completed ({run.status}) for {', '.join(dto.target_platforms)}.",
            dedup_key=f"viral-video:{run.id}:COMPLETED",
        )
        return run
    except Exception as exc:
        run.status = "FAILED"
        run.error_message = str(exc)[:500]
        await db.flush()
        await emit_publishing_notification(
            db,
            organization_id=org_id,
            business_id=dto.business_id,
            recipient_user_id=tenant_context.user.id,
            notification_type="AUTOMATION",
            title=f"AI Short Failed: {run.topic[:80]}",
            message=run.error_message or "Pipeline execution failed.",
            dedup_key=f"viral-video:{run.id}:FAILED",
        )
        return run


async def list_viral_video_runs(
    db: AsyncSession,
    tenant_context: TenantContext,
    *,
    business_id: uuid.UUID | None = None,
    limit: int = 20,
) -> list[ViralVideoRun]:
    stmt = (
        select(ViralVideoRun)
        .where(
            ViralVideoRun.organization_id == tenant_context.organization.id,
            ViralVideoRun.deleted_at.is_(None),
        )
        .order_by(ViralVideoRun.created_at.desc())
        .limit(limit)
    )
    if business_id is not None:
        stmt = stmt.where(ViralVideoRun.business_id == business_id)
    return list((await db.execute(stmt)).scalars().all())


async def get_viral_video_run(
    db: AsyncSession,
    tenant_context: TenantContext,
    *,
    run_id: uuid.UUID,
) -> ViralVideoRun:
    row = (
        await db.execute(
            select(ViralVideoRun).where(
                ViralVideoRun.id == run_id,
                ViralVideoRun.organization_id == tenant_context.organization.id,
                ViralVideoRun.deleted_at.is_(None),
            )
        )
    ).scalar_one_or_none()
    if row is None:
        raise ResourceNotFoundException("ViralVideoRun", str(run_id))
    return row
