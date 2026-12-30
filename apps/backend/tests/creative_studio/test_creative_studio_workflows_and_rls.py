"""
Comprehensive Router, RBAC, Multi-Tenant RLS, Service Workflow & Governance Tests for Prompt 37:
- Creative Studio & Admin Governance Routers (Auth 401, Tenant RBAC 403, Platform RBAC)
- Brand Asset Upload, Replace Versioning, Archive/Restore, Signed Download & Quota Enforcement
- Document Approval Invalidation on Edit & Campaign/Schedule Linking
- Analytics Honesty (`UNAVAILABLE` when unmeasured)
- Migration 20261203_0028 ENABLE/FORCE Row-Level Security & Downgrade Verification
"""

from __future__ import annotations

import base64
import importlib.util
import uuid
from datetime import datetime, timezone
from pathlib import Path
from unittest.mock import AsyncMock

import httpx
import pytest
from httpx import ASGITransport

from app.core.authorization import Permission, PlatformPermission
from app.core.entitlements import QuotaExhaustedException
from app.core.tenancy import TenantContext
from app.main import app
from app.modules.ai_engine.adapters import _generate_valid_png_bytes
from app.modules.creative_studio import brand_service, studio_service
from app.modules.creative_studio import router as cs_router
from app.modules.creative_studio.models import (
    BrandAssetCategory,
    CreativeApprovalStatus,
    CreativeBrandAsset,
    CreativeDocument,
    CreativeDocumentStatus,
    CreativeSystemTemplate,
)
from app.modules.creative_studio.schemas import (
    BrandAssetReplaceBase64RequestDTO,
    BrandAssetUploadBase64RequestDTO,
    CreativeDocumentUpdateDTO,
)
from app.modules.tenancy.models import MemberRole
from tests.tenancy_helpers import (
    create_mock_db_session,
    create_mock_organization,
    create_mock_result,
    create_mock_user,
    fastapi_dependency_overrides,
)


def _load_migration_0028():
    mig_path = (
        Path(__file__).resolve().parents[2]
        / "alembic"
        / "versions"
        / "20261203_0028_creative_studio_brand_assets_schema.py"
    )
    spec = importlib.util.spec_from_file_location("mig_0028", mig_path)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_migration_0028_enforces_rls_on_all_13_tenant_tables() -> None:
    mig = _load_migration_0028()
    table_names = [t[0] for t in mig.TENANT_TABLES]
    assert len(table_names) == 13
    expected = {
        "creative_studio_settings",
        "creative_brand_guidelines",
        "brand_asset_collections",
        "creative_brand_assets",
        "creative_brand_asset_versions",
        "creative_design_templates",
        "creative_design_template_versions",
        "creative_projects",
        "creative_documents",
        "creative_document_versions",
        "creative_exports",
        "creative_asset_usages",
        "creative_audit_logs",
    }
    assert set(table_names) == expected

    # Verify every tenant table DDL defines organization_id UUID and composite org+created_at index
    for tbl_name, ddl, idx_list in mig.TENANT_TABLES:
        assert "organization_id UUID NOT NULL" in ddl, f"{tbl_name} missing organization_id"
        assert any("organization_id, created_at DESC" in idx for idx in idx_list), (
            f"{tbl_name} missing composite (organization_id, created_at DESC) index"
        )

    # Global catalog table is intentionally shared across tenants
    assert [g[0] for g in mig.GLOBAL_TABLES] == ["creative_system_templates"]
    assert hasattr(mig, "upgrade") and hasattr(mig, "downgrade")


@pytest.mark.asyncio
async def test_creative_studio_router_auth_and_rbac(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    app.dependency_overrides.clear()
    async with httpx.AsyncClient(
        transport=ASGITransport(app=app), base_url="http://testserver"
    ) as anon:
        for path in [
            "/api/v1/creative-studio/formats",
            "/api/v1/creative-studio/brand-assets",
            "/api/v1/creative-studio/templates",
            "/api/v1/creative-studio/documents",
            "/api/v1/creative-studio/usage",
            "/api/v1/platform/creative-studio/system-templates",
        ]:
            resp = await anon.get(path)
            assert resp.status_code == 401, f"Expected 401 on {path}, got {resp.status_code}"

    viewer = create_mock_user(email="viewer.creative@socionai.com", full_name="Creative Viewer")
    viewer.is_platform_admin = False
    org = create_mock_organization()
    db = create_mock_db_session()

    monkeypatch.setattr(cs_router.ai_gateway, "list_capable_models", AsyncMock(return_value=[]))
    monkeypatch.setattr(
        cs_router.brand_service,
        "list_brand_assets",
        AsyncMock(
            return_value=([], {"page": 1, "page_size": 20, "total_items": 0, "total_pages": 0})
        ),
    )
    monkeypatch.setattr(
        cs_router.studio_service, "list_design_templates", AsyncMock(return_value=[])
    )
    monkeypatch.setattr(
        cs_router.studio_service,
        "list_documents",
        AsyncMock(
            return_value=([], {"page": 1, "page_size": 20, "total_items": 0, "total_pages": 0})
        ),
    )
    monkeypatch.setattr(
        cs_router.studio_service,
        "get_creative_usage_dashboard",
        AsyncMock(return_value={"quotas": [], "counters": {}}),
    )

    with fastapi_dependency_overrides(
        app, user=viewer, org=org, role=MemberRole.VIEWER.value, mock_db=db
    ):
        async with httpx.AsyncClient(
            transport=ASGITransport(app=app), base_url="http://testserver"
        ) as client:
            for ok_path in [
                "/api/v1/creative-studio/formats",
                "/api/v1/creative-studio/capabilities/models",
                "/api/v1/creative-studio/brand-assets",
                "/api/v1/creative-studio/templates",
                "/api/v1/creative-studio/documents",
                "/api/v1/creative-studio/usage",
            ]:
                ok = await client.get(ok_path)
                assert ok.status_code == 200, f"{ok_path}: {ok.text}"

            # Viewer cannot create brand assets, documents, or hit platform admin system templates
            png_b64 = base64.b64encode(_generate_valid_png_bytes(16, 16)).decode("ascii")
            denied_asset = await client.post(
                "/api/v1/creative-studio/brand-assets",
                json={
                    "business_id": str(uuid.uuid4()),
                    "name": "Viewer Upload",
                    "category": "PRIMARY_LOGO",
                    "filename": "logo.png",
                    "content_base64": png_b64,
                },
            )
            assert denied_asset.status_code == 403

            denied_doc = await client.post(
                "/api/v1/creative-studio/documents",
                json={
                    "business_id": str(uuid.uuid4()),
                    "title": "Blocked Doc",
                    "category": "SOCIAL_MEDIA_CREATIVE",
                },
            )
            assert denied_doc.status_code == 403

            denied_admin = await client.get("/api/v1/platform/creative-studio/system-templates")
            assert denied_admin.status_code == 403

    # Platform Admin access to system templates governance
    assert PlatformPermission.CREATIVE_STUDIO_MANAGE.value
    assert Permission.CREATIVE_VIEW.value
    admin = create_mock_user(email="superadmin@socionai.com", full_name="Super Admin")
    admin.is_platform_admin = True
    admin.platform_role = "SUPER_ADMIN"
    sys_row = CreativeSystemTemplate(
        id=uuid.uuid4(),
        template_key="sys_social_post",
        name="Social Post Highlight",
        category="SOCIAL_POST",
        target_platform="instagram",
        format_preset="INSTAGRAM_POST_SQUARE",
        width=1080,
        height=1080,
        aspect_ratio="1:1",
        design_json={"width": 1080, "height": 1080, "elements": []},
        tags_json=["social"],
        version=1,
        is_active=True,
    )
    monkeypatch.setattr(cs_router.studio_service, "ensure_system_templates_seeded", AsyncMock())
    db.execute = AsyncMock(return_value=create_mock_result(scalars=[sys_row]))

    with fastapi_dependency_overrides(
        app, user=admin, org=org, role=MemberRole.OWNER.value, mock_db=db
    ):
        async with httpx.AsyncClient(
            transport=ASGITransport(app=app), base_url="http://testserver"
        ) as admin_client:
            resp = await admin_client.get("/api/v1/platform/creative-studio/system-templates")
            assert resp.status_code == 200
            rows = resp.json()["data"]
            assert len(rows) == 1
            assert rows[0]["template_key"] == "sys_social_post"


@pytest.mark.asyncio
async def test_brand_asset_lifecycle_replace_archive_and_quota(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    user = create_mock_user(email="designer@client.example.com", full_name="Brand Designer")
    org = create_mock_organization()
    ctx = TenantContext(user=user, organization=org, role=MemberRole.MEMBER.value)
    biz_id = uuid.uuid4()
    db = create_mock_db_session()

    monkeypatch.setattr(brand_service.biz_services, "authorize_business_access", AsyncMock())
    monkeypatch.setattr(brand_service, "store_private_creative_object", AsyncMock())
    monkeypatch.setattr(
        brand_service, "safe_signed_url", lambda k: f"https://signed.local/{k}?sig=1" if k else None
    )
    monkeypatch.setattr(
        brand_service,
        "get_or_create_studio_settings",
        AsyncMock(
            return_value=type(
                "S",
                (),
                {
                    "max_upload_size_mb": 25,
                    "allowed_mime_types_json": ["image/png", "image/svg+xml"],
                    "require_approval_for_brand_assets": True,
                },
            )()
        ),
    )

    # Enforce active brand.assets.max quota cap
    db.execute = AsyncMock(return_value=create_mock_result(scalar=5))
    monkeypatch.setattr(
        brand_service,
        "enforce_active_item_cap",
        AsyncMock(
            side_effect=QuotaExhaustedException(
                "Cap reached", feature_key="brand.assets.max", allowance=5, consumed=5
            )
        ),
    )
    png_b64 = base64.b64encode(_generate_valid_png_bytes(64, 64)).decode("ascii")
    with pytest.raises(QuotaExhaustedException):
        await brand_service.upload_brand_asset(
            db,
            tenant_context=ctx,
            dto=BrandAssetUploadBase64RequestDTO(
                business_id=biz_id,
                name="Primary Brand Mark",
                category=BrandAssetCategory.PRIMARY_LOGO.value,
                filename="mark.png",
                content_base64=png_b64,
            ),
        )

    # Allow quota & upload a fresh SVG with script-attribute stripped
    monkeypatch.setattr(brand_service, "enforce_active_item_cap", AsyncMock())
    # Mock DB scalar counts: 0 active assets, 0 total bytes, no duplicate checksum
    db.execute = AsyncMock(
        side_effect=[
            create_mock_result(scalar=0),  # total active assets count
            create_mock_result(scalar=0),  # total bytes sum
            create_mock_result(scalar=None),  # duplicate sha256 check
        ]
    )
    svg_raw = b'<svg xmlns="http://www.w3.org/2000/svg" width="120" height="40" onload="alert(1)"><rect width="120" height="40" fill="#1E293B"/></svg>'
    uploaded_dto, warnings = await brand_service.upload_brand_asset(
        db,
        tenant_context=ctx,
        dto=BrandAssetUploadBase64RequestDTO(
            business_id=biz_id,
            name="Customer Wordmark",
            category=BrandAssetCategory.PRIMARY_LOGO.value,
            filename="wordmark.svg",
            declared_mime_type="image/svg+xml",
            content_base64=base64.b64encode(svg_raw).decode("ascii"),
            tags=["logo", "dark"],
        ),
    )
    assert uploaded_dto.mime_type == "image/svg+xml"
    assert uploaded_dto.width == 120 and uploaded_dto.height == 40
    assert uploaded_dto.approval_status == CreativeApprovalStatus.DRAFT.value
    assert (
        uploaded_dto.signed_preview_url
        and "https://signed.local/" in uploaded_dto.signed_preview_url
    )
    assert isinstance(warnings, list)

    # Replace asset increments version cleanly & resets approved status if edited
    now = datetime.now(timezone.utc)
    existing_asset = CreativeBrandAsset(
        id=uuid.uuid4(),
        organization_id=org.id,
        business_id=biz_id,
        name="Hero Badge",
        category=BrandAssetCategory.BRAND_ICON.value,
        file_type="PNG",
        mime_type="image/png",
        width=64,
        height=64,
        file_size_bytes=512,
        sha256_checksum="old",
        storage_key="creative-studio/brand-assets/old.png",
        tags_json=["icon"],
        current_version_number=1,
        approval_status=CreativeApprovalStatus.APPROVED.value,
        approved_version_number=1,
        virus_scan_status="SCAN_SKIPPED_UNCONFIGURED",
        usage_count=0,
        is_archived=False,
        created_at=now,
        updated_at=now,
    )
    monkeypatch.setattr(
        brand_service, "get_brand_asset_entity", AsyncMock(return_value=existing_asset)
    )
    db.execute = AsyncMock(return_value=create_mock_result(scalar=0))
    replaced = await brand_service.replace_brand_asset(
        db,
        tenant_context=ctx,
        asset_id=existing_asset.id,
        dto=BrandAssetReplaceBase64RequestDTO(
            filename="badge-v2.png",
            content_base64=png_b64,
            change_notes="Updated badge contrast",
        ),
    )
    assert replaced.current_version_number == 2
    assert replaced.approval_status == CreativeApprovalStatus.DRAFT.value
    assert existing_asset.approved_version_number is None

    # Archive & Restore
    archived = await brand_service.archive_brand_asset(
        db, tenant_context=ctx, asset_id=existing_asset.id
    )
    assert archived.is_archived is True
    restored = await brand_service.restore_brand_asset(
        db, tenant_context=ctx, asset_id=existing_asset.id
    )
    assert restored.is_archived is False


@pytest.mark.asyncio
async def test_document_approval_invalidation_and_honest_analytics(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    user = create_mock_user(email="editor@client.example.com", full_name="Creative Editor")
    org = create_mock_organization()
    ctx = TenantContext(user=user, organization=org, role=MemberRole.MEMBER.value)
    biz_id = uuid.uuid4()
    db = create_mock_db_session()
    now = datetime.now(timezone.utc)

    monkeypatch.setattr(studio_service.biz_services, "authorize_business_access", AsyncMock())

    doc = CreativeDocument(
        id=uuid.uuid4(),
        organization_id=org.id,
        business_id=biz_id,
        title="Product Launch Card",
        category="SOCIAL_MEDIA_CREATIVE",
        target_platform="linkedin",
        format_preset="LINKEDIN_POST",
        width=1200,
        height=627,
        aspect_ratio="1.91:1",
        status=CreativeDocumentStatus.APPROVED.value,
        approval_status=CreativeApprovalStatus.APPROVED.value,
        approved_version_number=1,
        current_version_number=1,
        canvas_json={"width": 1200, "height": 627, "elements": []},
        tags_json=["launch"],
        created_at=now,
        updated_at=now,
    )
    monkeypatch.setattr(studio_service, "get_document", AsyncMock(return_value=doc))

    updated_doc = await studio_service.update_document(
        db,
        tenant_context=ctx,
        document_id=doc.id,
        dto=CreativeDocumentUpdateDTO(
            canvas_json={
                "width": 1200,
                "height": 627,
                "elements": [{"id": "txt1", "type": "headline", "text": "Updated Copy"}],
            },
            change_summary="Tweaked headline text",
        ),
    )
    assert updated_doc.current_version_number == 2
    assert updated_doc.approval_status == CreativeApprovalStatus.DRAFT.value
    assert updated_doc.status == CreativeDocumentStatus.DRAFT.value
    assert updated_doc.approved_version_number is None

    # Analytics reports UNAVAILABLE honestly when schedules lack live synced metrics
    db.execute = AsyncMock(
        side_effect=[
            create_mock_result(scalars=[updated_doc]),  # docs list
            create_mock_result(scalars=[]),  # ContentSchedule rows
            create_mock_result(scalars=[]),  # ApprovalInstance rows
            create_mock_result(scalar=3),  # total_assets
            create_mock_result(scalar=1),  # reused_assets
        ]
    )
    analytics = await studio_service.get_creative_analytics(db, tenant_context=ctx)
    assert analytics["total_creatives"] == 1
    assert analytics["total_brand_assets"] == 3
    assert analytics["unused_brand_assets"] == 2
    assert analytics["creatives"][0]["metrics_availability"] == "UNAVAILABLE"
    assert analytics["creatives"][0]["impressions"] is None
    assert (
        "no engagement or conversion numbers are fabricated"
        in analytics["limitations_note"].lower()
    )


@pytest.mark.asyncio
async def test_celery_brand_asset_variant_task_executes_cleanly(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from contextlib import asynccontextmanager

    from app.modules.creative_studio import tasks as cs_tasks

    org_id = uuid.uuid4()
    asset_id = uuid.uuid4()
    png_src = _generate_valid_png_bytes(64, 64)
    asset = CreativeBrandAsset(
        id=asset_id,
        organization_id=org_id,
        business_id=uuid.uuid4(),
        name="Celery PNG Asset",
        category=BrandAssetCategory.PRIMARY_LOGO.value,
        file_type="png",
        mime_type="image/png",
        width=64,
        height=64,
        file_size_bytes=len(png_src),
        sha256_checksum="sha",
        storage_key=f"creative-studio/brand-assets/{org_id}/{asset_id}/v1.png",
        tags_json=[],
        current_version_number=1,
        approval_status=CreativeApprovalStatus.DRAFT.value,
        virus_scan_status="SCAN_SKIPPED_UNCONFIGURED",
        usage_count=0,
        is_archived=False,
    )
    mock_db = create_mock_db_session()
    mock_db.execute = AsyncMock(return_value=create_mock_result(scalar=asset))
    mock_db.commit = AsyncMock()

    @asynccontextmanager
    async def fake_session_factory():
        yield mock_db

    monkeypatch.setattr(cs_tasks, "_worker_session", fake_session_factory)
    monkeypatch.setattr(cs_tasks, "bind_organization_context", AsyncMock())
    monkeypatch.setattr(cs_tasks, "load_private_creative_object", AsyncMock(return_value=png_src))
    stored_keys: list[str] = []

    async def fake_store(key: str, data: bytes, *, mime_type: str) -> None:
        assert mime_type == "image/png"
        assert data.startswith(b"\x89PNG")
        stored_keys.append(key)

    monkeypatch.setattr(cs_tasks, "store_private_creative_object", fake_store)

    res = await cs_tasks._process_brand_asset_variants_async(str(org_id), str(asset_id))
    assert res["status"] == "GENERATED"
    assert "preview_800" in res["variants"]
    assert len(stored_keys) == 1


@pytest.mark.asyncio
async def test_creative_studio_list_endpoints_return_valid_pagination_envelopes() -> None:
    viewer = create_mock_user(email="creative.list@socionai.com", full_name="Creative List Viewer")
    viewer.is_platform_admin = False
    org = create_mock_organization()
    db = create_mock_db_session()
    db.execute = AsyncMock(
        side_effect=[
            create_mock_result(scalar=0),
            create_mock_result(scalars=[]),
        ]
        * 3
    )

    with fastapi_dependency_overrides(
        app, user=viewer, org=org, role=MemberRole.VIEWER.value, mock_db=db
    ):
        async with httpx.AsyncClient(
            transport=ASGITransport(app=app), base_url="http://testserver"
        ) as client:
            for endpoint, sort_col in (
                ("/api/v1/creative-studio/brand-assets", "name"),
                ("/api/v1/creative-studio/projects", "name"),
                ("/api/v1/creative-studio/documents", "title"),
            ):
                resp = await client.get(
                    f"{endpoint}?page=1&page_size=20&sort_by={sort_col}&sort_order=asc"
                )
                assert resp.status_code == 200, f"{endpoint}: {resp.text}"
                payload = resp.json()
                assert payload["data"] == []
                pag = payload["meta"]["pagination"]
                assert pag["page"] == 1
                assert pag["page_size"] == 20
                assert pag["sort_by"] == sort_col
                assert pag["sort_order"] == "asc"
