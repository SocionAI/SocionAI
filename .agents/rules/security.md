---
name: security
description: Enforces multi-tenant isolation, RBAC, OAuth token encryption, SSRF protection, and audit logging.
always_on: true
---

# Security & Tenant Protection Rules

## 1. Tenant-Level Authorization & Isolation
- Every database transaction handling tenant data must execute:
  ```sql
  SET LOCAL app.current_tenant_id = :tenant_id;
  ```
- Every connection checked in or out of the connection pool must execute `DISCARD ALL` or `RESET ALL` to eliminate dirty session variables.
- Application queries must never bypass Row-Level Security (RLS).

## 2. Role-Based Access Control (RBAC) & Least Privilege
- Enforce least-privilege role assignments scoped to specific hierarchy nodes (`Tenant`, `Organization`, `Business`, `Location`).
- Every protected endpoint must guard access with dependency checks (e.g. `Depends(require_permission("posts:publish"))`).

## 3. Secure OAuth Implementation & Token Vault
- Third-party OAuth handshakes must utilize cryptographically signed `state` parameters containing tenant context and expiration.
- All access and refresh tokens (GBP, Meta, LinkedIn, X, WhatsApp) must be encrypted at rest using **AES-256-GCM**.
- A unique, cryptographically random 12-byte (96-bit) Initialization Vector (IV) must be generated for **every encryption operation** (`os.urandom(12)`). Ciphertext format: `iv + ciphertext + auth_tag`.

## 4. Secure Token Storage & Webhook Defenses
- Web user session tokens must be stored exclusively in `HttpOnly`, `Secure`, `SameSite=Strict` cookies.
- Inbound webhooks must validate HMAC-SHA256 signatures and enforce a **5-minute freshness window** to block replay attacks. Event IDs must be deduplicated in Redis.

## 5. Input Validation, SSRF Defense & Secure Uploads
- All external input must be validated via Pydantic v2 schemas and sanitized against XSS and SQL injection.
- Link scraping utilities must implement strict **SSRF defenses**: resolve DNS before connection, reject private/reserved IP ranges (RFC 1918, RFC 3927), and block cloud metadata endpoints (`169.254.169.254`).
- File uploads must validate MIME types, enforce size caps, and upload directly to S3 via pre-signed URLs.

## 6. Audit Logging & Rate Limiting
- Administrative actions, permission changes, publish executions, and tenant configuration updates must produce immutable audit records.
- Enforce Redis token-bucket rate limits on all endpoints (120 req/min authenticated, 5 req/min auth ingress).

## 7. Release Governance, Admin AI Vault, OTP & Query Safety
- **Platform Admin RBAC Separation:** Restrict release management, QA approvals, PROD approvals, ops telemetry, and support operations to scoped `PlatformAdminRole` permissions (`app/core/authorization.py`). Enforce dual-approval segregation on high-risk PROD promotions (`requested_by_user_id != actor.id`).
- **PROD Backup & Rollback Safeguards:** Require verified `PlatformBackupRecord` snapshots before PROD schema deployments and exact confirmation phrase `ROLLBACK-PROD` for PROD rollbacks.
- **Admin AI Key Isolation:** Encrypt platform-wide AI keys (`ai_providers.platform_api_key_encrypted`) using AES-256-GCM with fresh random 12-byte IVs and zero plaintext exposure in API responses.
- **Email OTP & Verification Security:** Generate OTPs via `secrets`, store only salted HMAC-SHA256 hashes (never plaintext OTPs in DB or logs), enforce short expiry, single-use consumption, resend cooldown, max-attempt lockout, and Redis rate limiting.
- **Validated Server Sorting & Filtering:** All list endpoints (`sort_by`) must resolve against explicit SQLAlchemy column allowlists (`app/common/pagination.py`) and never interpolate user strings into raw `ORDER BY` or `WHERE` clauses.
