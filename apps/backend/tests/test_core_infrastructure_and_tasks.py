"""
Comprehensive Tests for Core Storage (SigV4/Silo/MinIO), Tenancy & Agency Delegation Guards,
Entitlement Overrides & Quota Reservations, and Async Pagination Engine (Prompts 11-16 & 32).
"""

from __future__ import annotations

import uuid
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace
from unittest.mock import AsyncMock

import httpx
import pytest
from sqlalchemy import Column, DateTime, Integer, String, select, table

from app.common.pagination import ListQueryParams, paginate_select
from app.core import storage as storage_mod
from app.core.entitlements import check_entitlement
from app.core.exceptions import BasePlatformException
from app.core.security import create_access_token
from app.core.tenancy import (
    TenantContext,
    _extract_bearer_or_cookie_token,
    get_current_tenant_context,
    get_current_user,
    require_permission,
    require_platform_admin,
    require_platform_permission,
)
from app.modules.billing.models import (
    CustomerSubscription,
    PlanFeature,
    SubscriptionEntitlementOverride,
    SubscriptionStatus,
    UsageAggregate,
)
from app.modules.tenancy.models import (
    AgencyClientRelationship,
    AgencyEmployeeAssignment,
    OrganizationMembership,
)
from tests.tenancy_helpers import (
    create_mock_db_session,
    create_mock_organization,
    create_mock_result,
    create_mock_user,
)

_ITEM_TBL = table(
    "sample_entities",
    Column("id", Integer),
    Column("title", String),
    Column("created_at", DateTime),
)


class _DummyAsyncClient:
    def __init__(self, handler) -> None:
        self._handler = handler

    async def __aenter__(self) -> _DummyAsyncClient:
        return self

    async def __aexit__(self, *args) -> None:
        return None

    async def get(self, url: str, headers: dict | None = None) -> httpx.Response:
        return self._handler("GET", url, headers=headers)

    async def head(self, url: str, headers: dict | None = None) -> httpx.Response:
        return self._handler("HEAD", url, headers=headers)

    async def put(
        self, url: str, content: bytes | None = None, headers: dict | None = None
    ) -> httpx.Response:
        return self._handler("PUT", url, content=content, headers=headers)


# ── S3 / SigV4 Storage Helper Tests (Prompt 12) ─────────────────────────────


def test_build_s3_headers_and_presigned_url() -> None:
    headers = storage_mod.build_s3_headers(
        "PUT", "/media-bucket/folder/file.png", b"abc", "image/png"
    )
    assert headers["Authorization"].startswith("AWS4-HMAC-SHA256 Credential=")
    assert "SignedHeaders=host;x-amz-content-sha256;x-amz-date" in headers["Authorization"]
    assert headers["Content-Type"] == "image/png"

    presigned = storage_mod.build_presigned_media_url(
        "/assets/banner.jpg", expires_in_seconds=120, bucket="socionai-media", method="GET"
    )
    assert "/socionai-media/assets/banner.jpg?" in presigned
    assert "X-Amz-Algorithm=AWS4-HMAC-SHA256" in presigned
    assert "X-Amz-Expires=120" in presigned
    assert "X-Amz-Signature=" in presigned


@pytest.mark.asyncio
async def test_storage_health_bucket_put_get_head_and_range(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def ok_handler(
        method: str, url: str, content: bytes | None = None, headers: dict | None = None
    ):
        if url.endswith("/minio/health/live"):
            return httpx.Response(200, text="OK")
        if method == "HEAD" and url.count("/") == 3:
            return httpx.Response(404)
        if method == "PUT" and url.count("/") == 3:
            return httpx.Response(200)
        if method == "PUT":
            return httpx.Response(200)
        if method == "GET" and headers and "Range" in headers:
            return httpx.Response(206, content=b"chunk")
        if method == "GET":
            return httpx.Response(200, content=b"hello-s3")
        if method == "HEAD":
            return httpx.Response(
                200, headers={"content-length": "8", "content-type": "text/plain"}
            )
        return httpx.Response(404)

    monkeypatch.setattr(httpx, "AsyncClient", lambda timeout=5.0: _DummyAsyncClient(ok_handler))

    ok, msg = await storage_mod.check_storage_health()
    assert ok is True
    assert "responsive" in msg

    status_code, data = await storage_mod.put_and_get_object("test/doc.txt", b"hello-s3")
    assert status_code == 200
    assert data == b"hello-s3"

    exists, size, ctype = await storage_mod.head_object("test/doc.txt")
    assert exists is True
    assert size == 8
    assert ctype == "text/plain"

    r_status, r_bytes = await storage_mod.get_object_range("test/doc.txt", start_byte=0, end_byte=4)
    assert r_status == 206
    assert r_bytes == b"chunk"


@pytest.mark.asyncio
async def test_storage_error_and_missing_object_paths(monkeypatch: pytest.MonkeyPatch) -> None:
    def err_handler(method: str, url: str, **kwargs):
        if url.endswith("/minio/health/live"):
            raise httpx.ConnectError("connection refused")
        if method == "PUT" and url.count("/") > 3:
            return httpx.Response(500, content=b"internal error")
        return httpx.Response(404)

    monkeypatch.setattr(httpx, "AsyncClient", lambda timeout=5.0: _DummyAsyncClient(err_handler))
    ok, _ = await storage_mod.check_storage_health()
    assert ok is False

    monkeypatch.setattr(storage_mod, "ensure_bucket_exists", AsyncMock(return_value=True))
    code, err_body = await storage_mod.put_and_get_object("fail.bin", b"123")
    assert code == 500
    assert err_body == b"internal error"

    exists, size, ctype = await storage_mod.head_object("missing.bin")
    assert exists is False
    assert size == 0
    assert ctype is None


# ── Tenancy, Agency Delegation & Platform Permission Guards (Prompt 14/31) ──


@pytest.mark.asyncio
async def test_tenancy_token_extraction_user_resolution_and_errors() -> None:
    req_bearer = SimpleNamespace(headers={"Authorization": "Bearer tok_abc"}, cookies={})
    assert _extract_bearer_or_cookie_token(req_bearer) == "tok_abc"

    req_cookie = SimpleNamespace(headers={}, cookies={"access_token": "cookie_tok"})
    assert _extract_bearer_or_cookie_token(req_cookie) == "cookie_tok"

    req_bad = SimpleNamespace(headers={"Authorization": "Basic xyz"}, cookies={})
    assert _extract_bearer_or_cookie_token(req_bad) is None

    db = create_mock_db_session()
    with pytest.raises(BasePlatformException) as missing_exc:
        await get_current_user(SimpleNamespace(headers={}, cookies={}), db)
    assert missing_exc.value.status_code == 401

    bad_jwt_req = SimpleNamespace(headers={"Authorization": "Bearer not.a.jwt"}, cookies={})
    with pytest.raises(BasePlatformException) as bad_jwt_exc:
        await get_current_user(bad_jwt_req, db)
    assert bad_jwt_exc.value.code == "UNAUTHORIZED"

    user = create_mock_user()
    valid_token = create_access_token(str(user.id))
    user.is_active = False
    db.execute.return_value = create_mock_result(scalar=user)
    with pytest.raises(BasePlatformException) as inactive_exc:
        await get_current_user(
            SimpleNamespace(headers={"Authorization": f"Bearer {valid_token}"}, cookies={}),
            db,
        )
    assert inactive_exc.value.status_code == 401

    user.is_active = True
    db.execute.return_value = create_mock_result(scalar=user)
    resolved = await get_current_user(
        SimpleNamespace(headers={"Authorization": f"Bearer {valid_token}"}, cookies={}),
        db,
    )
    assert resolved.id == user.id


@pytest.mark.asyncio
async def test_tenant_context_direct_agency_delegation_and_cross_tenant_denials() -> None:
    user = create_mock_user()
    org = create_mock_organization()
    db = create_mock_db_session()
    req = SimpleNamespace(path_params={}, headers={}, cookies={})

    # Invalid header UUID rejected
    with pytest.raises(BasePlatformException) as bad_hdr:
        await get_current_tenant_context(req, user, db, x_organization_id="bad-uuid")
    assert bad_hdr.value.code == "INVALID_TENANT_HEADER"

    # Mismatch between path org and header rejected as cross-tenant
    other_id = uuid.uuid4()
    mismatch_req = SimpleNamespace(path_params={"organization_id": str(other_id)})
    with pytest.raises(BasePlatformException) as mismatch_exc:
        await get_current_tenant_context(mismatch_req, user, db, x_organization_id=str(org.id))
    assert mismatch_exc.value.code == "CROSS_TENANT_ACCESS_DENIED"

    # Agency delegate succeeds with restricted_business_ids & delegated_permissions
    agency_org_id = uuid.uuid4()
    biz_allowed = str(uuid.uuid4())
    assignment = AgencyEmployeeAssignment(
        id=uuid.uuid4(),
        relationship_id=uuid.uuid4(),
        agency_user_id=user.id,
        assigned_role="COLLABORATOR",
    )
    relationship = AgencyClientRelationship(
        id=assignment.relationship_id,
        agency_org_id=agency_org_id,
        client_org_id=org.id,
        status="ACTIVE",
        granted_permissions=["campaigns:manage"],
        restricted_business_ids=[biz_allowed],
    )
    db.execute.side_effect = [
        create_mock_result(scalar=org),
        create_mock_result(scalar=None),  # not direct member
        create_mock_result(first=(assignment, relationship)),
        create_mock_result(scalar=None),  # set_config
    ]
    ctx = await get_current_tenant_context(req, user, db, x_organization_id=str(org.id))
    assert ctx.is_agency_delegate is True
    assert ctx.has_permission("campaigns:manage") is True
    assert ctx.allows_business(uuid.UUID(biz_allowed)) is True
    assert ctx.allows_business(uuid.uuid4()) is False

    # Direct inactive/no-membership cross-tenant block
    db2 = create_mock_db_session()
    db2.execute.side_effect = [
        create_mock_result(scalar=org),
        create_mock_result(scalar=None),
        create_mock_result(first=None),
    ]
    with pytest.raises(BasePlatformException) as cross_exc:
        await get_current_tenant_context(req, user, db2, x_organization_id=str(org.id))
    assert cross_exc.value.code == "CROSS_TENANT_ACCESS_DENIED"

    # Direct membership succeeds and injects RLS context
    db3 = create_mock_db_session()
    mem = OrganizationMembership(
        id=uuid.uuid4(), organization_id=org.id, user_id=user.id, role="VIEWER", status="ACTIVE"
    )
    db3.execute.side_effect = [
        create_mock_result(scalar=org),
        create_mock_result(scalar=mem),
        create_mock_result(scalar=None),
    ]
    direct_ctx = await get_current_tenant_context(req, user, db3, x_organization_id=str(org.id))
    assert direct_ctx.role == "VIEWER"
    assert isinstance(direct_ctx, TenantContext)

    # RBAC & Platform admin dependency checks
    perm_guard = require_permission("campaigns:manage")
    with pytest.raises(BasePlatformException):
        await perm_guard(direct_ctx)

    non_admin = create_mock_user()
    non_admin.is_platform_admin = False
    with pytest.raises(BasePlatformException):
        await require_platform_admin(non_admin)

    auditor = create_mock_user()
    auditor.is_platform_admin = True
    auditor.platform_role = "SUPPORT_AGENT"
    with pytest.raises(BasePlatformException):
        await require_platform_permission("platform.releases:approve_prod")(auditor)


# ── Entitlements Grace Period, Overrides & Async Pagination Tests ────────────


@pytest.mark.asyncio
async def test_entitlements_grace_period_and_admin_overrides() -> None:
    now = datetime.now(timezone.utc)
    org_id = uuid.uuid4()
    plan_id = uuid.uuid4()

    sub_past_due = CustomerSubscription(
        id=uuid.uuid4(),
        organization_id=org_id,
        plan_id=plan_id,
        status=SubscriptionStatus.PAST_DUE.value,
        billing_cycle="MONTHLY",
        current_period_start=now - timedelta(days=5),
        current_period_end=now + timedelta(days=25),
    )
    db = create_mock_db_session()
    db.execute.return_value = create_mock_result(scalar=sub_past_due)
    denied = await check_entitlement(db, org_id, "campaigns.max")
    assert denied.is_allowed is False
    assert denied.code == "PAYMENT_PAST_DUE_RESTRICTION"

    # Admin DENY override blocks active subscription even with unlimited plan feature
    sub_active = CustomerSubscription(
        id=uuid.uuid4(),
        organization_id=org_id,
        plan_id=plan_id,
        status=SubscriptionStatus.ACTIVE.value,
        billing_cycle="MONTHLY",
        current_period_start=now - timedelta(days=5),
        current_period_end=now + timedelta(days=25),
    )
    deny_override = SubscriptionEntitlementOverride(
        id=uuid.uuid4(),
        subscription_id=sub_active.id,
        feature_key="campaigns.max",
        override_type="DENY",
        valid_from=now - timedelta(days=1),
        valid_until=now + timedelta(days=30),
    )
    db2 = create_mock_db_session()
    db2.execute.side_effect = [
        create_mock_result(scalar=sub_active),
        create_mock_result(scalar=deny_override),
    ]
    blocked = await check_entitlement(db2, org_id, "campaigns.max")
    assert blocked.is_allowed is False
    assert blocked.code == "FEATURE_ADMINISTRATIVELY_DISABLED"

    # Unlimited ALLOW override permits access
    allow_override = SubscriptionEntitlementOverride(
        id=uuid.uuid4(),
        subscription_id=sub_active.id,
        feature_key="campaigns.max",
        override_type="ALLOW",
        allowance_override=None,
        valid_from=now - timedelta(days=1),
    )
    db3 = create_mock_db_session()
    db3.execute.side_effect = [
        create_mock_result(scalar=sub_active),
        create_mock_result(scalar=allow_override),
    ]
    allowed = await check_entitlement(db3, org_id, "campaigns.max")
    assert allowed.is_allowed is True
    assert allowed.is_unlimited is True

    # Plan quota exhausted
    pf = PlanFeature(
        id=uuid.uuid4(),
        plan_id=plan_id,
        feature_key="campaigns.max",
        is_enabled=True,
        allowance=5,
        is_unlimited=False,
    )
    agg = UsageAggregate(
        id=uuid.uuid4(),
        subscription_id=sub_active.id,
        organization_id=org_id,
        feature_key="campaigns.max",
        billing_period_start=now - timedelta(days=1),
        billing_period_end=now + timedelta(days=29),
        units_consumed=4,
        units_reserved=1,
    )
    db4 = create_mock_db_session()
    db4.execute.side_effect = [
        create_mock_result(scalar=sub_active),
        create_mock_result(scalar=None),
        create_mock_result(scalar=pf),
        create_mock_result(scalar=agg),
    ]
    quota_res = await check_entitlement(db4, org_id, "campaigns.max", requested_units=1)
    assert quota_res.is_allowed is False
    assert quota_res.code == "QUOTA_EXHAUSTED"


@pytest.mark.asyncio
@pytest.mark.parametrize("page_size", [10, 20, 50, 100])
async def test_paginate_select_executes_async_count_and_meta(page_size: int) -> None:
    db = create_mock_db_session()
    rows = [{"id": i} for i in range(5)]
    db.execute.side_effect = [
        create_mock_result(scalar=125),
        create_mock_result(scalars=rows),
    ]
    params = ListQueryParams(page=2, page_size=page_size, sort_by="title:asc")
    items, meta = await paginate_select(
        db,
        select(_ITEM_TBL),
        params=params,
        allowed_sort_columns={
            "id": _ITEM_TBL.c.id,
            "title": _ITEM_TBL.c.title,
            "created_at": _ITEM_TBL.c.created_at,
        },
        filters_applied={"status": "ACTIVE"},
    )
    assert len(items) == 5
    assert meta.total_items == 125
    assert meta.page == 2
    assert meta.page_size == page_size
    assert meta.sort_by == "title"
    assert meta.sort_order == "asc"
    assert meta.has_previous is True
    assert meta.filters_applied == {"status": "ACTIVE"}
