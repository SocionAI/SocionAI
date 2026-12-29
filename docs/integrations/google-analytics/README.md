# Google Analytics 4 (GA4) Integration Documentation (`Prompt 26`)

**Provider Key:** `google_analytics`  
**APIs:** Google Analytics Data API (`v1beta`) & Google Analytics Admin API (`v1beta`)  
**Default Sync Cadence:** `3600s` (1 hour) via Celery `sync` queue  

---

## Documentation Index

| Document | Scope |
|---|---|
| [`api-capabilities.md`](./api-capabilities.md) | Verified endpoints, OAuth scopes, quotas, unsupported behaviors & constraints |
| [`google-cloud-configuration.md`](./google-cloud-configuration.md) | Google Cloud API enablement & OAuth client setup |
| [`oauth-setup.md`](./oauth-setup.md) | OAuth 2.0 PKCE flow, token refresh, AES-256-GCM storage & revocation |
| [`account-and-property-setup.md`](./account-and-property-setup.md) | Account summaries, multi-website property/branch mapping |
| [`data-api-reporting.md`](./data-api-reporting.md) | Standard, Acquisition, Engagement, Behavior, Key Events & conditional E-commerce reports |
| [`admin-api.md`](./admin-api.md) | Read-only Data Streams, Custom Dimensions/Metrics, Retention & Mutation Guard |
| [`realtime-reporting.md`](./realtime-reporting.md) | Isolated trailing-30m `runRealtimeReport` schema & quota separation |
| [`custom-reports.md`](./custom-reports.md) | `checkCompatibility` validation, saved report definitions & CSV exports |
| [`dimensions-and-metrics.md`](./dimensions-and-metrics.md) | Supported GA4 fields vs deprecated Universal Analytics & PII prohibitions |
| [`quotas-and-limits.md`](./quotas-and-limits.md) | Core vs Realtime token budgets (`returnPropertyQuota=true`) & SocionAI plan limits |
| [`google-ads-linkage.md`](./google-ads-linkage.md) | Cross-provider Google Ads attribution separation without double counting |
| [`security-and-compliance.md`](./security-and-compliance.md) | PostgreSQL RLS, RBAC, PII prohibition, CSV neutralization & audit trails |
| [`troubleshooting.md`](./troubleshooting.md) | Resolving 403 property permissions, thresholding, latency & 429 quota limits |
| [`testing.md`](./testing.md) | Offline sandbox scenarios, Pytest, Vitest & Playwright E2E coverage |
