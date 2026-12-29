# 23 — Open Questions & Business-Owner Decisions Required

> **Approval Status:** Business owner approved all recommended options (`DEC-001`–`DEC-007`) on December 26, 2026. Concrete business values for `DEC-002` (legal entity, physical address, live emails) and `DEC-004` (final pricing numbers) will be plugged in prior to Stage 3 production/checkout rollout.

---

## 1. Decision Register

| ID | Topic | Approved Decision | Status | Impact |
|---|---|---|---|---|
| `DEC-001` | **Canonical Commercial Brand Name** | **SocionAI** (`socionai.com`, `partner.socionai.com`, `admin.socionai.com`); remove `"SocionAI"` and `"SocionAI"` from customer-facing UIs. | **Approved** | Eliminates 3-way naming confusion (`SocionAI` / `SocionAI` / `SocionAI`). |
| `DEC-002` | **Legal Entity, Address & Support Emails** | Use live `socionai.com` emails (`support@socionai.com`, etc.) + registered company details before Stripe Checkout / PROD launch. | **Approved (Values Pending Stage 3)** | Unblocks `PAY-001` & `/contact`, `/privacy`, `/terms`. |
| `DEC-003` | **Refund & Cancellation Policy Terms** | Non-refundable after billing cycle starts (cancel anytime to stop renewal), with 7-day grace/pro-rata exception for annual plans. | **Approved** | Unblocks `PAY-003` & payment gateway review. |
| `DEC-004` | **Pricing Tiers & AI Token Units** | Publish 3–4 transparent tiers + Enterprise "Contact Sales" on `/pricing` backed by `/api/v1/plans`. | **Approved (Values Pending Stage 3)** | Unblocks `CUS-PUB-003` & `PAR-PUB-003`. |
| `DEC-005` | **Verified Testimonials & Case Studies** | Omit placeholder testimonials/metrics until verified customer quotes are provided. | **Approved** | Ensures `AUD-CON-003` compliance. |
| `DEC-006` | **Third-Party Integration Marks & Copy** | Use official unmodified SVGs + factual *"Integrates with..."* phrasing. | **Approved** | Prevents trademark/partner-claim issues. |
| `DEC-007` | **Mobile App Distribution Strategy** | Prioritize **Customer Mobile** (`customer-android-app`, `customer-ios-app`) for Phase 1 store launch, followed by Partner & Admin. | **Approved** | Focuses mobile engineering & App Store review effort. |
