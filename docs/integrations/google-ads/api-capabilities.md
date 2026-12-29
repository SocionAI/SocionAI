# Google Ads API v26 Verified Capabilities & Limitations

**Source of Truth:** Official Google Ads API documentation (`developers.google.com`, verified against v26 / v26.2).  
**Provider Identifier:** `google_ads`

---

## 1. Prerequisites & Access Reality Check

- **OAuth Authorization Alone Is Insufficient:** Obtaining a valid `https://www.googleapis.com/auth/adwords` token only proves user consent. API requests still fail against production accounts unless the hosting **Google Cloud Project** holds **Explorer**, **Basic**, or **Standard** access level (`TEST` access permits Google Ads test accounts only).
- **Developer Token Sunset (September 9, 2026):** Developer tokens were officially sunset by Google on September 9, 2026 in favor of Google Cloud Project-level access controls. Legacy `developer-token` headers are optional and ignored on current servers (to be rejected in future major versions).
- **Account & User Eligibility:** Not every Google account is an Ads user (`USER_PERMISSION_DENIED`), and child accounts under a Manager Account (MCC) often require the `login-customer-id` header specifying the managing MCC customer ID.
- **Billing & Policy Enforcement:** Newly created campaigns default to `PAUSED` in SocionAI; Google accounts without valid billing cannot serve live impressions, and newly created ads enter `PENDING_REVIEW` regardless of API `200 OK` acceptance.

---

## 2. Verified Supported Capabilities

| Capability Key | Operation / Resource | Restrictions & Verified Details |
| :--- | :--- | :--- |
| `account.discovery` | `customers:listAccessibleCustomers` + `customer_client` GAQL | Returns directly accessible customer IDs and traverses MCC child hierarchies via `login-customer-id`. |
| `ads.campaigns.manage` | `campaigns:mutate` & GAQL `campaign` | Supports `SEARCH`, `DISPLAY`, `SHOPPING`, `VIDEO`, `PERFORMANCE_MAX`, and `DEMAND_GEN` with mandatory `contains_eu_political_advertising` in v25/v26. |
| `ads.budgets_bidding.manage` | `campaignBudgets:mutate` & campaign bidding fields | Uses integer micros (`1 unit = 1,000,000 micros`) and enforces channel-type compatibility (`MANUAL_CPC` invalid for PMax/Demand Gen). |
| `ads.groups_and_ads.manage` | `adGroups:mutate`, `adGroupAds:mutate` | Manages Search/Display/Shopping/Video/Demand Gen ad groups & RSA/RDA/Video creatives (`3..15` headlines `<=30`, `2..4` descriptions `<=90`). |
| `ads.keywords_targeting.manage` | `adGroupCriteria:mutate`, `campaignCriteria:mutate` | Supports positive keywords (`EXACT`/`PHRASE`/`BROAD`) for `SEARCH`, negative keywords, geo locations, languages, devices, and audiences. |
| `ads.reporting.gaql` | `googleAds:search` (`pageToken`) & `searchStream` | Fetches metrics (`impressions`, `clicks`, `cost_micros`, `conversions`, `conversions_value`, `ctr`, `average_cpc`, `cost_per_conversion`, derived `ROAS`) scoped cleanly per currency. |
| `ads.conversions.read` | GAQL `conversion_action` | Read-only discovery of conversion actions, category, status, counting type, and attribution metadata. |

---

## 3. Explicitly Unsupported Operations (`422 UNSUPPORTED_PROVIDER_OPERATION`)

| Operation Key | Why Unsupported |
| :--- | :--- |
| `ads.bypass_policy_review` | Google Ads API prohibits bypassing automated/human ad policy review (`PENDING_REVIEW`). |
| `ads.pmax_traditional_ad_groups` | Performance Max campaigns use `AssetGroup` and Search Themes; traditional keyword `AdGroup` creation is invalid. |
| `ads.webhooks.realtime_events` | Google Ads API provides no HTTP push webhooks for campaign spend, ad status, or conversion metrics; SocionAI polls hourly via Celery. |
| `ads.auto_install_tracking_tag` | Creating or modifying website gtag/GTM snippets directly from an API call without explicit tracking configuration is unsupported. |
| `ads.guaranteed_spend_enforcement` | Google Ads budgets are target pacing configurations, not guaranteed billing caps. |
