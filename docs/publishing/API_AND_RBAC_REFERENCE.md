# Publishing API, RBAC & Commercial Entitlement Reference

## 1. REST Endpoints (`/api/v1/publishing`)
All endpoints enforce `get_current_tenant_context`, PostgreSQL RLS (`organization_id`), business/branch authorization (`authorize_business_access`), and return `{ success, data, meta }`. Mutating endpoints accept `Idempotency-Key`.

| Method | Path | Permission Required | Description |
| :--- | :--- | :--- | :--- |
| `GET` | `/destinations` | `posts:view` | Lists connected channels with eligibility badges & reasons |
| `POST` | `/media/presign` | `posts:schedule` | Reserves `publishing.media.mb` quota and returns S3 PUT URL |
| `POST` | `/media/{media_asset_id}/complete` | `posts:schedule` | Confirms upload and marks media `READY` |
| `POST` | `/media/import-ai` | `posts:schedule` | Imports AI Creative Studio media asset cleanly |
| `GET` | `/media` | `posts:view` | Lists staged publishing media assets |
| `POST` | `/validate` | `posts:view` | Runs pre-flight channel, URL SSRF, & WhatsApp compliance validation |
| `GET` | `/calendar` | `posts:view` | Queries Month/Week/Day/Agenda calendar in requested IANA timezone |
| `POST` | `/schedules` | `posts:schedule` / `posts:publish` / `posts:create` | Creates draft, scheduled multi-target post, or immediate publish (`Idempotency-Key` safe) |
| `GET` | `/schedules/{schedule_id}` | `posts:view` | Fetches schedule + per-target status details |
| `PATCH` | `/schedules/{schedule_id}` | `posts:schedule` | Updates editable draft/scheduled content |
| `POST` | `/schedules/{schedule_id}/reschedule` | `posts:schedule` | Updates scheduled timestamp & timezone safely |
| `POST` | `/schedules/{schedule_id}/duplicate` | `posts:create` | Clones an existing schedule cleanly |
| `POST` | `/schedules/{schedule_id}/cancel` | `posts:cancel` | Cancels non-published targets & releases `publishing.scheduled.max` slot |
| `POST` | `/schedules/{schedule_id}/pause` & `/resume` | `publishing:queue_manage` | Pauses or resumes scheduled schedule |
| `POST` | `/targets/{target_id}/retry` | `posts:retry` | Retries failed / reauthenticated target |
| `POST` | `/targets/{target_id}/pause` & `/resume` | `publishing:queue_manage` | Target-level queue control |
| `POST` | `/targets/{target_id}/cancel` | `posts:cancel` | Cancels individual target |
| `GET` | `/queue` | `posts:view` | Queue overview with status bucket counts |
| `GET` | `/history` | `publishing:history_read` | Delivery history metrics, failure rate, per-provider breakdown, & attempts |
| `GET` | `/notifications` | `notifications:view` | Deduplicated publishing alerts & unread counter |
| `POST` | `/notifications/{id}/read` & `/read-all` | `notifications:manage` | Marks alerts read |
| `GET` | `/audit-logs` | `publishing:history_read` | Immutable publishing lifecycle audit trail |

---

## 2. Subscription Quotas (`scripts/seed_default_accounts.py`)
| Feature Key | Starter Tier | Agency Tier | Settlement Model |
| :--- | :--- | :--- | :--- |
| `publishing.scheduled.max` | 100 active | 1,000 active | Reserved when `SCHEDULED`; released on cancel or final target completion |
| `publishing.posts.monthly` | 300/month | 3,000/month | Reserved right before upstream dispatch; confirmed on `PUBLISHED`/`UPLOADING`; refunded on failure |
| `publishing.media.mb` | 5,120 MB | 51,200 MB | Reserved on presign / AI import; confirmed upon `READY` completion |
