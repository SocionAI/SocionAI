# ADR-0006: Google Ads API v26 Integration, Project Access Tiers & Spend Safeguards

**Document ID:** `ADR-0006` (Master Log ID: `ADR-0009`)  
**Date:** 2026-11-27  
**Status:** Accepted  

---

## Context

The platform requires a production-grade Google Ads API integration supporting customer & MCC account discovery, campaign lifecycle management, budgets/bidding, ad groups/creatives, keywords/targeting, conversion action discovery, and GAQL reporting while protecting customers from unauthorized ad spend and mixed-currency math. Official Google documentation also established that Google Ads Developer Tokens were sunset on September 9, 2026 in favor of Google Cloud Project-level access controls (`v26` current release).

## Decisions

1. **Google Ads API v26 REST + Cloud Project Tier Model:** Pin default endpoint to `https://googleads.googleapis.com/v26` (`GOOGLE_ADS_API_VERSION`), track `GOOGLE_ADS_PROJECT_ACCESS_LEVEL` (`TEST`/`EXPLORER`/`BASIC`/`STANDARD`), support MCC `login-customer-id` traversal, and retain optional legacy `GOOGLE_ADS_DEVELOPER_TOKEN` header support strictly redacted server-side.
2. **Default-Paused Campaigns & Spend Confirmation Guard:** All newly created campaigns start in `PAUSED` / `PENDING_APPROVAL`. Campaign activation (`ENABLED`) and budget increases enforce `google_ads:budgets_approve`, `confirm_spend_action=True`, budget ceilings (`GOOGLE_ADS_MAX_DAILY_BUDGET_MICROS`), and audit trails.
3. **Exact Micros & Single-Currency Reporting:** Store `amount_micros` / `cost_micros` as 64-bit `BigInteger` (`1 unit = 1,000,000 micros`) and reject multi-currency aggregation unless grouped explicitly by `currency_code`.
4. **Strict Channel Compatibility & PMax Separation:** Enforce channel-type constraints (`PERFORMANCE_MAX` uses AssetGroups rather than keyword AdGroups; mandatory `contains_eu_political_advertising`; newly created ads remain `PENDING_REVIEW`).
5. **Hourly Incremental GAQL Polling (`3600s`):** Use `GoogleAdsSyncCheckpoint` on the Celery `sync` queue and `RESOURCE_EXHAUSTED` vs `RESOURCE_TEMPORARILY_EXHAUSTED` exponential backoff to respect Explorer/Basic daily quotas, while keeping `google_ads` strictly separate from `google_analytics`.

## Consequences

- Prevents runaway ad spend, currency mixing bugs, incompatible GAQL/campaign payloads, and accidental token/secret leaks.
- Ready for zero-cost offline CI/E2E via `GoogleAdsAdapter(sandbox_mode=True)` and seamless live Cloud Project credential activation.
