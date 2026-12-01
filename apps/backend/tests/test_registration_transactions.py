"""Registration keeps account creation and its required tenant audit atomic."""

from unittest.mock import AsyncMock, patch

import pytest

from app.modules.identity import services
from app.modules.identity.schemas import UserRegisterDTO
from tests.tenancy_helpers import create_mock_db_session, create_mock_result


@pytest.mark.parametrize("organization_name", [None, "Atomic Organization"])
async def test_registration_commits_once_after_organization_provisioning(
    organization_name: str | None,
) -> None:
    db = create_mock_db_session()
    db.execute.return_value = create_mock_result()
    dto = UserRegisterDTO(
        email="atomic@example.com",
        password="AtomicPassword!2026",
        full_name="Atomic Owner",
        organization_name=organization_name,
    )

    async def create_organization(*args: object, **kwargs: object) -> None:
        db.commit.assert_not_awaited()
        assert kwargs["commit"] is False

    with (
        patch.object(services, "hash_password", return_value="hashed"),
        patch.object(
            services.tenancy_services, "create_organization", side_effect=create_organization
        ) as create,
        patch.object(services, "list_user_organization_summaries", new=AsyncMock(return_value=[])),
    ):
        user, organizations = await services.register_user(db, dto)
    assert user.email == "atomic@example.com"
    assert organizations == []
    assert create.await_count == (1 if organization_name else 0)
    db.commit.assert_awaited_once()


async def test_registration_does_not_commit_account_when_organization_audit_fails() -> None:
    db = create_mock_db_session()
    db.execute.return_value = create_mock_result()
    dto = UserRegisterDTO(
        email="failed-atomic@example.com",
        password="AtomicPassword!2026",
        full_name="Atomic Owner",
        organization_name="Failed Atomic Organization",
    )
    with (
        patch.object(services, "hash_password", return_value="hashed"),
        patch.object(
            services.tenancy_services,
            "create_organization",
            new=AsyncMock(side_effect=RuntimeError("audit rejected")),
        ),
        pytest.raises(RuntimeError, match="audit rejected"),
    ):
        await services.register_user(db, dto)
    db.commit.assert_not_awaited()
