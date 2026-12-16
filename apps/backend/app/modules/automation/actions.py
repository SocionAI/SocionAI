"""Allowlisted adapters to existing public domain services."""

from __future__ import annotations

import re
import uuid
from datetime import datetime, timedelta, timezone
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.authorization import PermissionDeniedException
from app.core.exceptions import ValidationException
from app.core.tenancy import TenantContext


class NotificationPayload(BaseModel):
    model_config = ConfigDict(extra="forbid")
    title: str = Field(min_length=2, max_length=160)
    message: str = Field(min_length=2, max_length=2000)


class TaskPayload(BaseModel):
    model_config = ConfigDict(extra="forbid")
    campaign_id: uuid.UUID
    title: str = Field(min_length=2, max_length=240)
    description: str | None = Field(default=None, max_length=1000)
    assignee_user_id: uuid.UUID | None = None


class ContactPayload(BaseModel):
    model_config = ConfigDict(extra="forbid")
    contact_id: uuid.UUID
    lead_status: str = Field(pattern="^(NONE|POTENTIAL_LEAD|QUALIFIED_LEAD|CONVERTED|NOT_A_LEAD)$")


class CrmAssignLeadPayload(BaseModel):
    model_config = ConfigDict(extra="forbid")
    lead_id: uuid.UUID
    owner_user_id: uuid.UUID


class CrmUpdateLeadStatusPayload(BaseModel):
    model_config = ConfigDict(extra="forbid")
    lead_id: uuid.UUID
    status: str = Field(
        pattern="^(NEW|UNQUALIFIED|QUALIFIED|HIGH_PRIORITY|NURTURING|CONVERTED|LOST)$"
    )


class CrmUpdateContactFieldPayload(BaseModel):
    model_config = ConfigDict(extra="forbid")
    contact_id: uuid.UUID
    field_name: str = Field(min_length=1, max_length=64)
    field_value: str = Field(max_length=255)


class CrmTagModifyPayload(BaseModel):
    model_config = ConfigDict(extra="forbid")
    contact_id: uuid.UUID
    tag: str = Field(min_length=1, max_length=80)


class CrmActivityActionPayload(BaseModel):
    model_config = ConfigDict(extra="forbid")
    title: str = Field(min_length=2, max_length=240)
    contact_id: uuid.UUID | None = None
    lead_id: uuid.UUID | None = None
    assigned_user_id: uuid.UUID | None = None


class CrmAddToCampaignPayload(BaseModel):
    model_config = ConfigDict(extra="forbid")
    contact_id: uuid.UUID
    campaign_id: uuid.UUID


class CrmUpdateLifecyclePayload(BaseModel):
    model_config = ConfigDict(extra="forbid")
    contact_id: uuid.UUID
    lifecycle_stage_key: str = Field(min_length=2, max_length=48)


class SeoAssignRecommendationPayload(BaseModel):
    model_config = ConfigDict(extra="forbid")
    recommendation_id: uuid.UUID
    assigned_to_user_id: uuid.UUID
    notes: str | None = Field(default=None, max_length=1000)


class SeoTriggerAuditPayload(BaseModel):
    model_config = ConfigDict(extra="forbid")
    website_id: uuid.UUID


class FetchLandingPagePayload(BaseModel):
    model_config = ConfigDict(extra="forbid")
    url: str = Field(min_length=8, max_length=1000)


class FetchUnprocessedFeedbackPayload(BaseModel):
    model_config = ConfigDict(extra="forbid")
    business_id: uuid.UUID
    include_baserow: bool = True


class AnalyzeProcessFeedbackPayload(BaseModel):
    model_config = ConfigDict(extra="forbid")
    business_id: uuid.UUID
    feedback_items: list[dict] | None = None
    provider_key: str = Field(default="openai", max_length=64)
    model_key: str = Field(default="gpt-4o", max_length=120)


class ApplySopImprovementsPayload(BaseModel):
    model_config = ConfigDict(extra="forbid")
    business_id: uuid.UUID
    suggestion_ids: list[str] | None = None


class AnalyzeLandingPageCroPayload(BaseModel):
    model_config = ConfigDict(extra="forbid")
    business_id: uuid.UUID
    url: str = Field(min_length=8, max_length=1000)
    fetched_page: dict | str | None = None
    website_id: uuid.UUID | None = None
    target_audience: str | None = Field(default=None, max_length=500)
    conversion_goal: str | None = Field(default=None, max_length=300)
    provider_key: str = Field(default="openai", max_length=64)
    model_key: str = Field(default="gpt-4o", max_length=64)
    save_recommendations: bool = False


class ResearchLinkedInTopicPayload(BaseModel):
    model_config = ConfigDict(extra="forbid")
    business_id: uuid.UUID
    industry: str | None = Field(default=None, max_length=160)
    audience: str | None = Field(default=None, max_length=255)
    tone: str | None = Field(default=None, max_length=64)
    writing_style: str | None = Field(default=None, max_length=400)
    provider_key: str | None = Field(default="openai", max_length=64)
    model_key: str | None = Field(default=None, max_length=120)


class GenerateViralVideoPayload(BaseModel):
    model_config = ConfigDict(extra="forbid")
    business_id: uuid.UUID | None = None
    topic: str = Field(default="auto", min_length=1, max_length=300)
    niche: str = Field(default="asmr", max_length=120)
    preset_mode: Literal["general", "asmr_youtube_shorts"] = "asmr_youtube_shorts"
    aspect_ratio: Literal["9:16", "16:9", "1:1"] = "9:16"
    scene_count: int = Field(default=3, ge=1, le=6)
    target_platforms: list[Literal["tiktok", "youtube", "instagram"]] = Field(
        default_factory=lambda: ["youtube"]
    )
    auto_publish: bool = True
    privacy_status: Literal["public", "unlisted", "private"] = "public"
    use_llm_planner: bool = True
    audio_model: str = Field(default="fal-ai/stable-audio", max_length=120)


_STEP_REF_RE = re.compile(r"^\$steps\.([A-Za-z][A-Za-z0-9_-]{0,47})\.([a-z][a-z0-9_]{0,40})$")
_ALLOWED_STEP_FIELDS = {
    "topic",
    "hook",
    "angle",
    "image_prompt",
    "hashtags",
    "job_id",
    "ai_content_id",
    "title",
    "body",
    "ai_media_asset_id",
    "publishing_media_asset_id",
    "signals",
    "final_url",
    "roast_summary",
    "overall_score",
    "feedback_items",
    "suggestion_ids",
    "summary",
}


def _dummy_for_step_ref(field: str) -> object:
    if field in {"job_id", "ai_content_id", "ai_media_asset_id", "publishing_media_asset_id"}:
        return str(uuid.UUID(int=2))
    if field == "hashtags":
        return ["LinkedIn"]
    if field == "feedback_items":
        return [{"feedback_id": str(uuid.UUID(int=2))}]
    if field == "suggestion_ids":
        return [str(uuid.UUID(int=2))]
    if field == "signals":
        return {"title": "Placeholder"}
    if field == "overall_score":
        return 75
    return "Placeholder step output value"


def _substitute_validation_refs(value: object) -> object:
    if isinstance(value, str):
        if value == "$run.next_publish_at":
            return (datetime.now(timezone.utc) + timedelta(minutes=5)).isoformat()
        match = _STEP_REF_RE.match(value)
        if match:
            field = match.group(2)
            if field not in _ALLOWED_STEP_FIELDS:
                raise ValueError(f"Unsupported step output field '{field}'.")
            return _dummy_for_step_ref(field)
        return value
    if isinstance(value, list):
        return [_substitute_validation_refs(item) for item in value]
    if isinstance(value, dict):
        return {k: _substitute_validation_refs(v) for k, v in value.items()}
    return value


def validate_action(action: str, payload: dict) -> BaseModel:
    """Validate the exact service DTO, rejecting unknown or unsafe options."""
    from app.modules.ai_engine.schemas import AiGenerateCopyRequestDTO, AiImageGenerateRequestDTO
    from app.modules.automation.lead_gen_agent import LeadGenRunRequestDTO
    from app.modules.campaigns.schemas import CampaignCreateDTO
    from app.modules.publishing.schemas import ScheduleCreateRequestDTO

    contracts = {
        "notification": NotificationPayload,
        "create_task": TaskPayload,
        "update_contact": ContactPayload,
        "create_campaign": CampaignCreateDTO,
        "generate_copy": AiGenerateCopyRequestDTO,
        "research_linkedin_topic": ResearchLinkedInTopicPayload,
        "generate_viral_video": GenerateViralVideoPayload,
        "generate_image": AiImageGenerateRequestDTO,
        "schedule_content": ScheduleCreateRequestDTO,
        "crm_assign_lead": CrmAssignLeadPayload,
        "crm_update_lead_status": CrmUpdateLeadStatusPayload,
        "crm_update_contact_field": CrmUpdateContactFieldPayload,
        "crm_add_tag": CrmTagModifyPayload,
        "crm_remove_tag": CrmTagModifyPayload,
        "crm_create_task": CrmActivityActionPayload,
        "crm_create_reminder": CrmActivityActionPayload,
        "crm_add_to_campaign": CrmAddToCampaignPayload,
        "crm_update_lifecycle_stage": CrmUpdateLifecyclePayload,
        "seo_assign_recommendation": SeoAssignRecommendationPayload,
        "seo_trigger_audit": SeoTriggerAuditPayload,
        "fetch_landing_page": FetchLandingPagePayload,
        "analyze_landing_page_cro": AnalyzeLandingPageCroPayload,
        "lead_gen_run": LeadGenRunRequestDTO,
        "fetch_unprocessed_feedback": FetchUnprocessedFeedbackPayload,
        "analyze_process_feedback": AnalyzeProcessFeedbackPayload,
        "apply_sop_improvements": ApplySopImprovementsPayload,
    }
    contract = contracts.get(action)
    if contract is None or set(payload) - contract.model_fields.keys():
        raise ValueError("Unsupported action configuration.")
    compiled = _substitute_validation_refs(dict(payload))
    for field in ("contact_id", "campaign_id", "lead_id"):
        if compiled.get(field) == f"$event.{field}":
            compiled[field] = str(uuid.UUID(int=1))
    dto = contract.model_validate(compiled)
    # The publishing service enforces approvals and destination capabilities. Automation
    # never uses its immediate-publication bypass; scheduling remains a separate action.
    if action == "schedule_content" and payload.get("publish_now"):
        raise ValueError("Automation cannot request immediate publication.")
    if action == "generate_copy" and payload.get("async_mode"):
        raise ValueError("Automation tracks the existing synchronous generation result.")
    return dto


def _resolve_value(value: object, facts: dict, step_outputs: dict[str, dict]) -> object:
    if isinstance(value, str):
        if value == "$run.next_publish_at":
            return (datetime.now(timezone.utc) + timedelta(minutes=2)).isoformat()
        match = _STEP_REF_RE.match(value)
        if match:
            node_id, field = match.group(1), match.group(2)
            node_out = step_outputs.get(node_id)
            if not isinstance(node_out, dict) or field not in node_out or node_out[field] is None:
                raise ValidationException(
                    f"Required prior step output '{node_id}.{field}' is unavailable."
                )
            return node_out[field]
        return value
    if isinstance(value, list):
        return [_resolve_value(item, facts, step_outputs) for item in value]
    if isinstance(value, dict):
        return {k: _resolve_value(v, facts, step_outputs) for k, v in value.items()}
    return value


def resolve_action_payload(
    payload: dict, facts: dict, *, step_outputs: dict[str, dict] | None = None
) -> dict:
    """Only typed event/step identity & content bindings; no scripts or expressions."""
    resolved = _resolve_value(dict(payload), facts, step_outputs or {})
    assert isinstance(resolved, dict)
    for field in ("contact_id", "campaign_id", "lead_id"):
        if resolved.get(field) == f"$event.{field}":
            if not facts.get(field):
                raise ValidationException("The triggering event has no required target record.")
            resolved[field] = str(uuid.UUID(str(facts[field])))
    return resolved


async def execute_action(
    db: AsyncSession,
    *,
    tenant_context: TenantContext,
    business_id: uuid.UUID,
    action: str,
    payload: dict,
    operation_id: uuid.UUID,
) -> dict:
    """Stable keys make supported domain effects safe to recover after a crash."""
    from app.modules.automation.schemas import ACTION_PERMISSIONS
    from app.modules.business.services import authorize_business_access, get_business

    permission = ACTION_PERMISSIONS[action]
    from app.modules.automation.service import allowed

    if not allowed(tenant_context, permission):
        raise PermissionDeniedException(permission)
    await get_business(db, business_id, organization_id=tenant_context.organization.id)
    await authorize_business_access(db, tenant_context, business_id, permission)
    dto = validate_action(action, payload)
    if hasattr(dto, "business_id") and dto.business_id != business_id:
        raise ValidationException("Action business must match the workflow business.")
    key = f"automation:{operation_id}"
    if action == "notification":
        from app.modules.publishing.notifications import emit_publishing_notification

        row = await emit_publishing_notification(
            db,
            organization_id=tenant_context.organization.id,
            business_id=business_id,
            recipient_user_id=tenant_context.user.id,
            notification_type="AUTOMATION",
            title=dto.title,
            message=dto.message,
            dedup_key=key,
        )
        return {"notification_id": str(row.id)}
    if action == "create_campaign":
        from app.modules.campaigns.service import create_campaign

        row = await create_campaign(
            db, tenant_context=tenant_context, payload=dto, idempotency_key=key
        )
        return {"campaign_id": str(row.id)}
    if action == "create_task":
        from app.modules.campaigns.schemas import CampaignTaskCreateDTO
        from app.modules.campaigns.service import create_automation_task

        row = await create_automation_task(
            db,
            tenant_context=tenant_context,
            business_id=business_id,
            campaign_id=dto.campaign_id,
            operation_id=operation_id,
            dto=CampaignTaskCreateDTO(**dto.model_dump(exclude={"campaign_id"})),
        )
        return {"task_id": str(row.id)}
    if action == "update_contact":
        from app.modules.inbox.service import update_automation_contact

        row = await update_automation_contact(
            db,
            tenant_context=tenant_context,
            business_id=business_id,
            contact_id=dto.contact_id,
            lead_status=dto.lead_status,
            operation_id=operation_id,
        )
        return {"contact_id": str(row.id), "lead_status": row.lead_status}
    if action == "research_linkedin_topic":
        from app.modules.ai_engine.service import research_linkedin_topic

        return await research_linkedin_topic(
            db,
            tenant_context=tenant_context,
            business_id=dto.business_id,
            industry=dto.industry,
            audience=dto.audience,
            tone=dto.tone,
            writing_style=dto.writing_style,
            provider_key=dto.provider_key,
            model_key=dto.model_key,
        )
    if action == "generate_viral_video":
        from app.modules.automation.viral_video_pipeline import (
            ViralVideoRunRequestDTO,
            ViralVideoRunResponseDTO,
            run_viral_video_pipeline,
        )

        run = await run_viral_video_pipeline(
            db,
            tenant_context=tenant_context,
            dto=ViralVideoRunRequestDTO(
                business_id=dto.business_id or business_id,
                topic=dto.topic,
                niche=dto.niche,
                preset_mode=dto.preset_mode,
                aspect_ratio=dto.aspect_ratio,
                scene_count=dto.scene_count,
                target_platforms=dto.target_platforms,
                auto_publish=dto.auto_publish,
                privacy_status=dto.privacy_status,
                use_llm_planner=dto.use_llm_planner,
                audio_model=dto.audio_model,
            ),
            idempotency_key=key,
        )
        return ViralVideoRunResponseDTO.model_validate(run).model_dump(mode="json")
    if action == "generate_image":
        from app.modules.ai_engine.service import generate_images
        from app.modules.publishing.schemas import ImportAiMediaRequestDTO
        from app.modules.publishing.service import import_ai_media_asset

        assets = await generate_images(
            db, tenant_context=tenant_context, dto=dto, idempotency_key=key
        )
        if not assets:
            raise ValidationException("No image asset was produced by the AI provider.")
        ai_media_id = uuid.UUID(str(assets[0]["id"]))
        pub_media = await import_ai_media_asset(
            db,
            tenant_context=tenant_context,
            dto=ImportAiMediaRequestDTO(
                business_id=dto.business_id,
                location_id=dto.location_id,
                ai_media_asset_id=ai_media_id,
            ),
        )
        return {
            "ai_media_asset_id": str(ai_media_id),
            "publishing_media_asset_id": str(pub_media.id),
        }
    if action == "generate_copy":
        from app.modules.ai_engine.service import generate_copy

        result = await generate_copy(
            db, tenant_context=tenant_context, dto=dto, idempotency_key=key
        )
        if result["job"].status != "SUCCEEDED":
            raise ValidationException(
                "The AI job did not complete successfully; review its status."
            )
        items = result.get("items") or []
        first = items[0] if items else None
        out: dict[str, object] = {"job_id": str(result["job"].id)}
        if first is not None:
            out["ai_content_id"] = str(first.id)
            out["title"] = first.title
            out["body"] = first.body_text
            out["hashtags"] = list(first.hashtags_json or [])
        return out
    if action == "schedule_content":
        from app.modules.publishing.service import create_schedule

        row = await create_schedule(db, tenant_context=tenant_context, dto=dto, idempotency_key=key)
        return {"content_schedule_id": str(row.id)}
    if action == "crm_assign_lead":
        from app.modules.crm.automation_hooks import automation_assign_lead

        return await automation_assign_lead(
            db,
            tenant_context=tenant_context,
            business_id=business_id,
            lead_id=dto.lead_id,
            owner_user_id=dto.owner_user_id,
            operation_id=operation_id,
        )
    if action == "crm_update_lead_status":
        from app.modules.crm.automation_hooks import automation_update_lead_status

        return await automation_update_lead_status(
            db,
            tenant_context=tenant_context,
            business_id=business_id,
            lead_id=dto.lead_id,
            status=dto.status,
            operation_id=operation_id,
        )
    if action == "crm_update_contact_field":
        from app.modules.crm.automation_hooks import automation_update_contact_field

        return await automation_update_contact_field(
            db,
            tenant_context=tenant_context,
            business_id=business_id,
            contact_id=dto.contact_id,
            field_name=dto.field_name,
            field_value=dto.field_value,
            operation_id=operation_id,
        )
    if action in {"crm_add_tag", "crm_remove_tag"}:
        from app.modules.crm.automation_hooks import automation_modify_contact_tag

        return await automation_modify_contact_tag(
            db,
            tenant_context=tenant_context,
            business_id=business_id,
            contact_id=dto.contact_id,
            tag=dto.tag,
            remove=(action == "crm_remove_tag"),
            operation_id=operation_id,
        )
    if action in {"crm_create_task", "crm_create_reminder"}:
        from app.modules.crm.automation_hooks import automation_create_crm_activity

        return await automation_create_crm_activity(
            db,
            tenant_context=tenant_context,
            business_id=business_id,
            activity_type="REMINDER" if action == "crm_create_reminder" else "TASK",
            title=dto.title,
            contact_id=dto.contact_id,
            lead_id=dto.lead_id,
            assigned_user_id=dto.assigned_user_id,
            operation_id=operation_id,
        )
    if action == "crm_add_to_campaign":
        from app.modules.crm.automation_hooks import automation_add_contact_to_campaign

        return await automation_add_contact_to_campaign(
            db,
            tenant_context=tenant_context,
            business_id=business_id,
            contact_id=dto.contact_id,
            campaign_id=dto.campaign_id,
            operation_id=operation_id,
        )
    if action == "crm_update_lifecycle_stage":
        from app.modules.crm.automation_hooks import automation_update_lifecycle_stage

        return await automation_update_lifecycle_stage(
            db,
            tenant_context=tenant_context,
            business_id=business_id,
            contact_id=dto.contact_id,
            lifecycle_stage_key=dto.lifecycle_stage_key,
            operation_id=operation_id,
        )
    if action == "seo_assign_recommendation":
        from app.modules.seo.automation_hooks import automation_assign_seo_recommendation

        return await automation_assign_seo_recommendation(
            db,
            tenant_context=tenant_context,
            business_id=business_id,
            recommendation_id=dto.recommendation_id,
            assigned_to_user_id=dto.assigned_to_user_id,
            notes=dto.notes,
            operation_id=operation_id,
        )
    if action == "seo_trigger_audit":
        from app.modules.seo.automation_hooks import automation_trigger_seo_audit

        return await automation_trigger_seo_audit(
            db,
            tenant_context=tenant_context,
            business_id=business_id,
            website_id=dto.website_id,
            operation_id=operation_id,
        )
    if action == "fetch_landing_page":
        from app.modules.seo.service_growth import fetch_landing_page_signals_for_cro

        return await fetch_landing_page_signals_for_cro(dto.url)
    if action == "analyze_landing_page_cro":
        from app.modules.seo.service_growth import (
            fetch_landing_page_signals_for_cro,
            run_landing_page_cro_audit,
        )

        fetched = (
            dto.fetched_page
            if isinstance(dto.fetched_page, dict) and dto.fetched_page.get("signals")
            else await fetch_landing_page_signals_for_cro(dto.url)
        )
        return await run_landing_page_cro_audit(
            db,
            ctx=tenant_context,
            business_id=dto.business_id,
            fetched_page=fetched,
            website_id=dto.website_id,
            target_audience=dto.target_audience,
            conversion_goal=dto.conversion_goal,
            provider_key=dto.provider_key,
            model_key=dto.model_key,
            save_recommendations=dto.save_recommendations,
        )
    if action == "lead_gen_run":
        from app.modules.automation.lead_gen_agent import run_lead_generation_pipeline

        return await run_lead_generation_pipeline(
            db,
            tenant_context=tenant_context,
            dto=dto,
        )
    if action == "fetch_unprocessed_feedback":
        from app.modules.automation.process_improvement import fetch_unprocessed_feedback

        return await fetch_unprocessed_feedback(
            db,
            ctx=tenant_context,
            business_id=dto.business_id,
            include_baserow=dto.include_baserow,
        )
    if action == "analyze_process_feedback":
        from app.modules.automation.process_improvement import analyze_process_feedback

        return await analyze_process_feedback(
            db,
            ctx=tenant_context,
            business_id=dto.business_id,
            feedback_items=dto.feedback_items,
            provider_key=dto.provider_key,
            model_key=dto.model_key,
        )
    if action == "apply_sop_improvements":
        from app.modules.automation.process_improvement import apply_sop_improvements

        return await apply_sop_improvements(
            db,
            ctx=tenant_context,
            business_id=dto.business_id,
            suggestion_ids=dto.suggestion_ids,
        )
    raise ValidationException("Action is unavailable.")
