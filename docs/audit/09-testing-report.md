# 09 — Automated Testing & QA Report

## Static, Lint, Type-Check & Spell Check (Post-Fix)
| Check | Scope | Result |
|---|---|---|
| `corepack pnpm -r --if-present run type-check` | 13 workspace packages | **PASS** (exit 0) |
| `corepack pnpm -r --if-present run lint` | 13 workspace packages | **PASS** (exit 0) |
| `uv run ruff check apps/backend` | FastAPI backend + Alembic | **PASS** (0 errors) |
| `corepack pnpm cspell` | 1,252 files | **PASS** (0 issues) |

## Unit & Integration Suites (Post-Fix)
| Suite | Passed | Failed | Skipped |
|---|---|---|---|
| `packages/mobile-core` (Vitest) | 3 | 0 | 0 |
| `packages/ui` (Vitest) | 49 | 0 | 0 |
| `apps/admin-portal` (Vitest) | 35 | 0 | 0 |
| `apps/partner-portal` (Vitest, newly added) | 2 | 0 | 0 |
| `apps/customer-portal` (Vitest) | 125 | 0 | 0 |
| `apps/backend/tests/unit` (Pytest) | 23 | 0 | 0 |
| `apps/backend` RLS/Security/Auth (Pytest) | 77 | 0 | 0 |
| `apps/backend` Health/Billing/Integration/Webhook (Pytest) | 24 | 0 | 0 |

## Playwright E2E Suites
- **Passed:** `landing-page-cro.spec.ts` (2/2), `responsive-layout.spec.ts` (24/24), `seo.spec.ts` (2/2), `admin-portal.spec.ts` (2/2), `admin-complete-modules.spec.ts` (1/1), `customer-workspaces-and-channels.spec.ts` (1/1), `cookie-portal-workflows.spec.ts` (2/2), `partner-portal.spec.ts` (1/1), `theme-persistence.spec.ts` (16/16), `analytics-bi.spec.ts` (2/2), `crm.spec.ts` (2/2), `ui-controls-and-agent.spec.ts` (1/1), `automation-workflows.spec.ts` (3/4, 1 hit `429`), `creative-studio.spec.ts` (1/2, 2nd failed on S3 bucket name), `customer-portal.spec.ts` (1/2, 2nd failed only on S3 bucket name at L701).
- **Skipped:** `mobile-app.spec.ts` (1 skipped; `MOBILE_URL` not running).
