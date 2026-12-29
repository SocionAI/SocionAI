"""
Test Helpers & Mock Entities for Tenancy and Security Suites.
"""

import uuid
from collections.abc import Generator, Sequence
from contextlib import contextmanager
from datetime import datetime, timezone
from typing import Any
from unittest.mock import AsyncMock, MagicMock

from fastapi import FastAPI
from sqlalchemy import Uuid, inspect
from sqlalchemy.orm import InstanceState

from app.core.database import get_db_session
from app.core.security import create_access_token
from app.core.tenancy import TenantContext, get_current_tenant_context, get_current_user
from app.modules.identity.models import User
from app.modules.tenancy.models import (
    MemberRole,
    MembershipStatus,
    Organization,
    OrganizationMembership,
    OrgStatus,
    OrgType,
)


def create_mock_result(
    scalar: Any = None,
    scalars: list[Any] | None = None,
    all_items: list[Any] | None = None,
    first: Any = None,
    rowcount: int = 1,
) -> MagicMock:
    """Creates a synchronous SQLAlchemy Result mock object."""
    res = MagicMock()
    res.scalar.return_value = scalar
    res.scalar_one.return_value = scalar
    res.scalar_one_or_none.return_value = scalar
    scalars_mock = MagicMock()
    scalars_mock.all.return_value = scalars if scalars is not None else []
    res.scalars.return_value = scalars_mock
    res.all.return_value = all_items if all_items is not None else []
    res.first.return_value = first
    res.rowcount = rowcount
    return res


def create_mock_db_session() -> AsyncMock:
    """Creates a mock AsyncSession with synchronous add and asynchronous commit/flush/refresh."""
    db = AsyncMock()
    pending: list[object] = []

    def flush(objects: Sequence[object] | None = None) -> None:
        targets = (
            pending.copy()
            if objects is None
            else [item for item in pending if any(item is requested for requested in objects)]
        )
        for instance in targets:
            state = inspect(instance, raiseerr=False)
            if not isinstance(state, InstanceState):
                continue
            for column in state.mapper.primary_key:
                if not isinstance(column.type, Uuid) or column.default is None:
                    continue
                key = state.mapper.get_property_by_column(column).key
                if getattr(instance, key) is None and column.default.is_callable:
                    setattr(instance, key, column.default.arg(None))
        pending[:] = [item for item in pending if not any(item is target for target in targets)]

    db.add = MagicMock(side_effect=pending.append)
    db.add_all = MagicMock(side_effect=pending.extend)
    db.flush = AsyncMock(side_effect=flush)
    return db


@contextmanager
def fastapi_dependency_overrides(
    app: FastAPI,
    user: User,
    org: Organization,
    role: str = "OWNER",
    delegated_permissions: list[str] | None = None,
    is_agency_delegate: bool = False,
    restricted_business_ids: list[str] | None = None,
    mock_db: AsyncMock | None = None,
) -> Generator[tuple[AsyncMock, TenantContext], None, None]:
    """Context manager setting up FastAPI dependency overrides for test runs."""
    db = mock_db or create_mock_db_session()
    tenant_context = TenantContext(
        user=user,
        organization=org,
        role=role,
        is_agency_delegate=is_agency_delegate,
        delegated_permissions=delegated_permissions or [],
        restricted_business_ids=restricted_business_ids or [],
    )

    app.dependency_overrides[get_db_session] = lambda: db
    app.dependency_overrides[get_current_user] = lambda: user
    app.dependency_overrides[get_current_tenant_context] = lambda: tenant_context

    try:
        yield db, tenant_context
    finally:
        app.dependency_overrides.clear()


def create_mock_user(
    user_id: uuid.UUID | None = None,
    email: str = "test.user@socionai.com",
    full_name: str = "Test User",
) -> User:
    """Creates a mock User instance."""
    u = User(
        id=user_id or uuid.uuid4(),
        email=email,
        full_name=full_name,
        password_hash="mock_hash",
        is_active=True,
        is_verified=True,
    )
    u.created_at = datetime.now(timezone.utc)
    u.updated_at = datetime.now(timezone.utc)
    return u


def create_mock_organization(
    org_id: uuid.UUID | None = None,
    name: str = "SocionAI Enterprise Org",
    created_by: uuid.UUID | None = None,
    org_type: str = OrgType.STANDARD.value,
    status: str = OrgStatus.ACTIVE.value,
) -> Organization:
    """Creates a mock Organization instance."""
    org = Organization(
        id=org_id or uuid.uuid4(),
        name=name,
        org_type=org_type,
        status=status,
        created_by=created_by or uuid.uuid4(),
        country="US",
        timezone="UTC",
        default_language="en",
        currency="USD",
        is_verified=False,
    )
    org.created_at = datetime.now(timezone.utc)
    org.updated_at = datetime.now(timezone.utc)
    return org


def create_mock_membership(
    organization_id: uuid.UUID,
    user_id: uuid.UUID,
    role: str = MemberRole.OWNER.value,
    status: str = MembershipStatus.ACTIVE.value,
) -> OrganizationMembership:
    """Creates a mock OrganizationMembership instance."""
    mem = OrganizationMembership(
        id=uuid.uuid4(),
        organization_id=organization_id,
        user_id=user_id,
        role=role,
        status=status,
    )
    mem.created_at = datetime.now(timezone.utc)
    mem.updated_at = datetime.now(timezone.utc)
    return mem


def generate_auth_headers(
    user_id: uuid.UUID,
    organization_id: uuid.UUID | None = None,
) -> dict[str, str]:
    """Generates valid JWT Bearer Authorization and X-Organization-ID headers."""
    token = create_access_token(subject=user_id)
    headers = {"Authorization": f"Bearer {token}"}
    if organization_id:
        headers["X-Organization-ID"] = str(organization_id)
    return headers
