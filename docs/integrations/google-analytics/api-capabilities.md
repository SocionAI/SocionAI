# Google Analytics 4 API Capabilities & Constraints (`INT-GA4-CAP`)

**Verified Source:** Official Google Developers documentation (`analyticsdata.googleapis.com/v1beta`, `analyticsadmin.googleapis.com/v1beta`)

---

## 1. API Versions & Stability

| API Surface | Base URL | Active Version | Notes |
|---|---|---|---|
| **Google Analytics Data API** | `https://analyticsdata.googleapis.com` | `v1beta` | Stable channel for `runReport`, `batchRunReports`, `runRealtimeReport`, `getMetadata`, `checkCompatibility`. |
| **Google Analytics Admin API** | `https://analyticsadmin.googleapis.com` | `v1beta` (default) | Stable channel for `accountSummaries.list`, `properties`, `dataStreams`, `customDimensions`, `customMetrics`, `keyEvents`, `googleAdsLinks`, `dataRetentionSettings`. (`v1alpha` reserved for preview resources such as rollup/subproperties or BigQuery links). |

---

## 2. OAuth 2.0 Scopes (Least Privilege)

| Scope | Usage in SocionAI | Requested by Default? |
|---|---|---|
| `https://www.googleapis.com/auth/analytics.readonly` | All account/property discovery, Admin read-only metadata, Standard/Realtime/Custom reporting | Yes |
| `https://www.googleapis.com/auth/analytics.edit` | Configuration mutations | No (blocked unless explicitly reauthorized + confirmed) |
| `openid`, `email` | Google identity display metadata | Optional |

---

## 3. Verified Supported Capabilities

- **Account & Property Discovery:** `accountSummaries.list` returning accessible GA accounts and child GA4 properties with currency, timezone, property type, industry category, and service level (`STANDARD` vs `360`).
- **Admin Metadata Discovery (Read-Only):** `dataStreams` (Web `G-...`, iOS, Android Firebase), `customDimensions`, `customMetrics`, `keyEvents`, `googleAdsLinks`, and `dataRetentionSettings`.
- **Standard Historical Reports (`runReport`):** Acquisition, Engagement, User Behavior/Geo/Devices, Key Events (`keyEvents`), and conditional E-commerce (`ecommercePurchases`, `purchaseRevenue`, `itemsPurchased`, `itemName`) with `"returnPropertyQuota": true`.
- **Realtime Analytics (`runRealtimeReport`):** Trailing 30 minutes (60 minutes for Analytics 360) over restricted realtime dimensions/metrics.
- **Custom Report Validation (`getMetadata` & `checkCompatibility`):** Validates compatibility of custom dimensions/metrics and rejects invalid scope mixtures.

---

## 4. Explicitly Unsupported & Restricted Capabilities

| Capability | Reason / Policy | SocionAI Enforcement |
|---|---|---|
| Raw PII Export (`userId`, `clientId`, `email`, `ipAddress`) | Prohibited by Google Analytics Terms of Service | Rejected (`422 GA4_PROHIBITED_PII_FIELD`) |
| Deprecated Universal Analytics Fields (`ga:*`, legacy UA goals) | Universal Analytics sunset; GA4 Data API v1beta schema only (`keyEvents`) | Rejected (`422 GA4_DEPRECATED_UA_FIELD`) |
| Automatic Property Config Mutation | Risk of unconfirmed site analytics loss | Blocked (`422 GA4_ADMIN_CONFIRMATION_REQUIRED` / `403 GA4_EDIT_SCOPE_REQUIRED`) |
| Native Webhook Push Events | GA4 offers no HTTP push webhooks for report completions | `POLLING_ONLY` (`3600s` Celery `sync` queue) |
| Item Dimension + Session Bounce Mixing | Incompatible GA4 scopes (`itemName` + `bounceRate`) | Rejected (`422 GA4_INCOMPATIBLE_SCOPE_COMBINATION`) |
