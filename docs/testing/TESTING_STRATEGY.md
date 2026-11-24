# Quality Assurance & Automated Testing Strategy

**Document ID:** `ENG-TEST-001`  
**Classification:** Quality Engineering & Verification Standard  
**Frameworks:** Pytest, Vitest, Playwright, Testcontainers  

---

## 1. Testing Pyramid & Quality Gates

```mermaid
flowchart TD
    E2E["1. End-to-End Tests (10%)<br/>Playwright (Complete Web & API Journeys)"]
    INT["2. Integration & RLS Tests (30%)<br/>Pytest + Testcontainers (Postgres 16 + Redis 7)"]
    UNIT["3. Unit & Component Tests (60%)<br/>Pytest (FastAPI Modules) & Vitest (React Components)"]

    E2E --> INT --> UNIT
```

---

## 2. Mandatory Tenancy Isolation Regression Tests

Every pull request must pass automated RLS isolation verification tests:
1. `test_tenant_cannot_read_sibling_posts`: User A from Tenant 1 queries `/api/v1/publishing/posts`; verifies zero records from Tenant 2 are returned.
2. `test_rls_blocks_direct_sql_injection`: Direct parameterized SQL execution without setting `app.current_tenant_id` must return zero records or raise an RLS permission exception.
3. `test_agency_user_cross_brand_scoping`: Verifies that an agency user assigned to Brand X cannot access Brand Y's analytics.

---

## 3. Automated Test Command Reference

- **Backend Unit & Integration Tests:** `uv run pytest apps/backend/tests --ignore=apps/backend/tests/e2e -v --cov=app`
- **Backend Real-Service E2E Tests:** `uv run pytest apps/backend/tests/e2e -v`
- **Frontend Unit & Component Tests:** `pnpm -r --filter "./apps/web*" test`
- **End-to-End Browser Tests (Playwright):** `pnpm test:e2e`
- **Full-Stack E2E + Unified HTML Evidence Report:** `.\enterprise.ps1 -Action e2e` (see [`docs/testing/E2E_TESTING_GUIDE.md`](file:///d:/scratch/Social_Media_Tool/docs/testing/E2E_TESTING_GUIDE.md))
- **TypeScript Type Verification:** `pnpm type-check`
- **Python Linting & Formatting:** `uv run ruff check apps/backend scripts`
