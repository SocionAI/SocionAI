# ADR-0007: Google Analytics 4 (GA4) Data & Admin API (`v1beta`) Integration

**Document ID:** `ADR-0007` (Master Log ID: `ADR-0010`)  
**Date:** 2026-11-27  
**Status:** Accepted  

---

## Context

The SocionAI platform requires production-grade GA4 integration spanning OAuth 2.0 discovery, multi-property & multi-website mapping, Admin API metadata inspection, Standard/Acquisition/Engagement/Behavior/KeyEvents/E-commerce reporting, isolated Realtime monitoring, compatibility-checked custom reports, Google Ads attribution relationship comparison, and normalized 10-provider cross-platform data contracts.

## Decisions

1. **GA4 Data & Admin API `v1beta` with Read-Only Default Scope:** Pin Data API (`analyticsdata.googleapis.com/v1beta`) and Admin API (`analyticsadmin.googleapis.com/v1beta`) with least-privilege `https://www.googleapis.com/auth/analytics.readonly` OAuth PKCE scope. Automatic Admin config changes are blocked unless `confirm_admin_change=true` and `analytics.edit` scope exist.
2. **GA4 Schema Integrity (`keyEvents` vs Sunset Universal Analytics):** Reject deprecated Universal Analytics metrics (`ga:*`) and prohibited PII exports (`userId`, `clientId`, `email`) pre-flight with `422`, and validate custom queries against `checkCompatibility` and item-vs-session scope constraints.
3. **Freshness, Thresholding & Realtime Isolation:** Keep `runRealtimeReport` (trailing 30 minutes only) separated in schema, UI, and quota pool from historical `runReport` queries that exhibit 24–48h latency and possible Google Signals thresholding (`subjectToThresholding`).
4. **Source-Preserving Google Ads & Cross-Platform Attribution:** Read `googleAdsLinks` metadata from Admin API, match linked Google Ads campaigns read-only without duplicating Google Ads reporting, preserve source provenance, and never combine GA4 Key Events + Google Ads Conversions into double-counted totals.
5. **Quota-Aware Hourly Sync & Formula-Safe Exports:** Include `"returnPropertyQuota": true` on Data API queries, persist idempotent metric facts under PostgreSQL RLS (`20261125_0016`, 8 tables), and sanitize CSV exports against spreadsheet formula injection.

## Consequences

- Prevents Universal Analytics regressions, privacy violations, double-counted conversion totals, and mixed-currency errors.
- Supports offline CI/E2E testing via `GoogleAnalyticsAdapter(sandbox_mode=True)` and seamless Google Cloud production activation.
