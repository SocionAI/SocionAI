# LinkedIn Multi-Format Publishing & Celery Scheduling

All publishing targets `POST https://api.linkedin.com/rest/posts` (and `DELETE /rest/posts/{urn}`). Deprecated `/v2/ugcPosts` and `/v2/shares` are prohibited.

- **Supported Formats:**
  - `TEXT`: Commentary up to **3,000 characters**.
  - `ARTICLE`: Link preview card (`content.article.source`, optional `title`, `description`, `thumbnail` URN) validated against SSRF rules.
  - `IMAGE`: Single JPEG/PNG/GIF (`<= 5 MB`).
  - `MULTI_IMAGE`: Carousel grid requiring **2 to 20** images (`<= 5 MB` each).
  - `VIDEO`: MP4 (`75 KB – 500 MB`, `2s – 30m` duration).
  - `DOCUMENT`: Carousel PDF/PPT/PPTX/DOC/DOCX (`<= 100 MB`, `<= 300` pages).
  - `POLL`: Organic poll with **2 to 4** options.
- **SocionAI Celery Scheduler (No Native `scheduled_at`):** Because LinkedIn `/rest/posts` does not accept a future native `scheduled_at` parameter (`posts.schedule_native.is_supported = False`), scheduled posts remain in `linkedin_posts` (`SCHEDULED`) and are dispatched by `run_linkedin_scheduled_posts_sweep_task` on Celery's `publishing` queue every 60s.
- **Idempotency:** `POST /api/v1/integrations/linkedin/posts` honors `Idempotency-Key` via unique constraint `(organization_id, idempotency_key)`.
