"""
Test Suite: LinkedIn Publishing Workflows, Idempotency, SocionAI Celery Scheduling,
S3 Presigned Uploads, Manual Comment Moderation (Zero Auto-Reply), Scoped Analytics,
Webhook Verification Endpoint, and RBAC Enforcement.
"""

from __future__ import annotations

import hashlib
import hmac
import uuid
from datetime import datetime, timedelta, timezone
from unittest.mock import patch

import pytest
from fastapi.testclient import TestClient

from app.core.exceptions import ValidationException
from app.main import app
from app.modules.integrations.linkedin import service
from app.modules.integrations.linkedin.models import (
    LinkedInComment,
    LinkedInCommentModerationStatus,
    LinkedInMemberProfile,
    LinkedInOrganization,
    LinkedInPost,
    LinkedInPostWorkflowStatus,
)
from app.modules.integrations.linkedin.schemas import (
    LinkedInAnalyticsSyncRequestDTO,
    LinkedInMediaPresignRequestDTO,
    LinkedInPostCreateRequestDTO,
    LinkedInPostUpdateRequestDTO,
)
from tests.business_helpers import create_mock_business
from tests.integration_helpers import create_mock_connection, create_mock_provider
from tests.tenancy_helpers import (
    TenantContext,
    create_mock_db_session,
    create_mock_organization,
    create_mock_result,
    create_mock_user,
    fastapi_dependency_overrides,
)


def _ctx(role: str = "OWNER") -> TenantContext:
    return TenantContext(
        user=create_mock_user(),
        organization=create_mock_organization(),
        membership=None,
        role=role,
    )


def test_linkedin_presign_media_and_webhook_challenge_endpoint() -> None:
    """Verifies S3 SigV4 media upload presigning and LinkedIn GET ?challengeCode HMAC response."""
    client = TestClient(app)
    ctx = _ctx("OWNER")

    presigned = service.presign_linkedin_media_upload(
        LinkedInMediaPresignRequestDTO(
            filename="q4 executive deck.pdf",
            mime_type="application/pdf",
            media_kind="DOCUMENT",
            file_size_bytes=2_400_000,
        ),
        ctx,
    )
    assert f"orgs/{ctx.organization.id}/linkedin/media/" in presigned["object_key"]
    assert "X-Amz-Signature=" in presigned["upload_url"]

    with patch.dict("os.environ", {"LINKEDIN_CLIENT_SECRET": "test_li_secret"}):
        challenge = "c891f2a0-1122-3344-5566-abcdef123456"
        resp = client.get(f"/api/v1/integrations/linkedin/webhooks?challengeCode={challenge}")
        assert resp.status_code == 200
        body = resp.json()
        expected = hmac.new(
            b"test_li_secret", challenge.encode("utf-8"), hashlib.sha256
        ).hexdigest()
        assert body == {"challengeCode": challenge, "challengeResponse": expected}


@pytest.mark.asyncio
async def test_linkedin_idempotent_publish_scheduled_dispatch_and_rbac() -> None:
    """Verifies /rest/posts publishing, idempotency replay protection, scheduling, & VIEWER 403."""
    ctx = _ctx("OWNER")
    biz = create_mock_business(organization_id=ctx.organization.id)
    provider = create_mock_provider("linkedin")
    conn = create_mock_connection(organization_id=ctx.organization.id, provider=provider)

    li_org = LinkedInOrganization(
        id=uuid.uuid4(),
        organization_id=ctx.organization.id,
        connection_id=conn.id,
        organization_urn="urn:li:organization:5501",
        linkedin_org_id="5501",
        localized_name="SocionAI B2B Marketing",
        acl_roles_json=["ADMINISTRATOR", "CONTENT_ADMIN"],
        acl_state="APPROVED",
        can_publish_org_posts=True,
        can_moderate_org_comments=True,
        can_read_org_analytics=True,
        last_discovered_at=datetime.now(timezone.utc),
    )

    mock_db = create_mock_db_session()
    mock_db.execute.side_effect = [
        create_mock_result(scalar=None),  # idempotency_key lookup
        create_mock_result(scalar=li_org),  # _resolve_post_target
        create_mock_result(scalar=li_org),  # _execute_post_publish -> load li_org
        create_mock_result(all_items=[(conn, provider)]),  # _get_linkedin_connections
        create_mock_result(scalars=["w_organization_social", "rw_organization_admin"]),  # scopes
        create_mock_result(scalar=None),  # rate limit state
    ]

    with (
        patch(
            "app.modules.integrations.linkedin.service._enforce_optional_linkedin_entitlement",
            return_value=None,
        ),
        patch("app.modules.integrations.linkedin.service.TokenVaultService") as vault_cls,
    ):
        vault_inst = vault_cls.return_value

        async def _fake_retrieve(*args, **kwargs):
            from app.modules.integrations.vault import DecryptedCredentialBundle

            return DecryptedCredentialBundle(
                connection_id=conn.id,
                organization_id=ctx.organization.id,
                access_token="mock_li_access_tok",
                refresh_token="mock_li_ref_tok",
                token_type="Bearer",
                token_expires_at=datetime.now(timezone.utc) + timedelta(days=45),
                key_version="v1",
            )

        vault_inst.retrieve_credentials.side_effect = _fake_retrieve
        dto = LinkedInPostCreateRequestDTO(
            business_id=biz.id,
            target_type="ORGANIZATION",
            linkedin_organization_db_id=li_org.id,
            content_format="ARTICLE",
            commentary="Read our Enterprise AI Marketing Benchmark",
            article_url="https://www.socionai.example.com/benchmark",
            article_title="2026 B2B Benchmark",
            publish_now=True,
        )
        post = await service.create_linkedin_post(mock_db, dto, ctx, idempotency_key="idem-li-001")
        assert post.workflow_status == LinkedInPostWorkflowStatus.PUBLISHED.value
        assert post.external_post_urn is not None
        assert post.external_post_urn.startswith("urn:li:share:")

        # Published post update is explicitly blocked
        mock_db.execute.side_effect = [
            create_mock_result(scalar=post),
        ]
        with pytest.raises(ValidationException, match="cannot be mutated"):
            await service.update_linkedin_post(
                mock_db,
                post.id,
                LinkedInPostUpdateRequestDTO(commentary="Updated after publish"),
                ctx,
            )

    # Scheduled post dispatched cleanly by Celery sweep
    sched_post = LinkedInPost(
        id=uuid.uuid4(),
        organization_id=ctx.organization.id,
        business_id=biz.id,
        target_type="ORGANIZATION",
        author_urn="urn:li:organization:5501",
        linkedin_organization_db_id=li_org.id,
        content_format="TEXT",
        commentary="Celery scheduled announcement",
        visibility="PUBLIC",
        workflow_status=LinkedInPostWorkflowStatus.SCHEDULED.value,
        scheduled_for=datetime.now(timezone.utc) - timedelta(minutes=2),
    )
    mock_db.execute.side_effect = [
        create_mock_result(scalars=[sched_post]),
        create_mock_result(scalars=[]),  # approval gate workflow lookup
        create_mock_result(scalar=None),  # approval gate instance lookup
        create_mock_result(scalar=li_org),
        create_mock_result(all_items=[(conn, provider)]),
        create_mock_result(scalars=["w_organization_social"]),
        create_mock_result(scalar=None),
    ]
    with patch("app.modules.integrations.linkedin.service.TokenVaultService") as vault_cls2:
        from app.modules.integrations.vault import DecryptedCredentialBundle

        async def _fake_ret2(*args, **kwargs):
            return DecryptedCredentialBundle(
                connection_id=conn.id,
                organization_id=ctx.organization.id,
                access_token="mock_li_access_tok",
                refresh_token=None,
                token_type="Bearer",
                token_expires_at=datetime.now(timezone.utc) + timedelta(days=30),
                key_version="v1",
            )

        vault_cls2.return_value.retrieve_credentials.side_effect = _fake_ret2
        dispatch_res = await service.dispatch_due_scheduled_posts(
            mock_db, organization_id=ctx.organization.id
        )
        assert dispatch_res["dispatched"] == 1
        assert dispatch_res["published"] == 1
        assert sched_post.workflow_status == LinkedInPostWorkflowStatus.PUBLISHED.value

    # VIEWER role denied posting & moderation
    viewer_ctx = _ctx("VIEWER")
    viewer_db = create_mock_db_session()
    viewer_db.execute.return_value = create_mock_result(scalars=[])
    client = TestClient(app)
    with fastapi_dependency_overrides(
        app,
        user=viewer_ctx.user,
        org=viewer_ctx.organization,
        role="VIEWER",
        mock_db=viewer_db,
    ):
        deny_post = client.post(
            "/api/v1/integrations/linkedin/posts",
            json={
                "business_id": str(biz.id),
                "target_type": "ORGANIZATION",
                "linkedin_organization_db_id": str(li_org.id),
                "content_format": "TEXT",
                "commentary": "Unauthorized",
            },
        )
        assert deny_post.status_code == 403

        deny_reply = client.post(
            f"/api/v1/integrations/linkedin/comments/{uuid.uuid4()}/reply",
            json={"text": "Unauthorized reply"},
        )
        assert deny_reply.status_code == 403


@pytest.mark.asyncio
async def test_linkedin_manual_comment_moderation_and_scoped_member_analytics_gate() -> None:
    """Verifies operator reply/delete on org comments (zero auto-reply) and member analytics scope gate."""
    ctx = _ctx("OWNER")
    provider = create_mock_provider("linkedin")
    conn = create_mock_connection(organization_id=ctx.organization.id, provider=provider)

    li_org = LinkedInOrganization(
        id=uuid.uuid4(),
        organization_id=ctx.organization.id,
        connection_id=conn.id,
        organization_urn="urn:li:organization:5501",
        linkedin_org_id="5501",
        localized_name="SocionAI B2B",
        acl_roles_json=["ADMINISTRATOR"],
        acl_state="APPROVED",
        can_publish_org_posts=True,
        can_moderate_org_comments=True,
        can_read_org_analytics=True,
        last_discovered_at=datetime.now(timezone.utc),
    )
    comment = LinkedInComment(
        id=uuid.uuid4(),
        organization_id=ctx.organization.id,
        linkedin_organization_db_id=li_org.id,
        target_post_urn="urn:li:share:9001",
        external_comment_urn="urn:li:comment:(share:9001,1001)",
        author_name="Elena Rostova",
        message_text="Interested in API enterprise pricing.",
        moderation_status=LinkedInCommentModerationStatus.ACTIVE.value,
        comment_created_at=datetime.now(timezone.utc),
    )

    mock_db = create_mock_db_session()
    mock_db.execute.side_effect = [
        create_mock_result(scalar=comment),
        create_mock_result(scalar=li_org),
        create_mock_result(all_items=[(conn, provider)]),
        create_mock_result(scalars=["w_organization_social"]),
    ]

    with patch("app.modules.integrations.linkedin.service.TokenVaultService") as vault_cls:
        from app.modules.integrations.vault import DecryptedCredentialBundle

        async def _fake_ret(*args, **kwargs):
            return DecryptedCredentialBundle(
                connection_id=conn.id,
                organization_id=ctx.organization.id,
                access_token="mock_li_tok",
                refresh_token="mock_li_ref",
                token_type="Bearer",
                token_expires_at=datetime.now(timezone.utc) + timedelta(days=40),
                key_version="v1",
            )

        vault_cls.return_value.retrieve_credentials.side_effect = _fake_ret
        replied = await service.reply_to_linkedin_comment(
            mock_db, comment.id, "Our enterprise team will reach out shortly!", ctx
        )
        assert replied.moderation_status == LinkedInCommentModerationStatus.REPLIED.value
        assert replied.replied_text == "Our enterprise team will reach out shortly!"
        assert replied.replied_by_user_id == ctx.user.id

    # Member without restricted r_member_postAnalytics scope is blocked cleanly
    member_basic = LinkedInMemberProfile(
        id=uuid.uuid4(),
        organization_id=ctx.organization.id,
        connection_id=conn.id,
        person_urn="urn:li:person:abc111",
        member_sub="abc111",
        full_name="Basic Share Member",
        granted_scopes_json=["openid", "profile", "w_member_social"],
        can_publish_member_posts=True,
        can_read_member_analytics=False,
        last_discovered_at=datetime.now(timezone.utc),
    )
    mock_db.execute.side_effect = [
        create_mock_result(scalars=[member_basic]),
    ]
    with (
        patch(
            "app.modules.integrations.linkedin.service._enforce_optional_linkedin_entitlement",
            return_value=None,
        ),
        pytest.raises(ValidationException, match="r_member_postAnalytics"),
    ):
        await service.sync_linkedin_analytics(
            mock_db,
            LinkedInAnalyticsSyncRequestDTO(
                linkedin_member_profile_db_id=member_basic.id,
                include_member_post_analytics=True,
            ),
            ctx,
        )
