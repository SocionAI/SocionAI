"""Action-boundary permission revocation after a workflow was activated."""

from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock
from uuid import uuid4

import pytest

from app.core.authorization import PermissionDeniedException
from app.core.tenancy import TenantContext
from app.modules.automation import runtime


async def test_approval_step_rechecks_explicit_agency_grant(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from app.core import database
    from app.modules.approvals import service as approvals

    org, actor, business, operation = uuid4(), uuid4(), uuid4(), uuid4()
    ctx = TenantContext(
        user=SimpleNamespace(id=actor),
        organization=SimpleNamespace(id=org),
        role="OWNER",
        is_agency_delegate=True,
        delegated_permissions=["automation:view", "automation:execute"],
    )
    # Role grants cannot replace a revoked delegation: the narrowed grant list wins.
    assert not ctx.has_permission("approvals:submit")
    db = AsyncMock()
    manager = AsyncMock()
    manager.__aenter__.return_value = db
    factory = Mock(return_value=manager)
    monkeypatch.setattr(database, "bind_organization_context", AsyncMock())
    monkeypatch.setattr(runtime, "resolve_active_tenant_context", AsyncMock(return_value=ctx))
    monkeypatch.setattr(runtime, "authorize_business_access", AsyncMock())
    submit = AsyncMock()
    monkeypatch.setattr(approvals, "ensure_automation_approval", submit)
    with pytest.raises(PermissionDeniedException):
        await runtime._domain_step(
            factory,
            organization_id=org,
            actor_user_id=actor,
            business_id=business,
            operation_id=operation,
            node=SimpleNamespace(type="APPROVAL", config={}),
            event=SimpleNamespace(root_event_id=uuid4(), depth=0),
        )
    submit.assert_not_awaited()
    db.commit.assert_not_awaited()
