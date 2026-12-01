# Platform Security Architecture & Controls

**Document ID:** `SEC-ARCH-001`  
**Classification:** Enterprise Security Architecture Specification  
**Frameworks:** OWASP Top 10, NIST Cybersecurity Framework, CIS Benchmarks  

---

## 1. Defense-in-Depth Architecture

```mermaid
flowchart TD
    INTERNET["Public Internet Request"] --> EDGE["Edge Layer<br/>Cloud Ingress | DDoS Mitigation | TLS 1.3"]
    EDGE --> WAF["Web Application Firewall (WAF)<br/>OWASP Core Rules | IP Reputation"]
    WAF --> GATEWAY["API Gateway (FastAPI)<br/>JWT Validation | Rate Limiting | Tenant Injection"]
    GATEWAY --> APP["Modular Monolith Services<br/>Strict Input Validation (Pydantic v2)"]
    APP --> DB_LAYER["Data Layer<br/>PostgreSQL Row-Level Security (RLS)"]
    DB_LAYER --> STORAGE["Storage at Rest<br/>AES-256-GCM Encrypted Tables & Buckets"]
```

---

## 2. Cryptographic Standards & Secrets Management

- **Data in Transit:** All external and internal traffic mandates TLS 1.3 with secure cipher suites (`TLS_AES_256_GCM_SHA384`). Plain HTTP traffic is permanently redirected to HTTPS with HSTS headers.
- **Data at Rest:** 
  - Database volumes and S3 object stores are encrypted at rest using AES-256.
  - Sensitive third-party OAuth access and refresh tokens are encrypted using **AES-256-GCM** with authenticated 128-bit authentication tags.
- **Password Hashing:** User passwords are encrypted using **Argon2id** (Memory: 64MB, Iterations: 3, Parallelism: 4) or Bcrypt with cost factor 12.
- **Secrets Management:** Secrets are injected exclusively via environment variables or Cloud Secret Managers (AWS Secrets Manager / GCP Secret Manager). Zero plaintext secrets in code or git.

---

## 3. Vulnerability Management & Incident Response

1. **Automated Dependency Auditing:** CI/CD pipelines run automated vulnerability scans using `pip-audit`, `trivy`, and `pnpm audit`. High/Critical CVEs fail build pipelines.
2. **Security Incident Protocol:**
   - *Phase 1 (Detect & Triage):* Automated alert dispatched to SecOps team within 5 minutes.
   - *Phase 2 (Containment):* Session invalidation via Redis token blocklist; compromised OAuth tokens revoked.
   - *Phase 3 (Remediation & Notification):* Patch deployment and required stakeholder notification within regulatory windows (GDPR 72-hour window).

## HTTP access log privacy

Server access logs omit query strings, including legacy OAuth callback values,
before handler formatting. Method, encoded path, protocol and response status
remain available; request processing still receives the original query. Unknown
access-record formats are not emitted. This does not verify independently
configured reverse-proxy or managed ingress logs. See
[ADR-0022](../adr/0022-private-http-access-logging.md).
