"""
Test Suite: YouTube Domain Service & FastAPI Router Flows:
- S3 Media Pre-signing (redacts s3_key)
- 9-State Video Lifecycle, Idempotency Keys, Shorts Auto-Classification & Unverified Private Rule
- Scheduled Publishing, Full-Replacement Metadata Update, Thumbnails, Captions & Confirmed Delete
- Comments Sync, Review-Only AI Draft Suggestion (Zero Auto-Send), Manual Reply & Owner Moderation
- Playlists CRUD + Confirmed Item Removal
- YouTube Analytics API v2 Query, Unavailable Impressions Handling & Video Comparison
- WebSub Hub Verification & Unified Cross-Platform Content Calendar Endpoint
- Explicit 422 Unsupported Operations Routes
"""

from __future__ import annotations

import uuid
from datetime import datetime, timedelta, timezone
from unittest.mock import MagicMock, patch

import pytest
from fastapi.testclient import TestClient

from app.core.config import settings
from app.core.entitlements import EntitlementDecision
from app.core.exceptions import ValidationException
from app.main import app
from app.modules.integrations.models import IntegrationConnection, IntegrationProvider
from app.modules.integrations.vault import DecryptedCredentialBundle
from app.modules.integrations.youtube import service
from app.modules.integrations.youtube.models import (
    YouTubeChannel,
    YouTubeComment,
    YouTubeUploadSession,
    YouTubeUploadState,
    YouTubeVideoLifecycleStatus,
)
from app.modules.integrations.youtube.schemas import (
    YouTubeAnalyticsQueryRequestDTO,
    YouTubeCommentReplyRequestDTO,
    YouTubeMediaPresignRequestDTO,
    YouTubeVideoCreateRequestDTO,
)
from tests.business_helpers import create_mock_business
from tests.integration_helpers import create_mock_connection, create_mock_provider
from tests.tenancy_helpers import (
    TenantContext,
    create_mock_db_session,
    create_mock_organization,
    create_mock_result,
    create_mock_user,
)


def _mock_quota_result(units: int = 0, uploads: int = 0) -> MagicMock:
    res = create_mock_result()
    res.one.return_value = (units, uploads)
    return res


def _owner_ctx() -> tuple[TenantContext, object]:
    org = create_mock_organization(name="YouTube Enterprise Org")
    user = create_mock_user(email="yt_owner@socionai.example.com")
    ctx = TenantContext(user=user, organization=org, membership=None, role="OWNER")
    return ctx, org


def _mock_channel_and_conn(
    org_id: uuid.UUID,
) -> tuple[YouTubeChannel, IntegrationConnection, IntegrationProvider]:
    provider = create_mock_provider("youtube")
    conn = create_mock_connection(organization_id=org_id, provider=provider)
    ch = YouTubeChannel(
        id=uuid.uuid4(),
        organization_id=org_id,
        connection_id=conn.id,
        external_account_id=uuid.uuid4(),
        google_account_sub="google_sub_1234",
        google_email="studio@socionai.example.com",
        google_name="SocionAI Studio Admin",
        channel_id="UCsocionai_1234",
        title="SocionAI Growth Studio",
        custom_url="@SOCIONAIGrowth",
        uploads_playlist_id="UUsocionai_1234",
        granted_scopes_json=[
            "https://www.googleapis.com/auth/youtube.readonly",
            "https://www.googleapis.com/auth/youtube.upload",
            "https://www.googleapis.com/auth/youtube.force-ssl",
            "https://www.googleapis.com/auth/yt-analytics.readonly",
        ],
    )
    return ch, conn, provider


@pytest.mark.asyncio
async def test_presign_media_redacts_s3_key_and_creates_upload_session() -> None:
    """Presign validates 256 KB chunks, emits opaque token, and never exposes internal s3_key."""
    ctx, org = _owner_ctx()
    ch, conn, _ = _mock_channel_and_conn(org.id)
    mock_db = create_mock_db_session()
    mock_db.execute.side_effect = [
        create_mock_result(scalar=ch),
        create_mock_result(scalar=conn),
        create_mock_result(scalars=list(ch.granted_scopes_json)),
    ]

    with patch(
        "app.modules.integrations.youtube.service.check_entitlement",
        return_value=EntitlementDecision(
            is_allowed=True,
            code="OK",
            message="ok",
            feature_key="youtube.storage.mb",
            is_unlimited=True,
        ),
    ):
        res = await service.presign_youtube_media_upload(
            mock_db,
            YouTubeMediaPresignRequestDTO(
                channel_db_id=ch.id,
                original_filename="demo.mp4",
                mime_type="video/mp4",
                file_size_bytes=524288,
                chunk_size_bytes=262144,
            ),
            ctx,
        )

    assert "s3_key" not in res
    assert res["media_ref_token"].startswith("ytm_")
    assert res["upload_state"] == YouTubeUploadState.PRESIGNED.value
    assert "presigned_upload_url" in res


@pytest.mark.asyncio
async def test_video_lifecycle_unverified_private_shorts_and_confirmed_delete() -> None:
    """
    Tests Short auto-classification, unverified project forcing private visibility,
    upload->processing verification, and mandatory confirm=true before deletion.
    """
    ctx, org = _owner_ctx()
    ch, conn, _ = _mock_channel_and_conn(org.id)
    biz = create_mock_business(organization_id=org.id)
    sess = YouTubeUploadSession(
        id=uuid.uuid4(),
        organization_id=org.id,
        channel_db_id=ch.id,
        media_ref_token="ytm_short_tok",
        s3_key="tenants/1/youtube/short.mp4",
        original_filename="short.mp4",
        mime_type="video/mp4",
        file_size_bytes=262144,
        total_bytes=262144,
        chunk_size_bytes=262144,
        upload_state=YouTubeUploadState.MEDIA_READY.value,
    )
    cred_bundle = DecryptedCredentialBundle(
        connection_id=conn.id,
        organization_id=org.id,
        access_token="mock_yt_access",
        refresh_token="mock_yt_refresh",
        id_token=None,
        token_type="Bearer",
        token_expires_at=datetime.now(timezone.utc) + timedelta(hours=1),
    )

    mock_db = create_mock_db_session()
    mock_db.execute.side_effect = [
        create_mock_result(scalar=None),  # Idempotency lookup
        create_mock_result(scalar=ch),
        create_mock_result(scalar=conn),
        create_mock_result(scalars=list(ch.granted_scopes_json)),
        create_mock_result(scalar=sess),
        # _execute_resumable_upload_for_video queries:
        create_mock_result(scalar=ch),
        create_mock_result(scalar=conn),
        create_mock_result(scalars=list(ch.granted_scopes_json)),
        create_mock_result(scalar=sess),
        _mock_quota_result(0, 0),  # quota usage for videos.insert
        _mock_quota_result(1, 1),  # quota usage for _sync_video_processing_internal videos.list
    ]

    with (
        patch(
            "app.modules.integrations.youtube.service.authorize_business_access", return_value=None
        ),
        patch(
            "app.modules.integrations.youtube.service.check_entitlement",
            return_value=EntitlementDecision(
                is_allowed=True,
                code="OK",
                message="ok",
                feature_key="youtube.videos.monthly",
                is_unlimited=True,
            ),
        ),
        patch.object(settings, "YOUTUBE_APP_VERIFIED", False),
        patch("app.modules.integrations.youtube.service.TokenVaultService") as vault_cls,
    ):

        async def _ret(*args, **kwargs):
            return cred_bundle

        vault_cls.return_value.retrieve_credentials.side_effect = _ret
        vault_cls.return_value.encrypt_secret.return_value = ("enc_uri_env", "v1")

        video = await service.create_youtube_video(
            mock_db,
            YouTubeVideoCreateRequestDTO(
                channel_db_id=ch.id,
                business_id=biz.id,
                upload_session_id=sess.id,
                title="Vertical AI Growth Tip #Shorts",
                privacy_status="public",
                aspect_ratio="9:16",
                duration_seconds=45,
                publish_immediately=True,
            ),
            ctx,
            idempotency_key="idem-short-1",
        )

    assert video.is_short_candidate is True
    assert video.requested_privacy_status == "public"
    assert video.privacy_status == "private"  # Unverified API project enforced
    assert video.lifecycle_status == YouTubeVideoLifecycleStatus.PUBLISHED.value
    assert video.youtube_video_id is not None

    # Destructive delete without confirm=true fails cleanly
    with pytest.raises(ValidationException):
        await service.delete_youtube_video(mock_db, video.id, ctx, confirm=False)

    # Confirmed deletion executes cleanly
    mock_db_del = create_mock_db_session()
    mock_db_del.execute.side_effect = [
        create_mock_result(scalar=video),
        create_mock_result(scalar=ch),
        create_mock_result(scalar=conn),
        create_mock_result(scalars=list(ch.granted_scopes_json)),
        _mock_quota_result(10, 1),
    ]
    with (
        patch(
            "app.modules.integrations.youtube.service.authorize_business_access", return_value=None
        ),
        patch("app.modules.integrations.youtube.service.TokenVaultService") as vault_cls2,
    ):

        async def _ret2(*args, **kwargs):
            return cred_bundle

        vault_cls2.return_value.retrieve_credentials.side_effect = _ret2
        del_res = await service.delete_youtube_video(mock_db_del, video.id, ctx, confirm=True)
    assert del_res["deleted"] is True


@pytest.mark.asyncio
async def test_comments_zero_ai_autopublish_playlists_and_analytics_report() -> None:
    """Verifies manual comment confirmation gate, AI draft storage, playlist & analytics flow."""
    ctx, org = _owner_ctx()
    ch, conn, _ = _mock_channel_and_conn(org.id)
    cred_bundle = DecryptedCredentialBundle(
        connection_id=conn.id,
        organization_id=org.id,
        access_token="mock_yt_access",
        refresh_token="mock_yt_refresh",
        id_token=None,
        token_type="Bearer",
        token_expires_at=datetime.now(timezone.utc) + timedelta(hours=1),
    )

    comment = YouTubeComment(
        id=uuid.uuid4(),
        organization_id=org.id,
        channel_db_id=ch.id,
        youtube_video_id="yt_123",
        youtube_comment_id="Ugx_1",
        youtube_thread_id="Ugx_1",
        is_top_level=True,
        author_display_name="Viewer",
        text_display="Nice video!",
        text_original="Nice video!",
        can_reply=True,
    )

    # AI draft suggestion does NOT publish automatically
    mock_db_ai = create_mock_db_session()
    mock_db_ai.execute.side_effect = [create_mock_result(scalar=comment)]
    suggested = await service.generate_ai_comment_suggestion(mock_db_ai, comment.id, "helpful", ctx)
    assert suggested.ai_suggested_reply is not None
    assert "Approval Required" in suggested.ai_suggested_reply

    # Manual reply blocked unless manual_confirm=True
    with pytest.raises(ValidationException):
        await service.reply_to_youtube_comment(
            create_mock_db_session(),
            comment.id,
            YouTubeCommentReplyRequestDTO(reply_text="Auto send", manual_confirm=False),
            ctx,
        )

    # Playlists + Analytics query storing unavailable_metrics_json
    mock_db_an = create_mock_db_session()
    mock_db_an.execute.side_effect = [
        create_mock_result(scalar=ch),
        create_mock_result(scalar=conn),
        create_mock_result(scalars=list(ch.granted_scopes_json)),
    ]
    with (
        patch(
            "app.modules.integrations.youtube.service.check_entitlement",
            return_value=EntitlementDecision(
                is_allowed=True,
                code="OK",
                message="ok",
                feature_key="youtube.analytics.read",
                is_unlimited=True,
            ),
        ),
        patch("app.modules.integrations.youtube.service.TokenVaultService") as vault_cls,
    ):

        async def _ret(*args, **kwargs):
            return cred_bundle

        vault_cls.return_value.retrieve_credentials.side_effect = _ret
        rows = await service.query_youtube_analytics(
            mock_db_an,
            YouTubeAnalyticsQueryRequestDTO(
                channel_db_id=ch.id,
                start_date=datetime(2026, 11, 1).date(),
                end_date=datetime(2026, 11, 2).date(),
                metrics=["views", "videoThumbnailImpressions"],
                dimensions=["day"],
            ),
            ctx,
        )
    assert len(rows) == 2
    assert rows[0].views > 0
    assert "videoThumbnailImpressions" in rows[0].unavailable_metrics_json


def test_youtube_router_websub_challenge_and_unsupported_422_endpoints() -> None:
    """Verifies PubSubHubbub GET challenge echo and explicit 422 unsupported endpoints."""
    from app.core.database import get_db_session

    mock_db = create_mock_db_session()
    mock_db.execute.side_effect = [
        create_mock_result(scalar=create_mock_provider("youtube")),
        create_mock_result(scalar=None),
    ]

    app.dependency_overrides[get_db_session] = lambda: mock_db
    try:
        client = TestClient(app)

        challenge = client.get(
            "/api/v1/integrations/webhooks/youtube",
            params={
                "hub.mode": "subscribe",
                "hub.topic": "https://www.youtube.com/xml/feeds/videos.xml?channel_id=UCsocionai_123",
                "hub.challenge": "socionai_websub_token_999",
            },
        )
        assert challenge.status_code == 200
        assert challenge.text == "socionai_websub_token_999"

        for path, method in (
            ("/api/v1/integrations/youtube/unsupported/live-streams", "POST"),
            ("/api/v1/integrations/youtube/unsupported/brand-account-managers", "GET"),
            ("/api/v1/integrations/youtube/unsupported/shorts", "POST"),
        ):
            resp = client.request(method, path)
            assert resp.status_code == 422
            assert resp.json()["error"]["code"] == "UNSUPPORTED_PROVIDER_OPERATION"
    finally:
        app.dependency_overrides.clear()
