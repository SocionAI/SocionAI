# GA4 Data & Admin API Quotas vs SocionAI Entitlements

## Google Analytics 4 API Quotas (Upstream)
- **Standard Property Core Limits:** `200,000` tokens/day, `40,000` tokens/hour, `14,000` tokens/project/property/hour, `10` concurrent requests.
- **Realtime Limits:** Separate pool (`200,000`/day, `40,000`/hour on Standard properties).
- **Row Cap:** `250,000` max rows per request (SocionAI defaults to configurable `10,000` row ceiling + pagination).
- **Quota Telemetry:** All SocionAI Data API calls set `"returnPropertyQuota": true` and track remaining tokens in `google_analytics_report_executions` and `google_analytics_sync_checkpoints`.

## SocionAI Subscription Entitlements (Platform Tier)
- `ga4.properties.max` (Starter `3`, Agency `25`)
- `ga4.reports.daily` (Starter `250`, Agency `2500`)
- `ga4.realtime.requests` (Starter `120`, Agency `1200`)
- `ga4.custom_reports.max` (Starter `10`, Agency `100`)
- `ga4.history_days` (Starter `90` days, Agency `365` days)
- `ga4.exports.monthly` (Starter `50`, Agency `500`)
