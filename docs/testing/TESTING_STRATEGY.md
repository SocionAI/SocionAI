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

- **Backend Unit & Integration Tests:** `uv run pytest apps/backend/tests --ignore=apps/backend/tests/e2e -v --cov=app --cov-report=term` (`514` tests across Core Infrastructure, Celery sweeps, Email/OTP, Tenancy, Billing & Payment Gateways, Businesses, AI Studio, Omnichannel Integrations across all 10 providers, Content Publishing, Approval Workflows, Unified Inbox, Platform Ops/Releases, and Campaign Management)
- **Backend Real-Service E2E Tests:** `uv run pytest apps/backend/tests/e2e -v` (`21` suites covering PostgreSQL 16 + RLS, Redis 7.2, Celery Beat/Worker, MinIO S3, Mailpit `:8025`, Email OTP, and Omnichannel Campaign lifecycles)
- **Frontend & Shared Component Suites (`packages/ui`, `web-admin`, `web-customer`, `mobile`):** `pnpm test` (`77` Vitest tests across `26` test files covering `@socion/ui` hooks/tables/forms, Admin Control Center, Customer Portal panels/wizards/subtabs, and Mobile Expo navigation & store contracts)
- **End-to-End Browser Tests (Playwright):** `pnpm test:e2e` (`4` Chromium Playwright specs capturing `39` PNG evidence screenshots with zero flaky retries and zero console errors)
- **Full-Stack E2E + Unified HTML Evidence Report:** `.\enterprise.ps1 -Action e2e` (see [`docs/testing/E2E_TESTING_GUIDE.md`](file:///d:/GitHub/rakshakar/SocionAI/docs/testing/E2E_TESTING_GUIDE.md))
- **TypeScript Type Verification:** `pnpm type-check`
- **Python Linting & Formatting:** `uv run ruff check apps/backend scripts`
- **Email & OTP Local Capture Verification:** `apps/backend/tests/test_email_and_otp.py` + real-service E2E (`test_e2e_campaigns_and_otp.py`, including resend cooldown, incorrect OTP rejection & single-use replay protection) + Playwright live mail inbox `:8025` verification & forgot-password reset flow in `customer-portal.spec.ts`
- **Reusable UI Primitive Tests:** `packages/ui/src/__tests__/reusable_table_and_hooks.test.tsx` & `packages/ui/src/__tests__/ui_components_and_hooks.test.tsx` (`DataTable`, `Pagination`, `PageSizeSelector`, `useTableState`, `FilterBar`, `DateRangeFilter`, `MultiSelectFilter`, `ActiveFilterChips`, `FormPrimitives`, `ConfirmDialog`, `LazyMedia`, `useInfiniteQuery`, `useLazyLoad`, `LoadingStates`)
