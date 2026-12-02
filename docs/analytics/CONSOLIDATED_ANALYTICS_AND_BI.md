# Consolidated Analytics, Business Intelligence & Enterprise Reporting Architecture

**Document ID:** `ANLY-BI-2026-001`  
**ADR Reference:** [ADR-0029](../adr/0029-consolidated-analytics-bi-and-reporting.md)  
**Migration:** `20261202_0025_consolidated_analytics_bi_schema.py`

## 1. Architecture Overview

The Consolidated Analytics & BI engine sits in `apps/backend/app/modules/analytics/` and aggregates verified metrics from all 10 integration modules (`gbp`, `facebook`, `instagram`, `linkedin`, `x`, `youtube`, `pinterest`, `whatsapp`, `google_ads`, `google_analytics`), `campaigns`, `publishing`, and `tenancy`.

- **Time-Zone Windowing (`date_utils.py`):** Evaluates presets (`last_7d`, `last_14d`, `last_30d`, `last_90d`, `month_to_date`, `quarter_to_date`, `year_to_date`, `custom`) in any valid IANA timezone (`ZoneInfo`) alongside an equal-length prior comparison period.
- **Metric Availability Semantics:** Distinguishes `AVAILABLE`, `ACTUAL_ZERO`, `NOT_CONNECTED`, `PERMISSION_UNAVAILABLE`, `NOT_SYNCHRONIZED`, `UNSUPPORTED_BY_PROVIDER`, and `SYNC_FAILED`. Never fabricates zeros or calculates `roas` when `conversion_value <= 0`.
- **Custom Report Builder & Schedules (`reports_service.py`):** Supports 8 reusable system templates, preview rendering, PDF/XLSX/CSV formula-safe export (`exporters.py`), authenticated private S3 download, and recurring delivery (`DAILY`, `WEEKLY`, `MONTHLY`, `CUSTOM`) via `EmailService` strictly to verified recipients.
- **Background Sync & Sweeps (`tasks.py`):** Registers `analytics-rollup-sync-sweep` (`900s`) and `bi-scheduled-reports-sweep` (`60s`) on Celery Beat (`sync` queue).
- **Grounded AI Insights (`ai_insights.py`):** Uses `ai_engine` gateway + `AiUsageRecord` FinOps accounting, honors `AnalyticsSettings.ai_insights_enabled`, and never auto-spends ad budgets or auto-publishes posts.
- **Admin Platform BI (`admin_bi.py`):** Exposes aggregate cross-tenant telemetry behind `PlatformPermission.ANALYTICS_PLATFORM_VIEW` (`GET /api/v1/platform/admin/bi`).
