# YouTube API Quota Management & Sync Design

---

## 1. Daily Quota Architecture

Google enforces two complementary daily quota buckets per Google Cloud project (`YOUTUBE_DAILY_QUOTA_UNITS` & `YOUTUBE_DAILY_UPLOAD_CALLS`):

1. **General Daily Data API Units:** `10,000 units/day` default (resets midnight Pacific Time).
2. **Dedicated Upload & Search Call Buckets:** `videos.insert` and `search.list` each operate under separate `100 calls/day` budgets (1 unit + 1 bucket call per invocation; historically `videos.insert` cost 1,600 units).

SocionAI persists per-call telemetry in `YouTubeSyncLog` (`quota_units_consumed`, `upload_calls_consumed`, `api_calls_made`) and executes `_check_daily_quota_budget` **before** dispatching live API requests.

---

## 2. Operation Cost Reference Table

| Operation | Cost (Units) | SocionAI Usage Pattern |
| :--- | :--- | :--- |
| `channels.list` | 1 | Used during discovery & metadata sync |
| `playlistItems.list` | 1 | Fetches channel `uploads` playlist IDs instead of `search.list` |
| `videos.list` | 1 (batched 50 IDs) | Polls `processingDetails`, `status`, `statistics` |
| `videos.insert` | 1 (+1 daily upload call) | Initiates resumable upload session |
| `videos.update`, `videos.delete` | 50 | Full metadata/privacy PUT or confirmed delete |
| `thumbnails.set` | 50 | Custom JPEG/PNG thumbnail upload |
| `playlists.*`, `playlistItems.insert/delete` | 50 (writes) / 1 (list) | Playlist & item management |
| `commentThreads.list`, `comments.list` | 1 | Comment thread ingestion |
| `comments.insert`, `setModerationStatus` | 50 | Manual reply & moderation |
| `captions.insert` / `captions.update` | 400 / 450 | Caption track upload |

---

## 3. Quota Optimization Rules Enforced

1. **Zero `search.list` Usage for Owned Channels:** Channel videos are discovered exclusively via `channels.list(contentDetails)` -> `uploads` `playlistItems.list` + batched `videos.list` (`id=...` up to 50 IDs per 1-unit call).
2. **WebSub Push First, Adaptive Polling Second:** `youtube-sync-sweep` Celery Beat task runs on 900s intervals (`sync` queue), while Google WebSub (PubSubHubbub) pushes immediate Atom XML notifications on new uploads or title/description edits (`0` quota units).
