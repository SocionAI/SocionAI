# Google Analytics 4 (GA4) Integration Architecture

**Document ID:** `INT-GA4-001`  
**Classification:** Digital Analytics & Attribution Specification  
**API Target:** Google Analytics Data API (`v1beta`) & Admin API (`v1beta`)  
**Lifecycle Status:** Implemented (Prompt 26 — Sandbox Verified & Live-Ready Pending Google Cloud Configuration)  

---

## 1. Architecture, Admin Discovery & Reporting Pipeline

SocionAI separates `google_analytics` from `google_ads` (Prompt 25) while enabling linked read-only attribution comparison via Admin API `googleAdsLinks`. Full setup, Data API presets, Realtime isolation, custom compatibility builder, quotas, RBAC, troubleshooting, and testing guides reside under [`docs/integrations/google-analytics/README.md`](./google-analytics/README.md) and [`api-capabilities.md`](./google-analytics/api-capabilities.md).

```mermaid
sequenceDiagram
    autonumber
    actor Customer as SocionAI Operator
    participant UI as Customer Web UI (GoogleAnalyticsPanel)
    participant API as FastAPI Backend (GoogleAnalyticsAdapter)
    participant Admin as GA4 Admin API v1beta
    participant Data as GA4 Data API v1beta

    Customer->>API: OAuth 2.0 PKCE Connect (analytics.readonly)
    API->>Admin: accountSummaries.list + dataStreams + googleAdsLinks
    Admin-->>API: Accessible Properties, Currencies, Timezones, Ads Links
    API->>Data: runReport / runRealtimeReport (returnPropertyQuota=true)
    Data-->>API: Dimensioned metrics + thresholding + quota telemetry
    API-->>UI: Normalized source-preserving reports & CSV exports
```

---

## 2. Standardized UTM Tagging Protocol

The post composer automatically injects standardized UTM parameters to all external links:
- `utm_source`: Target network name (`google_business_profile`, `meta_facebook`, `meta_instagram`, `linkedin`, `x_twitter`).
- `utm_medium`: Standardized as `social_organic` (or `social_paid` for ad campaigns).
- `utm_campaign`: Sanitized, URL-safe campaign slug (`summer_promo_2026`).
- `utm_content`: Unique post ID (`post_e2f7b8a1`) for granular single-post attribution.

---

## 3. Confirmed vs Unsupported Capabilities

### Confirmed Capabilities:
- ✅ Query core GA4 metrics: active users, new users, sessions, average session duration, conversion rate, purchase revenue.
- ✅ Filter analytics by specific connected landing page URLs.
- ✅ Aggregate multi-channel social referral traffic in a single comparative chart.

### Unsupported Capabilities:
- ❌ **Real-Time Raw Event Stream:** GA4 Data API provides batched data; standard reports experience a 24-to-48 hour data processing latency from Google's backend.
- ❌ **User-Level De-Anonymization:** Google prohibits exporting personally identifiable data (PII) from GA4.
