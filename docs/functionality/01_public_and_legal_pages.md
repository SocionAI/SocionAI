# 01. Public Marketing, Policy & API-Review Pages

**Portal:** `apps/customer-portal` (`:3000`)  
**Purpose:** Provide copyright-clean public landing, pricing, company, and mandatory third-party API review/compliance pages (Google OAuth / YouTube / GBP, Meta App Review, Stripe, X, LinkedIn, WhatsApp).

## Implemented Routes
- `/` — Public SocionAI landing page with persona entry links (Customer `:3000`, Partner `:3001`, Admin `:3002`).
- `/privacy` — Privacy Policy including explicit **Google API Services User Data Policy (Limited Use)** disclosure.
- `/terms` — Terms of Service.
- `/refund-policy` — Subscription & wallet refund terms.
- `/data-deletion` — User data deletion instructions + Meta Data Deletion callback integration (`POST /api/v1/integrations/meta/data-deletion`).
- `/acceptable-use` — Acceptable Use Policy (anti-spam, platform rate-limit & consent rules).
- `/cookies` — Cookie & session storage notice.
- `/security` — Security architecture overview (AES-256-GCM token vault, PostgreSQL RLS, TOTP MFA, Argon2id).
- `/pricing`, `/about`, `/contact`, `/status` — Commercial plans, company info, support contact, and public service status.
