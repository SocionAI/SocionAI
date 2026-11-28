# Testing Guide (`google_ads`)

## Zero-Spend Testing Guarantee

- Automated tests execute with `ENABLE_SANDBOX_MODE=true` using deterministic HTTP/adapter mocks and **never** invoke live `googleads.googleapis.com` spend-generating mutations or activate real advertising campaigns.

## Test Suites

- **Validators (`test_validators.py`):** Customer ID formatting, micros math, campaign/bidding matrix, EU political ad declaration, RSA limits & SSRF URLs, keyword match types, GAQL compatibility, and spend confirmation guards.
- **REST Client (`test_client.py`):** `listAccessibleCustomers`, `googleAds:search` + `pageToken` pagination, `searchStream` chunk parsing, `login-customer-id` & masked optional legacy `developer-token` headers, and `RESOURCE_EXHAUSTED` / `RESOURCE_TEMPORARILY_EXHAUSTED` error mapping.
- **Adapter (`test_adapter.py`):** OAuth PKCE authorization URL, token exchange/refresh/revoke, MCC hierarchy discovery, health check scenarios (`healthy`, `rate_limited_daily`, `unauthorized`, `suspended_account`, `test_only_restricted`).
- **Service & RBAC (`test_service.py`):** Spend-affecting confirmation blocking `ENABLED` / budget increases without explicit confirm + `GOOGLE_ADS_BUDGETS_APPROVE`, `PERFORMANCE_MAX` keyword/ad-group rejection, multi-currency aggregation block, idempotency keys, and entitlements.
- **API Router (`test_router.py`):** `/api/v1/integrations/google-ads/*` envelopes, RFC 7807 validation errors, conversion read-only discovery, `422 UNSUPPORTED_PROVIDER_OPERATION`.
- **Multi-Tenant RLS (`test_rls.py`):** Cross-tenant isolation across accounts/campaigns/budgets/ads/reports and migration `20261125_0015` `ENABLE + FORCE ROW LEVEL SECURITY` checks.
- **Frontend & E2E (`google_ads.test.tsx`, `test_e2e_google_ads_integration.py`, `customer-portal.spec.ts`):** UI rendering, spend confirmation dialog, live FastAPI+DB+Redis E2E, and Playwright Chromium screenshot capture (`10f4-customer-google-ads.png`).
