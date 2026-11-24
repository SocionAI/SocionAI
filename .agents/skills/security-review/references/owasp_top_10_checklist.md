# OWASP Top 10 Security Audit Checklist for PRs

- [ ] **A01: Broken Access Control:** Every endpoint checks `require_permission()`; all tenant entities enforce `tenant_id` RLS.
- [ ] **A02: Cryptographic Failures:** Zero plaintext secrets in code; AES-256-GCM uses a unique 12-byte IV for every encryption call.
- [ ] **A03: Injection:** All SQL queries use SQLAlchemy parameterized expressions; prompt injection delimiters isolate user input.
- [ ] **A04: Insecure Design:** Rate limiting active; circuit breakers active on external HTTP clients.
- [ ] **A05: Security Misconfiguration:** Default error messages omit stack traces; CORS restricted to approved domains.
- [ ] **A06: Vulnerable Dependencies:** `pip-audit` and `pnpm audit` pass with zero Critical/High CVEs.
- [ ] **A07: Identification & Auth Failures:** Passwords hashed with Argon2id; session tokens stored in `HttpOnly; Secure; SameSite=Strict` cookies.
- [ ] **A08: Software & Data Integrity:** Webhook HMAC-SHA256 validated; timestamps checked against 5-minute replay window.
- [ ] **A09: Logging & Monitoring Failures:** Security events, permission changes, and impersonation sessions logged to immutable audit ledger.
- [ ] **A10: Server-Side Request Forgery (SSRF):** Link scrapers reject private, loopback, and cloud metadata IP ranges (`169.254.169.254`).
