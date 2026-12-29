# Quotas, Rate Limits & Sync Resilience

## Google Ads Operation Accounting

- Each `googleAds:search` or `googleAds:searchStream` query consumes **1 API operation**.
- Each item inside a `*:mutate` `operations[]` array consumes **1 API operation** (capped at `10,000` operations per mutate request).
- **Explorer:** `2,880` operations/day against production accounts (`15,000`/day test).
- **Basic:** `15,000` operations/day.
- **Standard:** Unlimited operations/day (subject to QPS throttling).

## Error Differentiation & Backoff

- **`RESOURCE_EXHAUSTED` (Daily Quota Exhausted):** Do not hammer retries in a tight loop; log actionable Cloud Project tier warning (`BASIC` -> `STANDARD` upgrade needed) and halt polling until quota resets.
- **`RESOURCE_TEMPORARILY_EXHAUSTED` (QPS Burst / Short-Term Token Bucket):** Honors `retry-after` and triggers bounded exponential backoff with jitter via SocionAI resilience state (`ProviderRateLimitState`), strictly isolated per tenant and connection.
- **Default Polling Cadence:** `3600s` (hourly) incremental sync using `GoogleAdsSyncCheckpoint` (`last_synced_date`, `next_page_token`) to prevent redundant heavy GAQL scans.
