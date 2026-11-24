# End-to-End (E2E) Automation Testing & HTML Evidence Guide

**Document ID:** `ENG-E2E-2026-001`  
**Classification:** Full-Stack Verification & Reporting Runbook  
**Tools:** Pytest + HTTPX (Backend Real-Service E2E), Playwright Chromium (Frontend Web Portals), Unified HTML Reporter (`scripts/testing/generate_e2e_report.py`)  

---

## 1. Test Coverage Matrix

| Layer | Suite Location | Scope Verified |
| :--- | :--- | :--- |
| **Backend Infra & Worker** | `apps/backend/tests/e2e/test_e2e_infra_and_worker.py` | Live `/health/live`, `/health/ready`, `/health/storage`, AWS SigV4 Silo/MinIO S3 PUT/GET round-trip, real Celery Redis async task execution, PostgreSQL 16 `ENABLE + FORCE ROW LEVEL SECURITY` catalog check |
| **Backend API Lifecycle** | `apps/backend/tests/e2e/test_e2e_auth_tenancy_billing_business.py` | Bootstrap admin, auth register/login/me/refresh/logout, feature catalogue, plans, coupons, checkout, two-phase quota reserve/confirm/release, invoices, billing profile, invitations, teams, agency delegation, businesses, branches, operating hours, product catalogue & branch overrides, customer brand kit, internal verification, integrations readiness, org suspend/reinstate, audit logs, cross-tenant 403/404 isolation |
| **Admin Web Console (:3000)** | `tests/e2e/playwright/admin-portal.spec.ts` | DAMCO light/dark knockout logo switch, Platform Admin sign-in, live PostgreSQL/Redis/S3 readiness UI badges, Celery job dispatch to `SUCCESS`, Plan/Coupon/Feature Catalogue management, taxonomy seeding, organization suspend/reinstate + audit trail, sign out, zero runtime console/page errors |
| **Customer & Agency Portal (:3001)** | `tests/e2e/playwright/customer-portal.spec.ts` | DAMCO logo dark toggle, customer registration, workspace summary, multi-org creation & switcher, team creation, member invitation, plan checkout with promo coupon, usage quota ledger, tax invoices, billing profile, business/branch/brand kit creation, verification submission, cancellation scheduling, browser cross-tenant isolation check (Tenant B cannot see Tenant A entities), zero runtime console/page errors |

---

## 2. Quickstart: 1-Command Automated Execution (Recommended)

From the repository root in Windows PowerShell:

```powershell
# Runs Docker infra + Alembic migrations + Admin seed + Backend E2E + Playwright E2E + Combined HTML Report
.\enterprise.ps1 -Action e2e -OpenBrowser
```

To execute unit/integration tests and static quality gates (Ruff, Pytest unit/integration, ESLint, TypeScript `tsc`, Vitest, `cspell`):

```powershell
.\enterprise.ps1 -Action test
```

To validate PowerShell AST syntax, `docker-compose.yml`, `.env.example`, and Dockerfiles:

```powershell
.\enterprise.ps1 -Action validate
```

---

## 3. Manual Step-by-Step Automation Execution

### Step 1: Start Infrastructure & Apply Migrations
```powershell
docker compose up -d --wait db redis minio
.\enterprise.ps1 -Action migrate
```

### Step 2: Start Backend API, Celery Worker, Admin Portal & Customer Portal
Use the unified orchestrator (or run each in its own terminal):

```powershell
.\enterprise.ps1 -Action start -NoBrowser
```

Manual terminals alternative:
```powershell
# Terminal 1 — FastAPI Backend (port 8000)
$env:PYTHONPATH = "apps/backend"
.\.venv\Scripts\uvicorn.exe app.main:app --app-dir apps/backend --host 0.0.0.0 --port 8000

# Terminal 2 — Celery Worker
$env:PYTHONPATH = "apps/backend"
.\.venv\Scripts\celery.exe --workdir apps/backend -A app.core.celery_app worker --pool=solo -l info -Q default,publishing,ai_gen,sync

# Terminal 3 — Admin Portal (port 3000)
pnpm --filter web-admin dev --port 3000

# Terminal 4 — Customer Portal (port 3001)
pnpm --filter web-customer dev --port 3001
```

### Step 3: Ensure Deterministic Platform Admin Account
```powershell
.\.venv\Scripts\python.exe scripts/testing/ensure_e2e_admin.py admin@damco.example.com AdminPass123!
```

### Step 4: Run Backend & Frontend E2E Suites
```powershell
# 1. Backend Real-Service E2E Suite (writes reports/e2e/evidence/backend_evidence.json)
$env:PYTHONPATH = "apps/backend"
$env:E2E_EVIDENCE_DIR = "reports\e2e\evidence"
.\.venv\Scripts\pytest.exe apps/backend/tests/e2e -v --junitxml=reports/e2e/evidence/backend-e2e-junit.xml

# 2. Frontend Playwright E2E Suite (writes reports/playwright-results.json + screenshots)
# First-time browser binary download: pnpm exec playwright install chromium --with-deps
pnpm test:e2e

# 3. Generate Standalone Combined HTML Evidence Report
pnpm test:e2e:report
```

---

## 4. Report Outputs & Evidence Artifacts

| Artifact Path | Description |
| :--- | :--- |
| `reports/e2e/e2e_report.html` | **Master Standalone HTML Report:** DAMCO-branded executive dashboard combining Backend infra/RLS/isolation tables, HTTP API trace ledger, JUnit test metrics, Playwright spec results, and inline base64-embedded browser screenshots |
| `reports/e2e/evidence/backend_evidence.json` | Raw structured API traces (`method`, `path`, `status_code`, `elapsed_ms`), infra probes, and isolation checks |
| `reports/e2e/evidence/screenshots/*.png` | Full-page visual browser captures from key Admin & Customer Portal E2E milestones |
| `reports/playwright-html/index.html` | Native Playwright interactive trace/timeline report (`pnpm exec playwright show-report reports/playwright-html`) |
| `reports/playwright-results.json` | Machine-readable Playwright JSON execution summary |
| `reports/e2e/evidence/backend-e2e-junit.xml` | Pytest JUnit XML report for CI ingestion |
