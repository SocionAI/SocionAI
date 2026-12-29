# ADR-0031: Enterprise SEO & Social Media Optimization (SMO) Architecture

**Status:** Accepted  
**Date:** 2026-12-03  
**Module:** `apps/backend/app/modules/seo/` & `apps/backend/app/modules/integrations/gsc/`  
**Migration:** `20261203_0027_enterprise_seo_smo_schema.py`

## Context

Prompt 36 requires an enterprise-grade Search Engine Optimization (SEO) and Social Media Optimization (SMO) platform integrated across Business Profiles & Locations, Google Business Profile (GBP), Google Analytics 4 (GA4), Google Ads, Social Channels (Meta, LinkedIn, X, YouTube, Pinterest), AI Creative Studio, Content Calendar & Publishing Scheduler, Marketing Automation, Consolidated Analytics & BI Reporting, and Unified Admin Control Center.

## Decisions

1. **Modular `seo` Domain & RLS Isolation (`20261203_0027`):**
   - Introduce `apps/backend/app/modules/seo/` with 23 tenant-scoped tables enforcing `organization_id`, PostgreSQL `ENABLE + FORCE ROW LEVEL SECURITY` (`app.current_organization_id`), explicit foreign-key B-tree indexes, and composite `(organization_id, created_at DESC)` indexes.
   - Reuse existing `organizations`, `businesses`, `business_locations`, `google_analytics_*`, `google_business_*`, `google_ads_*`, social channel accounts/snapshots, `ai_engine`, `publishing`, `campaigns`, `automation`, and Prompt 34 `bi_report_*` / `exporters.py` without duplicating upstream tables.

2. **Verified Search Engine Integrations & Honest Data Availability:**
   - Register `google_search_console` in `integrations` (`webmasters/v3` Search Analytics + Sitemaps + `searchconsole/v1` read-only URL Inspection) reusing Prompt 17 OAuth 2.0 + PKCE + AES-256-GCM `TokenVaultService` and deterministic sandbox simulation when `ENABLE_SANDBOX_MODE=true`.
   - Never fabricate search volume, keyword difficulty, ranking position, or backlink data. Classify every observation as `MEASURED`, `ESTIMATED`, or `UNAVAILABLE`, and gate Backlink Analysis behind an extensible `BacklinkProviderPort` (honestly returning `UNAVAILABLE` with admin configuration when no provider is connected).

3. **SSRF-Hardened Controlled Crawler & Heuristic Labeling:**
   - Enforce `app/core/ssrf.py` (`validate_external_url`) on seed URLs and every redirect hop (`follow_redirects=False`), honor `robots.txt` and `Crawl-delay`, enforce configurable page/depth/rate/size/timeout caps, skip authenticated walls (`401`/`403`/login forms), and label audit scores explicitly as **SocionAI Heuristic Health Scores** (never official Google ranking scores).
   - Never auto-modify customer DNS records, live CMS pages, external business listings, or social profiles without authorized connectors and explicit approval.

4. **AI Optimization, Automation & BI Reuse:**
   - Route SEO briefs, metadata suggestions, FAQs, and SMO caption optimizations through `ai_engine.gateway` + `brand_context` + two-phase FinOps `AiUsageRecord` accounting, returning editable drafts requiring human approval.
   - Register SEO/SMO `DomainEvent` types/fields and bounded actions in `automation`, and register 10 SEO/SMO report templates in `analytics/catalog.py` reusing Prompt 34 PDF/XLSX/CSV export and scheduled `EmailService` delivery.

## Consequences

- Multi-tenant, agency-client (`restricted_business_ids`), and branch-level isolation hold at both PostgreSQL RLS and service boundaries.
- Live external APIs and crawling remain safe under SSRF defenses, sandbox isolation, and honest unavailability reporting.
