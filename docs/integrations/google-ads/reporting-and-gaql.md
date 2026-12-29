# Reporting & GAQL (`GoogleAdsService`)

## Endpoints & Pagination

- **Paginated GAQL:** `POST /v26/customers/{customer_id}/googleAds:search` supporting `pageSize` (up to `10,000` rows) and `pageToken` / `nextPageToken`.
- **Streaming GAQL:** `POST /v26/customers/{customer_id}/googleAds:searchStream` for bulk downloads with `fieldMask` and `queryResourceConsumption` metadata.

## Supported Reporting Levels & Metrics

| Report Level | GAQL Resource | Core Metrics |
| :--- | :--- | :--- |
| **Account** | `customer` | `impressions`, `clicks`, `cost_micros`, `average_cpc`, `ctr`, `conversions`, `conversions_value`, derived `cost_per_conversion`, derived `ROAS` |
| **Campaign** | `campaign` | Same + `campaign.id`, `campaign.advertising_channel_type`, `campaign.status` |
| **Ad Group** | `ad_group` | Same + `ad_group.id`, `ad_group.type` |
| **Ad** | `ad_group_ad` | Same + `ad_group_ad.ad.id`, `ad_group_ad.policy_summary.approval_status` |
| **Keyword** | `keyword_view` | Same (`ad_group_criterion.keyword.text`, `match_type`) — Search campaigns |

## Metric/Segment Compatibility & Currency Integrity

- Pre-flight validator blocks incompatible metric/segment combinations (e.g., querying `keyword_view` metrics against non-keyword campaigns or mixing incompatible conversion attribution segments).
- **Single-Currency Guarantee:** SocionAI refuses to sum `cost_micros` or `conversions_value` across Google Ads customer accounts with differing `currency_code` values without an explicit filter or conversion label, returning per-currency grouped totals when multi-currency aggregation is requested.
- Comparative reporting computes period-over-period deltas (`current` vs `previous` date range) identically scoped by currency and entity level.
