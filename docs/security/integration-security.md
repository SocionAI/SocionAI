# Integration Framework Security Controls & Threat Review

**Document ID:** `SEC-INT-2026-001`

---

## 1. Threat Controls Summary

| Threat Surface | Enforced Control |
| :--- | :--- |
| **OAuth CSRF / State Fixation** | Cryptographic single-use `state` stored as SHA-256 `state_hash` (`TTL 600s`), strictly validated against `TenantContext.organization.id` and `user.id` upon callback. |
| **Authorization Code Interception** | RFC 7636 PKCE `S256` (`code_challenge` / `code_verifier`) where supported; `code_verifier` stored AES-256-GCM encrypted with session AAD. |
| **Open Redirect / Callback Tampering** | Server-side allow-list validation (`OAUTH_ALLOWED_REDIRECT_URIS`), TLS mandated in production, callback `redirect_uri` equality check. |
| **Database Credential Theft** | AES-256-GCM (`os.urandom(12)` unique IV per write + tenant/connection AAD binding), key rotation (`v0 -> v1`), zero secret fields in API DTOs/logs/audits. |
| **SSRF on Webhook Targets** | `app/core/ssrf.py` resolves DNS and blocks loopback, RFC 1918, RFC 3927 link-local, ULA, `169.254.169.254`, and `metadata.google.internal`. |
| **Webhook Spoofing & Replay** | Signature verification precedes DB mutations/queueing; strict 5-minute freshness window (`WEBHOOK_REPLAY_WINDOW_SECONDS`); Redis + Postgres deduplication. |
| **Cross-Tenant / Agency Leak** | PostgreSQL `ENABLE + FORCE ROW LEVEL SECURITY` (`app.current_organization_id`), `TenantContext.allows_business()`, and branch-level `authorize_business_access()`. |
| **Log / Traceback Secret Leaks** | `DecryptedCredentialBundle.__repr__()` returns `[REDACTED]`; `_sanitize_error_message()` and `redact_sensitive_fields()` scrub sensitive keys before storage. |
