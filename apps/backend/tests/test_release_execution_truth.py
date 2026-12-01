"""Prompt 33: deployment requests must never fabricate execution or restore success."""

import uuid
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

import pytest

from app.modules.platform_ops import service
from app.modules.platform_ops.schemas import DeploymentTriggerDTO, RollbackTriggerDTO
from tests.tenancy_helpers import create_mock_db_session, create_mock_result, create_mock_user


@pytest.mark.asyncio
@pytest.mark.parametrize("dispatched", [False, True])
async def test_deployment_request_preserves_environment_and_approval(dispatched: bool) -> None:
    previous_release = uuid.uuid4()
    env = SimpleNamespace(
        env_key="QA",
        is_deployment_locked=False,
        requires_manual_approval=True,
        branch_name="qa",
        current_release_id=previous_release,
        current_version="1.0",
        current_commit_sha="previous",
        last_deployed_at=None,
    )
    release = SimpleNamespace(
        id=uuid.uuid4(),
        commit_sha="new-commit",
        version="2.0",
        release_tag="v2",
        requires_migration=False,
        deployment_strategy="ROLLING_ZERO_DOWNTIME",
        status="QA_APPROVED",
    )
    promotion = SimpleNamespace(id=uuid.uuid4(), status="APPROVED", executed_at=None)
    db = create_mock_db_session()
    db.execute.side_effect = [
        create_mock_result(scalar=value) for value in (env, release, promotion)
    ]
    with (
        patch.object(service, "ensure_platform_ops_baseline", new=AsyncMock()),
        patch.object(
            service, "_dispatch_github_workflow", new=AsyncMock(return_value=(dispatched, None))
        ),
    ):
        result = await service.trigger_deployment(
            db,
            dto=DeploymentTriggerDTO(
                environment_key="QA", release_id=release.id, dispatch_github_workflow=True
            ),
            actor=create_mock_user(),
        )
    assert result.status == ("DISPATCHED" if dispatched else "QUEUED")
    assert result.completed_at is None
    assert env.current_release_id == previous_release
    assert env.current_commit_sha == "previous"
    assert env.last_deployed_at is None
    assert promotion.status == "APPROVED"
    assert promotion.executed_at is None
    assert release.status == "QA_APPROVED"


@pytest.mark.asyncio
async def test_rollback_request_does_not_restore_backup_or_change_environment() -> None:
    env = SimpleNamespace(env_key="QA", current_commit_sha="current")
    release = SimpleNamespace(id=uuid.uuid4(), commit_sha="previous", release_tag="v1", version="1")
    backup = SimpleNamespace(
        id=uuid.uuid4(), environment_key="QA", status="VERIFIED", restored_at=None
    )
    db = create_mock_db_session()
    db.execute.side_effect = [
        create_mock_result(scalar=value) for value in (env, release, backup, None)
    ]
    with patch.object(service, "ensure_platform_ops_baseline", new=AsyncMock()):
        result = await service.trigger_rollback(
            db,
            dto=RollbackTriggerDTO(
                environment_key="QA",
                target_release_id=release.id,
                backup_id=backup.id,
                reason="Restore previous release",
            ),
            actor=create_mock_user(),
        )
    assert result.status == "QUEUED"
    assert result.completed_at is None
    assert env.current_commit_sha == "current"
    assert backup.status == "VERIFIED"
    assert backup.restored_at is None
