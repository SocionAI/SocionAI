# LinkedIn Webhooks (`challengeCode` & `X-LI-Signature`)

LinkedIn Organization Social Action Notifications are supported for approved Community Management API applications and complement SocionAI's 15-minute conservative polling fallback:

1. **URL Ownership Validation (`GET /api/v1/integrations/linkedin/webhooks?challengeCode=<uuid>`):**
   - Computes lowercase hex `HMAC-SHA256(challengeCode, client_secret)` and returns HTTP `200` JSON `{"challengeCode": "...", "challengeResponse": "..."}` well within LinkedIn's **3-second** SLA (repeated periodically by LinkedIn every 2 hours).
2. **Inbound Event Signature Verification (`POST /api/v1/integrations/linkedin/webhooks`):**
   - Verifies header `X-LI-Signature` via constant-time `hmac.compare_digest` against lowercase hex `HMAC-SHA256(client_secret, b"hmacsha256=" + raw_body_bytes)` before parsing payload fields or routing via Prompt 17 `WebhookRoutingIndex`.
   - Enforces Redis deduplication and 5-minute replay protection via Prompt 17 `ingest_provider_webhook`.
