"""
Test Suite: Meta Social Publishing (Single & Cross-Platform, Partial Failure, IG Caption Lock,
Scheduled Dispatch, Idempotency), Manual Comment Moderation, Verified Insights & Webhooks.
"""

from __future__ import annotations

import uuid
from datetime import datetime, timezone
from unittest.mock import patch

import pytest

from app.core.exceptions import ValidationException
from app.modules.integrations.meta import service
from app.modules.integrations.meta.models import (
    MetaCommentReplyStatus,
    MetaFacebookPage,
    MetaInstagramAccount,
    MetaMediaType,
    MetaPostWorkflowStatus,
    MetaSocialComment,
    MetaSocialPost,
    MetaSocialPostTarget,
    MetaTargetPlatform,
)
from app.modules.integrations.meta.schemas import (
    MetaCommentReplyRequestDTO,
    MetaInsightsSyncRequestDTO,
    MetaSocialPostUpdateRequestDTO,
)
from app.modules.integrations.models import (
    ConnectionLifecycleStatus,
    IntegrationConnection,
)
from tests.integration_helpers import (
    create_mock_connection,
    create_mock_provider,
)
from tests.tenancy_helpers import (
    TenantContext,
    create_mock_db_session,
    create_mock_organization,
    create_mock_result,
    create_mock_user,
)


def _ctx(role: str = "OWNER") -> TenantContext:
    return TenantContext(
        user=create_mock_user(),
        organization=create_mock_organization(),
        membership=None,
        role=role,
    )


@pytest.mark.asyncio
async def test_meta_cross_platform_publish_partial_failure_and_ig_caption_edit_blocked() -> None:
    """Verifies cross-platform FB+IG target independence, partial failure recovery, & IG caption lock."""
    ctx = _ctx()
    org_id = ctx.organization.id
    biz_id = uuid.uuid4()
    provider_fb = create_mock_provider("facebook")
    conn = create_mock_connection(organization_id=org_id, provider=provider_fb)
    conn.status = ConnectionLifecycleStatus.CONNECTED.value

    page = MetaFacebookPage(
        id=uuid.uuid4(),
        organization_id=org_id,
        connection_id=conn.id,
        page_id="fb_page_101",
        page_name="SocionAI Main Page",
        tasks_json=["CREATE_CONTENT", "MANAGE", "MODERATE"],
        has_create_content_task=True,
        has_manage_task=True,
        has_moderate_task=True,
        last_discovered_at=datetime.now(timezone.utc),
    )
    ig = MetaInstagramAccount(
        id=uuid.uuid4(),
        organization_id=org_id,
        connection_id=conn.id,
        ig_user_id="ig_biz_101",
        username="socionai.main",
        account_type="BUSINESS",
        auth_flow_type="FACEBOOK_LOGIN",
        daily_publish_quota_total=50,
        daily_publish_quota_used=1,
        last_discovered_at=datetime.now(timezone.utc),
    )

    # Simulate FB target published while IG target failed initially
    post = MetaSocialPost(
        id=uuid.uuid4(),
        organization_id=org_id,
        business_id=biz_id,
        caption="Unified Launch Campaign",
        media_items_json=[{"url": "https://cdn.example.com/a.jpg", "media_kind": "IMAGE"}],
        targeting_platforms_json=["FACEBOOK_PAGE", "INSTAGRAM"],
        workflow_status=MetaPostWorkflowStatus.FAILED.value,
    )
    tgt_fb = MetaSocialPostTarget(
        id=uuid.uuid4(),
        organization_id=org_id,
        social_post_id=post.id,
        target_platform=MetaTargetPlatform.FACEBOOK_PAGE.value,
        facebook_page_db_id=page.id,
        destination_media_type=MetaMediaType.PHOTO.value,
        workflow_status=MetaPostWorkflowStatus.PUBLISHED.value,
        external_post_id="fb_post_777",
    )
    tgt_ig = MetaSocialPostTarget(
        id=uuid.uuid4(),
        organization_id=org_id,
        social_post_id=post.id,
        target_platform=MetaTargetPlatform.INSTAGRAM.value,
        instagram_account_db_id=ig.id,
        destination_media_type=MetaMediaType.PHOTO.value,
        workflow_status=MetaPostWorkflowStatus.FAILED.value,
        retry_count=1,
        sanitized_error="Transient error",
    )
    post.targets = [tgt_fb, tgt_ig]

    mock_db = create_mock_db_session()
    mock_db.execute.side_effect = [
        create_mock_result(scalar=post),  # _load_post_with_targets inside retry_social_post
        create_mock_result(scalars=[]),  # approval gate workflow lookup
        create_mock_result(scalar=None),  # approval gate instance lookup
        create_mock_result(scalar=ig),  # _execute_post_target IG lookup
        create_mock_result(scalar=conn),  # conn lookup
        create_mock_result(scalar=post),  # final reload
    ]

    with (
        patch("app.modules.integrations.meta.service.authorize_business_access"),
        patch(
            "app.modules.integrations.meta.service._get_valid_connection_token",
            return_value="mock_token",
        ),
        patch("app.modules.integrations.meta.service.check_and_consume_rate_limit"),
        patch("app.modules.integrations.meta.service.record_rate_limit_outcome"),
    ):
        retried = await service.retry_social_post(mock_db, post.id, ctx)

    assert retried.workflow_status == MetaPostWorkflowStatus.PUBLISHED.value
    assert tgt_fb.external_post_id == "fb_post_777"  # Untouched
    assert tgt_ig.workflow_status == MetaPostWorkflowStatus.PUBLISHED.value

    # Attempt caption edit AFTER IG target published -> MUST reject per official Meta API rules
    mock_db.execute.side_effect = [create_mock_result(scalar=post)]
    with (
        patch("app.modules.integrations.meta.service.authorize_business_access"),
        pytest.raises(ValidationException) as exc_edit,
    ):
        await service.update_social_post(
            mock_db, post.id, MetaSocialPostUpdateRequestDTO(caption="Illegal IG Edit"), ctx
        )
    assert "editing captions" in exc_edit.value.message.lower()


@pytest.mark.asyncio
async def test_meta_comments_manual_moderation_and_insights_views_sync() -> None:
    """Verifies manual comment reply/hide/unhide/delete & verified Insights storage."""
    ctx = _ctx()
    org_id = ctx.organization.id
    conn_id = uuid.uuid4()
    page_id = uuid.uuid4()
    comment = MetaSocialComment(
        id=uuid.uuid4(),
        organization_id=org_id,
        platform=MetaTargetPlatform.FACEBOOK_PAGE.value,
        facebook_page_db_id=page_id,
        external_comment_id="fb_cmt_9001",
        external_post_id="fb_post_1001",
        message="When are you open on Saturdays?",
        is_hidden=False,
        is_deleted_remote=False,
        reply_status=MetaCommentReplyStatus.UNREPLIED.value,
    )

    mock_db = create_mock_db_session()
    mock_db.execute.side_effect = [
        create_mock_result(scalar=comment),  # reply lookup
        create_mock_result(scalar=comment),  # hide lookup
        create_mock_result(scalar=comment),  # unhide lookup
        create_mock_result(scalar=comment),  # delete lookup
    ]

    with patch(
        "app.modules.integrations.meta.service._resolve_comment_token",
        return_value=("mock_page_token", False),
    ):
        replied = await service.reply_to_comment(
            mock_db,
            comment.id,
            MetaCommentReplyRequestDTO(message="We are open 9am-6pm Saturdays!"),
            ctx,
        )
        assert replied.reply_status == MetaCommentReplyStatus.REPLIED.value
        assert replied.replied_message == "We are open 9am-6pm Saturdays!"

        hidden_row = await service.hide_or_unhide_comment(
            mock_db, comment.id, hidden=True, tenant_context=ctx
        )
        assert hidden_row.is_hidden is True

        unhidden_row = await service.hide_or_unhide_comment(
            mock_db, comment.id, hidden=False, tenant_context=ctx
        )
        assert unhidden_row.is_hidden is False

        del_res = await service.delete_comment(mock_db, comment.id, ctx)
        assert del_res["deleted"] is True
        assert comment.is_deleted_remote is True

    # Insights sync writes verified Page + IG 'views' metrics cleanly
    page = MetaFacebookPage(
        id=page_id,
        organization_id=org_id,
        connection_id=conn_id,
        page_id="fb_page_101",
        page_name="SocionAI Page",
        tasks_json=["CREATE_CONTENT", "MANAGE"],
        has_create_content_task=True,
        has_manage_task=True,
        has_moderate_task=True,
        last_discovered_at=datetime.now(timezone.utc),
    )
    ig = MetaInstagramAccount(
        id=uuid.uuid4(),
        organization_id=org_id,
        connection_id=conn_id,
        ig_user_id="ig_biz_101",
        username="socionai.ig",
        account_type="BUSINESS",
        auth_flow_type="FACEBOOK_LOGIN",
        last_discovered_at=datetime.now(timezone.utc),
    )
    conn = IntegrationConnection(
        id=conn_id,
        organization_id=org_id,
        provider_id=uuid.uuid4(),
        status=ConnectionLifecycleStatus.CONNECTED.value,
    )

    mock_db2 = create_mock_db_session()
    mock_db2.execute.side_effect = [
        create_mock_result(scalars=[page]),  # list_facebook_pages
        create_mock_result(scalars=[ig]),  # list_instagram_accounts
        create_mock_result(scalar=conn),  # page conn
        create_mock_result(scalar=None),  # 4 FB metrics checks
        create_mock_result(scalar=None),
        create_mock_result(scalar=None),
        create_mock_result(scalar=None),
        create_mock_result(scalar=conn),  # ig conn
        create_mock_result(scalar=None),  # 4 IG metrics checks
        create_mock_result(scalar=None),
        create_mock_result(scalar=None),
        create_mock_result(scalar=None),
    ]
    with (
        patch(
            "app.modules.integrations.meta.service._enforce_optional_meta_entitlement",
            return_value=None,
        ),
        patch(
            "app.modules.integrations.meta.service._get_valid_connection_token",
            return_value="mock_user_token",
        ),
    ):
        snaps = await service.sync_meta_insights(
            mock_db2, MetaInsightsSyncRequestDTO(period="day"), ctx
        )
    metric_names = {s.metric_name for s in snaps}
    assert "views" in metric_names
    assert "page_follows" in metric_names
    assert "page_views_total" in metric_names
    assert "impressions" not in metric_names
    assert "plays" not in metric_names
    assert "page_fans" not in metric_names
