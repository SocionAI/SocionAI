"""Allowlisted adapters to existing public domain services."""

from __future__ import annotations

import uuid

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


def validate_action(action: str, payload: dict) -> BaseModel:
    """Validate the exact service DTO, rejecting unknown or unsafe options."""
    from app.modules.ai_engine.schemas import AiGenerateCopyRequestDTO
    from app.modules.campaigns.schemas import CampaignCreateDTO
    from app.modules.publishing.schemas import ScheduleCreateRequestDTO

    contracts = {
        "notification": NotificationPayload,
        "create_task": TaskPayload,
        "update_contact": ContactPayload,
        "create_campaign": CampaignCreateDTO,
        "generate_copy": AiGenerateCopyRequestDTO,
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
    }
    contract = contracts.get(action)
    if contract is None or set(payload) - contract.model_fields.keys():
        raise ValueError("Unsupported action configuration.")
    compiled = dict(payload)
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


def resolve_action_payload(payload: dict, facts: dict) -> dict:
    """Only typed contact/campaign/lead identity bindings; no scripts or expressions."""
    resolved = dict(payload)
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
    if action == "generate_copy":
        from app.modules.ai_engine.service import generate_copy

        result = await generate_copy(
            db, tenant_context=tenant_context, dto=dto, idempotency_key=key
        )
        if result["job"].status != "SUCCEEDED":
            raise ValidationException(
                "The AI job did not complete successfully; review its status."
            )
        return {"job_id": str(result["job"].id)}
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
    raise ValidationException("Action is unavailable.")
