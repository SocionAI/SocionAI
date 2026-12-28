# 10 — Implementation Change Log

| File | Issue | Root Cause | Fix | Verification |
|---|---|---|---|---|
| `packages/ui/src/components/StatusBadge.tsx` | ISS-01 | `status.toUpperCase()` crashed on `undefined` | Added `safeStatus` fallback to `"UNKNOWN"` | `@socion/ui` 49/49 & `customer-portal` 125/125 passed |
| `apps/partner-portal/src/components/PartnerPortalShell.tsx` | ISS-03 | No `/api/v1/auth/me` hydration, hardcoded `localhost:3001` links, missing `aria-label`s | Added cookie hydration + logout, `<Link>` footer, `aria-label`s | `partner_portal.test.tsx` 2/2, `tsc`, `eslint` passed |
| `apps/partner-portal/src/__tests__/partner_portal.test.tsx` | ISS-04 | 0 Vitest tests in `partner-portal` | Added jsdom Vitest suite for landing, auth gate & hydration | 2/2 passed |
| `apps/customer-portal/src/components/CustomerReportsAndSupportPanel.tsx` | ISS-02 | New support ticket didn't appear in list after submit | Added optimistic `setQueriesData` + `refetchQueries` | `customer-portal.spec.ts` ticket assertion passed |
| `tests/e2e/playwright/partner-portal.spec.ts` | ISS-04 | 0 Playwright E2E tests for `:3001` | Added Partner Portal public, responsive & auth gate spec | `1/1` passed |
| `apps/admin-portal/src/components/AdminBrandStudioPanel.tsx` | ISS-05 | Unused `CheckCircle2` import | Removed unused import | `eslint` exit 0 |
| `apps/admin-portal/src/components/AdminCmsPanel.tsx` | ISS-05 | Unused `Globe` import | Removed unused import | `eslint` exit 0 |
| `apps/customer-portal/src/components/EngagementOpsPanel.tsx` | ISS-06 | Unused `setGreeting` state setter | Replaced with constant `greeting` | `eslint` exit 0 |
| `apps/backend/alembic/versions/20261225_0041_socionai_branding_cms_telephony.py` | ISS-07 | Ruff `I001` import sort | Ran `ruff check --fix` | `ruff check` exit 0 |
| `cspell.json` | ISS-08 | 15 unknown words in 11 files | Added valid domain/SVG words | `cspell` 0 issues |
| `tests/e2e/playwright/cookie-portal-workflows.spec.ts` | ISS-09 | `toHaveJSProperty("complete", true)` on `<div>` logo | Updated to `toBeVisible()` | 2/2 passed |
| `tests/e2e/playwright/theme-persistence.spec.ts` | ISS-10 | Mock router rejected `/api/v1/public/bootstrap` | Added bootstrap mock fixture | Admin 5/5 passed |
| `tests/e2e/playwright/portal-runtime.ts` | ISS-11 | `PARTNER_URL` missing from `frontOrigins` | Added `localOrigin("PARTNER_URL")` | Verified in Playwright |
| `apps/*/src/app/{robots,sitemap}.ts` | Phase 13 SEO | `/robots.txt` and `/sitemap.xml` returned `404` on `:3000`, `:3001`, `:3002` | Added Next.js App Router `robots.ts` & `sitemap.ts` to all 3 portals & rebuilt containers | `200` on all 6 endpoints; `tsc`, `eslint`, `cspell` passed |
