# SECURITY AUDIT REPORT

> **Disclaimer:** This is a targeted static code, configuration, and automated-test security review. It is **not** a formal third-party penetration test.

---

## 1. Verified Security Controls

- **PostgreSQL Row-Level Security (RLS):** Tenant-scoped tables enforce `ENABLE + FORCE ROW LEVEL SECURITY` using `app.current_organization_id`. `bind_organization_context` (`apps/backend/app/core/database.py`) rejects raw header trust and savepoint context switching; `OrganizationSession` clears context on `close()`, `reset()`, and `invalidate()`.
- **Unprivileged DB Role Enforcement:** `assert_application_database_role()` runs on FastAPI startup (`main.py`), verifying via `ROLE_SAFETY_QUERY` that neither `current_user` nor `session_user` has `rolsuper`, `rolbypassrls`, or `ADMIN OPTION` membership in privileged roles (`socion_ai` in Docker).
- **Password & Session Security:** New passwords use salted **Argon2id** (`cryptography.hazmat.primitives.kdf.argon2.Argon2id`) with timing-safe `hmac.compare_digest` migration from legacy PBKDF2 (`security.py`). Sessions support `HttpOnly; Secure; SameSite=Strict` cookies and `token_version` (`tv`) revocation.
- **Token & Credential Encryption:** OAuth tokens and service vault secrets use **AES-256-GCM** (`encrypt_aes_256_gcm`) with fresh `os.urandom(12)` 12-byte IVs, key-version envelopes, and AAD support (`security.py`).
- **SSRF Protection:** `apps/backend/app/core/ssrf.py` blocks non-HTTPS schemes (when `require_https=True`), `.internal`/`.local`/`.localhost` hostnames, direct private/loopback/link-local/metadata IPs (`169.254.169.254`, `fd00:ec2::254`), and DNS-resolved private IPs.
- **OTP & Auth Rate Limiting:** `otp_service.py` enforces Redis-backed rate limits (`otp_send`, `otp_pwd_reset_ip`) and max attempt lockouts.
- **Request Size & Host Guards:** `RequestSizeLimitMiddleware` (10 MB default, HTTP 413) and `TrustedHostMiddleware` (when `ALLOWED_HOSTS` excludes `*`).

---

## 2. Security Findings by Severity

| ID | Severity | Finding | Evidence | Impact | Recommended Remediation |
|---|---|---|---|---|---|
| SEC-01 | **HIGH** | **Remote CD / Artifact Delivery & Restore Executors Unimplemented** | `.github/workflows/deploy-prod.yml` (`exit 1`), `promote-qa.yml` (`exit 1`), `enterprise.ps1` | Production/QA releases and DR restores cannot execute securely end-to-end | Implement signed artifact delivery, OIDC/KMS secret injection, and verified remote migration/restore runner |
| SEC-02 | **HIGH** | **Live Payment Gateway Execution Unverified Against Live Keys** | `apps/backend/app/modules/billing/gateways/` | Real `httpx` Stripe/Razorpay adapters implemented & tested via `MockTransport`; factory fails closed (`503`) unless live keys are configured | Configure live/test Stripe & Razorpay keys in Staging/PROD |
| SEC-03 | **MEDIUM** | **Default `ALLOWED_HOSTS = ["*"]` in Base Config** | `apps/backend/app/core/config.py:47,339-340` | Already mitigated in `production` (`config.py:339-340` rejects `*`); non-prod envs allow `*` for local dev | Keep explicit hostnames in QA/PROD env files |
| SEC-04 | **MEDIUM** | **AI RPM Limiter In-Process Fallback Added** | `apps/backend/app/modules/ai_engine/service.py` | Remediated: falls back to bounded in-process per-worker RPM buckets when Redis is unavailable | Verified via `ruff` and `ai_engine` tests |
| SEC-05 | **LOW** | **CORS `allow_headers` Restricted** | `apps/backend/app/main.py:93` | Remediated: restricted from `*` to explicit header allowlist | Verified via `ruff` |
| SEC-06 | **INFORMATIONAL** | **AV Malware Scanning Not Wired for Uploaded Brand Assets** | `docs/adr/0032-advanced-ai-creative-studio-and-brand-assets.md` | Documented honestly as not implemented; relies on MIME/size validation | Integrate ClamAV or cloud S3 object-scan hook before production GA |
