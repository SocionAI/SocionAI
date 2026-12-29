# Google Business Profile — Local Posts, Media & Celery Scheduler

---

## 1. Supported Local Post Types (`My Business API v4`)

- **Allowed `topicType` values:** `STANDARD`, `EVENT`, `OFFER`, `ALERT`.
- **Unsupported post types:** Product posts cannot be created through `localPosts` (`UNSUPPORTED_OPERATION`).
- **Allowed Call-To-Action `actionType` values:** `BOOK`, `ORDER`, `SHOP`, `LEARN_MORE`, `SIGN_UP`, `CALL` (non-`CALL` CTA URLs and `media_items[].sourceUrl` undergo strict SSRF validation via `app/core/ssrf.py`).

## 2. SocionAI Scheduled Publishing (No Native Google `scheduled_at`)

Because Google Business Profile `localPosts` API publishes immediately upon `POST` and offers no remote scheduling field:
1. Creating a post with `publish_immediately=false` and `scheduled_for` stores the post in `google_business_posts` with `status = "SCHEDULED"`.
2. Celery Beat runs `run_gbp_scheduled_posts_sweep_task` every 60 seconds, enqueuing per-organization `dispatch_org_scheduled_gbp_posts_task` on the `publishing` queue under isolated PostgreSQL RLS.
3. Rows are claimed with `FOR UPDATE SKIP LOCKED`, transitioned cleanly `SCHEDULED -> PUBLISHING -> PUBLISHED / FAILED`, and protected by `Idempotency-Key` uniqueness on `(organization_id, idempotency_key)` to prevent duplicate publishing.

## 3. Location Media (`POST /media`)

Validates `https://` URLs via SSRF checks (with optional Silo/MinIO metadata staging when `stage_to_silo=true`) and records category associations (`COVER`, `LOGO`, `EXTERIOR`, `INTERIOR`, `ADDITIONAL`, etc.) via v4 `media`. Unverified locations cannot accept media uploads.
