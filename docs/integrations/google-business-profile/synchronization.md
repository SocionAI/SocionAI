# Google Business Profile — Synchronization, Pub/Sub Webhooks & Celery Workers

---

## 1. Synchronization Modes

| Mode | Trigger | Execution |
| :--- | :--- | :--- |
| **Account & Location Discovery** | User/Admin API (`POST /accounts/discover`) | Account v1 + Business Info v1 paginated fetch |
| **Manual / Incremental Review Sync** | `POST /reviews/sync` or Celery `sync` queue | `v4/reviews` upsert + `GoogleBusinessSyncLog` |
| **Scheduled Post Dispatch** | Celery Beat (`gbp-scheduled-posts-dispatch`, 60s) | Tenant-scoped `publishing` queue dispatch |
| **Google Cloud Pub/Sub Push** | `POST /api/v1/integrations/webhooks/google_business_profile` | Signature/OIDC verify + Replay/Dedup + Targeted Update |

## 2. Google Cloud Pub/Sub Notification Ingress

1. `POST /notifications/configure` sets `pubsubTopic` and `notificationTypes` via Notifications API v1 (`PATCH /v1/{account_name}/notificationSetting`) and indexes `pubsubTopic` and `google_account_name` in `WebhookRoutingIndex`.
2. Inbound Pub/Sub envelopes (`{"subscription": "...", "message": {"data": "<base64>", "messageId": "...", "publishTime": "..."}}`) are verified BEFORE parsing/storing untrusted data:
   - Requires valid OIDC bearer token OR valid HMAC-SHA256 signature.
   - Enforces 5-minute replay freshness on `publishTime` and Redis/DB idempotency deduplication on `messageId`.
   - Explicitly rejects deprecated Q&A notifications (`NEW_QUESTION`, `NEW_ANSWER`).
   - Updates local reviews or flags `is_duplicate=true` for `DUPLICATE_LOCATION`.

## 3. Sync & Conflict Observability

Every discovery, import, push, review sync, post failure, and webhook action appends a sanitized entry to `google_business_sync_logs` (`error_code`, `sanitized_error`, item counters, zero OAuth secrets).
