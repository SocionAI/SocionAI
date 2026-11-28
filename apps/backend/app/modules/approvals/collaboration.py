"""
Collaboration Helpers: Threaded Comments, Permission-Checked @Mentions,
Content Version Retrieval & Diffing, Version Restore, and Activity Timelines.
"""

from __future__ import annotations

import difflib
import re
import uuid
from datetime import datetime, timezone
from typing import Any

from sqlalchemy import desc, select
from sqlalchemy import inspect as sa_inspect
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.authorization import Permission
from app.core.exceptions import (
    ForbiddenException,
    ResourceNotFoundException,
    ValidationException,
)
from app.core.tenancy import TenantContext
from app.modules.ai_engine.models import (
    AiContentVersion,
    AiEditAction,
    AiGeneratedContent,
)
from app.modules.approvals.engine import _user_allowed_for_business
from app.modules.approvals.gatekeeper import compute_content_snapshot_hash
from app.modules.approvals.models import (
    ApprovalAuditLog,
    ApprovalComment,
    ApprovalCommentType,
    ApprovalInstance,
    ContentScheduleRevision,
)
from app.modules.approvals.schemas import (
    ApprovalCommentCreateDTO,
    ApprovalCommentResponseDTO,
    ApprovalCommentUpdateDTO,
    ApprovalMentionCandidateDTO,
    ApprovalTimelineEventDTO,
    ContentDiffFieldDTO,
    ContentVersionDiffResponseDTO,
    ContentVersionItemDTO,
)
from app.modules.business.models import BusinessMemberAssignment
from app.modules.business.services import authorize_business_access
from app.modules.identity.models import User
from app.modules.publishing.models import (
    ContentSchedule,
    PublishingNotificationType,
    PublishingTarget,
)
from app.modules.publishing.notifications import emit_publishing_notification
from app.modules.tenancy.models import MembershipStatus, OrganizationMembership

_EMAIL_MENTION_RE = re.compile(r"@([A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,})")


async def _load_user_map(
    db: AsyncSession, user_ids: set[uuid.UUID]
) -> dict[uuid.UUID, tuple[str, str]]:
    if not user_ids:
        return {}
    rows = (
        await db.execute(
            select(User.id, User.full_name, User.email).where(User.id.in_(list(user_ids)))
        )
    ).all()
    return {r[0]: (str(r[1] or r[2] or ""), str(r[2] or "")) for r in rows}


async def _resolve_comment_target(
    db: AsyncSession,
    *,
    tenant_context: TenantContext,
    instance_id: uuid.UUID | None,
    content_schedule_id: uuid.UUID | None,
    ai_content_id: uuid.UUID | None,
    permission: str = Permission.COMMENTS_VIEW.value,
) -> tuple[
    uuid.UUID, uuid.UUID | None, int | None, uuid.UUID | None, uuid.UUID | None, uuid.UUID | None
]:
    """Resolves & authorizes target business context for comments/versions/timeline."""
    org_id = tenant_context.organization.id
    if instance_id is not None:
        inst = (
            await db.execute(
                select(ApprovalInstance).where(
                    ApprovalInstance.id == instance_id,
                    ApprovalInstance.organization_id == org_id,
                    ApprovalInstance.is_deleted.is_(False),
                )
            )
        ).scalar_one_or_none()
        if inst is None:
            raise ResourceNotFoundException("ApprovalInstance", str(instance_id))
        await authorize_business_access(
            db, tenant_context, inst.business_id, permission, inst.location_id
        )
        return (
            inst.business_id,
            inst.location_id,
            inst.submitted_version_number,
            inst.id,
            inst.content_schedule_id,
            inst.ai_content_id,
        )

    if content_schedule_id is not None:
        sched = (
            await db.execute(
                select(ContentSchedule).where(
                    ContentSchedule.id == content_schedule_id,
                    ContentSchedule.organization_id == org_id,
                    ContentSchedule.is_deleted.is_(False),
                )
            )
        ).scalar_one_or_none()
        if sched is None:
            raise ResourceNotFoundException("ContentSchedule", str(content_schedule_id))
        await authorize_business_access(
            db, tenant_context, sched.business_id, permission, sched.location_id
        )
        return (
            sched.business_id,
            sched.location_id,
            sched.current_version_number,
            sched.active_approval_instance_id,
            sched.id,
            sched.ai_content_id,
        )

    if ai_content_id is not None:
        ai_item = (
            await db.execute(
                select(AiGeneratedContent).where(
                    AiGeneratedContent.id == ai_content_id,
                    AiGeneratedContent.organization_id == org_id,
                    AiGeneratedContent.is_deleted.is_(False),
                )
            )
        ).scalar_one_or_none()
        if ai_item is None:
            raise ResourceNotFoundException("AiGeneratedContent", str(ai_content_id))
        if ai_item.business_id is None:
            if not tenant_context.has_permission(permission):
                raise ForbiddenException("Access denied.")
            biz_id = uuid.UUID("00000000-0000-0000-0000-000000000000")
        else:
            await authorize_business_access(
                db, tenant_context, ai_item.business_id, permission, ai_item.location_id
            )
            biz_id = ai_item.business_id
        return (
            biz_id,
            ai_item.location_id,
            ai_item.current_version_number,
            ai_item.active_approval_instance_id,
            None,
            ai_item.id,
        )

    raise ValidationException(
        "One of instance_id, content_schedule_id, or ai_content_id must be specified."
    )


async def list_mention_candidates(
    db: AsyncSession,
    *,
    tenant_context: TenantContext,
    business_id: uuid.UUID,
) -> list[ApprovalMentionCandidateDTO]:
    """Lists active organization/business users authorized to be @mentioned for a business."""
    org_id = tenant_context.organization.id
    await authorize_business_access(
        db, tenant_context, business_id, Permission.COMMENTS_VIEW.value, None
    )

    members = (
        await db.execute(
            select(OrganizationMembership, User)
            .join(User, User.id == OrganizationMembership.user_id)
            .where(
                OrganizationMembership.organization_id == org_id,
                OrganizationMembership.status == MembershipStatus.ACTIVE.value,
                User.is_active.is_(True),
            )
        )
    ).all()

    biz_roles_rows = (
        await db.execute(
            select(BusinessMemberAssignment.user_id, BusinessMemberAssignment.role).where(
                BusinessMemberAssignment.business_id == business_id,
                BusinessMemberAssignment.is_active.is_(True),
            )
        )
    ).all()
    biz_role_map = {r[0]: r[1] for r in biz_roles_rows}

    candidates: list[ApprovalMentionCandidateDTO] = []
    for mem, usr in members:
        if not await _user_allowed_for_business(
            db, organization_id=org_id, user_id=usr.id, business_id=business_id
        ):
            continue
        candidates.append(
            ApprovalMentionCandidateDTO(
                user_id=usr.id,
                email=usr.email,
                full_name=usr.full_name or usr.email,
                role=mem.role,
                business_role=biz_role_map.get(usr.id),
            )
        )
    return candidates


def _serialize_comment(
    row: ApprovalComment, user_map: dict[uuid.UUID, tuple[str, str]]
) -> ApprovalCommentResponseDTO:
    author_name, author_email = (
        user_map.get(row.author_user_id, (None, None)) if row.author_user_id else (None, None)
    )
    return ApprovalCommentResponseDTO(
        id=row.id,
        organization_id=row.organization_id,
        business_id=row.business_id,
        location_id=row.location_id,
        instance_id=row.instance_id,
        content_schedule_id=row.content_schedule_id,
        ai_content_id=row.ai_content_id,
        parent_comment_id=row.parent_comment_id,
        author_user_id=row.author_user_id,
        author_name=author_name,
        author_email=author_email,
        comment_type=row.comment_type,
        body="[Comment removed]" if row.is_deleted else row.body,
        mentions_json=list(row.mentions_json or []),
        content_version_number=row.content_version_number,
        is_resolved=row.is_resolved,
        resolved_by_user_id=row.resolved_by_user_id,
        resolved_at=row.resolved_at,
        edit_history_json=list(row.edit_history_json or []),
        is_deleted=row.is_deleted,
        created_at=row.created_at,
        updated_at=row.updated_at,
    )


async def list_comments(
    db: AsyncSession,
    *,
    tenant_context: TenantContext,
    instance_id: uuid.UUID | None = None,
    content_schedule_id: uuid.UUID | None = None,
    ai_content_id: uuid.UUID | None = None,
) -> list[ApprovalCommentResponseDTO]:
    org_id = tenant_context.organization.id
    _, _, _, inst_id, sched_id, ai_id = await _resolve_comment_target(
        db,
        tenant_context=tenant_context,
        instance_id=instance_id,
        content_schedule_id=content_schedule_id,
        ai_content_id=ai_content_id,
        permission=Permission.COMMENTS_VIEW.value,
    )
    stmt = select(ApprovalComment).where(ApprovalComment.organization_id == org_id)
    if instance_id is not None:
        stmt = stmt.where(
            (ApprovalComment.instance_id == inst_id)
            | (ApprovalComment.content_schedule_id == sched_id if sched_id is not None else False)
        )
    elif content_schedule_id is not None:
        stmt = stmt.where(ApprovalComment.content_schedule_id == content_schedule_id)
    elif ai_content_id is not None:
        stmt = stmt.where(ApprovalComment.ai_content_id == ai_id)

    rows = list((await db.execute(stmt.order_by(ApprovalComment.created_at.asc()))).scalars().all())
    user_ids = {r.author_user_id for r in rows if r.author_user_id is not None}
    user_map = await _load_user_map(db, user_ids)
    return [_serialize_comment(r, user_map) for r in rows]


async def create_comment(
    db: AsyncSession,
    *,
    tenant_context: TenantContext,
    dto: ApprovalCommentCreateDTO,
) -> ApprovalCommentResponseDTO:
    org_id = tenant_context.organization.id
    ctype = dto.comment_type.upper()
    if ctype not in {e.value for e in ApprovalCommentType}:
        raise ValidationException(f"Unsupported comment_type '{dto.comment_type}'.")

    biz_id, loc_id, ver_num, inst_id, sched_id, ai_id = await _resolve_comment_target(
        db,
        tenant_context=tenant_context,
        instance_id=dto.instance_id,
        content_schedule_id=dto.content_schedule_id,
        ai_content_id=dto.ai_content_id,
        permission=Permission.COMMENTS_VIEW.value,
    )

    if dto.parent_comment_id is not None:
        parent = (
            await db.execute(
                select(ApprovalComment).where(
                    ApprovalComment.id == dto.parent_comment_id,
                    ApprovalComment.organization_id == org_id,
                )
            )
        ).scalar_one_or_none()
        if parent is None:
            raise ResourceNotFoundException("ApprovalComment", str(dto.parent_comment_id))
        if parent.business_id != biz_id:
            raise ForbiddenException("Cannot reply across business boundaries.")

    # Resolve & strictly validate @mentions against active tenant & business permissions
    mentioned_ids: set[uuid.UUID] = set(dto.mentioned_user_ids)
    inline_emails = {m.lower() for m in _EMAIL_MENTION_RE.findall(dto.body)}
    if inline_emails:
        matched_rows = (
            (await db.execute(select(User.id).where(User.email.in_(list(inline_emails)))))
            .scalars()
            .all()
        )
        mentioned_ids.update(matched_rows)

    validated_mentions: list[dict[str, Any]] = []
    for mid in sorted(mentioned_ids):
        member_row = (
            await db.execute(
                select(OrganizationMembership, User)
                .join(User, User.id == OrganizationMembership.user_id)
                .where(
                    OrganizationMembership.organization_id == org_id,
                    OrganizationMembership.user_id == mid,
                    OrganizationMembership.status == MembershipStatus.ACTIVE.value,
                    User.is_active.is_(True),
                )
            )
        ).scalar_one_or_none()
        if member_row is None:
            raise ForbiddenException(
                f"Cannot mention user {mid}: user is not an active member of this organization."
            )
        if not await _user_allowed_for_business(
            db, organization_id=org_id, user_id=mid, business_id=biz_id
        ):
            raise ForbiddenException(
                f"Cannot mention user {mid}: user lacks access to this business scope."
            )
        usr = (await db.execute(select(User).where(User.id == mid))).scalar_one()
        validated_mentions.append(
            {
                "user_id": str(usr.id),
                "email": usr.email,
                "full_name": usr.full_name or usr.email,
            }
        )

    cmt = ApprovalComment(
        id=uuid.uuid4(),
        organization_id=org_id,
        business_id=biz_id,
        location_id=loc_id,
        instance_id=inst_id,
        content_schedule_id=sched_id,
        ai_content_id=ai_id,
        parent_comment_id=dto.parent_comment_id,
        author_user_id=tenant_context.user.id,
        comment_type=ctype,
        body=dto.body.strip(),
        mentions_json=validated_mentions,
        content_version_number=ver_num,
        is_resolved=False,
        edit_history_json=[],
    )
    db.add(cmt)
    await db.flush()

    db.add(
        ApprovalAuditLog(
            organization_id=org_id,
            business_id=biz_id,
            location_id=loc_id,
            actor_user_id=tenant_context.user.id,
            instance_id=inst_id,
            action="COMMENT_ADDED",
            resource_type="approval_comment",
            resource_id=str(cmt.id),
            severity="INFO",
            details_json={
                "comment_type": ctype,
                "mentions_count": len(validated_mentions),
                "parent_comment_id": str(dto.parent_comment_id) if dto.parent_comment_id else None,
            },
        )
    )

    actor_label = tenant_context.user.full_name or tenant_context.user.email
    for mention in validated_mentions:
        uid = uuid.UUID(mention["user_id"])
        if uid == tenant_context.user.id:
            continue
        await emit_publishing_notification(
            db,
            organization_id=org_id,
            notification_type=PublishingNotificationType.APPROVAL_MENTION.value,
            title=f"{actor_label} mentioned you in a review comment",
            message=dto.body.strip()[:400],
            severity="INFO",
            business_id=biz_id,
            recipient_user_id=uid,
            schedule_id=sched_id,
            approval_instance_id=inst_id,
            comment_id=cmt.id,
            dedup_key=f"mention:{cmt.id}:{uid}",
            metadata={"mentioned_by": str(tenant_context.user.id)},
            request_email_hook=True,
        )

    await db.commit()
    await db.refresh(cmt)
    user_map = await _load_user_map(db, {tenant_context.user.id})
    return _serialize_comment(cmt, user_map)


async def update_comment(
    db: AsyncSession,
    *,
    tenant_context: TenantContext,
    comment_id: uuid.UUID,
    dto: ApprovalCommentUpdateDTO,
) -> ApprovalCommentResponseDTO:
    org_id = tenant_context.organization.id
    cmt = (
        await db.execute(
            select(ApprovalComment).where(
                ApprovalComment.id == comment_id,
                ApprovalComment.organization_id == org_id,
                ApprovalComment.is_deleted.is_(False),
            )
        )
    ).scalar_one_or_none()
    if cmt is None:
        raise ResourceNotFoundException("ApprovalComment", str(comment_id))

    await authorize_business_access(
        db, tenant_context, cmt.business_id, Permission.COMMENTS_VIEW.value, cmt.location_id
    )
    can_moderate = tenant_context.has_permission(Permission.APPROVALS_COMMENTS_MANAGE.value)
    if cmt.author_user_id != tenant_context.user.id and not can_moderate:
        raise ForbiddenException("Only the comment author or a moderator may edit this comment.")

    history = list(cmt.edit_history_json or [])
    history.append(
        {
            "previous_body": cmt.body,
            "edited_by_user_id": str(tenant_context.user.id),
            "edited_at": datetime.now(timezone.utc).isoformat(),
        }
    )
    cmt.edit_history_json = history
    cmt.body = dto.body.strip()
    cmt.updated_at = datetime.now(timezone.utc)

    db.add(
        ApprovalAuditLog(
            organization_id=org_id,
            business_id=cmt.business_id,
            location_id=cmt.location_id,
            actor_user_id=tenant_context.user.id,
            instance_id=cmt.instance_id,
            action="COMMENT_EDITED",
            resource_type="approval_comment",
            resource_id=str(cmt.id),
            severity="INFO",
            details_json={"edit_count": len(history)},
        )
    )
    await db.commit()
    await db.refresh(cmt)
    uid_set = {cmt.author_user_id} if cmt.author_user_id else set()
    user_map = await _load_user_map(db, uid_set)
    return _serialize_comment(cmt, user_map)


async def delete_comment(
    db: AsyncSession,
    *,
    tenant_context: TenantContext,
    comment_id: uuid.UUID,
) -> ApprovalCommentResponseDTO:
    org_id = tenant_context.organization.id
    cmt = (
        await db.execute(
            select(ApprovalComment).where(
                ApprovalComment.id == comment_id,
                ApprovalComment.organization_id == org_id,
                ApprovalComment.is_deleted.is_(False),
            )
        )
    ).scalar_one_or_none()
    if cmt is None:
        raise ResourceNotFoundException("ApprovalComment", str(comment_id))

    await authorize_business_access(
        db, tenant_context, cmt.business_id, Permission.COMMENTS_VIEW.value, cmt.location_id
    )
    can_moderate = tenant_context.has_permission(Permission.APPROVALS_COMMENTS_MANAGE.value)
    if cmt.author_user_id != tenant_context.user.id and not can_moderate:
        raise ForbiddenException("Only the comment author or a moderator may delete this comment.")

    now = datetime.now(timezone.utc)
    cmt.is_deleted = True
    cmt.deleted_at = now
    db.add(
        ApprovalAuditLog(
            organization_id=org_id,
            business_id=cmt.business_id,
            location_id=cmt.location_id,
            actor_user_id=tenant_context.user.id,
            instance_id=cmt.instance_id,
            action="COMMENT_DELETED",
            resource_type="approval_comment",
            resource_id=str(cmt.id),
            severity="INFO",
            details_json={},
        )
    )
    await db.commit()
    await db.refresh(cmt)
    uid_set = {cmt.author_user_id} if cmt.author_user_id else set()
    user_map = await _load_user_map(db, uid_set)
    return _serialize_comment(cmt, user_map)


async def set_comment_resolution(
    db: AsyncSession,
    *,
    tenant_context: TenantContext,
    comment_id: uuid.UUID,
    resolved: bool,
) -> ApprovalCommentResponseDTO:
    org_id = tenant_context.organization.id
    cmt = (
        await db.execute(
            select(ApprovalComment).where(
                ApprovalComment.id == comment_id,
                ApprovalComment.organization_id == org_id,
                ApprovalComment.is_deleted.is_(False),
            )
        )
    ).scalar_one_or_none()
    if cmt is None:
        raise ResourceNotFoundException("ApprovalComment", str(comment_id))

    await authorize_business_access(
        db, tenant_context, cmt.business_id, Permission.COMMENTS_VIEW.value, cmt.location_id
    )
    cmt.is_resolved = resolved
    cmt.resolved_by_user_id = tenant_context.user.id if resolved else None
    cmt.resolved_at = datetime.now(timezone.utc) if resolved else None
    db.add(
        ApprovalAuditLog(
            organization_id=org_id,
            business_id=cmt.business_id,
            location_id=cmt.location_id,
            actor_user_id=tenant_context.user.id,
            instance_id=cmt.instance_id,
            action="COMMENT_RESOLVED" if resolved else "COMMENT_REOPENED",
            resource_type="approval_comment",
            resource_id=str(cmt.id),
            severity="INFO",
            details_json={},
        )
    )
    await db.commit()
    await db.refresh(cmt)
    uid_set = {cmt.author_user_id} if cmt.author_user_id else set()
    user_map = await _load_user_map(db, uid_set)
    return _serialize_comment(cmt, user_map)


async def list_content_versions(
    db: AsyncSession,
    *,
    organization_id: uuid.UUID,
    content_schedule_id: uuid.UUID | None = None,
    ai_content_id: uuid.UUID | None = None,
) -> list[ContentVersionItemDTO]:
    """Lists immutable version snapshots from ContentScheduleRevision or AiContentVersion."""
    if content_schedule_id is not None:
        revs = list(
            (
                await db.execute(
                    select(ContentScheduleRevision)
                    .where(
                        ContentScheduleRevision.organization_id == organization_id,
                        ContentScheduleRevision.schedule_id == content_schedule_id,
                    )
                    .order_by(desc(ContentScheduleRevision.revision_number))
                )
            )
            .scalars()
            .all()
        )
        if revs:
            return [
                ContentVersionItemDTO(
                    version_number=r.revision_number,
                    edit_action=r.edit_action,
                    title=r.title,
                    body_text=r.base_body,
                    hashtags=list(r.hashtags_json or []),
                    link_url=r.link_url,
                    media_asset_ids=list(r.media_asset_ids_json or []),
                    targets_snapshot=list(r.targets_snapshot_json or []),
                    snapshot_hash=r.content_snapshot_hash,
                    change_summary=r.change_summary,
                    created_by_user_id=r.created_by_user_id,
                    created_at=r.created_at,
                )
                for r in revs
            ]
        # Fallback synthesize v1 from current schedule row when created prior to revisions
        sched = (
            await db.execute(
                select(ContentSchedule)
                .options(selectinload(ContentSchedule.targets))
                .where(
                    ContentSchedule.id == content_schedule_id,
                    ContentSchedule.organization_id == organization_id,
                )
            )
        ).scalar_one_or_none()
        if sched is not None:
            st = sa_inspect(sched)
            if st.session is not None and "targets" in st.unloaded:
                loaded_tgts = list(
                    (
                        await db.execute(
                            select(PublishingTarget).where(
                                PublishingTarget.schedule_id == sched.id,
                                PublishingTarget.organization_id == organization_id,
                                PublishingTarget.is_deleted.is_(False),
                            )
                        )
                    )
                    .scalars()
                    .all()
                )
            else:
                loaded_tgts = [t for t in (sched.targets or []) if not t.is_deleted]
            tgts = [
                {
                    "provider_key": t.provider_key,
                    "external_account_ref_id": t.external_account_ref_id,
                    "platform_variant_payload": t.platform_variant_payload_json,
                    "media_asset_ids": t.media_asset_ids_json,
                }
                for t in loaded_tgts
            ]
            return [
                ContentVersionItemDTO(
                    version_number=sched.current_version_number,
                    edit_action="CURRENT",
                    title=sched.title,
                    body_text=sched.base_body,
                    hashtags=list(sched.hashtags_json or []),
                    link_url=sched.link_url,
                    media_asset_ids=list(sched.media_asset_ids_json or []),
                    targets_snapshot=tgts,
                    snapshot_hash=compute_content_snapshot_hash(
                        title=sched.title,
                        base_body=sched.base_body,
                        link_url=sched.link_url,
                        hashtags=sched.hashtags_json,
                        media_asset_ids=sched.media_asset_ids_json,
                        targets_payload=tgts,
                    ),
                    change_summary="Current schedule state",
                    created_by_user_id=sched.created_by_user_id,
                    created_at=sched.created_at,
                )
            ]

    if ai_content_id is not None:
        ai_revs = list(
            (
                await db.execute(
                    select(AiContentVersion)
                    .where(
                        AiContentVersion.organization_id == organization_id,
                        AiContentVersion.content_id == ai_content_id,
                    )
                    .order_by(desc(AiContentVersion.version_number))
                )
            )
            .scalars()
            .all()
        )
        return [
            ContentVersionItemDTO(
                version_number=v.version_number,
                edit_action=v.edit_action,
                title=v.title,
                body_text=v.body_text,
                hashtags=list(v.hashtags_json or []),
                link_url=None,
                media_asset_ids=[],
                targets_snapshot=[],
                snapshot_hash=compute_content_snapshot_hash(
                    title=v.title,
                    base_body=v.body_text,
                    hashtags=v.hashtags_json,
                    ai_content_version_number=v.version_number,
                ),
                change_summary=v.change_summary,
                created_by_user_id=v.created_by_user_id,
                created_at=v.created_at,
            )
            for v in ai_revs
        ]
    return []


async def compare_content_versions(
    db: AsyncSession,
    *,
    tenant_context: TenantContext,
    instance_id: uuid.UUID,
    from_version: int,
    to_version: int,
) -> ContentVersionDiffResponseDTO:
    """Computes a structured & line-by-line diff between two versions of reviewed content."""
    _, _, _, _, sched_id, ai_id = await _resolve_comment_target(
        db,
        tenant_context=tenant_context,
        instance_id=instance_id,
        content_schedule_id=None,
        ai_content_id=None,
        permission=Permission.POSTS_VIEW.value,
    )
    versions = await list_content_versions(
        db,
        organization_id=tenant_context.organization.id,
        content_schedule_id=sched_id,
        ai_content_id=ai_id,
    )
    vmap = {v.version_number: v for v in versions}
    v_from = vmap.get(from_version)
    v_to = vmap.get(to_version)
    if v_from is None or v_to is None:
        raise ResourceNotFoundException("ContentVersion", f"v{from_version}->v{to_version}")

    fields: list[ContentDiffFieldDTO] = []
    for fname, a, b in [
        ("title", v_from.title, v_to.title),
        ("body_text", v_from.body_text, v_to.body_text),
        ("link_url", v_from.link_url or "", v_to.link_url or ""),
        ("hashtags", v_from.hashtags, v_to.hashtags),
        ("media_asset_ids", v_from.media_asset_ids, v_to.media_asset_ids),
    ]:
        changed = a != b
        udiff: list[str] = []
        if changed and isinstance(a, str) and isinstance(b, str):
            udiff = list(
                difflib.unified_diff(
                    a.splitlines(),
                    b.splitlines(),
                    fromfile=f"v{from_version}",
                    tofile=f"v{to_version}",
                    lineterm="",
                )
            )
        fields.append(
            ContentDiffFieldDTO(
                field=fname,
                from_value=a,
                to_value=b,
                changed=changed,
                unified_diff=udiff,
            )
        )

    return ContentVersionDiffResponseDTO(
        from_version=from_version,
        to_version=to_version,
        has_changes=any(f.changed for f in fields),
        fields=fields,
    )


async def build_collaboration_timeline(
    db: AsyncSession,
    *,
    organization_id: uuid.UUID,
    instance: ApprovalInstance,
    versions: list[ContentVersionItemDTO],
    comments: list[ApprovalCommentResponseDTO],
) -> list[ApprovalTimelineEventDTO]:
    """Assembles unified chronological activity timeline for content & approval workflow."""
    decisions = list(instance.decisions or [])
    audit_rows = list(
        (
            await db.execute(
                select(ApprovalAuditLog)
                .where(
                    ApprovalAuditLog.organization_id == organization_id,
                    ApprovalAuditLog.instance_id == instance.id,
                )
                .order_by(ApprovalAuditLog.created_at.asc())
            )
        )
        .scalars()
        .all()
    )
    user_ids: set[uuid.UUID] = set()
    for v in versions:
        if v.created_by_user_id:
            user_ids.add(v.created_by_user_id)
    for d in decisions:
        if d.actor_user_id:
            user_ids.add(d.actor_user_id)
    for c in comments:
        if c.author_user_id:
            user_ids.add(c.author_user_id)
    for a in audit_rows:
        if a.actor_user_id:
            user_ids.add(a.actor_user_id)

    umap = await _load_user_map(db, user_ids)
    events: list[ApprovalTimelineEventDTO] = []

    for v in versions:
        actor_name = (
            umap.get(v.created_by_user_id, (None, None))[0] if v.created_by_user_id else None
        )
        events.append(
            ApprovalTimelineEventDTO(
                event_id=f"ver:{v.version_number}",
                event_type="CONTENT_CREATED" if v.version_number == 1 else "CONTENT_EDITED",
                title=f"Content v{v.version_number} ({v.edit_action})",
                description=v.change_summary or v.title,
                actor_user_id=v.created_by_user_id,
                actor_name=actor_name,
                content_version_number=v.version_number,
                timestamp=v.created_at,
                metadata={"snapshot_hash": v.snapshot_hash},
            )
        )

    for d in decisions:
        actor_name = umap.get(d.actor_user_id, (None, None))[0] if d.actor_user_id else None
        events.append(
            ApprovalTimelineEventDTO(
                event_id=f"dec:{d.id}",
                event_type=d.action,
                title=f"{d.action.replace('_', ' ').title()} · Stage {d.stage_order}",
                description=d.comment or f"Stage '{d.stage_key}' action: {d.action}",
                actor_user_id=d.actor_user_id,
                actor_name=actor_name,
                content_version_number=d.content_version_number,
                timestamp=d.created_at,
                metadata={
                    "on_behalf_of_user_id": str(d.on_behalf_of_user_id)
                    if d.on_behalf_of_user_id
                    else None,
                    **(d.metadata_json or {}),
                },
            )
        )

    for c in comments:
        if not c.is_deleted:
            events.append(
                ApprovalTimelineEventDTO(
                    event_id=f"cmt:{c.id}",
                    event_type="COMMENT_ADDED",
                    title=f"{c.comment_type.title()} Comment",
                    description=c.body[:300],
                    actor_user_id=c.author_user_id,
                    actor_name=c.author_name,
                    content_version_number=c.content_version_number,
                    timestamp=c.created_at,
                    metadata={"is_resolved": c.is_resolved},
                )
            )

    for a in audit_rows:
        if a.action in {
            "REVIEWER_ASSIGNED",
            "REVIEWER_ADDED",
            "REVIEWER_REMOVED",
            "PUBLISHING_BLOCKED_BY_APPROVAL_GATE",
            "WORKFLOW_COMPLETED",
            "APPROVAL_TASK_OVERDUE",
        }:
            actor_name = umap.get(a.actor_user_id, (None, None))[0] if a.actor_user_id else None
            events.append(
                ApprovalTimelineEventDTO(
                    event_id=f"aud:{a.id}",
                    event_type=a.action,
                    title=a.action.replace("_", " ").title(),
                    description=str(
                        (a.details_json or {}).get("message")
                        or (a.details_json or {}).get("reason")
                        or a.action
                    ),
                    actor_user_id=a.actor_user_id,
                    actor_name=actor_name,
                    content_version_number=None,
                    timestamp=a.created_at,
                    metadata=dict(a.details_json or {}),
                )
            )

    events.sort(key=lambda e: e.timestamp)
    return events


async def restore_instance_content_version(
    db: AsyncSession,
    *,
    tenant_context: TenantContext,
    instance_id: uuid.UUID,
    version_number: int,
) -> dict[str, Any]:
    """
    Restores an immutable previous version on either a ContentSchedule or AiGeneratedContent,
    recording a new forward version and invalidating any prior approvals on outdated snapshots.
    """
    from app.modules.approvals.service import handle_content_mutated

    org_id = tenant_context.organization.id
    inst = (
        await db.execute(
            select(ApprovalInstance).where(
                ApprovalInstance.id == instance_id,
                ApprovalInstance.organization_id == org_id,
                ApprovalInstance.is_deleted.is_(False),
            )
        )
    ).scalar_one_or_none()
    if inst is None:
        raise ResourceNotFoundException("ApprovalInstance", str(instance_id))

    await authorize_business_access(
        db, tenant_context, inst.business_id, Permission.POSTS_SCHEDULE.value, inst.location_id
    )

    if inst.content_schedule_id is not None:
        sched = (
            await db.execute(
                select(ContentSchedule).where(
                    ContentSchedule.id == inst.content_schedule_id,
                    ContentSchedule.organization_id == org_id,
                )
            )
        ).scalar_one_or_none()
        if sched is None:
            raise ResourceNotFoundException("ContentSchedule", str(inst.content_schedule_id))
        rev = (
            await db.execute(
                select(ContentScheduleRevision).where(
                    ContentScheduleRevision.organization_id == org_id,
                    ContentScheduleRevision.schedule_id == sched.id,
                    ContentScheduleRevision.revision_number == version_number,
                )
            )
        ).scalar_one_or_none()
        if rev is None:
            raise ResourceNotFoundException("ContentScheduleRevision", f"v{version_number}")

        sched.title = rev.title
        sched.base_body = rev.base_body
        sched.link_url = rev.link_url
        sched.hashtags_json = list(rev.hashtags_json or [])
        sched.media_asset_ids_json = list(rev.media_asset_ids_json or [])
        sched.current_version_number += 1
        sched.updated_by_user_id = tenant_context.user.id

        snap_hash = compute_content_snapshot_hash(
            title=sched.title,
            base_body=sched.base_body,
            link_url=sched.link_url,
            hashtags=sched.hashtags_json,
            media_asset_ids=sched.media_asset_ids_json,
            targets_payload=list(rev.targets_snapshot_json or []),
        )
        db.add(
            ContentScheduleRevision(
                id=uuid.uuid4(),
                organization_id=org_id,
                schedule_id=sched.id,
                created_by_user_id=tenant_context.user.id,
                revision_number=sched.current_version_number,
                edit_action="RESTORE_ROLLBACK",
                title=sched.title,
                base_body=sched.base_body,
                link_url=sched.link_url,
                hashtags_json=list(sched.hashtags_json or []),
                media_asset_ids_json=list(sched.media_asset_ids_json or []),
                targets_snapshot_json=list(rev.targets_snapshot_json or []),
                ai_content_version_number=rev.ai_content_version_number,
                content_snapshot_hash=snap_hash,
                change_summary=f"Restored from v{version_number}",
            )
        )
        await db.flush()
        await handle_content_mutated(
            db,
            organization_id=org_id,
            schedule=sched,
            actor_user_id=tenant_context.user.id,
            reason=f"Schedule restored to v{version_number} (saved as v{sched.current_version_number})",
        )
        await db.commit()
        return {
            "restored_to_version": sched.current_version_number,
            "source_version": version_number,
        }

    if inst.ai_content_id is not None:
        ai_item = (
            await db.execute(
                select(AiGeneratedContent).where(
                    AiGeneratedContent.id == inst.ai_content_id,
                    AiGeneratedContent.organization_id == org_id,
                )
            )
        ).scalar_one_or_none()
        if ai_item is None:
            raise ResourceNotFoundException("AiGeneratedContent", str(inst.ai_content_id))
        ver = (
            await db.execute(
                select(AiContentVersion).where(
                    AiContentVersion.organization_id == org_id,
                    AiContentVersion.content_id == ai_item.id,
                    AiContentVersion.version_number == version_number,
                )
            )
        ).scalar_one_or_none()
        if ver is None:
            raise ResourceNotFoundException("AiContentVersion", f"v{version_number}")

        ai_item.title = ver.title
        ai_item.headline = ver.headline
        ai_item.body_text = ver.body_text
        ai_item.call_to_action = ver.call_to_action
        ai_item.hashtags_json = list(ver.hashtags_json or [])
        ai_item.seo_keywords_json = list(ver.seo_keywords_json or [])
        ai_item.current_version_number += 1
        ai_item.updated_by_user_id = tenant_context.user.id
        db.add(
            AiContentVersion(
                id=uuid.uuid4(),
                organization_id=org_id,
                content_id=ai_item.id,
                version_number=ai_item.current_version_number,
                edit_action=AiEditAction.RESTORE_ROLLBACK.value,
                title=ai_item.title,
                headline=ai_item.headline,
                body_text=ai_item.body_text,
                call_to_action=ai_item.call_to_action,
                hashtags_json=list(ai_item.hashtags_json or []),
                seo_keywords_json=list(ai_item.seo_keywords_json or []),
                structured_payload_json=dict(ai_item.structured_payload_json or {}),
                claims_requiring_verification_json=list(
                    ai_item.claims_requiring_verification_json or []
                ),
                change_summary=f"Restored from v{version_number}",
                created_by_user_id=tenant_context.user.id,
            )
        )
        await db.flush()
        await handle_content_mutated(
            db,
            organization_id=org_id,
            ai_content=ai_item,
            actor_user_id=tenant_context.user.id,
            reason=f"AI draft restored to v{version_number} (saved as v{ai_item.current_version_number})",
        )
        await db.commit()
        return {
            "restored_to_version": ai_item.current_version_number,
            "source_version": version_number,
        }

    raise ValidationException("Version restore is not supported for this content target type.")
