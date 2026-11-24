---
name: integration-engineering
description: Enforces OAuth 2.0 handshake flows, the unified ChannelAdapterPort architecture, token encryption, exponential backoff retries, webhook signature verification, and sandbox simulation.
---

# Integration Engineering & Third-Party Adapter Skill

## Purpose
Governs the development, testing, and maintenance of third-party channel adapters connecting Google Business Profile, Meta, LinkedIn, X, WhatsApp, Google Ads, and GA4.

## When to Use
- When implementing or updating channel adapters implementing `ChannelAdapterPort`.
- When managing OAuth 2.0 authorization code exchanges, PKCE, or token refresh cron jobs.
- When processing inbound webhooks from Meta, WhatsApp, or Google Pub/Sub.
- When implementing exponential backoff retries, circuit breakers, or rate limiters.
- When expanding the deterministic `SandboxMockAdapter`.

## When Not to Use
- For internal database migrations (use `database-engineering`).
- For frontend UI development (use `frontend-development`).

## Required Documentation References
- [`docs/architecture/INTEGRATION_ARCHITECTURE.md`](file:///d:/scratch/Social_Media_Tool/docs/architecture/INTEGRATION_ARCHITECTURE.md)
- Channel integration guides: `docs/integrations/*.md`
- [`.agents/rules/security.md`](file:///d:/scratch/Social_Media_Tool/.agents/rules/security.md)

---

## Step-by-Step Integration Workflow

```mermaid
flowchart TD
    REQ["New Channel Capability"] --> PORT["1. Implement ChannelAdapterPort Interface"]
    PORT --> AUTH["2. Implement OAuth 2.0 Handshake & AES-256-GCM Token Encryption"]
    AUTH --> RETRY["3. Wrap Remote Calls in Circuit Breaker & Exponential Backoff"]
    RETRY --> WEBHOOK["4. Implement Webhook Ingestion (HMAC + 5-min Window)"]
    WEBHOOK --> MOCK["5. Implement Corresponding SandboxMockAdapter Behavior"]
    MOCK --> TEST["6. Write Integration & Mock Unit Tests"]
```

### Technical Standards & Security Rules
1. **Unified Channel Adapter Port (`ChannelAdapterPort`):**
   - Every provider adapter must implement the standard port interface (`publish_post`, `fetch_reviews`, `post_review_reply`, `fetch_metrics`).
2. **AES-256-GCM Token Vault:**
   - Encrypt access and refresh tokens using AES-256-GCM with a unique 12-byte IV per encryption call:
     ```python
     iv = os.urandom(12)
     encryptor = Cipher(algorithms.AES(key), modes.GCM(iv)).encryptor()
     ciphertext = encryptor.update(token_bytes) + encryptor.finalize()
     stored_blob = iv + ciphertext + encryptor.tag
     ```
3. **Asynchronous Polling for Video Containers (Meta):**
   - For Instagram Reels and carousels, never call `media_publish` immediately. Poll `GET /{container-id}?fields=status_code` until `FINISHED`.
4. **Webhook Security:**
   - Validate HMAC-SHA256 signatures before reading payloads.
   - Enforce a 5-minute timestamp replay window; deduplicate event IDs in Redis.
5. **Deterministic Sandbox Mocking:**
   - Every external call must have a matching mock implementation in `SandboxMockAdapter` allowing 100% offline development and zero-cost automated testing.

## Testing & Quality Gates
- Run adapter test suite: `uv run pytest apps/backend/tests/integration/test_channels.py`
