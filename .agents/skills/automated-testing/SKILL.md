---
name: automated-testing
description: Enforces full-stack test automation across Pytest, Playwright, Testcontainers, mobile test runners, CI pipelines, and mandatory multi-tenant isolation suites.
---

# Automated Testing & Continuous Verification Skill

## Purpose
Governs test architecture, test writing, mocking standards, coverage thresholds, and automated test execution across the polyglot monorepo. Enforces the absolute law: **no feature is complete without verifiable automated test output.**

## When to Use
- When authoring unit, integration, or end-to-end test suites.
- When configuring `Testcontainers` for PostgreSQL 16 and Redis 7 test environments.
- When writing Playwright browser automation tests for `apps/web-admin/` or `apps/web-customer/`.
- When authoring cross-tenant RLS isolation regression suites.
- When verifying bug fixes and establishing regression test baselines.

## When Not to Use
- For reviewing code quality or architectural deviations without running tests (use `code-review`).
- For high-level requirements definition (use `product-discovery`).

## Required Documentation References
- [`docs/testing/TESTING_STRATEGY.md`](file:///d:/scratch/Social_Media_Tool/docs/testing/TESTING_STRATEGY.md)
- [`.agents/rules/testing.md`](file:///d:/scratch/Social_Media_Tool/.agents/rules/testing.md)
- [`docs/architecture/RECOMMENDATIONS.md`](file:///d:/scratch/Social_Media_Tool/docs/architecture/RECOMMENDATIONS.md)

---

## Testing Pyramid & Execution Workflow

```mermaid
flowchart TD
    CODE["New Feature or Bugfix"] --> CLEAN["1. Console Hygiene & cSpell<br/>Target: Eliminate all console warnings, deprecations & check spelling"]
    CLEAN --> UNIT["2. Unit Tests (Pytest / Vitest)<br/>Target: Pure business logic & DTO validation"]
    UNIT --> INT["3. Integration Tests (Pytest + Testcontainers)<br/>Target: FastAPI routes, DB transactions, Celery tasks"]
    INT --> RLS["4. Mandatory Tenant Isolation Test<br/>Target: Verify zero cross-tenant leakage under RLS"]
    RLS --> E2E["5. End-to-End Tests (Playwright)<br/>Target: Multi-step browser customer journeys"]
    E2E --> VERIFY["6. Report Verifiable Terminal Execution Output"]
```

### Core Testing Standards
0. **Pre-Testing Console Cleanliness & Spell Check (cSpell):**
   - Before executing automated test suites, inspect and resolve all console errors, deprecations, and unhandled warnings.
   - Run `npx cspell lint` across affected files and register any new domain-specific terms into `cspell.json`. Tests must execute against a clean console baseline.
1. **Pytest & Testcontainers Integration:**
   - Integration tests spin up ephemeral PostgreSQL 16 (with `pgvector`) and Redis 7 containers via `testcontainers-python`, guaranteeing tests run against production-parity database engines.
2. **Mandatory Tenant Isolation Regression Tests:**
   ```python
   async def test_tenant_isolation_prevents_cross_tenant_read(client_tenant_1, client_tenant_2):
       # Create post under Tenant 1
       post = await create_test_post(client_tenant_1, "Tenant 1 Post")
       
       # Query posts under Tenant 2
       response = await client_tenant_2.get("/api/v1/publishing/posts")
       assert response.status_code == 200
       post_ids = [p["id"] for p in response.json()["data"]]
       assert post["id"] not in post_ids, "CRITICAL: Cross-tenant data leakage detected!"
   ```
3. **Zero Test Fabrication Law:**
   - Never output "All tests passed" without executing the command and reporting real terminal results (counts, exit codes).
   - If tests fail, diagnose root causes, remediate code, and re-run until clean.
4. **Local Email Capture & OTP End-to-End Verification:**
   - Automated tests must never send real customer emails. Trigger OTP/verification/password-reset/notification emails through `EmailService` into the local capture server (`SMTP :1025`, HTTP inbox `http://localhost:8025/api/v1/messages`), fetch captured emails cleanly via HTTP helper, extract the OTP dynamically, and assert valid OTP, invalid OTP, expired OTP, max-attempt lock, resend cooldown, and rate-limit behavior.
5. **Reusable UI Pagination, Filter & Sort Testing:**
   - Component and E2E suites must test configurable `page_size` (`10`/`20`/`50`/`100`), search/filter/sort preservation across page switches, loading/empty/error states, and responsive mobile layouts.

## Standard Test Commands
- Backend Test Suite: `uv run pytest apps/backend/tests -v --cov=app`
- Web Component Tests: `pnpm -r --filter "./apps/web*" test`
- Playwright E2E Tests: `npx playwright test`
- Mobile Tests: `pnpm --filter mobile test`
