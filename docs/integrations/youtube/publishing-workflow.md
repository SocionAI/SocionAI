# YouTube Video Publishing, Scheduling & Shorts Workflow

---

## 1. Explicit 9-State Lifecycle (`YouTubeVideoLifecycleStatus`)

Every `YouTubeVideo` record transitions explicitly through:

1. `DRAFT` — Initial composition without approval or upload trigger.
2. `PENDING_APPROVAL` — Submitted for reviewer sign-off (`/submit-approval`).
3. `APPROVED` — Approved for immediate or future release (`/approve`).
4. `SCHEDULED` — Scheduled for future UTC release (`scheduled_at`).
5. `UPLOADING` — Resumable chunks actively streaming from S3 to YouTube.
6. `PROCESSING` — Upload completed (`youtube_video_id` assigned); awaiting YouTube transcoding verification. **SocionAI never reports a video as `PUBLISHED` merely because chunk upload succeeded.**
7. `PUBLISHED` — Confirmed via `videos.list` that `processingDetails.processingStatus == 'succeeded'` and visibility matches release criteria.
8. `FAILED` — Resumable session or processing failure (`retry_count` tracked; `POST /videos/{id}/retry` resumes cleanly from last confirmed byte offset).
9. `CANCELLED` — Pre-publication cancellation.

---

## 2. Native `publishAt` vs SocionAI Celery Beat Scheduling

- **YouTube Native `status.publishAt`:** Allowed ONLY when the initial upload has `privacyStatus = 'private'` and `scheduled_at` is future UTC transitioning to `public`.
- **SocionAI Celery Beat (`run_youtube_publishing_sweep_task`, 60s `publishing` queue):** Used automatically when:
  - Target privacy is `unlisted`, OR
  - Drafts/approved videos are held in SocionAI until release time (`use_native_publish_at=False`), OR
  - Pre-uploaded `private` videos are promoted at `scheduled_at` via `videos.update`.
- **Idempotency:** `POST /videos` supports `Idempotency-Key` uniqueness per `(organization_id, idempotency_key)` and encrypted `resumable_session_uri_encrypted` prevents duplicate uploads across retries.

---

## 3. YouTube Shorts & Out-of-Scope Operations

- **YouTube Shorts:** YouTube does **not** expose a separate Shorts publishing endpoint. Vertical (`9:16`) or square (`1:1`) videos `<= 180 seconds` uploaded via `/videos` are automatically flagged `is_short_candidate = true`. Calling `/unsupported/shorts` returns `422 UNSUPPORTED_PROVIDER_OPERATION`.
- **Live Streaming:** Out of scope (`/unsupported/live-streams` returns `422 UNSUPPORTED_PROVIDER_OPERATION`).
