# YouTube Security, Privacy & Multi-Tenant Compliance

---

## 1. Cryptographic & Secret Controls

- **OAuth Tokens:** `access_token`, `refresh_token`, and `id_token` are encrypted using AES-256-GCM via `TokenVaultService` with unique 12-byte random IVs (`os.urandom(12)`).
- **Resumable Upload Session URIs:** Google `Location` session URIs act as bearer upload capabilities and are stored encrypted in `resumable_session_uri_encrypted` with org/session AAD (`org:{org_id}|yt_upload:{session_id}`), never returned in API DTOs.
- **Internal Storage Keys Redacted:** `s3_key` and `thumbnail_s3_key` are strictly internal; clients receive opaque `media_ref_token` and temporary S3 pre-signed URLs.

## 2. PostgreSQL Multi-Tenant Row-Level Security (RLS)

All 10 YouTube tables in migration `20261125_0012` enforce:

```sql
ALTER TABLE <table> ENABLE ROW LEVEL SECURITY;
ALTER TABLE <table> FORCE ROW LEVEL SECURITY;
CREATE POLICY tenant_isolation_<table> ON <table>
    USING (organization_id = current_setting('app.current_organization_id', true)::uuid);
```

## 3. Input Validation, SSRF & XXE Defenses

- External URLs (token/API targets, upload URIs, media sources) pass `validate_external_url_sync` blocking RFC 1918, loopback, link-local, and cloud metadata IPs (`169.254.169.254`).
- YouTube WebSub Atom XML feeds verify optional `X-Hub-Signature: sha1=<hex>` / `sha256=<hex>` using `hmac.compare_digest` and reject `<!DOCTYPE` / `<!ENTITY` declarations to block XXE injection.

## 4. Human-in-the-Loop & Destructive Action Guards

- **Comments:** AI suggestions save only to `ai_suggested_reply`; `reply_to_youtube_comment` requires `manual_confirm=true` and `COMMENTS_MODERATE` permission.
- **Deletion:** `DELETE /videos/{id}` and `DELETE /playlists/{pl}/items/{item}` refuse execution unless `confirm=true` is explicitly supplied.
- **No Mobile Gaps Hidden:** Note `apps/mobile/` is not yet scaffolded in the repository; all REST & `@socion/ts-types` contracts are ready for future mobile integration.
