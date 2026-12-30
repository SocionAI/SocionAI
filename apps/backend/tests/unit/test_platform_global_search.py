"""Regression tests for global search authorization and literal matching."""

from __future__ import annotations

import uuid
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest
from sqlalchemy import select
from sqlalchemy.dialects import postgresql

from app.core.authorization import Permission
from app.core.exceptions import ValidationException
from app.modules.business import services as business_service
from app.modules.business.models import Business
from app.modules.campaigns import service as campaigns_service
from app.modules.campaigns.models import Campaign
from app.modules.crm import service as crm_service
from app.modules.crm.models import CrmLead
from app.modules.platform_ops.router import global_tenant_search_endpoint


def make_context(*, permissions=(), role="VIEWER", delegate=False, restricted=()):
    return SimpleNamespace(
        organization=SimpleNamespace(id=uuid.uuid4()),
        user=SimpleNamespace(id=uuid.uuid4(), is_platform_admin=False),
        role=role,
        is_agency_delegate=delegate,
        restricted_business_ids=list(restricted),
        has_permission=lambda permission: permission in permissions,
    )


def compile_sql(statement):
    return statement.compile(dialect=postgresql.dialect())


@pytest.mark.asyncio
async def test_search_delegates_with_authorization_context(monkeypatch):
    ctx = make_context()
    db = object()
    mocks = []
    for module, name in (
        (business_service, "search_businesses_summary"),
        (campaigns_service, "search_campaigns_summary"),
        (crm_service, "search_leads_summary"),
    ):
        mock = AsyncMock(return_value=[])
        monkeypatch.setattr(module, name, mock)
        mocks.append(mock)
    result = await global_tenant_search_endpoint(tenant_context=ctx, db=db, q="  Acme  ", limit=5)
    assert result.data == {"query": "Acme", "results": [], "total": 0}
    for mock in mocks:
        mock.assert_awaited_once_with(db, ctx=ctx, q="Acme", limit=5)


@pytest.mark.asyncio
async def test_whitespace_query_rejected_before_search(monkeypatch):
    search = AsyncMock()
    monkeypatch.setattr(business_service, "search_businesses_summary", search)
    with pytest.raises(ValidationException):
        await global_tenant_search_endpoint(
            tenant_context=make_context(), db=object(), q="   ", limit=5
        )
    search.assert_not_awaited()


@pytest.mark.asyncio
async def test_scope_denies_missing_permission_and_limits_delegates():
    db = SimpleNamespace(execute=AsyncMock())
    denied = make_context(role="OWNER")
    assert await business_service.search_business_scope(db, denied, Permission.CRM_VIEW.value) == {}
    business_id = uuid.uuid4()
    delegate = make_context(
        permissions={Permission.CRM_VIEW.value}, delegate=True, restricted=[str(business_id)]
    )
    assert await business_service.search_business_scope(
        db, delegate, Permission.CRM_VIEW.value
    ) == {business_id: None}
    db.execute.assert_not_awaited()


@pytest.mark.asyncio
async def test_scope_respects_assignment_permissions_and_branches(monkeypatch):
    business_id, location_id, other_id = uuid.uuid4(), uuid.uuid4(), uuid.uuid4()
    rows = [
        SimpleNamespace(business_id=business_id, location_id=location_id, role="ALLOWED"),
        SimpleNamespace(business_id=other_id, location_id=None, role="DENIED"),
    ]
    db = SimpleNamespace(execute=AsyncMock(return_value=SimpleNamespace(all=lambda: rows)))
    monkeypatch.setattr(
        business_service, "business_role_has_permission", lambda role, permission: role == "ALLOWED"
    )
    ctx = make_context(permissions={Permission.CAMPAIGNS_VIEW.value})
    scope = await business_service.search_business_scope(db, ctx, Permission.CAMPAIGNS_VIEW.value)
    assert scope == {business_id: {location_id}}
    statement = select(Campaign.id).where(
        business_service.search_scope_filter(scope, Campaign.business_id, Campaign.location_id)
    )
    compiled = compile_sql(statement)
    assert "campaigns.location_id" in str(compiled)
    assert business_id in compiled.params.values()
    assert any(
        isinstance(value, list) and location_id in value for value in compiled.params.values()
    )


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("module", "name", "model", "permission"),
    [
        (business_service, "search_businesses_summary", Business, Permission.BUSINESS_VIEW.value),
        (campaigns_service, "search_campaigns_summary", Campaign, Permission.CAMPAIGNS_VIEW.value),
        (crm_service, "search_leads_summary", CrmLead, Permission.CRM_VIEW.value),
    ],
)
async def test_search_filters_organization_and_escapes_wildcards(
    monkeypatch, module, name, model, permission
):
    ctx = make_context(permissions={permission}, role="OWNER")
    db = SimpleNamespace(execute=AsyncMock(return_value=SimpleNamespace(all=lambda: [])))
    assert await getattr(module, name)(db, ctx=ctx, q=r"50%_\\", limit=5) == []
    compiled = compile_sql(db.execute.await_args.args[0])
    assert ctx.organization.id in compiled.params.values()
    assert business_service.literal_search_pattern(r"50%_\\") in compiled.params.values()
    assert business_service.literal_search_pattern(r"50%_\\") == "%50\\%\\_\\\\\\\\%"
    assert "ESCAPE" in str(compiled)
    assert f"{model.__tablename__}.organization_id" in str(compiled)
    if model is CrmLead:
        assert "crm_leads.email" not in str(compiled)


@pytest.mark.asyncio
async def test_lead_summary_never_returns_email(monkeypatch):
    ctx = make_context(permissions={Permission.CRM_VIEW.value}, role="VIEWER")
    monkeypatch.setattr(crm_service, "search_business_scope", AsyncMock(return_value=None))
    row = SimpleNamespace(
        id=uuid.uuid4(), full_name="Example Lead", status="NEW", email="private@example.org"
    )
    db = SimpleNamespace(execute=AsyncMock(return_value=SimpleNamespace(all=lambda: [row])))
    results = await crm_service.search_leads_summary(db, ctx=ctx, q="Example")
    assert results[0]["subtitle"] == "Lead • NEW"
    assert "private@example.org" not in str(results)


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("module", "name", "model", "permission"),
    [
        (business_service, "search_businesses_summary", Business, Permission.BUSINESS_VIEW.value),
        (campaigns_service, "search_campaigns_summary", Campaign, Permission.CAMPAIGNS_VIEW.value),
        (crm_service, "search_leads_summary", CrmLead, Permission.CRM_VIEW.value),
    ],
)
async def test_delegated_search_limits_to_organization_and_allowed_business(
    module, name, model, permission
):
    allowed = uuid.uuid4()
    ctx = make_context(permissions={permission}, delegate=True, restricted=[str(allowed)])
    db = SimpleNamespace(execute=AsyncMock(return_value=SimpleNamespace(all=lambda: [])))
    await getattr(module, name)(db, ctx=ctx, q="Acme")
    compiled = compile_sql(db.execute.await_args.args[0])
    assert ctx.organization.id in compiled.params.values()
    assert allowed in compiled.params.values() or any(
        isinstance(value, list) and allowed in value for value in compiled.params.values()
    )
    assert f"{model.__tablename__}.organization_id" in str(compiled)


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("module", "name"),
    [
        (business_service, "search_businesses_summary"),
        (campaigns_service, "search_campaigns_summary"),
        (crm_service, "search_leads_summary"),
    ],
)
async def test_search_without_domain_permission_uses_deny_all_filter(module, name):
    db = SimpleNamespace(execute=AsyncMock(return_value=SimpleNamespace(all=lambda: [])))
    await getattr(module, name)(db, ctx=make_context(), q="Acme")
    compiled = compile_sql(db.execute.await_args.args[0])

    if module is business_service:
        assert any(value == [] for value in compiled.params.values())
    else:
        assert "false" in str(compiled).lower()
