# 01 — Executive Summary & Master Issue Tracker

**Audit Date:** 2026-12-26  
**Platform:** SocionAI / GBS AI Enterprise Ecosystem  
**Environment:** Local Docker Compose DEV (`127.0.0.1:3000`, `:3001`, `:3002`, `:8000`, PostgreSQL 16 `:5432`, Redis 7.2 `:6379`, MinIO/Silo `:9000`, Mailpit `:1025/:8025`)

## Overall Platform Status

- **Static & Type Safety:** **PASSED** (`tsc --noEmit` 13/13 packages, `eslint` 13/13 packages, `ruff check apps/backend` 0 errors, `cspell` 1,252 files / 0 issues).
- **Unit & Integration Suites:** **PASSED** (`@socion/ui` 49/49, `@socion/mobile-core` 3/3, `admin-portal` 35/35, `partner-portal` 2/2, `customer-portal` 125/125, backend unit `23/23`, backend RLS/security/auth `77/77`).
- **Live Web Portals (`:3000`, `:3001`, `:3002`):** All **61** routes return HTTP `200`; public landing, responsive layout matrix, SEO, analytics BI, CRM, cookie session workflows, and admin governance suites verified.
- **Outstanding Limitations:**
  1. **Mobile Native Targets:** `adb`, `eas`, `expo` CLI, and Xcode/iOS Simulator are not available on this Windows host; mobile QA covers TypeScript (`tsc --noEmit`), `@socion/mobile-core` Vitest, and code/security/config inspection.
  2. **E2E Storage Bucket & Rate Limits:** `customer-portal.spec.ts` and `creative-studio.spec.ts` generated-media checks require `E2E_STORAGE_BUCKET` to match the backend's `S3_BUCKET_NAME` (`marketing-platform-media` vs `audit-0123456789ab`), and `automation-workflows.spec.ts:257` hit API `429` rate limiting on consecutive runs.

## Master Issue Tracker

| ID | Application | Module | Issue | Priority | Status | Fix | Test Result |
|---|---|---|---|---|---|---|---|
| ISS-01 | `@socion/ui` / `customer-portal` | `StatusBadge` / Support | `status.toUpperCase()` crashed on `undefined` status | P1 | Fixed | Guarded `status` fallback to `"UNKNOWN"` in `StatusBadge.tsx` | Passed (`customer-portal` 125/125, `@socion/ui` 49/49) |
| ISS-02 | `customer-portal` | `CustomerReportsAndSupportPanel` | Newly created ticket did not appear in list during `customer-portal.spec.ts` | P1 | Fixed | Added optimistic React Query cache update + `refetchQueries` in `CustomerReportsAndSupportPanel.tsx` & rebuilt `web-customer` | Passed (`customer-portal.spec.ts` reached L701 cleanly) |
| ISS-03 | `partner-portal` | `PartnerPortalShell` | No cookie session hydration on reload; hardcoded `localhost:3001` footer links; missing `aria-label` on auth inputs | P1 | Fixed | Added `/api/v1/auth/me` hydration, `/api/v1/auth/logout`, `<Link>`, and `aria-label`s; rebuilt `partner-portal` | Passed (`partner_portal.test.tsx` 2/2, `partner-portal.spec.ts` 1/1) |
| ISS-04 | `partner-portal` | Test Coverage | 0 Vitest tests and 0 Playwright E2E tests | P1 | Fixed | Added `partner_portal.test.tsx` and `partner-portal.spec.ts` | Passed (`2/2` Vitest, `1/1` Playwright) |
| ISS-05 | `admin-portal` | `AdminBrandStudioPanel`, `AdminCmsPanel` | 2 unused Lucide imports (`CheckCircle2`, `Globe`) | P2 | Fixed | Removed unused imports | Passed (`eslint` exit 0) |
| ISS-06 | `customer-portal` | `EngagementOpsPanel` | Unused `setGreeting` state setter | P2 | Fixed | Replaced with constant `greeting` | Passed (`eslint` exit 0) |
| ISS-07 | `backend` | `alembic/versions/20261225_0041_*` | Ruff `I001` import sorting | P2 | Fixed | Ran `ruff check --fix` | Passed (`ruff check` exit 0) |
| ISS-08 | Repo-wide | `cspell.json` | 15 unknown domain/SVG words across 11 files | P2 | Fixed | Registered `centralised`, `dasharray`, `lucide`, `paytm`, `talktime`, `tiangolo` | Passed (`cspell` 0 issues) |
| ISS-09 | `tests/e2e/playwright` | `cookie-portal-workflows.spec.ts` | Asserted `complete === true` on `<div>` `socion-brand-logo` | P2 | Fixed | Updated to `toBeVisible()` | Passed (2/2) |
| ISS-10 | `tests/e2e/playwright` | `theme-persistence.spec.ts` | Mock router rejected `/api/v1/public/bootstrap` & `/api/v1/plans`; Customer auth gate & `"SocionAI"` copy | P2 | Fixed | Added bootstrap/plans fixtures, `openCustomerAuthGate`, & `"SocionAI"` copy | Passed (`16/16`) |
| ISS-11 | `tests/e2e/playwright` | `portal-runtime.ts` | `PARTNER_URL` (`:3001`) missing from `frontOrigins` allowlist | P2 | Fixed | Added `localOrigin("PARTNER_URL")` | Passed (`partner-portal.spec.ts` 1/1) |
