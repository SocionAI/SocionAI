# Google Analytics 4 (GA4) Integration Architecture

**Document ID:** `INT-GA4-001`  
**Classification:** Digital Analytics & Attribution Specification  
**API Target:** Google Analytics Data API (v1beta) & Admin API (v1alpha)  
**Lifecycle Status:** Phase 3 Optimization Channel  

---

## 1. GA4 Data Pipeline & Attribution Model

The platform integrates with GA4 to close the loop between social media publishing and actual website footfall, lead generation, and e-commerce conversions:

```mermaid
sequenceDiagram
    autonumber
    actor Customer as Social Media User
    participant Social as Social Network (GBP, Meta, LinkedIn, X)
    participant Site as Client Website (with GA4 tag)
    participant GA4 as Google Analytics Data API
    participant App as Platform Analytics Engine

    Social->>Customer: Displays post with UTM-tagged URL
    Customer->>Site: Clicks link (?utm_source=meta&utm_medium=social&utm_campaign=summer_sale)
    Site->>GA4: Records session and subsequent purchase conversion
    
    Note over GA4,App: Daily Attribution Sync
    App->>GA4: Query runReport (Dimensions: sessionSourceMedium, campaign; Metrics: sessions, conversions)
    GA4-->>App: Conversion metrics attributed to campaign
    App->>App: Calculate blended Social ROI & render attribution dashboard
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
