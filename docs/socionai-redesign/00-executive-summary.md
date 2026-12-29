# 00 — Executive Summary: SocionAI Master Ecosystem Discovery & Five-Year Redesign Blueprint

> **Execution Mode:** Discovery and Planning Only — No application code, schemas, dependencies, or existing documentation were modified.  
> **Audit Date:** December 26, 2026  
> **Status Legend:** `Verified` (observed in source/config) | `Partial` (partially implemented) | `Missing` (not implemented) | `Proposed` (blueprint recommendation) | `Needs Owner Confirmation`

---

## 1. Purpose & Scope

This blueprint documents a full-stack discovery, UI/UX audit, architectural evaluation, market research benchmark, and five-year redesign roadmap for the **SocionAI** ecosystem (internally also referenced as **SocionAI** / **SocionAI** across repo files). It covers:

- **3 Web Portals** (`apps/customer-portal` on `:3000`, `apps/partner-portal` on `:3001`, `apps/admin-portal` on `:3002`)
- **6 Mobile Applications** (`{customer,partner,admin}-{android,ios}-app`, all wrapping `packages/mobile-core`)
- **Backend Modular Monolith** (`apps/backend`, 25 domain modules, FastAPI + SQLAlchemy 2.0 + PostgreSQL 16 RLS + Celery + Redis)
- **Shared Packages** (`@socion/ui`, `@socion/ts-types`, `@socion/config`, `@socion/mobile-core`)
- **Infrastructure & Quality Gates** (`docker-compose.yml`, `infrastructure/`, `tests/e2e/playwright/`)

---

## 2. Top-Level Findings (Verified)

### 2.1 Strengths of the Current Platform
1. **Rich Backend Domain Coverage:** 25 modular monolith domains under `apps/backend/app/modules/` with PostgreSQL Row-Level Security (`OrganizationAsyncSession`, `socionai_app` with `NOBYPASSRLS`), AES-256-GCM token vaulting (`app/core/security.py`), SSRF DNS validation (`app/core/ssrf.py`), and environment fail-safes (`app/core/config.py`).
2. **Existing Shared Package Foundation:** `@socion/ui` already provides `AppShell`, `DataTable`, `FilterBar`, `Pagination`, `ThemeToggle`, `Captcha`, `AnalyticsCharts`, `apiRequest`, and `usePaginatedQuery`/`useTableState` hooks; `@socion/mobile-core` already centralizes mobile screens for all 6 mobile apps.
3. **Strong Automated Test Harness:** 80+ backend Pytest files + 16 Playwright E2E specs + 10 `@socion/ui` Vitest suites + 3 `@socion/mobile-core` Vitest suites.

### 2.2 Critical Gaps Blocking Commercial Readiness & Trust
1. **Brand Identity Fragmentation (`SocionAI` vs `SocionAI` vs `SocionAI`):**
   - `AGENTS.md` / `GEMINI.md` state product-facing identity is **SocionAI**, while portals/mobile use **SocionAI**, workspace packages use `@socion/*`, session storage keys use `socionai_*`, and ~12 customer portal panels contain hardcoded `"SocionAI"` strings.
2. **Customer & Partner Portal UX / Architecture Flaws:**
   - **No SSR/Middleware Auth Gate:** None of the 3 web portals have `middleware.ts`/`proxy.ts`; all auth gating is client-side inside monolithic shells (`CustomerPortalShell`, `PartnerPortalShell`, `AdminPortalShell`).
   - **Broken Deep-Link Routing in Partner Portal:** `/customers`, `/whitelabel`, `/bookings`, `/payouts`, and `/settings/security` all render the exact same full-page dashboard; `/whitelabel` has no white-label form.
   - **Duplicate Render Bug in Admin Portal:** `AdminPortalShell.tsx` mounts `AdminEcosystemGovernancePanel` twice when `activeTab === "ecosystem_governance"` (`/compliance`).
   - **Public Website & Conversion Gaps:** `/contact` in `customer-portal` is a client-only stub (no backend POST); `/status` in `partner-portal` and `admin-portal` are hardcoded static text; `/pricing` in `partner-portal` is a 1-sentence stub; placeholder `.example.com` emails and hardcoded preview metrics (`88/100`, `"Acme Retail Group"`) appear on public pages.
3. **Mobile Parity & Persistence Gaps:**
   - All 6 mobile apps have only 1 route (`app/index.tsx`), store auth tokens **in memory only** (`expo-secure-store` is installed but unused), lack push notifications, biometrics, camera/S3 presigned uploads, and omit major customer/partner/admin workflows (Analytics, SEO, Creative Studio, Billing, OAuth channel linking, White-Label, AI/Release Governance).
4. **Inconsistent Design System Adoption:**
   - `partner-portal` does not use `DataTable`, `FilterBar`, `Pagination`, or `@socion/ts-types`, and mixes legacy warm-cream/brown hex colors (`#FAF8F5`, `#181410`, `#26201A`) with indigo/slate tokens (`#4F46E5`, `#0F172A`).
   - Several forms across `partner-portal` and `admin-portal` lack `<label>` / `aria-label` attributes, failing WCAG 2.2 AA expectations.

---

## 3. Blueprint Document Index (`docs/socionai-redesign/`)

| Doc | Title | Focus |
|---|---|---|
| `00` | Executive Summary | Master overview & key findings |
| `01` | System Architecture | End-to-end topology, data/auth flows, limitations |
| `02` | Application Inventory | All 10 apps, 4 shared packages, infra & test suites |
| `03` | Customer Page Inventory | `CUS-*` master table (25 web routes + workspace tabs) |
| `04` | Partner Page Inventory | `PAR-*` master table (17 web routes + workspace sections) |
| `05` | Admin Page Inventory | `ADM-*` master table (19 web routes + 23 console tabs) |
| `06` | Customer Mobile Inventory | `CUS-MOB-*` screen/tab inventory |
| `07` | Partner Mobile Inventory | `PAR-MOB-*` screen/tab inventory |
| `08` | Admin Mobile Inventory | `ADM-MOB-*` screen/tab inventory |
| `09` | Component Inventory | Master component inventory & `@socion/ui` audit |
| `10` | Control Inventory | Interactive control specs, validation, APIs, a11y |
| `11` | Web & Mobile Parity | Cross-platform parity matrix & justifications |
| `12` | UI/UX Market Research | Benchmarks, official design systems, 5-yr outlook |
| `13` | Design System Recommendations | Brand identity, 3-persona system, centralized tokens |
| `14` | Reusable Component Architecture | Monorepo strategy, dynamic components, dependency map |
| `15` | Customer Conversion Strategy | Funnel, public pages, hero/pricing/checkout CRO |
| `16` | Payment Readiness | Stripe/gateway compliance vs legal vs trust checklist |
| `17` | Domain & Subdomain Architecture | `socionai.com`, `partner.*`, `admin.*`, cookies, SSO, CORS |
| `18` | Content, Brand & Copyright Audit | Placeholders, `SocionAI`/`SocionAI`/`SocionAI`, 3rd-party marks |
| `19` | Page-by-Page Redesign Plan | Individual page specs & redesign matrix |
| `20` | Five-Year Technology Roadmap | `Adopt now` -> `3–5 yr` classification & extensibility |
| `21` | Redesign Prioritization | Phased 9-stage rollout & complexity table |
| `22` | Technical Dependencies | Backend, DB, API, and package prerequisites |
| `23` | Open Questions & Decisions | Business-owner & product decisions required before build |
