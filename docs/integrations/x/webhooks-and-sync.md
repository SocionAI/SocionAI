# Webhooks (`CRC + HMAC-SHA256`) & Adaptive Sync Policy

- **Adaptive Sync Floor:** Default sync interval is **`1800s` (30 minutes)** (`X_DEFAULT_SYNC_INTERVAL_SECONDS=1800`) to protect Pay-Per-Use read credits (`$0.005`/read). Enterprise/Pro or BYOK accounts may lower cadence down to `300s`.
- **Activity Webhooks (`GET`/`POST /api/v1/integrations/x/webhooks`):**
  - `GET ?crc_token=...` returns `{"response_token": "sha256=<base64_hmac_sha256>"}`.
  - `POST` validates `X-Twitter-Webhooks-Signature` against platform/BYOK secrets before queuing deduplicated `WebhookEvent` jobs via Prompt 17 `WebhookRoutingIndex`.
