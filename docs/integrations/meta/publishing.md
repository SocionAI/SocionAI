# Social Publishing Engine & 3-Step Instagram Containers

- **Unified & Single-Platform Publishing:** `MetaSocialPost` coordinates shared campaign copy/media across one or more `MetaSocialPostTarget` rows (`FACEBOOK_PAGE` and/or `INSTAGRAM`) while validating destination rules independently so partial failures can be retried per failed destination without duplicating succeeded posts.
- **Workflow States:** `DRAFT` ➔ `PENDING_APPROVAL` ➔ `APPROVED` ➔ `SCHEDULED` ➔ `PUBLISHING` ➔ `PUBLISHED` / `FAILED` / `CANCELLED`.
- **Supported Media Formats:**
  - **Facebook Pages:** `TEXT`, `LINK`, `PHOTO`, `MULTI_PHOTO` (unpublished photo containers linked via `attached_media`), `VIDEO`, `REELS`, `STORIES`.
  - **Instagram Professional:** `PHOTO` (max 8 MB, 4:5–1.91:1), `CAROUSEL` (**2–10 items maximum in API**, regardless of mobile 20-item UI limit), `REELS` (vertical 9:16 MP4/MOV H.264/HEVC), `VIDEO`, `STORIES` (no interactive link stickers).
- **Instagram 3-Step Async Workflow:**
  1. `POST /{ig-user-id}/media` creates child and/or parent container(s).
  2. `GET /{container-id}?fields=status_code,status` verifies `status_code == FINISHED` (`IN_PROGRESS` defers to async Celery retry; `ERROR`/`EXPIRED` marks failed cleanly).
  3. `POST /{ig-user-id}/media_publish` publishes the ready container.
- **Scheduled Publishing & Idempotency:** Celery Beat (`run_meta_scheduled_posts_sweep_task`, 60s on `publishing` queue) dispatches due posts per tenant; `Idempotency-Key` headers prevent duplicate posts. Zero AI content generation is performed in Prompt 19.
