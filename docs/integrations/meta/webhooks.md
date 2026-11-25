# Meta Webhooks (`hub.challenge` & `X-Hub-Signature-256`)

- **Endpoints:**
  - `GET /api/v1/integrations/meta/webhooks` (and `/api/v1/integrations/webhooks/{facebook|instagram|meta_facebook|meta_instagram}`): validates `hub.mode=subscribe` and `hub.verify_token` against `META_WEBHOOK_VERIFY_TOKEN` (`mock_meta_verify_token` in sandbox) and returns `hub.challenge`.
  - `POST /api/v1/integrations/meta/webhooks`: verifies `X-Hub-Signature-256: sha256=<HMAC-SHA256>` against `META_APP_SECRET` / subscription secret BEFORE trusting payload fields, validates event freshness (`entry[].time` within `WEBHOOK_REPLAY_WINDOW_SECONDS`), deduplicates via Redis + PostgreSQL, resolves tenant RLS via `WebhookRoutingIndex`, and enqueues processing on the Celery `sync` queue.
- **Page Subscriptions:** Uses `POST /{page-id}/subscribed_apps?subscribed_fields=feed,mention` with the encrypted Page Access Token.
- **Explicit Exclusion:** **WhatsApp Business Cloud API messaging and webhooks are strictly excluded** from the Meta social module.
