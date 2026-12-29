# YouTube Analytics API v2 Integration Guide

> **Canonical Endpoint:** `GET https://youtubeanalytics.googleapis.com/v2/reports`  
> **SocionAI Endpoints:** `POST /api/v1/integrations/youtube/analytics/query`, `GET /api/v1/integrations/youtube/analytics/records`, `POST /api/v1/integrations/youtube/analytics/compare`

---

## 1. Scope & Latency Boundaries

- Requires OAuth scope `https://www.googleapis.com/auth/yt-analytics.readonly` (kept strictly distinct from YouTube Data API scopes).
- Enforces Prompt 15 entitlement `youtube.analytics.read` (`ANALYTICS_VIEW` RBAC permission).
- **48–72 Hour Data Latency:** Analytics reports reflect validated time-series data (`data_latency_hours = 72`) and must never be conflated with near-real-time public `statistics` counters returned by YouTube Data API v3.

## 2. Verified Metrics & Dimensions

**Queryable Metrics:**
- `views`, `estimatedMinutesWatched`, `averageViewDuration`, `averageViewPercentage`
- `subscribersGained`, `subscribersLost`
- `likes`, `dislikes`, `comments`, `shares`
- `videosAddedToPlaylists`, `videosRemovedFromPlaylists`

**Supported Dimensions:**
- `day`, `month`, `video`, `channel`, `country`, `ageGroup`, `gender`, `sharingService`

## 3. Explicitly Unavailable Metrics (`unavailable_metrics_json`)

YouTube Analytics API v2 targeted queries do **not** return thumbnail impressions or click-through rate (`videoThumbnailImpressions`, `videoThumbnailImpressionsClickRate`) — sending those in `/v2/reports` produces HTTP 400.

When requested (or by default in stored snapshots), SocionAI records clear diagnostic entries inside `unavailable_metrics_json`:

```json
{
  "videoThumbnailImpressions": "Unavailable via YouTube Analytics API v2 targeted reports; only available via YouTube Reporting API bulk CSV job 'channel_reach_basic_a1'.",
  "videoThumbnailImpressionsClickRate": "Unavailable via YouTube Analytics API v2 targeted reports; only available via YouTube Reporting API bulk CSV job 'channel_reach_basic_a1'."
}
```
