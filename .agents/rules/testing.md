---
name: testing
description: Enforces mandatory automated testing, tenant isolation verification, and quality gates.
always_on: true
---

# Testing & Quality Assurance Rules

## 1. Mandatory Automated Test Execution
- **Absolute Law:** No feature, API endpoint, or UI component can be marked complete merely because its code or layout exists.
- Completion requires executing automated tests, type checks, and linting, and reporting verifiable terminal output (exit code, test counts). Never fake or simulate test success.

## 1.1 Pre-Testing Console Cleanliness & Spell Check Gate (cSpell)
- Before running automated test suites, eliminate all console errors, warnings, and deprecation alerts across backend, web, and mobile runtimes.
- Run spell check (`npx cspell lint`), fix any genuine typos, and register unknown domain terms in `cspell.json`.
- Test execution must produce clean, readable output with zero deprecation warnings or unhandled rejections.

## 2. Testing Pyramid & Minimum Test Gates
Every pull request or milestone must satisfy the testing gates:
- **Unit Tests:** Pytest for Python backend services (`apps/backend/tests/unit/`); Vitest for frontend components.
- **Integration Tests:** FastAPI `TestClient` / `httpx` testing endpoint lifecycles, database transactions, and Celery task execution (`apps/backend/tests/integration/`).
- **End-to-End Tests:** Playwright testing multi-step browser journeys across the web applications (`apps/web-customer/e2e/`).
- **Type Checking:** `pnpm type-check` (covering packages, `web-admin`, `web-customer`, and `mobile`) and `mypy` / `pyright` for Python.
- **Mobile Tests:** `pnpm --filter mobile type-check`, `pnpm --filter mobile lint`, and `pnpm --filter mobile test` (`Vitest`).
- **Linting:** `ruff check` (clean Python) and `pnpm lint` (clean TypeScript/ESLint).

## 2.1 Mandatory Test-Before-Promotion Law
- No release may be approved or promoted to `PROD` without recorded passing `QA` automated/regression test gates (`PlatformTestRun.status == 'PASSED'`) linked to the release manifest.

## 3. Mandatory Tenant Isolation Regression Tests
Every database mutation or authorization change must execute automated RLS isolation tests:
1. Verify User A from Tenant 1 cannot read, modify, or delete entities belonging to Tenant 2.
2. Verify executing queries without setting `app.current_tenant_id` returns zero records or raises an RLS security exception.
3. Verify agency users scoped to Client Brand X cannot access Client Brand Y under the same tenant account.

## 4. Regression & Bug Fix Verification
- Every bug fix must be accompanied by a reproducing regression test that fails before the fix and passes after the fix.

## 5. Email, OTP & Reusable UI Verification
- Automated backend & E2E tests for verification OTPs, password resets, or transactional emails must capture messages via the local dev SMTP inbox (`http://localhost:8025/api/v1/messages`), parse the OTP/body dynamically, test expiry/invalid/max-attempt/resend-cooldown/rate-limit paths, and never send live customer emails or hardcode OTPs in app logic.
- Reusable table/list modules must verify search, filter, sort preservation across page changes, configurable `page_size` (`10`/`20`/`50`/`100`), loading/empty/error states, and mobile responsiveness.
