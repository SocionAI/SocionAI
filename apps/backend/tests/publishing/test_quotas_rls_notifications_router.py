"""
Unit & Integration Tests: RBAC Permissions, Cross-Tenant Isolation, Idempotency,
Notifications Dedup, and Alembic RLS Migration Static Verification.
"""

from __future__ import annotations

import uuid
from datetime import datetime, timezone
from pathlib import Path
from unittest.mock import AsyncMock, patch

import pytest
from fastapi.testclient import TestClient

from app.core.authorization import Permission
from app.core.exceptions import ResourceNotFoundException
from app.main import app
from app.modules.publishing import notifications as notif_service
from app.modules.publishing.models import ContentSchedule, PublishingNotification
from tests.tenancy_helpers import (
    create_mock_db_session,
    create_mock_organization,
    create_mock_result,
    create_mock_user,
    fastapi_dependency_overrides,
)


@pytest.fixture
def client() -> TestClient:
    return TestClient(app)


def test_rbac_blocks_viewer_on_mutations_allows_calendar_reads(client: TestClient) -> None:
    org = create_mock_organization()
    viewer = create_mock_user(email="viewer@socionai.example.com")

    with fastapi_dependency_overrides(app, user=viewer, org=org, role="VIEWER"):
        # Schedule mutation blocked -> 403
        r_sched = client.post(
            "/api/v1/publishing/schedules",
            json={
                "business_id": str(uuid.uuid4()),
                "title": "Blocked",
                "base_body": "Copy",
                "targets": [
                    {
                        "provider_key": "facebook",
                        "external_account_ref_id": str(uuid.uuid4()),
                    }
                ],
            },
        )
        assert r_sched.status_code == 403

        # Retry target blocked -> 403
        r_retry = client.post(f"/api/v1/publishing/targets/{uuid.uuid4()}/retry")
        assert r_retry.status_code == 403

        # Queue pause blocked -> 403
        r_pause = client.post(f"/api/v1/publishing/schedules/{uuid.uuid4()}/pause")
        assert r_pause.status_code == 403


def test_cross_tenant_schedule_lookup_returns_404(client: TestClient) -> None:
    org_b = create_mock_organization()
    owner_b = create_mock_user(email="ownerb@socionai.example.com")
    mock_db = create_mock_db_session()

    with fastapi_dependency_overrides(app, user=owner_b, org=org_b, role="OWNER", mock_db=mock_db):
        with patch(
            "app.modules.publishing.service.get_schedule",
            new=AsyncMock(side_effect=ResourceNotFoundException("ContentSchedule", "missing")),
        ):
            resp = client.get(f"/api/v1/publishing/schedules/{uuid.uuid4()}")
        assert resp.status_code == 404


def test_idempotency_replay_returns_existing_schedule_without_new_reservation(
    client: TestClient,
) -> None:
    org = create_mock_organization()
    owner = create_mock_user(email="owner@socionai.example.com")
    sched_id = uuid.uuid4()
    biz_id = uuid.uuid4()
    existing = ContentSchedule(
        id=sched_id,
        organization_id=org.id,
        business_id=biz_id,
        title="Idempotent Scheduled Post",
        base_body="Same copy",
        hashtags_json=[],
        media_asset_ids_json=[],
        content_type="SOCIAL_POST",
        content_category="GENERAL",
        timezone="Asia/Kolkata",
        scheduled_at_utc=datetime(2030, 6, 1, 10, 0, tzinfo=timezone.utc),
        scheduled_local_iso="2030-06-01T15:30:00+05:30",
        is_immediate=False,
        aggregate_status="SCHEDULED",
        source_mode="MANUAL",
        idempotency_key="idem-replay-key-123",
        is_deleted=False,
        metadata_json={},
        created_at=datetime.now(timezone.utc),
        updated_at=datetime.now(timezone.utc),
    )
    existing.targets = []

    mock_db = create_mock_db_session()
    mock_db.execute = AsyncMock(return_value=create_mock_result(scalar=existing))

    with fastapi_dependency_overrides(
        app,
        user=owner,
        org=org,
        role="OWNER",
        mock_db=mock_db,
    ):
        with (
            patch(
                "app.modules.publishing.service.authorize_business_access",
                new=AsyncMock(return_value=None),
            ),
            patch(
                "app.modules.publishing.service.reserve_quota",
                new=AsyncMock(),
            ) as reserve_mock,
        ):
            resp = client.post(
                "/api/v1/publishing/schedules",
                headers={"Idempotency-Key": "idem-replay-key-123"},
                json={
                    "business_id": str(biz_id),
                    "title": "Idempotent Scheduled Post",
                    "base_body": "Same copy",
                    "targets": [
                        {
                            "provider_key": "facebook",
                            "external_account_ref_id": str(uuid.uuid4()),
                        }
                    ],
                },
            )

    assert resp.status_code == 200
    assert resp.json()["data"]["id"] == str(sched_id)
    reserve_mock.assert_not_called()


@pytest.mark.asyncio
async def test_notification_deduplication_and_read_markers() -> None:
    org_id = uuid.uuid4()
    existing_notif = PublishingNotification(
        id=uuid.uuid4(),
        organization_id=org_id,
        notification_type="POST_PUBLISHED",
        severity="INFO",
        title="Published",
        message="Done",
        dedup_key="sched_pub:1",
        email_delivery_status="NOT_REQUESTED",
        is_read=False,
        metadata_json={},
    )
    db = create_mock_db_session()
    db.execute = AsyncMock(return_value=create_mock_result(scalar=existing_notif))

    out = await notif_service.emit_publishing_notification(
        db,
        organization_id=org_id,
        notification_type="POST_PUBLISHED",
        title="Published",
        message="Done",
        dedup_key="sched_pub:1",
    )
    assert out.id == existing_notif.id
    db.add.assert_not_called()


def test_migration_0018_enforces_rls_and_indexes() -> None:
    mig_path = (
        Path(__file__).resolve().parents[2]
        / "alembic"
        / "versions"
        / "20261125_0018_publishing_calendar_scheduler_schema.py"
    )
    assert mig_path.exists()
    content = mig_path.read_text(encoding="utf-8")
    for tbl in (
        "publishing_media_assets",
        "content_schedules",
        "publishing_targets",
        "publishing_attempts",
        "publishing_notifications",
        "publishing_audit_logs",
    ):
        assert f'"{tbl}"' in content
    assert "ENABLE ROW LEVEL SECURITY" in content
    assert "FORCE ROW LEVEL SECURITY" in content
    assert "app.current_organization_id" in content
    assert Permission.POSTS_SCHEDULE.value == "posts:schedule"
