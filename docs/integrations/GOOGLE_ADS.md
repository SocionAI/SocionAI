# Google Ads API Integration Architecture

**Document ID:** `INT-GADS-001`  
**Classification:** Paid Advertising Channel Specification  
**API Target:** Google Ads API (v18)  
**Lifecycle Status:** Phase 3 Optimization Channel  

---

## 1. Google Ads API Architecture & Manager Accounts (MCC)

The integration interacts with Google Ads using **OAuth 2.0** and the official **Google Ads API v18**:

```mermaid
flowchart TD
    subgraph GoogleAdsHierarchy["Google Ads Enterprise Account Hierarchy"]
        MCC["Agency / Enterprise Manager Account (MCC)<br/>Holds Developer Token"]
        CLIENT1["Client Account A (Google Ads Customer ID)"]
        CLIENT2["Client Account B (Google Ads Customer ID)"]
        MCC --> CLIENT1 & CLIENT2
    end

    APP["Platform FastAPI Backend"] -->|OAuth 2.0 + Developer Token| MCC
```

---

## 2. Authentication & Developer Token Tiers

- **OAuth 2.0 Scope:** `https://www.googleapis.com/auth/adwords`
- **Developer Token Access Levels:**
  - *Test Accounts:* Can only make calls against dedicated test manager accounts.
  - *Basic Access:* Permits up to 15,000 operations per day across up to 2,000 accounts (Suitable for early SaaS).
  - *Standard Access:* Unlimited operations per day (Required for enterprise SaaS scale).

---

## 3. Core Operational Features

1. **Campaign Performance Ingestion:** Hourly sync of impressions, clicks, cost (micros converted to USD), conversions, cost-per-click (CPC), and return on ad spend (ROAS).
2. **AI Ad Copy Generator:** Generates responsive search ad (RSA) components conforming strictly to Google length limits:
   - *Headlines:* Max 30 characters each (generates up to 15 variants).
   - *Descriptions:* Max 90 characters each (generates up to 4 variants).
3. **Automated Budget Pacing Alerts:** Triggers notifications when a campaign exhausts more than 80% of its daily budget before 12:00 PM local time.

---

## 4. Confirmed vs Unsupported Capabilities

### Confirmed Capabilities:
- ✅ Query campaign, ad group, and keyword performance metrics.
- ✅ Ingest daily search query reports to identify negative keyword opportunities.
- ✅ Create and modify Responsive Search Ads in existing ad groups.
- ✅ Pause underperforming campaigns and adjust daily budget caps.

### Unsupported Capabilities:
- ❌ **Bypassing Policy Approval:** All created ads remain in `PENDING_REVIEW` until Google's internal automated review systems approve them.
- ❌ **Zero Spend Verification:** Cannot activate ad campaigns without valid billing payment methods linked in the target client Google Ads account.
