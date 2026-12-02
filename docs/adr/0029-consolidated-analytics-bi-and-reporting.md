# ADR-0029: Consolidated Analytics, Business Intelligence & Enterprise Reporting

**Status:** Accepted  
**Date:** 2026-12-02  
**Module:** `apps/backend/app/modules/analytics/`  
**Migration:** `20261202_0025_consolidated_analytics_bi_schema.py`

## Context

Prompt 34 requires a centralized, enterprise-grade Analytics, Business Intelligence, Custom Report Builder, Scheduled Delivery, AI Insights, and Platform BI capability unified across all 10 connected providers, Campaign Management, Content Scheduler, Approvals, Unified Inbox, Agency portfolios, and multi-location storefronts without duplicating upstream data tables, fabricating unavailable metrics, mixing currencies, or adding brittle binary dependencies.

## Decisions

1. **In-Process `analytics` Module Reusing Verified Domain Stores:**
   - Implemented `apps/backend/app/modules/analytics/` reading upstream provider snapshot tables (`gbp`, `meta`, `linkedin`, `x`, `youtube`, `pinterest`, `whatsapp`, `google_ads`, `google_analytics`), `campaigns`, `publishing`, and `tenancy` rather than duplicating raw provider payloads.
   - Added read-only GBP Business Profile Performance API v1 methods (`fetch_daily_metrics`, `fetch_search_keywords`) on `GoogleBusinessProfileClient` / `GoogleBusinessProfileAdapter` while preserving existing review aggregation.
2. **Timezone-Aware Idempotent Rollups (`20261202_0025`):**
   - Added 2 global catalog tables (`analytics_metric_definitions`, `bi_report_templates`) and 9 RLS-enforced tenant tables (`ENABLE` + `FORCE ROW LEVEL SECURITY` using `app.current_organization_id`), with idempotent upsert (`uq_analytics_rollup_idempotent`), freshness lag tracking (`analytics_sync_runs`), and best-effort Redis caching.
3. **Honest Metric Availability & Single-Currency Financial Isolation:**
   - Distinguished `ACTUAL_ZERO`, `NOT_CONNECTED`, `PERMISSION_UNAVAILABLE`, `NOT_SYNCHRONIZED`, `UNSUPPORTED_BY_PROVIDER`, and `SYNC_FAILED` instead of coalescing missing metrics to `0`.
   - Refused cross-currency aggregation (`mixed_currencies_detected=true`) and suppressed `roas` unless verified conversion value and positive ad spend both exist.
4. **Zero-Dependency PDF, XLSX, CSV Exporters & Private Authenticated Delivery:**
   - Implemented formula-injection-sanitized pure-Python stdlib exporters (`exporters.py`) generating compliant `%PDF-1.4`, OOXML `.xlsx` (`zipfile`), and UTF-8 `.csv` artifacts stored in private S3/MinIO keys and downloaded only over authenticated `/api/v1/reports/executions/{id}/download` with tenant & `reports:export` enforcement.
   - Extended `app.common.email.EmailSendRequest` with optional binary attachments so scheduled BI reports reuse the existing `EmailService` and DEV Mailpit transport, restricted strictly to verified active org members or `reports:recipients_manage`-authorized recipients.
5. **Grounded AI Insights & Isolated Platform Admin BI:**
   - Routed optional AI insights through `app.modules.ai_engine.gateway.execute_text_with_failover` and `AiUsageRecord` FinOps accounting, governed by tenant admin opt-out (`AnalyticsSettings.ai_insights_enabled`) with explicit factual-vs-recommendation separation.
   - Guarded `/api/v1/platform/admin/bi` behind `PlatformPermission.ANALYTICS_PLATFORM_VIEW` returning aggregate fleet operational telemetry only.

## Consequences

- Zero new external Python dependencies are introduced into Docker/venv images.
- All tenant analytics and scheduled report artifacts enforce database-level RLS, RBAC, and agency `restricted_business_ids` bounds.
- Live external provider calls remain subject to sandbox vs OAuth credentials per environment.
