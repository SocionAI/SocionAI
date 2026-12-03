"""Idempotent Automation Action Execution Hooks for Enterprise CRM (Prompt 35 §12 & §13)."""

from __future__ import annotations

import uuid
from datetime import datetime, timezone
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.common.events import domain_effect_recorded, record_domain_effect
from app.core.exceptions import ResourceNotFoundException, ValidationException
from app.core.tenancy import TenantContext
from app.modules.crm.models import (
    CrmActivity,
    CrmActivityType,
    CrmContact,
    CrmLead,
    CrmLifecycleHistory,
    CrmSegment,
)
from app.modules.crm.service import record_crm_audit


async def automation_assign_lead(
    db: AsyncSession,
    *,
    tenant_context: TenantContext,
    business_id: uuid.UUID,
    lead_id: uuid.UUID,
    owner_user_id: uuid.UUID,
    operation_id: uuid.UUID,
) -> dict[str, Any]:
    org_id = tenant_context.organization.id
    if await domain_effect_recorded(db, organization_id=org_id, operation_id=operation_id):
        return {"lead_id": str(lead_id), "idempotent_replay": True}
    lead = await db.get(CrmLead, lead_id)
    if lead is None or lead.organization_id != org_id or lead.is_deleted:
        raise ResourceNotFoundException("CrmLead", str(lead_id))
    lead.owner_user_id = owner_user_id
    record_domain_effect(
        db,
        organization_id=org_id,
        business_id=business_id,
        operation_id=operation_id,
        facts={"lead_id": str(lead.id), "owner_user_id": str(owner_user_id)},
    )
    record_crm_audit(
        db,
        organization_id=org_id,
        actor_user_id=tenant_context.user.id,
        action="crm:automation_lead_assigned",
        resource_type="crm_lead",
        resource_id=str(lead.id),
    )
    await db.commit()
    return {"lead_id": str(lead.id), "owner_user_id": str(owner_user_id)}


async def automation_update_lead_status(
    db: AsyncSession,
    *,
    tenant_context: TenantContext,
    business_id: uuid.UUID,
    lead_id: uuid.UUID,
    status: str,
    operation_id: uuid.UUID,
) -> dict[str, Any]:
    org_id = tenant_context.organization.id
    if await domain_effect_recorded(db, organization_id=org_id, operation_id=operation_id):
        return {"lead_id": str(lead_id), "idempotent_replay": True}
    lead = await db.get(CrmLead, lead_id)
    if lead is None or lead.organization_id != org_id or lead.is_deleted:
        raise ResourceNotFoundException("CrmLead", str(lead_id))
    lead.status = status
    record_domain_effect(
        db,
        organization_id=org_id,
        business_id=business_id,
        operation_id=operation_id,
        facts={"lead_id": str(lead.id), "lead_status": status},
    )
    await db.commit()
    return {"lead_id": str(lead.id), "status": status}


async def automation_update_contact_field(
    db: AsyncSession,
    *,
    tenant_context: TenantContext,
    business_id: uuid.UUID,
    contact_id: uuid.UUID,
    field_name: str,
    field_value: str,
    operation_id: uuid.UUID,
) -> dict[str, Any]:
    org_id = tenant_context.organization.id
    if await domain_effect_recorded(db, organization_id=org_id, operation_id=operation_id):
        return {"contact_id": str(contact_id), "idempotent_replay": True}
    ct = await db.get(CrmContact, contact_id)
    if ct is None or ct.organization_id != org_id or ct.is_deleted:
        raise ResourceNotFoundException("CrmContact", str(contact_id))
    allowed_direct = {"job_title", "company_name", "region", "country", "customer_status"}
    if field_name in allowed_direct:
        setattr(ct, field_name, field_value)
    else:
        cf = dict(ct.custom_fields_json or {})
        cf[field_name] = field_value
        ct.custom_fields_json = cf
    record_domain_effect(
        db,
        organization_id=org_id,
        business_id=business_id,
        operation_id=operation_id,
        facts={"contact_id": str(ct.id)},
    )
    await db.commit()
    return {"contact_id": str(ct.id), "field_name": field_name}


async def automation_modify_contact_tag(
    db: AsyncSession,
    *,
    tenant_context: TenantContext,
    business_id: uuid.UUID,
    contact_id: uuid.UUID,
    tag: str,
    remove: bool,
    operation_id: uuid.UUID,
) -> dict[str, Any]:
    org_id = tenant_context.organization.id
    if await domain_effect_recorded(db, organization_id=org_id, operation_id=operation_id):
        return {"contact_id": str(contact_id), "idempotent_replay": True}
    ct = await db.get(CrmContact, contact_id)
    if ct is None or ct.organization_id != org_id or ct.is_deleted:
        raise ResourceNotFoundException("CrmContact", str(contact_id))
    tags = set(ct.tags_json or [])
    if remove:
        tags.discard(tag)
    else:
        tags.add(tag)
    ct.tags_json = sorted(tags)
    record_domain_effect(
        db,
        organization_id=org_id,
        business_id=business_id,
        operation_id=operation_id,
        facts={"contact_id": str(ct.id)},
    )
    await db.commit()
    return {"contact_id": str(ct.id), "tags": ct.tags_json}


async def automation_create_crm_activity(
    db: AsyncSession,
    *,
    tenant_context: TenantContext,
    business_id: uuid.UUID,
    activity_type: str,
    title: str,
    contact_id: uuid.UUID | None,
    lead_id: uuid.UUID | None,
    assigned_user_id: uuid.UUID | None,
    operation_id: uuid.UUID,
) -> dict[str, Any]:
    org_id = tenant_context.organization.id
    if await domain_effect_recorded(db, organization_id=org_id, operation_id=operation_id):
        return {"idempotent_replay": True}
    act = CrmActivity(
        id=uuid.uuid4(),
        organization_id=org_id,
        business_id=business_id,
        contact_id=contact_id,
        lead_id=lead_id,
        assigned_user_id=assigned_user_id or tenant_context.user.id,
        created_by_user_id=tenant_context.user.id,
        activity_type=activity_type
        if activity_type in {a.value for a in CrmActivityType}
        else CrmActivityType.TASK.value,
        title=title[:240],
        priority="MEDIUM",
        due_at=datetime.now(timezone.utc),
    )
    db.add(act)
    record_domain_effect(
        db,
        organization_id=org_id,
        business_id=business_id,
        operation_id=operation_id,
        facts={"activity_id": str(act.id)},
    )
    await db.commit()
    return {"activity_id": str(act.id)}


async def automation_update_lifecycle_stage(
    db: AsyncSession,
    *,
    tenant_context: TenantContext,
    business_id: uuid.UUID,
    contact_id: uuid.UUID,
    lifecycle_stage_key: str,
    operation_id: uuid.UUID,
) -> dict[str, Any]:
    org_id = tenant_context.organization.id
    if await domain_effect_recorded(db, organization_id=org_id, operation_id=operation_id):
        return {"contact_id": str(contact_id), "idempotent_replay": True}
    ct = await db.get(CrmContact, contact_id)
    if ct is None or ct.organization_id != org_id or ct.is_deleted:
        raise ResourceNotFoundException("CrmContact", str(contact_id))
    prev = ct.lifecycle_stage_key
    ct.lifecycle_stage_key = lifecycle_stage_key.upper()
    db.add(
        CrmLifecycleHistory(
            id=uuid.uuid4(),
            organization_id=org_id,
            contact_id=ct.id,
            from_stage_key=prev,
            to_stage_key=ct.lifecycle_stage_key,
            actor_user_id=tenant_context.user.id,
            trigger_source="AUTOMATION",
        )
    )
    record_domain_effect(
        db,
        organization_id=org_id,
        business_id=business_id,
        operation_id=operation_id,
        facts={"contact_id": str(ct.id), "lifecycle_stage": ct.lifecycle_stage_key},
    )
    await db.commit()
    return {"contact_id": str(ct.id), "lifecycle_stage_key": ct.lifecycle_stage_key}


async def automation_add_contact_to_campaign(
    db: AsyncSession,
    *,
    tenant_context: TenantContext,
    business_id: uuid.UUID,
    contact_id: uuid.UUID,
    campaign_id: uuid.UUID,
    operation_id: uuid.UUID,
) -> dict[str, Any]:
    """Adds consented contact into a campaign-linked CRM static segment without bypassing opt-in."""
    org_id = tenant_context.organization.id
    if await domain_effect_recorded(db, organization_id=org_id, operation_id=operation_id):
        return {
            "contact_id": str(contact_id),
            "campaign_id": str(campaign_id),
            "idempotent_replay": True,
        }
    ct = await db.get(CrmContact, contact_id)
    if ct is None or ct.organization_id != org_id or ct.is_deleted:
        raise ResourceNotFoundException("CrmContact", str(contact_id))
    if ct.do_not_contact or ct.consent_status != "OPTED_IN":
        raise ValidationException(
            "Contact must be OPTED_IN and not Do Not Contact to enter campaign workflows."
        )
    seg_name = f"Campaign Audience {campaign_id}"
    seg = (
        await db.execute(
            select(CrmSegment).where(
                CrmSegment.organization_id == org_id,
                CrmSegment.name == seg_name,
                CrmSegment.is_deleted.is_(False),
            )
        )
    ).scalar_one_or_none()
    if seg is None:
        seg = CrmSegment(
            id=uuid.uuid4(),
            organization_id=org_id,
            business_id=business_id,
            created_by_user_id=tenant_context.user.id,
            name=seg_name,
            segment_mode="STATIC",
            static_contact_ids_json=[str(ct.id)],
            member_count=1,
            last_calculated_at=datetime.now(timezone.utc),
        )
        db.add(seg)
    else:
        ids = set(seg.static_contact_ids_json or [])
        ids.add(str(ct.id))
        seg.static_contact_ids_json = sorted(ids)
        seg.member_count = len(seg.static_contact_ids_json)
        seg.last_calculated_at = datetime.now(timezone.utc)
    record_domain_effect(
        db,
        organization_id=org_id,
        business_id=business_id,
        operation_id=operation_id,
        facts={"contact_id": str(ct.id), "campaign_id": str(campaign_id)},
    )
    await db.commit()
    return {"contact_id": str(ct.id), "campaign_id": str(campaign_id), "segment_id": str(seg.id)}
