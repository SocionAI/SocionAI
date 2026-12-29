# Inbound Webhook Framework & Replay Defenses

**Document ID:** `INT-WEBHOOK-2026-001`  
**Endpoints:** `GET/POST /api/v1/integrations/webhooks/{provider_id}`, `POST .../subscriptions`, `GET .../events`

---

## 1. Zero-Trust Ingestion Pipeline

1. **Pre-Trust Routing Lookup:** `WebhookRoutingIndex` maps `(provider_key, route_key)` to `(organization_id, connection_id)` without storing secrets or payloads, enabling PostgreSQL `SET LOCAL app.current_organization_id` inside the transaction.
2. **Cryptographic Verification First:** Requests failing HMAC-SHA256 verification (`X-Hub-Signature-256`, `X-Webhook-Signature`, `X-Signature-256`) or Meta `hub.verify_token` challenge are rejected immediately with `HTTP 403` before any state mutation or task dispatch.
3. **5-Minute Replay Defense (`ARB-SEC-003`):** Events missing timestamps or falling outside `WEBHOOK_REPLAY_WINDOW_SECONDS` (`300s`) / `>60s` clock skew fail immediately with `HTTP 400 WEBHOOK_TIMESTAMP_EXPIRED`.
4. **Dual-Layer Deduplication:**
   - Fast path in Redis (`SET socionai:int:wh:dedup:{provider}:{event_id} NX EX 86400`).
   - Database constraint `uq_webhook_provider_event_id` on `webhook_events(provider_id, external_event_id)`.
   - Duplicates return idempotent `200 OK` (`status="duplicate_ignored"`) without re-enqueueing workers.
5. **Asynchronous Execution & Dead-Letter Queue:** Verified events persist as `QUEUED` and dispatch `process_webhook_event_task` onto the Celery `"sync"` queue (<500ms ingress response). Repeated downstream processing errors (`retry_count >= 3`) transition cleanly to `DEAD_LETTER`.

---

## 2. SSRF Protection on Subscription URLs

Subscription targets (`POST /api/v1/integrations/webhooks/{provider_id}/subscriptions`) pass `validate_external_url(..., require_https=True)`, blocking loopback, RFC 1918, RFC 3927 link-local, ULA, and cloud instance metadata endpoints (`169.254.169.254`, `metadata.google.internal`).
