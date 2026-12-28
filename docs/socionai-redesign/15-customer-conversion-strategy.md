# 15 — Customer Acquisition, Trust & Conversion Strategy

> **Journey:** `Visitor -> Discovery -> Interest -> Understanding -> Trust -> Registration -> Onboarding -> Purchase -> Usage -> Retention`

---

## 1. Public Website Information Architecture (`apps/customer-portal`)

| Candidate Page | Recommendation | Rationale |
|---|---|---|
| **Home (`/`)** | **Redesign (Critical)** | Replace hardcoded `"Acme Retail Group"` / `88/100` preview with authentic product visuals, clear ICP value prop, and frictionless primary CTA (`Start Free Trial` / `Explore Interactive Demo`). |
| **Features (`/features`) & Solutions (`/solutions`)** | **Add (High)** | Currently absent as dedicated routes; visitors must scroll `/` or sign in to understand Publishing, Unified Inbox, AI Studio, SEO, CRM, and Agency White-Label. |
| **Integrations Directory (`/integrations`)** | **Add (High)** | Showcase verified adapters (Google Business, Meta, LinkedIn, X, YouTube, Pinterest, TikTok, WhatsApp, Google Ads, GA4) with accurate capability scopes. |
| **Pricing (`/pricing`)** | **Redesign (High)** | Keep live `/api/v1/plans`, default to Annual toggle ("Save 20%"), state exact AI token & workspace units, and replace static `COMPARISON_ROWS` with plan-backed matrix. |
| **Interactive Demo / Screenshots** | **Add (Medium)** | Replace static fake metrics with verified, clearly labeled product walkthroughs or interactive sandbox preview. |
| **Case Studies / Testimonials** | **Hold (`Needs Owner Confirmation`)** | Do **not** publish fabricated testimonials or metrics. Add only after verified customer quotes/logos are approved. |
| **Help Center / FAQ (`/help`)** | **Add (Medium)** | Reduces pre-sales friction and support tickets; satisfies WCAG 2.2 `3.2.6` Consistent Help. |
| **About, Contact, Security, Status, Legal** | **Fix & Upgrade (Critical)** | Wire `/contact` (`CUS-PUB-004`) to a real backend endpoint; replace `.example.com` emails; keep `/privacy`, `/terms`, `/refund-policy`, `/cookies`, `/acceptable-use`, `/data-deletion` linked in global footer. |

---

## 2. Conversion Optimization (CRO) Playbook
1. **Above-the-Fold Clarity:** State *what* SocionAI does, *who* it serves (businesses & agencies), and *measurable workflow value* in 1 headline + 1 subhead + 2 CTAs (`Start Free Trial` primary, `Book a Demo` / `View Pricing` secondary).
2. **Trust Signals Near CTAs:** Place security/isolation highlights (PostgreSQL RLS, AES-256-GCM token vault, GDPR/data-deletion compliance) directly adjacent to Pricing & Registration CTAs—not buried only in the footer.
3. **Intent-Based Onboarding (`CUS-AUTH-001` -> `CUS-DASH-001`):** After registration, ask 1 routing question (*Single Business* vs *Agency Managing Clients*) to tailor the 3-step onboarding checklist.
4. **Mobile Conversion:** Sticky bottom CTA bar on `/pricing` and `/` mobile viewports; single-column pricing cards; Passkey/one-tap auth.
