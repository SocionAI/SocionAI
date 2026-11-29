---
name: security-review
description: Conducts adversarial security audits, evaluates OWASP vulnerabilities, audits OAuth encryption vaults (AES-256-GCM with unique IVs), verifies SSRF defenses, and validates tenant isolation.
---

# Security Review & Vulnerability Assessment Skill

## Purpose
Enforces adversarial security reviews across all PRs, commits, and architectural modifications. Audits code against OWASP Top 10, OWASP Top 10 for LLMs, cryptographic standards, and tenant isolation policies.

## When to Use
- When reviewing authentication, token exchange, or password hashing implementations.
- When inspecting third-party OAuth credential storage and cryptographic operations.
- When auditing external input handling, file uploads, or URL fetching for SSRF vulnerabilities.
- When conducting pre-release security gating and automated dependency vulnerability scans.
- When validating tenant boundary isolation and PostgreSQL Row-Level Security (RLS) policies.

## When Not to Use
- For writing routine test assertions without security implications (use `automated-testing`).
- For general code styling or formatting reviews (use `code-review`).

## Required Documentation References
- [`docs/security/SECURITY.md`](file:///d:/scratch/Social_Media_Tool/docs/security/SECURITY.md)
- [`docs/security/SECURITY_REVIEW.md`](file:///d:/scratch/Social_Media_Tool/docs/security/SECURITY_REVIEW.md)
- [`docs/security/AUTHENTICATION_AND_AUTHORIZATION.md`](file:///d:/scratch/Social_Media_Tool/docs/security/AUTHENTICATION_AND_AUTHORIZATION.md)
- [`.agents/rules/security.md`](file:///d:/scratch/Social_Media_Tool/.agents/rules/security.md)

---

## Security Audit Checklist & Verification Protocol

```mermaid
flowchart TD
    CODE["Code / Architectural Change"] --> AUDIT_SEC["1. Audit Secrets & Plaintext Tokens"]
    AUDIT_SEC --> AUDIT_RLS["2. Audit Tenant Isolation & RLS Enforcement"]
    AUDIT_RLS --> AUDIT_CRYPTO["3. Audit Cryptographic Routines (AES-GCM Unique IVs)"]
    AUDIT_CRYPTO --> AUDIT_SSRF["4. Audit External URL Fetching & SSRF Hardening"]
    AUDIT_SSRF --> AUDIT_HOOKS["5. Audit Webhook HMAC & Timestamp Replay Defense"]
    AUDIT_HOOKS --> AUDIT_DEPS["6. Audit Third-Party Dependencies (CVE Scan)"]
```

### Critical Security Verification Points
1. **Zero Raw Secrets (`SEC-001`):** Verify no hardcoded API keys, OAuth client secrets, or private keys exist in code, comments, or git history.
2. **AES-256-GCM Cryptographic Integrity (`ARB-SEC-002`):**
   - Confirm a cryptographically random 12-byte IV is generated on **every single encryption call** (`os.urandom(12)`).
   - Confirm the ciphertext format is `iv + ciphertext + auth_tag`. Reject static or counter-based IVs.
3. **SSRF Hardening (`ARB-SEC-001`):**
   - Inspect link scraping utilities. Verify DNS resolution rejects RFC 1918 private ranges, link-local ranges, and cloud metadata IPs (`169.254.169.254`).
4. **Webhook Freshness (`ARB-SEC-003`):**
   - Verify HMAC signatures and assert payloads older than 5 minutes are rejected.
5. **Session Cookie Security (`ARB-SEC-005`):**
   - Verify authentication cookies declare `HttpOnly; Secure; SameSite=Strict`.
6. **Email OTP Security (`SEC-OTP-001`):**
   - Verify OTP generation uses `secrets`, persisted values are HMAC-SHA256 salted hashes, plaintext OTPs never appear in DB rows or logs, verification enforces `hmac.compare_digest`, single-use consumption, short expiry, attempt lockouts, resend cooldown, and Redis rate limiting.
7. **Sort & Filter Allowlist Enforcement (`SEC-SQLI-001`):**
   - Verify all dynamic sorting/filtering parameters route through `app/common/pagination.py` column allowlists.

## Audit & Verification Commands
- Python Dependency Audit: `uv run pip-audit`
- Node.js Dependency Audit: `pnpm audit`
- Run security test suite: `uv run pytest apps/backend/tests/security -v`
