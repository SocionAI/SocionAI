# TEST EXECUTION REPORT

- **Execution Date:** 2026-12-16
- **Commit:** `d734a57`
- **Python Runtime:** `3.15.2` (`.local/venv-latest/Scripts/python.exe`)
- **Node / pnpm Runtime:** `v26.13.1` / `12.25.1` (`.local/tools/`)

---

## 1. Executed Checks & Observed Results

| Check | Exact Command | Result | Details |
|---|---|---|---|
| **Backend Linter** | `.local\tools\uv-0.13.10\bin\uv.exe run --project apps/backend ruff check apps/backend` | **PASSED** | `All checks passed!` (0 errors) |
| **JS/TS Lint** | `pnpm lint` (with local Node/pnpm on `PATH`) | **PASSED** | `5 successful, 5 total` (`@socion_ai/ts-types`, `@socion_ai/ui`, `mobile`, `web-admin`, `web-customer`) |
| **JS/TS Type-Check** | `pnpm type-check` (with local Node/pnpm on `PATH`) | **PASSED** | `5 successful, 5 total` |
| **Spell Check** | `.local\tools\pnpm-12.25.1\native\pnpm.exe cspell` | **PASSED** | `Files checked: 1029, Issues found: 0 in 0 files.` |
| **Production Builds** | `pnpm build` (with local Node/pnpm on `PATH`) | **PASSED** | `3 successful, 3 total` (`web-admin`, `web-customer` Next.js 16.4.6; `mobile` Android Hermes bundle `2.6MB`) |
| **JS/TS Unit Tests** | `pnpm test` (`turbo run test`) | **PASSED** | **246/246 passed** (`@socion_ai/ui`: 44/9 files, `mobile`: 45/7 files, `web-admin`: 35/12 files, `web-customer`: 122/27 files, `@socion_ai/ts-types`: ok) |
| **Backend Unit & Integration** | `.local\venv-latest\Scripts\python.exe -m pytest apps/backend/tests -q --tb=short --ignore=apps/backend/tests/e2e` | **PASSED** | **881/881 passed** (`[100%]`, exit code 0, 1m21s) |
| **Security & RLS Subset** | `.local\venv-latest\Scripts\python.exe -m pytest apps/backend/tests/test_tenant_isolation.py apps/backend/tests/test_security_stabilization.py apps/backend/tests/test_database_role_safety.py -v --tb=short` | **PASSED** | **70/70 passed** in 3.50s |
| **Ops Script Pytest** | `.local\venv-latest\Scripts\python.exe -m pytest scripts/testing/tests -q --tb=short` | **PASSED** | **176 passed, 84 subtests passed** in 165.34s |
| **PowerShell Ops Suite** | `.\scripts\operations\Test-EnterpriseOperations.ps1` | **PASSED** | **103 cases; 0 failures** |
| **Infra Static Check** | `.\scripts\validate_infrastructure.ps1` | **PASSED** | All PS AST syntax, `.env` template keys, file presence, and DEV/QA/PROD Compose checks passed |
| **Alembic Migration State** | `.local\venv-latest\Scripts\python.exe -m alembic -c apps/backend/alembic.ini heads` & `current` | **PASSED** | Single linear head `20261215_0030 (head)` matches live DB |
| **Service Health & Env** | `.\enterprise.ps1 -Action health` & `-Action env-validate -TargetEnv local` | **PASSED** | All 9 Docker services healthy; local endpoints validated |
| **Playwright Responsive (Bare)** | `pnpm exec playwright test tests/e2e/playwright/responsive-layout.spec.ts --reporter=list` | **FAILED (GUARD)** | **0/24 passed**: blocked by `observeRealApi` ownership guard (`non-owned loopback storage`) because it was invoked outside `enterprise.ps1 -Action e2e` / `verify_portal_themes.ps1` |

---

## 2. Prior Same-Commit Checkpoint & Unexecuted Scopes

- **Prior Same-Commit (`d734a57`) Portal UI Check:** `reports/test-reports/portal-ui-20261215_231835-5286c13b6fe54d2987a62a296b3a79c3/results.json` recorded `PASSED` (`Isolated portal UI browser command`, mocked runtime metadata).
- **Unexecuted in This Audit:**
  - Full `enterprise.ps1 -Action e2e` (live-service Playwright E2E + `apps/backend/tests/e2e`) was not re-run to avoid disturbing the active Docker stack.
  - Native mobile APK/IPA builds (`eas build`) and physical device/emulator tests were not executed.
  - Live external social/ad/AI/payment provider tests were not executed (no live credentials).
- **Minor Warnings Observed:**
  - `oauth_popup.test.tsx`: React `act(...)` warning during state update test.
  - `scripts/testing/tests`: `PytestDeprecationWarning` for unset `asyncio_default_fixture_loop_scope` when invoked from repo root (already configured in `apps/backend/pyproject.toml`).
