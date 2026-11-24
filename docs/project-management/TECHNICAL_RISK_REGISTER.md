# Technical & Operational Risk Register

**Document ID:** `PM-RISK-2026-001`  
**Classification:** Enterprise Project Risk & Vulnerability Matrix  
**Scoring Model:** Likelihood (1 - 5) x Impact (1 - 5) = Risk Score (1 - 25)  
**Risk Tiers:**  
- 🔴 **Critical (20 - 25):** Immediate architectural showstopper; mandatory remediation.  
- 🟠 **High (12 - 19):** Severe operational or financial threat; remediation required before public launch.  
- 🟡 **Medium (6 - 11):** Manageable risk; standard sprint mitigation.  
- 🟢 **Low (1 - 5):** Acceptable technical debt / minor operational friction.  

---

## 1. Master Risk Matrix

```mermaid
quadrantChart
    title Risk Heat Map (Likelihood vs Impact)
    x-axis Low Likelihood --> High Likelihood
    y-axis Low Impact --> High Impact
    "RISK-001: Connection Pool RLS Leakage": [0.4, 0.95]
    "RISK-002: X API Pricing Collapse": [0.85, 0.85]
    "RISK-003: Google GBP API Approval Delay": [0.90, 0.80]
    "RISK-004: WhatsApp Direct Billing Debt": [0.70, 0.85]
    "RISK-005: Instagram Media Transcode Timeout": [0.80, 0.70]
    "RISK-006: AI FinOps Token Drift": [0.75, 0.65]
    "RISK-007: Celery Beat Single Point of Failure": [0.50, 0.75]
    "RISK-008: Link Scraper SSRF Breach": [0.35, 0.95]
```

---

## 2. Quantitative Risk Evaluation & Contingency Register

| Risk ID | Category | Likelihood (1-5) | Impact (1-5) | Score (1-25) | Severity | Description & Mitigating Controls |
| :--- | :--- | :---: | :---: | :---: | :---: | :--- |
| **`RISK-001`** | Security | 3 | 5 | **15** | 🟠 **HIGH** | **PostgreSQL Connection Pool RLS Bypass:** Reusing async connections without resetting `app.current_tenant_id` exposes tenant data.<br/>*Mitigation:* Connection pool checkout/checkin lifecycle reset listeners (`DISCARD ALL`). |
| **`RISK-002`** | Financial | 5 | 5 | **25** | 🔴 **CRITICAL** | **X API Platform Cost Explosion:** X API charges \$5,000/mo for Pro tier. Shared pooled quotas on \$49/mo plans destroy SaaS gross margins.<br/>*Mitigation:* Bring-Your-Own-Key (BYOK) for standard tiers; pass-through cost metering for enterprise. |
| **`RISK-003`** | External API | 5 | 4 | **20** | 🔴 **CRITICAL** | **Google Business Profile Approval Bottleneck:** Google requires manual enterprise review for GBP API access, taking 4 to 8 weeks.<br/>*Mitigation:* Build and validate entirely on high-fidelity `SandboxMockAdapter`; submit Google Developer Console application immediately. |
| **`RISK-004`** | Financial | 4 | 5 | **20** | 🔴 **CRITICAL** | **WhatsApp Direct Messaging Debt Liability:** Meta bills the platform directly for outbound customer conversations. Unpaid client broadcasts leave the platform liable.<br/>*Mitigation:* Prepaid Credits Wallet architecture; hold balance before broadcast dispatch. |
| **`RISK-005`** | Integration | 4 | 4 | **16** | 🟠 **HIGH** | **Meta Instagram Asynchronous Container Failure:** Publishing media containers before transcoding finishes throws immediate error `2207027`.<br/>*Mitigation:* Celery worker polling state machine checking `status_code == 'FINISHED'` with exponential backoff. |
| **`RISK-006`** | FinOps | 4 | 3 | **12** | 🟠 **HIGH** | **AI Token Estimation Reconciliation Drift:** Billing customers on estimated tokenizer counts causes financial accounting discrepancies.<br/>*Mitigation:* Two-phase FinOps accounting: reserve estimate, settle on provider's exact HTTP response usage tokens. |
| **`RISK-007`** | Operations | 3 | 4 | **12** | 🟠 **HIGH** | **Celery Beat Single Point of Failure (SPOF):** Process crash halts scheduled publishing; multi-instance deployment causes duplicate posts.<br/>*Mitigation:* Redbeat with Redis distributed lock (`redlock`) and standby instance failover. |
| **`RISK-008`** | Security | 2 | 5 | **10** | 🟡 **MEDIUM** | **OpenGraph Link Scraper SSRF:** Pasting internal cloud metadata URLs (`169.254.169.254`) extracts cloud credentials.<br/>*Mitigation:* Hardened HTTP client rejecting non-public IP ranges (RFC 1918/3927) and blocking DNS rebinding. |
| **`RISK-009`** | Compliance | 4 | 4 | **16** | 🟠 **HIGH** | **EU AI Act Transparency Non-Compliance:** Unwatermarked generative AI content published in Europe violates Article 50.<br/>*Mitigation:* Inject C2PA provenance metadata into all generated images and videos. |
| **`RISK-010`** | Architecture | 4 | 4 | **16** | 🟠 **HIGH** | **Direct Mobile Media Upload Bandwidth Saturation:** Mobile clients uploading 100MB+ video files directly to FastAPI bottleneck server event loops.<br/>*Mitigation:* Direct-to-S3 pre-signed multipart upload URLs. |
