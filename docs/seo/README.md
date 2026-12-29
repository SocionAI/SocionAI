# Enterprise SEO & Social Media Optimization (SMO) Management (Prompt 36)

## 1. Architecture Overview

The SEO & SMO module (`apps/backend/app/modules/seo/`) extends the SocionAI / SocionAI modular monolith with search engine integration, SSRF-hardened website auditing, domain ownership verification, keyword tracking with strict provenance, local SEO NAP & Google Business Profile consistency analysis, public-only competitor snapshots, extensible backlink provider ports, multi-network Social Media Optimization (SMO), AI-assisted content briefs, and BI reporting.

See [ADR-0031](../adr/0031-enterprise-seo-and-smo-architecture.md) for architectural decisions, tenant isolation boundaries, and honesty guarantees.

### Reuse Across Existing Modules
- **Organization & Locations:** `app/modules/business` (`Business`, `BusinessLocation`).
- **Search & Performance Adapters:** `app/modules/integrations/gsc` (`GoogleSearchConsoleAdapter`), `app/modules/integrations/gbp`, `app/modules/integrations/google_analytics`, `app/modules/integrations/google_ads`.
- **Social Channels:** `meta` (`MetaFacebookPage`, `MetaInstagramAccount`), `linkedin` (`LinkedInProfile`), `x` (`XAccount`), `youtube` (`YouTubeChannel`), `pinterest` (`PinterestAccount`), `publishing` (`ContentSchedule`).
- **AI Gateway & FinOps:** `app/modules/ai_engine` (`execute_text_with_failover`, `assemble_brand_context`, `AiUsageRecord`) and `app/core/entitlements` (`reserve_quota`, `confirm_usage`, `release_reservation`).
- **Reporting & Exports:** `app/modules/analytics` (`catalog.py`, `reports_service.py`, `exporters.py` formula-safe PDF/XLSX/CSV).
- **SSRF & Crypto:** `app/core/ssrf.validate_external_url`, `app/core/security.encrypt_aes_256_gcm` / `decrypt_aes_256_gcm`.
- **Automation:** `app/common/events.py` (`seo.*` event definitions) and `app/modules/automation/actions.py` (`seo_trigger_audit`).

---

## 2. Website, Domain Ownership Verification & Audit Engine

1. **Registration:** Websites belong to an `organization_id` + `business_id` and may link multiple `BusinessLocation` rows (`seo_website_locations`).
2. **Ownership Verification (`verification.py`):** Generates high-entropy tokens verified explicitly against live records before transitioning to `VERIFIED`:
   - `DNS_TXT`: Queries public TXT records at `_socionai-verification.<domain>`.
   - `HTML_FILE`: Validates SSRF-checked fetch of `/.well-known/socionai-site-verification-<prefix>.txt`.
   - `HTML_META`: Validates `<meta name="socionai-site-verification" content="...">` on the verified landing page.
   - Automatic customer DNS modification is never performed.
3. **SSRF-Safe Crawler (`crawler.py`) & Analyzers (`analyzers.py`):**
   - Validates seed URLs and every redirect hop with `validate_external_url`.
   - Enforces `robots.txt` rules, `Crawl-delay`, max pages, max depth, response byte cap, request timeout, content-type filtering (`text/html`), auth-wall detection (`401`/`403`/login forms), loop detection, and rate limiting.
   - Scores (`technical_score`, `on_page_score`, `structured_data_score`, `accessibility_ux_score`, `overall_health_score`) are explicitly labeled **SocionAI Heuristic Indicators** and are never presented as official Google ranking factors.
4. **Scheduled & Async Audits (`tasks.py`):** Queued audits dispatch to Celery worker `app.modules.seo.tasks.run_seo_audit_job_task` (reusing the queued `SeoAuditJob` ID); recurring schedules sweep via `run_scheduled_seo_audits_sweep_task`.

---

## 3. Search Console, Keywords, Local SEO, Competitors, Backlinks & SMO

- **Google Search Console (`integrations/gsc/`):** Supports read-only Search Analytics (`query`, `page`, `country`, `device`, `searchAppearance`), Sitemaps listing, and URL Inspection Index API using OAuth scope `https://www.googleapis.com/auth/webmasters.readonly`. Unsupported forced-indexing claims are explicitly rejected (`gsc.force_indexing`).
- **Keywords & Data Provenance:** Keyword metrics carry explicit provenance (`MEASURED`, `ESTIMATED`, `UNAVAILABLE`). When no keyword volume or difficulty provider supplies values, metrics remain `null` and `UNAVAILABLE` — never invented.
- **Local SEO:** Compares Business/Location Name, Address, Phone (NAP), website URL, categories, hours, and descriptions against mapped `GoogleBusinessLocation` records, scores completeness, flags inconsistencies into deduplicated recommendations, and drafts editable human-approved reply suggestions for `GoogleBusinessReview` items. External listings are never auto-updated.
- **Competitor Analysis:** Analyzes only SSRF-validated publicly accessible HTML metadata, headings, viewport tags, and JSON-LD blocks; private competitor analytics are never accessed.
- **Backlink Analysis (`backlinks.py`):** Pluggable `BacklinkProviderPort` with AES-256-GCM encrypted API credentials (`SeoBacklinkProviderConfig`). If unconfigured, `UnconfiguredBacklinkProvider` reports `available: false` (`UNAVAILABLE`) honestly.
- **Social Media Optimization (SMO):** Evaluates connected Facebook, Instagram, LinkedIn, X, YouTube, and Pinterest profiles plus 30-day publishing consistency, bio/caption length vs platform limits, hashtag range checks, UTM/link hygiene, and media aspect ratio guidance without promising algorithmic reach guarantees.
- **AI Optimization:** Uses `ai_engine.gateway.execute_text_with_failover` with two-phase quota reservation/confirmation and outputs editable drafts (`requires_human_approval: true`).

---

## 4. API Surface, Admin Governance & RBAC

- **Permissions (`authorization.py`):** 13 tenant-scoped `seo:*` permissions plus `PlatformPermission.SEO_SETTINGS_MANAGE`.
- **Plan Entitlements (`scripts/seed_default_accounts.py`):** `seo.websites.max`, `seo.keywords.max`, `seo.audits.monthly`, `seo.competitors.max`, `seo.ai_optimizations.monthly`, `seo.backlinks.enabled`.
- **Endpoints (`/api/v1/seo/*` & `/api/v1/platform/admin/seo/overview`):** Projects, Websites, Domains & Challenge/Verify, Audits & Async Tasks, Schedules, Keywords/Groups/Sync, GSC Queries/URL Inspect, Local SEO, Competitors, Backlinks Provider Config & Sync, SMO Analyze/List, AI Optimize, Recommendations & History, Tenant Settings, Dashboard, and BI Export (`PDF`/`XLSX`/`CSV`).
- **UI Portals:**
  - Customer Web (`apps/web-customer`): **SEO & SMO** navigation tab (`SeoWorkspacePanel`, `SeoAuditAndKeywordsViews`, `SeoGrowthAndReportsViews`).
  - Admin Web (`apps/web-admin`): **SEO & Crawler** tab (`AdminSeoSettingsPanel`).
  - Mobile (`apps/mobile`): **SEO & SMO** tab (`app/(tabs)/seo.tsx`).

---

## 5. Verification & Operational Guides

### Administrator Setup
1. Configure Google OAuth credentials for `google_search_console` (`https://www.googleapis.com/auth/webmasters.readonly`).
2. In Admin Console -> **SEO & Crawler** (or Customer -> **Reports & Settings**), tune crawl limits (`default_max_crawl_pages`, `default_max_crawl_depth`, `default_crawl_rate_rps`, `default_request_timeout_seconds`, `respect_robots_txt`) and optionally configure an authorized backlink provider API credential (encrypted with AES-256-GCM).
3. Ensure Celery workers consume the `sync` queue (routing `app.modules.seo.tasks.*`) alongside `default`, `publishing`, and `ai_gen`.

### Testing
- Backend unit, crawler SSRF, RBAC, RLS migration, GSC, backlinks, Local SEO, SMO, AI FinOps, task reuse & export tests:
  ```powershell
  Push-Location apps/backend
  ..\..\.local\venv-latest\Scripts\python.exe -m pytest tests/seo -v
  Pop-Location
  ```
- Frontend & Mobile Vitest suites:
  ```powershell
  pnpm --filter web-customer test -- src/__tests__/seo_workspace.test.tsx
  pnpm --filter web-admin test -- src/__tests__/admin_seo.test.tsx
  pnpm --filter mobile test -- src/__tests__/seo_mobile.test.ts
  ```
