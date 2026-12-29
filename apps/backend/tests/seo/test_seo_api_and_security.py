"""
Integration, RBAC, Migration RLS, GSC Adapter, Backlinks, Local SEO, SMO, AI FinOps,
Recommendation Deduplication, Automation & Export Tests for Prompt 36.
"""

from __future__ import annotations

import uuid
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

import httpx
import pytest
from httpx import ASGITransport, AsyncClient

from app.core.authorization import (
    Permission,
    PlatformAdminRole,
    PlatformPermission,
    platform_role_has_permission,
    role_has_permission,
)
from app.core.exceptions import ResourceNotFoundException
from app.main import app
from app.modules.ai_engine.ports import AiGenerationResponse
from app.modules.automation.actions import validate_action
from app.modules.integrations.gsc.adapter import GoogleSearchConsoleAdapter
from app.modules.seo import service_core, service_growth, tasks
from app.modules.seo.backlinks import (
    decrypt_provider_secret,
    encrypt_provider_secret,
    resolve_backlink_provider,
)
from app.modules.seo.models import (
    SeoAuditJob,
    SeoCompetitorDomain,
    SeoRecommendation,
    SeoSettings,
)
from app.modules.seo.schemas import (
    SeoAiOptimizeRequestDTO,
    SeoRecommendationUpdateDTO,
    SeoSocialOptimizationAnalyzeDTO,
)
from app.modules.tenancy.models import MemberRole
from tests.tenancy_helpers import (
    create_mock_db_session,
    create_mock_organization,
    create_mock_result,
    create_mock_user,
    fastapi_dependency_overrides,
)


def test_prompt36_rbac_and_platform_permissions() -> None:
    assert role_has_permission(MemberRole.OWNER.value, Permission.SEO_WEBSITES_MANAGE.value)
    assert role_has_permission(MemberRole.ADMIN.value, Permission.SEO_SETTINGS_MANAGE.value)
    assert role_has_permission(MemberRole.MEMBER.value, Permission.SEO_AUDITS_RUN.value)
    assert not role_has_permission(MemberRole.MEMBER.value, Permission.SEO_SETTINGS_MANAGE.value)
    assert not role_has_permission(MemberRole.VIEWER.value, Permission.SEO_AUDITS_RUN.value)
    assert role_has_permission(MemberRole.VIEWER.value, Permission.SEO_VIEW.value)
    assert platform_role_has_permission(
        PlatformAdminRole.SUPER_ADMIN.value, PlatformPermission.SEO_SETTINGS_MANAGE.value
    )
    assert platform_role_has_permission(
        PlatformAdminRole.OPS_ADMIN.value, PlatformPermission.SEO_SETTINGS_MANAGE.value
    )


def test_alembic_migration_0027_enforces_rls_on_all_seo_tables() -> None:
    mig = (
        Path(__file__).resolve().parents[2]
        / "alembic"
        / "versions"
        / "20261203_0027_enterprise_seo_smo_schema.py"
    )
    content = mig.read_text(encoding="utf-8")
    assert 'down_revision = "20261202_0026"' in content
    expected_tables = [
        "seo_settings",
        "seo_backlink_providers",
        "seo_projects",
        "seo_websites",
        "seo_website_locations",
        "seo_domains",
        "seo_domain_verifications",
        "seo_keyword_groups",
        "seo_keywords",
        "seo_keyword_observations",
        "seo_audit_schedules",
        "seo_audit_jobs",
        "seo_audit_execution_logs",
        "seo_audit_results",
        "seo_page_snapshots",
        "seo_issues",
        "seo_recommendations",
        "seo_recommendation_history",
        "seo_competitor_domains",
        "seo_competitor_snapshots",
        "seo_backlink_observations",
        "seo_social_optimization_reports",
        "seo_audit_logs",
    ]
    for tbl in expected_tables:
        assert tbl in content
    assert "ENABLE ROW LEVEL SECURITY" in content
    assert "FORCE ROW LEVEL SECURITY" in content
    assert "app.current_organization_id" in content
    assert "def downgrade()" in content


@pytest.mark.asyncio
async def test_google_search_console_adapter_sandbox_and_mock_http() -> None:
    adapter = GoogleSearchConsoleAdapter(sandbox_mode=True)
    token_bundle = await adapter.exchange_authorization_code(
        provider_key="google_search_console",
        token_url="https://oauth2.googleapis.com/token",
        code="mock_gsc_code",
        redirect_uri="http://localhost:3001/integrations/callback",
        client_id="cid",
        client_secret="csec",
    )
    assert token_bundle.access_token.startswith("mock_gsc_access_")
    refreshed = await adapter.refresh_token(
        provider_key="google_search_console",
        token_url="https://oauth2.googleapis.com/token",
        refresh_token=token_bundle.refresh_token or "mock_gsc_ref",
        client_id="cid",
        client_secret="csec",
    )
    assert refreshed.access_token.startswith("mock_gsc_access_ref_")
    sync_page = await adapter.fetch_sync_page(
        provider_key="google_search_console",
        access_token="mock_gsc",
        resource_type="search_analytics",
    )
    assert sync_page.items_processed > 0
    accounts = await adapter.discover_accounts(
        provider_key="google_search_console", access_token="mock_gsc"
    )
    assert len(accounts) >= 1
    perf = await adapter.query_search_analytics(
        access_token="mock_gsc",
        site_url="sc-domain:socionaigrowth.example.com",
        start_date="2026-11-01",
        end_date="2026-11-30",
        dimensions=["query"],
    )
    assert len(perf["rows"]) > 0
    inspect_res = await adapter.inspect_url(
        access_token="mock_gsc",
        site_url="sc-domain:socionaigrowth.example.com",
        inspection_url="https://socionaigrowth.example.com/",
    )
    assert inspect_res["inspectionResult"]["indexStatusResult"]["verdict"] == "PASS"

    # Non-sandbox transport test
    live_mock = GoogleSearchConsoleAdapter(
        sandbox_mode=False,
        transport=httpx.MockTransport(
            lambda req: httpx.Response(
                200,
                json={
                    "rows": [
                        {
                            "keys": ["socionai seo"],
                            "clicks": 15,
                            "impressions": 120,
                            "ctr": 0.125,
                            "position": 3.4,
                        }
                    ]
                },
            )
        ),
    )
    live_res = await live_mock.query_search_analytics(
        access_token="real_tok",
        site_url="https://example.com/",
        start_date="2026-11-01",
        end_date="2026-11-30",
        dimensions=["query"],
    )
    assert live_res["rows"][0]["clicks"] == 15


@pytest.mark.asyncio
async def test_backlink_provider_unconfigured_vs_sandbox_and_secret_encryption() -> None:
    org_id = uuid.uuid4()
    blob, ver, masked = encrypt_provider_secret(
        "super_secret_backlink_api_key_1234", organization_id=org_id
    )
    assert masked == "supe...1234"
    assert ver
    assert (
        decrypt_provider_secret(blob, organization_id=org_id)
        == "super_secret_backlink_api_key_1234"
    )

    unconfigured = resolve_backlink_provider("none")
    res_unconf = await unconfigured.fetch_backlinks(domain_name="example.com")
    assert res_unconf.available is False
    assert res_unconf.items == []

    sandbox_prov = resolve_backlink_provider("sandbox_backlinks")
    res_sbx = await sandbox_prov.fetch_backlinks(domain_name="example.com")
    assert res_sbx.available is True
    assert len(res_sbx.items) > 0


@pytest.mark.asyncio
async def test_seo_ai_optimization_uses_gateway_and_finops() -> None:
    user = create_mock_user(email="seo@example.com")
    org = create_mock_organization(name="SEO Org")
    biz_id = uuid.uuid4()
    db = create_mock_db_session()
    ctx = SimpleNamespace(
        user=user, organization=org, membership=None, role="OWNER", restricted_business_ids=None
    )

    db.execute = AsyncMock(
        side_effect=[
            create_mock_result(
                scalar=SeoSettings(organization_id=org.id, ai_optimization_enabled=True)
            ),
        ]
    )
    fake_brand = SimpleNamespace(
        business_name="SocionAI Demo",
        voice_preset="PROFESSIONAL",
        communication_style="Clear",
        target_audience="SMB Leaders",
    )
    fake_ai = AiGenerationResponse(
        provider_key="sandbox_deterministic",
        model_key="gemini-2.5-pro",
        text='{"title":"Optimized Title","meta_description":"Actionable description"}',
        structured_json={"title": "Optimized Title"},
        prompt_tokens=120,
        completion_tokens=80,
        total_tokens=200,
        is_sandbox=True,
    )
    with (
        patch("app.modules.seo.service_growth.get_business", AsyncMock()),
        patch("app.modules.seo.service_growth.authorize_business_access", AsyncMock()),
        patch("app.modules.seo.service_growth.seed_ai_catalog", AsyncMock()),
        patch(
            "app.modules.seo.service_growth.reserve_quota",
            AsyncMock(return_value=SimpleNamespace(id=uuid.uuid4())),
        ),
        patch("app.modules.seo.service_growth.confirm_usage", AsyncMock()),
        patch(
            "app.modules.seo.service_growth.assemble_brand_context",
            AsyncMock(return_value=fake_brand),
        ) as mock_brand_ctx,
        patch(
            "app.modules.seo.service_growth.execute_text_with_failover",
            AsyncMock(
                return_value=(
                    fake_ai,
                    [{"provider_key": "sandbox_deterministic", "status": "SUCCEEDED"}],
                )
            ),
        ),
    ):
        res = await service_growth.generate_seo_ai_optimization(
            db,
            ctx=ctx,  # type: ignore[arg-type]
            payload=SeoAiOptimizeRequestDTO(
                business_id=biz_id,
                content_type="SEO_BRIEF",
                keywords=["local seo"],
            ),
        )
    mock_brand_ctx.assert_awaited_once_with(
        db,
        tenant_context=ctx,
        business_id=biz_id,
        location_id=None,
    )
    assert res["requires_human_approval"] is True
    assert res["is_editable_draft"] is True
    assert res["tokens_used"] == 200


@pytest.mark.asyncio
async def test_recommendation_deduplication_and_status_lifecycle() -> None:
    org = create_mock_organization(name="Rec Org")
    user = create_mock_user(email="rec@example.com")
    db = create_mock_db_session()
    existing_rec = SeoRecommendation(
        id=uuid.uuid4(),
        organization_id=org.id,
        source="WEBSITE_AUDIT",
        affected_resource="https://example.com/",
        title="Missing H1",
        description="Old",
        priority="HIGH",
        evidence_json={},
        suggested_action="Add H1",
        status="OPEN",
        dedup_fingerprint="fp-1",
    )
    db.execute = AsyncMock(return_value=create_mock_result(scalar=existing_rec))
    updated = await service_core._upsert_recommendation(
        db,
        organization_id=org.id,
        website_id=None,
        business_id=None,
        source="WEBSITE_AUDIT",
        affected_resource="https://example.com/",
        title="Missing H1",
        description="Updated evidence",
        priority="HIGH",
        evidence={"count": 2},
        suggested_action="Add H1",
        dedup_fingerprint="fp-1",
    )
    assert updated.id == existing_rec.id
    assert updated.description == "Updated evidence"

    ctx = SimpleNamespace(
        user=user, organization=org, membership=None, role="OWNER", restricted_business_ids=None
    )
    db.execute = AsyncMock(return_value=create_mock_result(scalar=existing_rec))
    resolved = await service_core.update_recommendation(
        db,
        ctx=ctx,  # type: ignore[arg-type]
        recommendation_id=existing_rec.id,
        payload=SeoRecommendationUpdateDTO(status="RESOLVED", notes="Fixed H1"),
    )
    assert resolved.status == "RESOLVED"
    assert resolved.resolved_at is not None


def test_seo_automation_contracts_and_api_export_rbac() -> None:
    dto = validate_action("seo_trigger_audit", {"website_id": str(uuid.uuid4())})
    assert dto.website_id is not None

    with pytest.raises(ValueError):
        validate_action("seo_trigger_audit", {"website_id": str(uuid.uuid4()), "unknown": 1})


@pytest.mark.asyncio
async def test_seo_dashboard_and_export_endpoints_rbac_and_isolation() -> None:
    org = create_mock_organization(name="Endpoint Org")
    viewer = create_mock_user(email="viewer@example.com")

    # Viewer lacks seo:reports_export -> 403
    with fastapi_dependency_overrides(app, user=viewer, org=org, role="VIEWER"):
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            resp = await client.post("/api/v1/seo/reports/export?export_format=CSV")
            assert resp.status_code == 403

    owner = create_mock_user(email="owner@example.com")
    db = create_mock_db_session()
    with (
        fastapi_dependency_overrides(app, user=owner, org=org, role="OWNER", mock_db=db),
        patch(
            "app.modules.seo.service_growth.get_seo_dashboard",
            AsyncMock(
                return_value={
                    "period": {"start_date": "2026-11-03", "end_date": "2026-12-03"},
                    "kpis": {
                        "websites_monitored": 1,
                        "audits_completed": 1,
                        "avg_site_health_score": 88,
                        "critical_issues": 0,
                        "resolved_issues": 2,
                        "open_recommendations": 1,
                        "keywords_tracked": 4,
                        "search_impressions": None,
                        "search_clicks": None,
                        "search_ctr_pct": None,
                        "avg_search_position": None,
                        "search_availability_status": "NOT_CONNECTED",
                        "organic_sessions": None,
                        "organic_conversions": None,
                        "ga4_availability_status": "NOT_CONNECTED",
                        "social_profile_health_score": None,
                        "social_availability_status": "NOT_SYNCHRONIZED",
                    },
                    "score_disclaimer": "Heuristic score",
                }
            ),
        ),
        patch(
            "app.modules.seo.router.reports_service.list_report_templates",
            AsyncMock(return_value=[]),
        ),
    ):
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            dash_resp = await client.get("/api/v1/seo/dashboard")
            assert dash_resp.status_code == 200
            assert dash_resp.json()["data"]["kpis"]["search_availability_status"] == "NOT_CONNECTED"

            csv_resp = await client.post("/api/v1/seo/reports/export?export_format=CSV")
            assert csv_resp.status_code == 200
            assert b"Websites Monitored" in csv_resp.content


@pytest.mark.asyncio
async def test_local_seo_nap_consistency_and_review_reply_drafts() -> None:
    org = create_mock_organization(name="Local Org")
    user = create_mock_user(email="local@example.com")
    biz_id = uuid.uuid4()
    loc_id = uuid.uuid4()
    db = create_mock_db_session()
    ctx = SimpleNamespace(
        user=user, organization=org, membership=None, role="OWNER", restricted_business_ids=None
    )

    biz = SimpleNamespace(
        id=biz_id,
        name="SocionAI Dental",
        phone="+1-555-0100",
        website="https://socionaidental.example.com",
        category_id=uuid.uuid4(),
        short_description="Dental clinic",
        long_description="Comprehensive family care.",
    )
    loc = SimpleNamespace(
        id=loc_id,
        name="SocionAI Dental Downtown",
        address_line1="100 Main St",
        city="Austin",
        country="US",
        phone="+1-555-0100",
        website="https://socionaidental.example.com",
        is_primary=True,
    )
    gbp_mapping = SimpleNamespace(location_id=loc_id)
    gbp_loc = SimpleNamespace(
        title="SocionAI Dental Old Name",
        primary_phone="+1-555-9999",
        website_uri="https://socionaidental.example.com",
        address_payload={"locality": "Austin"},
        regular_hours_payload={},
        profile_description="",
        is_verified=True,
    )
    review = SimpleNamespace(
        id=uuid.uuid4(),
        reviewer_display_name="Alex",
        star_rating="TWO",
        comment="Long wait time.",
        reply_status="PENDING",
    )

    db.execute = AsyncMock(
        side_effect=[
            create_mock_result(scalars=[loc]),
            create_mock_result(all_items=[(gbp_mapping, gbp_loc)]),
            create_mock_result(scalar=None),  # _upsert_recommendation lookup
            create_mock_result(scalars=[review]),
        ]
    )
    with (
        patch("app.modules.seo.service_growth.get_business", AsyncMock(return_value=biz)),
        patch("app.modules.seo.service_growth.authorize_business_access", AsyncMock()),
    ):
        report = await service_growth.analyze_local_seo(db, ctx=ctx, business_id=biz_id)  # type: ignore[arg-type]

    assert report["locations_count"] == 1
    assert report["inconsistencies_total"] >= 2
    assert report["location_scorecards"][0]["consistency_status"] == "NEEDS_REVIEW"
    assert report["recent_reviews"][0]["requires_human_approval"] is True
    assert "SocionAI Dental" in report["recent_reviews"][0]["suggested_reply_draft"]


@pytest.mark.asyncio
async def test_competitor_public_snapshot_uses_public_html_only() -> None:
    org = create_mock_organization(name="Comp Org")
    user = create_mock_user(email="comp@example.com")
    biz_id = uuid.uuid4()
    comp_id = uuid.uuid4()
    db = create_mock_db_session()
    ctx = SimpleNamespace(
        user=user, organization=org, membership=None, role="OWNER", restricted_business_ids=None
    )
    comp = SeoCompetitorDomain(
        id=comp_id,
        organization_id=org.id,
        business_id=biz_id,
        competitor_name="Rival Co",
        competitor_domain="rival.example.com",
        competitor_url="https://rival.example.com/",
    )
    db.execute = AsyncMock(return_value=create_mock_result(scalar=comp))
    transport = httpx.MockTransport(
        lambda req: httpx.Response(
            200,
            text=(
                "<html><head><title>Rival Services</title>"
                '<meta name="description" content="Competitive public copy." />'
                '<meta name="viewport" content="width=device-width, initial-scale=1" /></head>'
                "<body><h1>Rival Co</h1><h2>Features</h2></body></html>"
            ),
            headers={"content-type": "text/html"},
        )
    )
    with (
        patch("app.modules.seo.service_growth.authorize_business_access", AsyncMock()),
        patch(
            "app.modules.seo.service_growth.validate_external_url",
            AsyncMock(return_value="https://rival.example.com/"),
        ),
    ):
        snap = await service_growth.analyze_competitor_public_snapshot(
            db,
            ctx=ctx,
            competitor_id=comp_id,
            transport=transport,  # type: ignore[arg-type]
        )

    assert snap.page_title == "Rival Services"
    assert snap.heuristic_score > 0
    assert comp.latest_health_score == snap.heuristic_score
    assert comp.latest_snapshot_json["data_source"] == "PUBLIC_HTTP_METADATA"


@pytest.mark.asyncio
async def test_smo_analysis_evaluates_real_platform_capabilities() -> None:
    org = create_mock_organization(name="SMO Org")
    user = create_mock_user(email="smo@example.com")
    biz_id = uuid.uuid4()
    db = create_mock_db_session()
    ctx = SimpleNamespace(
        user=user, organization=org, membership=None, role="OWNER", restricted_business_ids=None
    )
    biz = SimpleNamespace(id=biz_id, name="SocionAI Brand", short_description="Enterprise SaaS")
    fb_page = SimpleNamespace(
        page_id="fb-123",
        page_name="SocionAI Official",
        about="Growth platform",
        website="https://socionai.example.com",
        profile_image_url="https://cdn.example.com/logo.png",
    )
    db.execute = AsyncMock(
        side_effect=[
            create_mock_result(scalar=4),  # ContentSchedule count
            create_mock_result(scalars=[fb_page]),  # MetaFacebookPage rows
            create_mock_result(scalars=[]),  # XAccount rows
        ]
    )
    with (
        patch("app.modules.seo.service_growth.get_business", AsyncMock(return_value=biz)),
        patch("app.modules.seo.service_growth.authorize_business_access", AsyncMock()),
    ):
        reports = await service_growth.run_smo_analysis(
            db,
            ctx=ctx,  # type: ignore[arg-type]
            payload=SeoSocialOptimizationAnalyzeDTO(
                business_id=biz_id,
                platforms=["facebook", "x"],
                sample_caption="Launching our new Q4 playbook!",
            ),
        )

    assert len(reports) == 2
    fb_rep = next(r for r in reports if r.platform == "facebook")
    x_rep = next(r for r in reports if r.platform == "x")
    assert fb_rep.account_ref == "fb-123"
    assert fb_rep.profile_completeness_score == 100
    assert x_rep.account_ref == "unconnected"
    assert x_rep.profile_completeness_score == 0
    assert "Connect your x business account" in x_rep.bio_recommendations_json[0]


@pytest.mark.asyncio
async def test_seo_website_cross_tenant_isolation_and_async_task_job_reuse() -> None:
    org_a = create_mock_organization(name="Org A")
    user_a = create_mock_user(email="a@example.com")
    ctx_a = SimpleNamespace(
        user=user_a, organization=org_a, membership=None, role="OWNER", restricted_business_ids=None
    )
    db = create_mock_db_session()
    db.execute = AsyncMock(return_value=create_mock_result(scalar=None))
    with pytest.raises(ResourceNotFoundException):
        await service_core.get_seo_website(db, ctx=ctx_a, website_id=uuid.uuid4())  # type: ignore[arg-type]

    job_id = uuid.uuid4()
    site_id = uuid.uuid4()
    queued_job = SeoAuditJob(
        id=job_id,
        organization_id=org_a.id,
        website_id=site_id,
        trigger_type="MANUAL",
        status="QUEUED",
        seed_url="https://www.socionaigrowth.example.com/",
        max_pages=20,
        max_depth=2,
        respect_robots_txt=True,
    )
    task_db = create_mock_db_session()
    task_db.execute = AsyncMock(
        side_effect=[
            create_mock_result(scalar=queued_job),
            create_mock_result(scalar=org_a),
        ]
    )

    class _SessionCtx:
        async def __aenter__(self):
            return task_db

        async def __aexit__(self, *args):
            return False

    fake_execute = AsyncMock(return_value=SimpleNamespace(id=job_id, status="COMPLETED"))
    with (
        patch("app.modules.seo.tasks._worker_session", return_value=_SessionCtx()),
        patch("app.modules.seo.tasks.bind_organization_context", AsyncMock()),
        patch("app.modules.seo.tasks.execute_website_audit", fake_execute),
    ):
        res = await tasks._run_audit_job_async(str(org_a.id), str(job_id))

    assert res["status"] == "COMPLETED"
    assert res["job_id"] == str(job_id)
    assert fake_execute.await_args is not None
    assert fake_execute.await_args.kwargs["existing_job_id"] == job_id


@pytest.mark.asyncio
async def test_seo_scheduled_sweep_uses_task_scoped_session_safely() -> None:
    session_db = create_mock_db_session()
    session_db.execute = AsyncMock(return_value=create_mock_result(scalars=[]))

    class _SweepCtx:
        async def __aenter__(self):
            return session_db

        async def __aexit__(self, *args):
            return False

    calls = 0

    def _factory():
        nonlocal calls
        calls += 1
        return _SweepCtx()

    with patch("app.modules.seo.tasks._worker_session", side_effect=_factory):
        res1 = await tasks._run_scheduled_audits_sweep_async()
        res2 = await tasks._run_scheduled_audits_sweep_async()

    assert res1 == {"dispatched": 0}
    assert res2 == {"dispatched": 0}
    assert calls == 2


@pytest.mark.asyncio
async def test_seo_dashboard_executes_date_window_and_gsc_provider_join() -> None:
    """Exercise get_seo_dashboard directly (no mocking of resolve_date_window or _find_gsc_connection)."""
    org_id = uuid.uuid4()
    ctx = SimpleNamespace(
        organization=SimpleNamespace(id=org_id),
        is_agency_delegate=False,
        restricted_business_ids=[],
    )
    db = create_mock_db_session()
    db.execute = AsyncMock(
        side_effect=[
            create_mock_result(scalars=[]),  # websites
            create_mock_result(scalar=0),  # audits_completed
            create_mock_result(scalar=0),  # critical_issues
            create_mock_result(scalar=0),  # resolved_recs
            create_mock_result(scalar=0),  # open_recs
            create_mock_result(scalars=[]),  # keywords
            create_mock_result(scalar=None),  # _find_gsc_connection
            create_mock_result(scalars=[]),  # ga4_maps
            create_mock_result(scalars=[]),  # ga4_records
            create_mock_result(scalars=[]),  # smo_rows
        ]
    )

    payload = await service_growth.get_seo_dashboard(db, ctx=ctx, preset="last_30d")  # type: ignore[arg-type]

    assert payload["period"]["preset"] == "last_30d"
    assert payload["kpis"]["websites_monitored"] == 0
    assert payload["kpis"]["search_availability_status"] == "NOT_CONNECTED"
    assert payload["kpis"]["ga4_availability_status"] == "NOT_CONNECTED"
    assert payload["kpis"]["social_availability_status"] == "NOT_SYNCHRONIZED"

    # Non-delegate empty restricted_business_ids must NOT emit an empty IN() filter.
    site_sql = str(db.execute.await_args_list[0].args[0])
    assert "business_id IN" not in site_sql

    # Verify the GSC connection lookup SQL joins integration_providers cleanly.
    gsc_stmt = db.execute.await_args_list[6].args[0]
    compiled_sql = str(gsc_stmt)
    assert "integration_providers" in compiled_sql
    assert "integration_connections" in compiled_sql
