"""
Domain Service tests for Pinterest API v5 Integration:
- Media Pre-sign redacts internal s3_key
- Video 3-step /v5/media registration in complete_pinterest_media_upload
- Pin creation, idempotency deduplication & confirm=true delete guard
- Continuous rotating refresh token persistence & expired-without-refresh handling
- Business Account prerequisite & derived Board Rollup analytics
"""

from __future__ import annotations

import uuid
from datetime import datetime, timedelta, timezone
from unittest.mock import AsyncMock, patch

import pytest

from app.core.entitlements import EntitlementDecision
from app.core.exceptions import ValidationException
from app.modules.integrations.models import (
    IntegrationConnection,
    IntegrationProvider,
)
from app.modules.integrations.pinterest import service
from app.modules.integrations.pinterest.adapter import PinterestAdapter
from app.modules.integrations.pinterest.models import (
    PinterestAccount,
    PinterestAnalyticsScope,
    PinterestBoard,
    PinterestMediaState,
    PinterestMediaUpload,
    PinterestPin,
    PinterestPinLifecycleStatus,
)
from app.modules.integrations.pinterest.schemas import (
    PinterestAnalyticsQueryRequestDTO,
    PinterestMediaPresignRequestDTO,
    PinterestPinCreateRequestDTO,
)
from app.modules.integrations.vault import DecryptedCredentialBundle
from tests.business_helpers import create_mock_business
from tests.integration_helpers import (
    create_mock_connection,
    create_mock_oauth_config,
    create_mock_provider,
)
from tests.tenancy_helpers import (
    TenantContext,
    create_mock_db_session,
    create_mock_organization,
    create_mock_result,
    create_mock_user,
)


def _owner_ctx() -> tuple[TenantContext, object]:
    org = create_mock_organization(name="Pinterest Enterprise Org")
    user = create_mock_user(email="pin_owner@socionai.example.com")
    ctx = TenantContext(user=user, organization=org, membership=None, role="OWNER")
    return ctx, org


def _mock_account_and_conn(
    org_id: uuid.UUID,
    *,
    account_type: str = "BUSINESS",
) -> tuple[PinterestAccount, IntegrationConnection, IntegrationProvider]:
    provider = create_mock_provider("pinterest")
    conn = create_mock_connection(organization_id=org_id, provider=provider)
    acct = PinterestAccount(
        id=uuid.uuid4(),
        organization_id=org_id,
        connection_id=conn.id,
        external_account_id=uuid.uuid4(),
        pinterest_user_id="pin_acct_12345",
        username="socionai_studio",
        display_name="SocionAI Design Studio",
        business_name="SocionAI Growth Studio",
        account_type=account_type,
        access_tier="TRIAL",
        granted_scopes_json=[
            "user_accounts:read",
            "boards:read",
            "boards:write",
            "pins:read",
            "pins:write",
        ],
    )
    return acct, conn, provider


@pytest.mark.asyncio
async def test_presign_media_redacts_s3_key_and_stages_record() -> None:
    ctx, org = _owner_ctx()
    acct, conn, provider = _mock_account_and_conn(org.id)
    mock_db = create_mock_db_session()
    mock_db.execute.side_effect = [
        create_mock_result(scalar=acct),
        create_mock_result(first=(conn, provider)),
    ]

    with patch(
        "app.modules.integrations.pinterest.service.check_entitlement",
        return_value=EntitlementDecision(
            is_allowed=True,
            code="OK",
            message="ok",
            feature_key="pinterest.storage.mb",
            is_unlimited=True,
        ),
    ):
        res = await service.presign_pinterest_media_upload(
            mock_db,
            PinterestMediaPresignRequestDTO(
                pinterest_account_db_id=acct.id,
                media_kind="IMAGE",
                filename="product_photo.jpg",
                mime_type="image/jpeg",
                file_size_bytes=2 * 1024 * 1024,
            ),
            ctx,
        )

    assert "s3_key" not in res
    assert res["media_ref_token"].startswith("pinm_")
    assert res["upload_state"] == PinterestMediaState.PRESIGNED.value
    assert "presigned_upload_url" in res


@pytest.mark.asyncio
async def test_complete_video_media_registers_three_step_pinterest_media_id() -> None:
    ctx, org = _owner_ctx()
    acct, conn, provider = _mock_account_and_conn(org.id)
    media_row = PinterestMediaUpload(
        id=uuid.uuid4(),
        organization_id=org.id,
        pinterest_account_db_id=acct.id,
        media_ref_token="pinm_vid_tok",
        media_kind="VIDEO",
        s3_key=f"tenants/{org.id}/pinterest/{acct.id}/vid.mp4",
        original_filename="vid.mp4",
        mime_type="video/mp4",
        file_size_bytes=524288,
        upload_state=PinterestMediaState.PRESIGNED.value,
    )
    bundle = DecryptedCredentialBundle(
        connection_id=conn.id,
        organization_id=org.id,
        access_token="pin_access_ok",
        refresh_token="pin_refresh_ok",
        id_token=None,
        token_type="bearer",
        token_expires_at=datetime.now(timezone.utc) + timedelta(hours=1),
    )
    mock_db = create_mock_db_session()
    mock_db.execute.side_effect = [
        create_mock_result(scalar=media_row),
        create_mock_result(scalar=acct),
        create_mock_result(first=(conn, provider)),
    ]

    with patch("app.modules.integrations.pinterest.service.TokenVaultService") as vault_cls:
        vault_cls.return_value.retrieve_credentials = AsyncMock(return_value=bundle)
        updated = await service.complete_pinterest_media_upload(
            mock_db, media_row.id, ctx, register_with_pinterest=True
        )

    assert updated.upload_state == PinterestMediaState.SUCCEEDED.value
    assert (updated.pinterest_media_id or "").startswith("pin_media_")


@pytest.mark.asyncio
async def test_create_pin_idempotency_deduplication_and_confirmed_delete() -> None:
    ctx, org = _owner_ctx()
    acct, _, _ = _mock_account_and_conn(org.id)
    biz = create_mock_business(organization_id=org.id)
    existing_pin = PinterestPin(
        id=uuid.uuid4(),
        organization_id=org.id,
        pinterest_account_db_id=acct.id,
        board_db_id=uuid.uuid4(),
        business_id=biz.id,
        remote_board_id="pin_brd_1",
        pinterest_pin_id="pin_remote_abc",
        title="Deduped Pin",
        media_source_type="image_url",
        lifecycle_status=PinterestPinLifecycleStatus.PUBLISHED.value,
        idempotency_key="idem-pin-1",
    )

    mock_db = create_mock_db_session()
    mock_db.execute.side_effect = [create_mock_result(scalar=existing_pin)]

    returned = await service.create_pinterest_pin(
        mock_db,
        PinterestPinCreateRequestDTO(
            pinterest_account_db_id=acct.id,
            board_db_id=existing_pin.board_db_id,
            business_id=biz.id,
            title="Deduped Pin",
            media_source_type="image_url",
            media_url="https://example.com/img.jpg",
        ),
        ctx,
        idempotency_key="idem-pin-1",
    )
    assert returned.id == existing_pin.id

    # Deleting a PUBLISHED Pin without confirm=true fails cleanly
    mock_db_del = create_mock_db_session()
    mock_db_del.execute.side_effect = [create_mock_result(scalar=existing_pin)]
    with pytest.raises(ValidationException, match="confirm=true"):
        await service.delete_pinterest_pin(mock_db_del, existing_pin.id, ctx, confirm=False)


@pytest.mark.asyncio
async def test_get_valid_access_token_persists_rotated_refresh_token() -> None:
    """When Pinterest rotates refresh_token on continuous_refresh, new token MUST be saved."""
    ctx, org = _owner_ctx()
    acct, conn, provider = _mock_account_and_conn(org.id)
    oauth_cfg = create_mock_oauth_config(provider.id, "pinterest")
    expired_bundle = DecryptedCredentialBundle(
        connection_id=conn.id,
        organization_id=org.id,
        access_token="pin_expired_at",
        refresh_token="pin_old_rt",
        id_token=None,
        token_type="bearer",
        token_expires_at=datetime.now(timezone.utc) - timedelta(minutes=10),
    )
    adapter = PinterestAdapter(sandbox_mode=True)
    mock_db = create_mock_db_session()

    with (
        patch("app.modules.integrations.pinterest.service.TokenVaultService") as vault_cls,
        patch(
            "app.modules.integrations.pinterest.service.int_services._resolve_oauth_config",
            AsyncMock(return_value=oauth_cfg),
        ),
        patch(
            "app.modules.integrations.pinterest.service.int_services._resolve_oauth_client_pair",
            return_value=("pin_app_id", "pin_app_secret"),
        ),
    ):
        vault_cls.return_value.retrieve_credentials = AsyncMock(return_value=expired_bundle)
        vault_cls.return_value.store_credentials = AsyncMock()
        new_token = await service._get_valid_access_token(
            mock_db, organization_id=org.id, connection=conn, adapter=adapter
        )

    assert new_token.startswith("pin_sandbox_at_")
    store_call = vault_cls.return_value.store_credentials.call_args
    assert store_call is not None
    assert store_call.kwargs["refresh_token"] != "pin_old_rt"
    assert store_call.kwargs["refresh_token"].startswith("pin_sandbox_rt_")


@pytest.mark.asyncio
async def test_query_analytics_board_rollup_and_pinner_rejection() -> None:
    ctx, org = _owner_ctx()
    biz_acct, conn, provider = _mock_account_and_conn(org.id, account_type="BUSINESS")
    board = PinterestBoard(
        id=uuid.uuid4(),
        organization_id=org.id,
        pinterest_account_db_id=biz_acct.id,
        board_id="pin_brd_rollup",
        name="Rollup Board",
        privacy="PUBLIC",
    )
    pub_pin = PinterestPin(
        id=uuid.uuid4(),
        organization_id=org.id,
        pinterest_account_db_id=biz_acct.id,
        board_db_id=board.id,
        business_id=uuid.uuid4(),
        remote_board_id=board.board_id,
        pinterest_pin_id="pin_pub_1",
        title="Rollup Pin",
        media_source_type="image_url",
        lifecycle_status=PinterestPinLifecycleStatus.PUBLISHED.value,
    )
    bundle = DecryptedCredentialBundle(
        connection_id=conn.id,
        organization_id=org.id,
        access_token="pin_access_ok",
        refresh_token="pin_refresh_ok",
        id_token=None,
        token_type="bearer",
        token_expires_at=datetime.now(timezone.utc) + timedelta(hours=1),
    )

    end_d = datetime.now(timezone.utc).date()
    start_d = end_d - timedelta(days=3)

    mock_db = create_mock_db_session()
    mock_db.execute.side_effect = [
        create_mock_result(scalar=None),  # CustomerSubscription for history allowance
        create_mock_result(scalar=biz_acct),
        create_mock_result(first=(conn, provider)),
        create_mock_result(scalar=board),
        create_mock_result(scalars=[pub_pin]),
    ]

    with (
        patch(
            "app.modules.integrations.pinterest.service.check_entitlement",
            return_value=EntitlementDecision(
                is_allowed=True,
                code="OK",
                message="ok",
                feature_key="pinterest.analytics.read",
                is_unlimited=True,
            ),
        ),
        patch("app.modules.integrations.pinterest.service.TokenVaultService") as vault_cls,
    ):
        vault_cls.return_value.retrieve_credentials = AsyncMock(return_value=bundle)
        result = await service.query_pinterest_analytics(
            mock_db,
            PinterestAnalyticsQueryRequestDTO(
                pinterest_account_db_id=biz_acct.id,
                board_db_id=board.id,
                start_date=start_d,
                end_date=end_d,
            ),
            ctx,
        )

    assert result["scope"] == PinterestAnalyticsScope.BOARD_ROLLUP.value
    assert result["derived_rollup"] is True
    assert result["summary_metrics"]["pins_aggregated"] == 1
    assert len(result["records"]) == 4

    # PINNER account rejected on Analytics query
    pinner_acct, _, _ = _mock_account_and_conn(org.id, account_type="PINNER")
    mock_db_pinner = create_mock_db_session()
    mock_db_pinner.execute.side_effect = [
        create_mock_result(scalar=None),
        create_mock_result(scalar=pinner_acct),
        create_mock_result(first=(conn, provider)),
    ]
    with (
        patch(
            "app.modules.integrations.pinterest.service.check_entitlement",
            return_value=EntitlementDecision(
                is_allowed=True,
                code="OK",
                message="ok",
                feature_key="pinterest.analytics.read",
                is_unlimited=True,
            ),
        ),
        pytest.raises(ValidationException, match="Business Account"),
    ):
        await service.query_pinterest_analytics(
            mock_db_pinner,
            PinterestAnalyticsQueryRequestDTO(
                pinterest_account_db_id=pinner_acct.id,
                start_date=start_d,
                end_date=end_d,
            ),
            ctx,
        )
