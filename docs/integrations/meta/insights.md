# Meta Insights & Verified Metrics (`views` Migration)

Effective April 21, 2025 across all Meta Graph API versions, Meta unified legacy `impressions`, `plays`, `clips_replays_count`, and `ig_reels_aggregated_all_plays_count` into **`views`**, and replaced `page_fans` / `page_impressions` in favor of current Page metrics.

- **Facebook Page Insights Metrics:** `page_views_total`, `page_follows`, `page_post_engagements`, `page_media_view`.
- **Instagram Professional Insights Metrics:** `views`, `reach`, `accounts_engaged`, `total_interactions`.
- **Snapshot Storage:** Synchronized metrics are stored by `snapshot_date_key` and `metric_period` (`day`, `week`, `days_28`, `lifetime`) in `meta_insight_snapshots` with PostgreSQL RLS isolation.
- **Deprecated Metrics Guarded:** Legacy `page_impressions`, `page_fans`, `impressions`, and `plays` are listed in `DEPRECATED_META_METRICS` and never requested.
