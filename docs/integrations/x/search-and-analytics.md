# 7-Day Scoped Search & 30-Day Analytics Snapshots

- **Search (`GET /2/tweets/search/recent`):** Strictly limited to the rolling **7-day window**; full historical archive (`>7d`) on starter/standard plans is rejected with `422 UNSUPPORTED_PROVIDER_OPERATION`. Saved `x_search_monitors` enforce `daily_read_budget` caps.
- **Analytics (`GET /2/users/me` + `GET /2/users/:id/tweets`):** Captures `public_metrics` and author-owned `non_public_metrics` / `organic_metrics` (`impressions`, `url_link_clicks`, `user_profile_clicks`) into `x_analytics_snapshots` before X's 30-day upstream metric window expires.
