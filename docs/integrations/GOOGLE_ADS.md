# Google Ads API v26 Integration Architecture

**Document ID:** `INT-GADS-001`  
**Classification:** Paid Advertising Channel Specification  
**API Target:** Google Ads API (`v26` / `v26.2`, configurable via `GOOGLE_ADS_API_VERSION`)  
**Lifecycle Status:** Implemented (Prompt 25 — Sandbox Verified & Live-Ready Pending Cloud Project Production Approval)  

---

## 1. Architecture, Cloud Project Access & Manager Hierarchies (MCC)

Unlike legacy pre-2026 integrations that relied on Manager Account developer tokens, Google **sunset developer tokens on September 9, 2026**. API access levels (`TEST`, `EXPLORER`, `BASIC`, `STANDARD`) and daily operation quotas are now managed at the **Google Cloud Project** level holding the OAuth Client ID. SocionAI retains optional, strictly redacted support for legacy `GOOGLE_ADS_DEVELOPER_TOKEN` environment configuration during enterprise transition while treating Cloud Project access and OAuth 2.0 (`https://www.googleapis.com/auth/adwords`) as the primary authorization contract.

```mermaid
flowchart TD
    subgraph GoogleAdsHierarchy["Google Ads Account Hierarchy"]
        MCC["Manager Account (MCC)<br/>login-customer-id Header"]
        CLIENT1["Customer Account A (USD / Search & PMax)"]
        CLIENT2["Customer Account B (EUR / Display & Demand Gen)"]
        MCC --> CLIENT1 & CLIENT2
    end

    APP["SocionAI FastAPI Backend<br/>GoogleAdsAdapter (v26 REST + GAQL)"] -->|"OAuth 2.0 PKCE + Optional Legacy Dev Token"| MCC
```

Full setup, GAQL, spend-safety, RBAC, troubleshooting, and testing guides reside under [`docs/integrations/google-ads/README.md`](./google-ads/README.md) and [`api-capabilities.md`](./google-ads/api-capabilities.md).

---

## 2. Authentication, Access Levels & Daily Quotas

- **OAuth 2.0 Scope:** `https://www.googleapis.com/auth/adwords` (plus optional `openid`, `email`), PKCE `S256`, `access_type=offline`, encrypted via `TokenVaultService` (AES-256-GCM with unique 12-byte IVs).
- **Cloud Project Access Tiers:**
  - *Test:* `15,000` ops/day against Google Ads Test Accounts only.
  - *Explorer:* `2,880` ops/day (production) / `15,000` ops/day (test).
  - *Basic:* `15,000` ops/day (production & test, requires brand verification).
  - *Standard:* Unlimited ops/day (manual review + RMF compliance).
- **Sync Cadence:** Hourly incremental GAQL polling (`3600s` default) with `GoogleAdsSyncCheckpoint` pagination and `RESOURCE_EXHAUSTED` / `RESOURCE_TEMPORARILY_EXHAUSTED` exponential backoff.

---

## 3. Core Operational Features & Spend Safeguards

1. **Multi-Level GAQL Performance & Comparative Reporting:** Account, Campaign, Ad Group, Ad, and Keyword reporting (`impressions`, `clicks`, `cost_micros`, `average_cpc_micros`, `ctr`, `conversions`, `conversions_value`, `cost_per_conversion_micros`, `roas`) stored with exact 64-bit integer **micros** and strict single-currency guarantees.
2. **Campaign, Ad Group, RSA & Keyword Lifecycle:** Enforces channel compatibility (`SEARCH`, `DISPLAY`, `SHOPPING`, `VIDEO`, `PERFORMANCE_MAX` AssetGroups, `DEMAND_GEN`), mandatory `contains_eu_political_advertising`, and strict RSA character/path bounds (`3..15` headlines `<=30`, `2..4` descriptions `<=90`).
3. **Spend-Affecting Safeguards:** All new campaigns default to `PAUSED` (`PENDING_APPROVAL`). Activation to `ENABLED` or budget increases enforce `google_ads:budgets_approve` RBAC, configurable `GOOGLE_ADS_MAX_DAILY_BUDGET_MICROS` ceilings, explicit user confirmation (`confirm_spend_action=True`), and immutable audit logging.
4. **Read-Only Conversion Action Discovery:** Syncs `conversion_action` metadata cleanly while documenting Google Tag / GTM / Enhanced Conversions prerequisites.
