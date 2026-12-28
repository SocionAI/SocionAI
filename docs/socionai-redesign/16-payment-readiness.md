# 16 — Payment Gateway Readiness & Legal Compliance Checklist

> **Important:** Meeting these requirements is necessary for payment processor review (e.g., Stripe, Razorpay, PayPal), **not** a guarantee of merchant approval. Final legal copy requires counsel/business-owner sign-off.

---

## 1. Readiness Matrix (Distinguishing Legal vs Gateway vs Trust)

| ID | Requirement | Category | Current Repo Status | Action Required |
|---|---|---|---|---|
| `PAY-001` | **Accurate Business Identity & Physical/Support Contact** | `Payment-Provider Requirement` & `Legal` | **Failing:** `/contact` (`CUS-PUB-004`, `PAR-PUB-004`, `ADM-PUB`) uses `.example.com` emails; `customer-portal` `/contact` form is a stub; no physical address or phone. | Publish real legal entity name, registered business address, verified support email (`support@socionai.com`), and working `/contact` API submission. |
| `PAY-002` | **Transparent Pricing, Currency & Billing Cycle** | `Payment-Provider Requirement` | **Partial:** `CUS-PUB-003` (`/pricing`) fetches `/api/v1/plans`, but `PAR-PUB-003` (`/pricing`) is a 1-sentence stub. | Display exact currency, monthly/annual cadence, and overage/AI-token terms before checkout. |
| `PAY-003` | **Standalone Refund & Cancellation Policy** | `Payment-Provider Requirement` | **Partial:** `/refund-policy` exists on all 3 portals, but lacks explicit cancellation deadline, refund window (days), and bank processing timeline (5–10 business days). | Expand `/refund-policy` with clear cancellation mechanics, refund eligibility window, and renewal notice; link in footer & checkout. |
| `PAY-004` | **Terms of Service & Checkout Acknowledgment** | `Payment-Provider Requirement` & `Legal` | **Partial:** `/terms` exists; checkout flow must capture explicit ToS + recurring billing consent. | Add explicit recurring-charge + trial-conversion disclosure & ToS checkbox/notice at checkout. |
| `PAY-005` | **Privacy Policy, Cookie Policy & Data Deletion** | `Legal` (GDPR / CCPA / Meta / Google) | **Partial:** `/privacy`, `/cookies`, `/data-deletion` exist, but contain `.example.com` placeholders and encoding artifacts. | Clean copy, verify Meta data-deletion callback docs, and align with actual cookie/session behavior (`HttpOnly` cookies + `localStorage` org ID). |
| `PAY-006` | **Accurate Product Descriptions & Live Status** | `Payment-Provider Requirement` & `Trust` | **Partial:** `CUS-PUB-001` has hardcoded demo metrics; `PAR`/`ADM` `/status` pages are static text. | Remove fake metrics; wire all `/status` pages to live `/api/v1/platform/status` or `/api/v1/health`. |
| `PAY-007` | **HTTPS / SSL & PCI-DSS Scope Minimization** | `Payment-Provider Requirement` | **Needs Production Infra:** Localhost is HTTP; production requires TLS + hosted Stripe Checkout / Elements so raw card data never touches SocionAI servers. | Enforce HTTPS/HSTS in production ingress and use Stripe-hosted Checkout / Payment Element. |
