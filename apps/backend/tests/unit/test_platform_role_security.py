"""Regression coverage for platform role and bootstrap authorization."""

import uuid
from unittest.mock import AsyncMock, patch

import pytest
from pydantic import SecretStr

from app.core.authorization import (
    PermissionDeniedException,
    PlatformAdminRole,
    PlatformPermission,
    platform_role_has_permission,
)
from app.core.exceptions import ConflictException, ValidationException
from app.core.tenancy import require_platform_admin
from app.modules.identity import services
from app.modules.identity.models import User
from app.modules.identity.schemas import UserRegisterDTO
from tests.tenancy_helpers import create_mock_db_session, create_mock_result


@pytest.mark.parametrize("role", [None, "", "UNKNOWN", PlatformAdminRole.SECURITY_ADMIN.value])
def test_unprivileged_roles_cannot_manage_platform_users(role: str | None) -> None:
    assert not platform_role_has_permission(role, PlatformPermission.USERS_MANAGE.value)


@pytest.mark.asyncio
@pytest.mark.parametrize("role", [None, "", "UNKNOWN"])
async def test_platform_guard_rejects_missing_or_unknown_roles(role: str | None) -> None:
    actor = User(id=uuid.uuid4(), is_platform_admin=True, platform_role=role)
    with pytest.raises(PermissionDeniedException):
        await require_platform_admin(actor)


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("is_admin", "role"),
    [(False, "SUPER_ADMIN"), (True, None), (True, "SECURITY_ADMIN"), (True, "UNKNOWN")],
)
async def test_role_changes_require_explicit_super_admin(is_admin: bool, role: str | None) -> None:
    db = create_mock_db_session()
    actor = User(id=uuid.uuid4(), is_platform_admin=is_admin, platform_role=role)
    with pytest.raises(PermissionDeniedException):
        await services.update_platform_user_role(
            db,
            actor=actor,
            target_user_id=uuid.uuid4(),
            is_platform_admin=True,
            platform_role="SUPER_ADMIN",
        )
    db.execute.assert_not_awaited()


@pytest.mark.asyncio
async def test_super_admin_cannot_change_own_role() -> None:
    db = create_mock_db_session()
    actor = User(id=uuid.uuid4(), is_platform_admin=True, platform_role="SUPER_ADMIN")
    with pytest.raises(ValidationException):
        await services.update_platform_user_role(
            db,
            actor=actor,
            target_user_id=actor.id,
            is_platform_admin=True,
            platform_role="OPS_ADMIN",
        )
    db.execute.assert_not_awaited()


@pytest.mark.asyncio
async def test_bootstrap_locks_before_checking_existing_admin() -> None:
    db = create_mock_db_session()
    db.execute.side_effect = [create_mock_result(), create_mock_result(scalar=User())]
    dto = UserRegisterDTO(email="admin@example.com", password="StrongPass!123", full_name="Admin")
    with patch.object(services.settings, "BOOTSTRAP_ADMIN_TOKEN", SecretStr("test-token")):
        with pytest.raises(ConflictException):
            await services.bootstrap_first_platform_admin(db, dto, "test-token")
    assert "pg_advisory_xact_lock" in str(db.execute.await_args_list[0].args[0])


@pytest.mark.asyncio
async def test_bootstrap_creates_explicit_super_admin() -> None:
    db = create_mock_db_session()
    db.execute.side_effect = [create_mock_result(), create_mock_result()]
    dto = UserRegisterDTO(email="admin@example.com", password="StrongPass!123", full_name="Admin")
    with (
        patch.object(services.settings, "BOOTSTRAP_ADMIN_TOKEN", SecretStr("test-token")),
        patch.object(services, "register_user", new_callable=AsyncMock) as register,
    ):
        await services.bootstrap_first_platform_admin(db, dto, "test-token")
    assert register.await_args.kwargs["is_platform_admin"] is True
