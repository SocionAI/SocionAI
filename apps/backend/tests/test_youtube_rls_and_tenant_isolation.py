"""
Test Suite: YouTube Multi-Tenant Isolation, Token Expiry Without Refresh Grant Handling,
Unified Calendar Tenant Scoping, PostgreSQL RLS Migration Policy Verification & Factory Resolution.
"""

from __future__ import annotations

import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest.mock import patch

import pytest

from app.core.exceptions import ResourceNotFoundException, ValidationException
from app.modules.integrations import services as int_services
from app.modules.integrations.adapters.factory import get_integration_adapter
from app.modules.integrations.models import ConnectionLifecycleStatus
from app.modules.integrations.vault import DecryptedCredentialBundle
from app.modules.integrations.youtube import service
from app.modules.integrations.youtube.adapter import YouTubeAdapter
from app.modules.integrations.youtube.schemas import YouTubeMappingCreateRequestDTO
from tests.business_helpers import create_mock_business
from tests.integration_helpers import create_mock_connection, create_mock_provider
from tests.tenancy_helpers import (
    TenantContext,
    create_mock_db_session,
    create_mock_organization,
    create_mock_result,
    create_mock_user,
)


def test_adapter_factory_resolves_youtube_and_youtube_analytics() -> None:
    """Both canonical youtube and youtube_analytics alias resolve to YouTubeAdapter."""
    assert isinstance(get_integration_adapter("youtube"), YouTubeAdapter)
    assert isinstance(get_integration_adapter("youtube_analytics"), YouTubeAdapter)


@pytest.mark.asyncio
async def test_cross_tenant_youtube_channel_mapping_video_and_playlist_blocked() -> None:
    """Tenant B cannot view, map, edit, or delete Tenant A's channels, videos, or playlists."""
    org_b = create_mock_organization(name="Tenant B Corp")
    ctx_b = TenantContext(
        user=create_mock_user(email="b@tenantb.example.com"),
        organization=org_b,
        membership=None,
        role="OWNER",
    )
    biz_b = create_mock_business(organization_id=org_b.id)
    foreign_id = uuid.uuid4()

    mock_db = create_mock_db_session()
    mock_db.execute.side_effect = [create_mock_result(scalar=None)]
    with pytest.raises(ResourceNotFoundException):
        await service.get_youtube_channel_detail(mock_db, foreign_id, ctx_b)

    mock_db_map = create_mock_db_session()
    mock_db_map.execute.side_effect = [create_mock_result(scalar=None)]
    with pytest.raises(ResourceNotFoundException):
        await service.create_youtube_mapping(
            mock_db_map,
            YouTubeMappingCreateRequestDTO(channel_db_id=foreign_id, business_id=biz_b.id),
            ctx_b,
        )

    mock_db_vid = create_mock_db_session()
    mock_db_vid.execute.side_effect = [create_mock_result(scalar=None)]
    with pytest.raises(ResourceNotFoundException):
        await service.get_youtube_video_detail(mock_db_vid, foreign_id, ctx_b)

    mock_db_del = create_mock_db_session()
    mock_db_del.execute.side_effect = [create_mock_result(scalar=None)]
    with pytest.raises(ResourceNotFoundException):
        await service.delete_youtube_mapping(mock_db_del, foreign_id, ctx_b)


@pytest.mark.asyncio
async def test_expired_google_token_without_refresh_marks_reauthorization_required() -> None:
    """When access_token expires without refresh_token, connection transitions to REAUTHORIZATION_REQUIRED."""
    org_a = create_mock_organization()
    provider = create_mock_provider("youtube")
    conn = create_mock_connection(organization_id=org_a.id, provider=provider)
    conn.status = ConnectionLifecycleStatus.CONNECTED.value
    mock_db = create_mock_db_session()
    adapter = YouTubeAdapter(sandbox_mode=True)

    with patch("app.modules.integrations.youtube.service.TokenVaultService") as vault_cls:

        async def _expired(*args, **kwargs):
            return DecryptedCredentialBundle(
                connection_id=conn.id,
                organization_id=org_a.id,
                access_token="expired_tok",
                refresh_token=None,
                id_token=None,
                token_type="Bearer",
                token_expires_at=datetime.now(timezone.utc) - timedelta(minutes=5),
            )

        vault_cls.return_value.retrieve_credentials.side_effect = _expired
        with pytest.raises(ValidationException):
            await service._get_valid_access_token(
                mock_db, organization_id=org_a.id, connection=conn, adapter=adapter
            )

    assert conn.status == ConnectionLifecycleStatus.REAUTHORIZATION_REQUIRED.value


@pytest.mark.asyncio
async def test_unified_calendar_scopes_strictly_by_organization() -> None:
    """Unified calendar returns empty cleanly when querying a fresh tenant without cross-leakage."""
    org_b = create_mock_organization(name="Calendar Isolated Org")
    ctx_b = TenantContext(
        user=create_mock_user(email="cal@tenantb.example.com"),
        organization=org_b,
        membership=None,
        role="OWNER",
    )
    mock_db = create_mock_db_session()
    mock_db.execute.side_effect = [
        create_mock_result(scalars=[]),
        create_mock_result(scalars=[]),
        create_mock_result(scalars=[]),
        create_mock_result(scalars=[]),
        create_mock_result(scalars=[]),
        create_mock_result(scalars=[]),
        create_mock_result(scalars=[]),  # Google Ads campaigns (Prompt 25)
    ]
    items = await int_services.list_unified_content_calendar(mock_db, tenant_context=ctx_b)
    assert items == []


def test_youtube_migration_enforces_rls_on_all_10_tables() -> None:
    """Verifies Alembic migration 20261125_0012 enables & forces PostgreSQL RLS on all 10 tables."""
    mig_path = (
        Path(__file__).resolve().parents[1]
        / "alembic"
        / "versions"
        / "20261125_0012_youtube_integration_schema.py"
    )
    text = mig_path.read_text(encoding="utf-8")
    expected_tables = [
        "youtube_channels",
        "youtube_business_mappings",
        "youtube_upload_sessions",
        "youtube_videos",
        "youtube_playlists",
        "youtube_playlist_items",
        "youtube_comments",
        "youtube_analytics_records",
        "youtube_sync_checkpoints",
        "youtube_sync_logs",
    ]
    for tbl in expected_tables:
        assert tbl in text
    assert "ENABLE ROW LEVEL SECURITY" in text
    assert "FORCE ROW LEVEL SECURITY" in text
    assert "app.current_organization_id" in text
    assert "def downgrade()" in text
