"""
Backend E2E Suite 1: Live Infrastructure (Postgres, Redis, Silo S3) & Celery Worker Execution.
"""

from __future__ import annotations

import os
import time
import uuid

import pytest
from sqlalchemy import text
from sqlalchemy.ext.asyncio import create_async_engine
from sqlalchemy.pool import NullPool

from app.core.config import get_settings
from app.core.storage import put_and_get_object
from tests.e2e.conftest import EvidenceRecorder, TrackedClient


def test_live_health_and_storage_probes(
    api_client: TrackedClient,
    evidence: EvidenceRecorder,
) -> None:
    """Validates liveness, DB+Redis readiness, and Silo S3 object storage endpoints."""
    live = api_client.request(
        "GET",
        "/api/v1/health/live",
        test_name="test_live_health_and_storage_probes",
        summary="Verify FastAPI process liveness",
    )
    assert live.status_code == 200
    assert live.json()["status"] == "live"

    ready = api_client.request(
        "GET",
        "/api/v1/health/ready",
        test_name="test_live_health_and_storage_probes",
        summary="Verify PostgreSQL 16 + Redis 7.2 readiness",
    )
    assert ready.status_code == 200
    ready_json = ready.json()
    assert ready_json["status"] == "ready"
    assert ready_json["dependencies"]["database"]["healthy"] is True
    assert ready_json["dependencies"]["redis"]["healthy"] is True
    evidence.record_infra(
        "PostgreSQL 16 + Redis 7.2",
        "PASSED",
        (
            f"database={ready_json['dependencies']['database']['status']}, "
            f"redis={ready_json['dependencies']['redis']['status']}"
        ),
    )

    storage = api_client.request(
        "GET",
        "/api/v1/health/storage",
        test_name="test_live_health_and_storage_probes",
        summary="Verify Silo/MinIO S3 health probe",
    )
    assert storage.status_code == 200
    assert storage.json()["healthy"] is True
    evidence.record_infra("Silo / MinIO S3 Health", "PASSED", storage.json()["details"])


@pytest.mark.asyncio
async def test_silo_s3_put_and_get_roundtrip(
    evidence: EvidenceRecorder,
    run_id: str,
) -> None:
    """Uploads and retrieves a real payload via AWS SigV4 against local Silo/MinIO S3."""
    if os.environ.get("S3_ENDPOINT_URL") is None:
        os.environ["S3_ENDPOINT_URL"] = "http://localhost:9000"
    payload = f"socionai-e2e-s3-roundtrip-{run_id}".encode("utf-8")
    key = f"e2e/roundtrip-{run_id}.txt"
    status_code, body = await put_and_get_object(key=key, content=payload)
    assert status_code == 200
    assert body == payload
    evidence.record_infra(
        "Silo S3 PUT/GET Round-Trip",
        "PASSED",
        f"Uploaded & verified {len(payload)} bytes at key '{key}'",
    )


def test_celery_sample_job_execution_end_to_end(
    api_client: TrackedClient,
    evidence: EvidenceRecorder,
    run_id: str,
) -> None:
    """Dispatches a Celery background task via HTTP and polls Redis until SUCCESS."""
    submit_resp = api_client.request(
        "POST",
        "/api/v1/jobs/sample",
        test_name="test_celery_sample_job_execution_end_to_end",
        summary="Dispatch sample job to Celery Redis queue",
        json_body={
            "job_name": f"e2e_worker_probe_{run_id}",
            "payload_data": {"suite": "backend_e2e", "run_id": run_id},
        },
    )
    assert submit_resp.status_code == 202
    job_id = submit_resp.json()["data"]["job_id"]
    assert uuid.UUID(job_id)

    final_data: dict | None = None
    for _ in range(30):
        status_resp = api_client.request(
            "GET",
            f"/api/v1/jobs/sample/{job_id}",
            test_name="test_celery_sample_job_execution_end_to_end",
            summary="Poll Celery worker completion status",
        )
        assert status_resp.status_code == 200
        body = status_resp.json()["data"]
        if body["ready"]:
            final_data = body
            break
        time.sleep(0.5)

    assert final_data is not None, "Celery worker did not complete task within 15 seconds"
    assert final_data["status"] == "SUCCESS"
    assert final_data["result"]["status"] == "COMPLETED"
    evidence.record_infra(
        "Celery Worker Async Execution",
        "PASSED",
        f"Task {job_id} completed in {final_data['result']['duration_ms']}ms",
    )


@pytest.mark.asyncio
async def test_postgresql_rls_policies_active_in_live_db(evidence: EvidenceRecorder) -> None:
    """Confirms PostgreSQL RLS is enabled and forced on all tenant-scoped tables."""
    expected_tables = [
        "teams",
        "organization_audit_logs",
        "billing_profiles",
        "customer_subscriptions",
        "invoices",
        "usage_records",
        "usage_aggregates",
        "usage_reservations",
        "businesses",
        "business_locations",
        "business_audit_logs",
        "oauth_authorization_sessions",
        "integration_connections",
        "integration_credentials",
        "granted_scopes",
        "external_accounts",
        "business_integration_mappings",
        "webhook_subscriptions",
        "webhook_events",
        "sync_jobs",
        "sync_checkpoints",
        "provider_rate_limit_states",
        "integration_audit_logs",
        "google_business_accounts",
        "google_business_locations",
        "google_business_location_mappings",
        "google_business_reviews",
        "google_business_posts",
        "google_business_media",
        "google_business_sync_logs",
        "meta_facebook_pages",
        "meta_instagram_accounts",
        "meta_business_mappings",
        "meta_social_posts",
        "meta_social_post_targets",
        "meta_social_comments",
        "meta_insight_snapshots",
        "meta_sync_logs",
        "linkedin_member_profiles",
        "linkedin_organizations",
        "linkedin_business_mappings",
        "linkedin_posts",
        "linkedin_comments",
        "linkedin_analytics_snapshots",
        "linkedin_sync_logs",
        "x_accounts",
        "x_business_mappings",
        "x_posts",
        "x_media_assets",
        "x_post_threads",
        "x_mentions_and_replies",
        "x_analytics_snapshots",
        "x_search_monitors",
        "x_sync_logs",
        "youtube_channels",
        "youtube_business_mappings",
        "youtube_upload_sessions",
        "youtube_videos",
        "youtube_playlists",
        "youtube_playlist_items",
        "youtube_comments",
        "youtube_analytics_records",
        "youtube_sync_checkpoints",
        "youtube_sync_logs",
        "pinterest_accounts",
        "pinterest_business_mappings",
        "pinterest_boards",
        "pinterest_media_uploads",
        "pinterest_pins",
        "pinterest_analytics_records",
        "pinterest_sync_checkpoints",
        "pinterest_sync_logs",
        "whatsapp_accounts",
        "whatsapp_phone_numbers",
        "whatsapp_business_mappings",
        "whatsapp_templates",
        "whatsapp_contacts",
        "whatsapp_conversations",
        "whatsapp_media_assets",
        "whatsapp_campaigns",
        "whatsapp_messages",
        "whatsapp_campaign_recipients",
        "whatsapp_wallet_accounts",
        "whatsapp_wallet_transactions",
        "whatsapp_analytics_records",
        "whatsapp_sync_logs",
        "whatsapp_notifications",
        "google_ads_accounts",
        "google_ads_business_mappings",
        "google_ads_budgets",
        "google_ads_campaigns",
        "google_ads_ad_groups",
        "google_ads_ads",
        "google_ads_keywords",
        "google_ads_conversion_actions",
        "google_ads_performance_records",
        "google_ads_sync_checkpoints",
        "google_analytics_accounts",
        "google_analytics_properties",
        "google_analytics_business_mappings",
        "google_analytics_data_streams",
        "google_analytics_report_definitions",
        "google_analytics_report_executions",
        "google_analytics_metric_records",
        "google_analytics_sync_checkpoints",
        "ai_provider_configurations",
        "ai_prompt_templates",
        "ai_prompt_template_versions",
        "ai_brand_voice_profiles",
        "ai_content_folders",
        "ai_content_jobs",
        "ai_generated_contents",
        "ai_content_versions",
        "ai_generated_media_assets",
        "ai_usage_records",
        "ai_audit_logs",
        "publishing_media_assets",
        "content_schedules",
        "publishing_targets",
        "publishing_attempts",
        "publishing_notifications",
        "publishing_audit_logs",
        "approval_workflows",
        "approval_workflow_versions",
        "approval_workflow_stages",
        "content_schedule_revisions",
        "approval_instances",
        "approval_delegations",
        "approval_tasks",
        "approval_decisions",
        "approval_comments",
        "approval_audit_logs",
        "inbox_contacts",
        "inbox_sla_policies",
        "inbox_conversations",
        "inbox_items",
        "inbox_labels",
        "inbox_conversation_labels",
        "inbox_internal_notes",
        "inbox_assignment_history",
        "inbox_saved_views",
        "inbox_saved_replies",
        "inbox_ai_drafts",
        "inbox_audit_logs",
        "platform_support_tickets",
        "campaigns",
        "campaign_channels",
        "campaign_asset_links",
        "campaign_audience_segments",
        "campaign_audience_links",
        "campaign_budgets",
        "campaign_budget_allocations",
        "campaign_utm_configs",
        "campaign_metric_snapshots",
        "campaign_status_history",
        "campaign_tasks",
        "campaign_comments",
        "campaign_activities",
    ]
    e2e_engine = create_async_engine(get_settings().DATABASE_URL, poolclass=NullPool)
    try:
        async with e2e_engine.connect() as conn:
            rows = (
                await conn.execute(
                    text(
                        """
                        SELECT c.relname, c.relrowsecurity, c.relforcerowsecurity
                        FROM pg_class c
                        JOIN pg_namespace n ON n.oid = c.relnamespace
                        WHERE n.nspname = 'public' AND c.relname = ANY(:tables)
                        """
                    ),
                    {"tables": expected_tables},
                )
            ).all()
    finally:
        await e2e_engine.dispose()

    rls_map = {r[0]: (bool(r[1]), bool(r[2])) for r in rows}
    for tbl in expected_tables:
        assert tbl in rls_map, f"Missing table {tbl}"
        assert rls_map[tbl] == (True, True), f"RLS not enabled+forced on {tbl}: {rls_map[tbl]}"

    evidence.record_infra(
        "PostgreSQL RLS Verification",
        "PASSED",
        f"Verified ENABLE + FORCE ROW LEVEL SECURITY on {len(expected_tables)} tenant tables",
    )
