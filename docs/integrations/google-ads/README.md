# Google Ads API v26 Integration Guide

**Provider Key:** `google_ads`  
**API Version:** Google Ads REST API `v26` (`v26.2` minor compatible, configurable via `GOOGLE_ADS_API_VERSION`)  
**Authentication:** Google OAuth 2.0 + PKCE (`https://www.googleapis.com/auth/adwords`) + Google Cloud Project Access Level (+ optional legacy `GOOGLE_ADS_DEVELOPER_TOKEN` secret)  
**Sync Model:** Hourly incremental GAQL polling (`3600s` default) via `GoogleAdsService` (no push spend webhooks exist)  

---

## Architecture Overview

```mermaid
flowchart LR
    WEB["Customer Portal<br/>GoogleAdsPanel.tsx"] --> API["FastAPI Router<br/>/api/v1/integrations/google-ads/*"]
    API --> SVC["GoogleAds Domain Service<br/>RBAC + RLS + Spend Confirmation Guards"]
    SVC --> VAULT["TokenVaultService<br/>AES-256-GCM Unique 12B IV"]
    SVC --> ADP["GoogleAdsAdapter<br/>Live REST v26 or Sandbox Mock"]
    BEAT["Celery Beat (3600s)"] --> WORK["Celery Sync Queue<br/>Accounts, Campaigns, Budgets, Conversions & GAQL Metrics"]
    WORK --> SVC
```

## Documentation Index

1. [api-capabilities.md](./api-capabilities.md) — Verified capabilities, unsupported operations, and v26 constraints
2. [oauth-setup.md](./oauth-setup.md) — Google Cloud OAuth 2.0 PKCE setup and token refresh
3. [developer-token-setup.md](./developer-token-setup.md) — September 9, 2026 developer token sunset & legacy configuration
4. [google-ads-access-levels.md](./google-ads-access-levels.md) — Test, Explorer, Basic, and Standard Cloud Project tiers & RMF rules
5. [manager-account-setup.md](./manager-account-setup.md) — MCC hierarchy discovery and `login-customer-id` header routing
6. [account-connection.md](./account-connection.md) — Customer selection, Business/Branch mapping, health, and revocation
7. [campaign-management.md](./campaign-management.md) — Search, Display, Shopping, Video, Performance Max, Demand Gen, and EU political ad rules
8. [budget-and-bidding.md](./budget-and-bidding.md) — Exact micros math, compatible bidding strategies, and spend-affecting confirmations
9. [ads-and-assets.md](./ads-and-assets.md) — RSA, RDA, Video creative validation & `PENDING_REVIEW` honesty
10. [reporting-and-gaql.md](./reporting-and-gaql.md) — `GoogleAdsService` search/searchStream, pagination, metrics/segments, and currency rules
11. [conversion-tracking.md](./conversion-tracking.md) — Read-only `conversion_action` discovery & Google Tag / GTM prerequisites
12. [quotas-and-limits.md](./quotas-and-limits.md) — Daily operation budgets, QPS bursts (`RESOURCE_EXHAUSTED`), and backoff
13. [security-and-compliance.md](./security-and-compliance.md) — AES-256-GCM, SSRF defense, RBAC, tenant RLS, and audit logs
14. [troubleshooting.md](./troubleshooting.md) — Common errors (`TEST_ACCOUNT_ONLY`, `NOT_ADS_USER`, permission & currency blocks)
15. [testing.md](./testing.md) — Unit, contract, RLS, Playwright, and zero-spend sandbox testing

> **Scope & Boundaries:** Google Ads remains strictly decoupled from Google Analytics (GA4), while contributing campaigns and metrics to SocionAI's shared integration reporting and calendar summaries. `apps/mobile/` is absent from the current monorepo and prepared via versioned `/api/v1/integrations/google-ads/*` endpoints and `@socion/ts-types`.
