import type { MobilePersona } from "../apiClient";

export type MobilePublicPageKey =
  | "features"
  | "integrations-overview"
  | "ai-architecture"
  | "solutions"
  | "mobile-apps"
  | "capabilities"
  | "security-controls"
  | "operations-scope"
  | "blog"
  | "pricing"
  | "security"
  | "about"
  | "contact"
  | "status"
  | "privacy"
  | "terms"
  | "refund-policy"
  | "data-deletion"
  | "acceptable-use"
  | "cookies";

export interface MobileNavSubItem {
  key: MobilePublicPageKey;
  label: string;
}

export interface MobileNavMenuGroup {
  id: string;
  label: string;
  items: MobileNavSubItem[];
}

export interface MobilePublicPageSection {
  heading: string;
  body: string;
}

export interface MobilePublicPageDefinition {
  key: MobilePublicPageKey;
  eyebrow: string;
  title: string;
  summary: string;
  highlights: string[];
  sections: MobilePublicPageSection[];
}

const SHARED_LEGAL_KEYS: MobileNavSubItem[] = [
  { key: "privacy", label: "Privacy Policy" },
  { key: "terms", label: "Terms of Service" },
  { key: "refund-policy", label: "Refund Policy" },
  { key: "data-deletion", label: "Data Deletion" },
  { key: "acceptable-use", label: "Acceptable Use" },
  { key: "cookies", label: "Cookie Policy" },
];

export const MOBILE_HEADER_MENUS: Record<MobilePersona, MobileNavMenuGroup[]> = {
  customer: [
    {
      id: "platform",
      label: "Platform",
      items: [
        { key: "features", label: "Capabilities & AI Studio" },
        { key: "integrations-overview", label: "Channel Integrations" },
        { key: "ai-architecture", label: "AI Metering & Approvals" },
      ],
    },
    {
      id: "solutions",
      label: "Solutions",
      items: [
        { key: "solutions", label: "For Businesses & Teams" },
        { key: "mobile-apps", label: "Customer Mobile Apps" },
        { key: "about", label: "About SocionAI" },
      ],
    },
    {
      id: "resources",
      label: "Resources & Pricing",
      items: [
        { key: "pricing", label: "Plans, 15-Day Trial & 80% Promo" },
        { key: "blog", label: "Growth Blog" },
        { key: "security", label: "Security Trust Center" },
        { key: "status", label: "System Status" },
        { key: "contact", label: "Contact" },
      ],
    },
    {
      id: "legal",
      label: "Legal & Compliance",
      items: SHARED_LEGAL_KEYS,
    },
  ],
  partner: [
    {
      id: "partner-hub",
      label: "Partner Hub",
      items: [
        { key: "capabilities", label: "Partner Capabilities" },
        { key: "mobile-apps", label: "Partner Mobile Apps" },
        { key: "about", label: "About Partner Network" },
      ],
    },
    {
      id: "partner-commercial",
      label: "Trust & Commercial",
      items: [
        { key: "pricing", label: "Partner Tiers & Payouts" },
        { key: "security", label: "Partner Security" },
        { key: "status", label: "System Status" },
        { key: "contact", label: "Partner Support" },
      ],
    },
    {
      id: "legal",
      label: "Legal & Compliance",
      items: SHARED_LEGAL_KEYS,
    },
  ],
  admin: [
    {
      id: "governance",
      label: "Governance",
      items: [
        { key: "security-controls", label: "Security & Access Controls" },
        { key: "operations-scope", label: "Platform Operations Scope" },
        { key: "pricing", label: "Commercial Plans & Policy" },
      ],
    },
    {
      id: "trust",
      label: "Trust & Reliability",
      items: [
        { key: "security", label: "Security Architecture" },
        { key: "about", label: "About Platform Admin" },
        { key: "status", label: "System Status" },
        { key: "contact", label: "Operator Contact" },
      ],
    },
    {
      id: "legal",
      label: "Legal & Compliance",
      items: SHARED_LEGAL_KEYS,
    },
  ],
};

export function normalizeMobilePageKey(rawHref: string): MobilePublicPageKey | null {
  const cleaned =
    rawHref.trim().replace(/^\/+#?/, "").replace(/^#/, "").split(/[?#]/)[0] ?? "";
  if (!cleaned) return null;
  const aliasMap: Record<string, MobilePublicPageKey> = {
    features: "features",
    "integrations-overview": "integrations-overview",
    "ai-architecture": "ai-architecture",
    solutions: "solutions",
    "mobile-apps": "mobile-apps",
    capabilities: "capabilities",
    "security-controls": "security-controls",
    "operations-scope": "operations-scope",
    blog: "blog",
    pricing: "pricing",
    security: "security",
    about: "about",
    contact: "contact",
    status: "status",
    privacy: "privacy",
    terms: "terms",
    "refund-policy": "refund-policy",
    "data-deletion": "data-deletion",
    "acceptable-use": "acceptable-use",
    cookies: "cookies",
  };
  return aliasMap[cleaned] ?? null;
}

export function getMobilePublicPage(
  persona: MobilePersona,
  key: MobilePublicPageKey,
): MobilePublicPageDefinition {
  const personaLabel =
    persona === "admin"
      ? "Platform Administration"
      : persona === "partner"
        ? "SocionAI for Partners"
        : "SocionAI Customer Workspace";

  switch (key) {
    case "features":
      return {
        key,
        eyebrow: `${personaLabel} · PLATFORM`,
        title: "AI Creative Studio, Publishing & CRM Features",
        summary:
          "Generate on-brand posts across Gemini, OpenAI, and Claude routers, route reviews under 3 stars for human approval, and publish cleanly from one unified workspace.",
        highlights: [
          "Two-phase Redis reserve + PostgreSQL settle token metering",
          "Unified inbox spanning Google Business Profile, Meta, LinkedIn, X & WhatsApp",
          "Human-in-the-loop approval gates and campaign ROI scorecards",
        ],
        sections: [
          {
            heading: "Content & AI Studio",
            body: "Multi-provider LLM failover with C2PA provenance tags and Brand Kit guardrails.",
          },
          {
            heading: "Omnichannel Scheduling",
            body: "Queued Celery workers honor API quotas, container readiness polling, and idempotency keys.",
          },
        ],
      };
    case "integrations-overview":
      return {
        key,
        eyebrow: `${personaLabel} · INTEGRATIONS`,
        title: "Channel Integrations & Encrypted Token Vault",
        summary:
          "Connect Google Business Profile, Meta/Instagram, LinkedIn, X, YouTube, Pinterest, WhatsApp Business, Twilio/MSG91 SMS, and Stripe/Razorpay billing webhooks.",
        highlights: [
          "AES-256-GCM encryption with unique 12-byte random IV per secret",
          "SSRF DNS validation blocking private and cloud metadata CIDRs",
          "HMAC webhook signature + 5-minute replay window protection",
        ],
        sections: [
          {
            heading: "Verified Provider Adapters",
            body: "All third-party channels implement ChannelAdapterPort with SandboxMockAdapter safety in DEV.",
          },
          {
            heading: "Instagram & GBP Compliance",
            body: "Polls Instagram media containers to FINISHED state and enforces GBP <3-star approval gates.",
          },
        ],
      };
    case "ai-architecture":
      return {
        key,
        eyebrow: `${personaLabel} · FINOPS`,
        title: "AI Metering, Failover & Review Approval Flow",
        summary:
          "Every generation tracks exact prompt and completion tokens against your plan entitlement while enforcing human sign-off on sensitive replies.",
        highlights: [
          "Deterministic Gemini → GPT-4o → Claude fallback chain",
          "Zero negative balance slippage via Redis atomic reservation",
          "Mandatory manual review gate for <3-star customer reviews",
        ],
        sections: [
          {
            heading: "FinOps Precision",
            body: "Provider usage metadata reconciles reserved tokens cleanly after every generation.",
          },
          {
            heading: "Auditability",
            body: "All approvals, rejections, and overrides record reviewer identity and timestamp.",
          },
        ],
      };
    case "solutions":
      return {
        key,
        eyebrow: `${personaLabel} · SOLUTIONS`,
        title: "Solutions for Local Businesses, Multi-Location Brands & Teams",
        summary:
          "Standardize brand voice, protect customer data per tenant with PostgreSQL RLS, and automate local search & social engagement without manual spreadsheets.",
        highlights: [
          "Dedicated tenant workspaces with strict RBAC roles",
          "Local SEO rank tracking & Google Business Profile sync",
          "Mobile-first approvals and campaign calendars",
        ],
        sections: [
          {
            heading: "Growth Teams",
            body: "Draft campaigns once and adapt formats per channel automatically.",
          },
          {
            heading: "Franchise & Multi-Site Ops",
            body: "Assign location-scoped members while executives monitor aggregate ROI.",
          },
        ],
      };
    case "mobile-apps":
      return {
        key,
        eyebrow: `${personaLabel} · MOBILITY`,
        title: `${personaLabel} Android & iOS Apps`,
        summary:
          persona === "partner"
            ? "Dedicated Partner Android & iOS apps for KYC document uploads, weekday booking availability, directory sync, and payout settlements."
            : "Dedicated Android & iOS apps with modal sign-in/register, Email & SMS OTP verification, 15-day trial & 80% off Month-1 billing, and offline draft queuing.",
        highlights: [
          "Hardware-backed Expo SecureStore token storage",
          "Native modal AuthModal & MobileBillingSheet checkout UX",
          "Automatic dark/light SocionAI theme & footer sync",
        ],
        sections: [
          {
            heading: "Cross-Platform Security",
            body: "Enforces strict persona boundaries so customer sessions cannot enter partner or admin tools.",
          },
          {
            heading: "Pre-Signed Direct Uploads",
            body: "Media assets upload directly to S3-compatible object storage without blocking API threads.",
          },
        ],
      };
    case "capabilities":
      return {
        key,
        eyebrow: "PARTNER HUB · CAPABILITIES",
        title: "Partner, Agency & Vendor Operating Capabilities",
        summary:
          "Manage authorized client organizations, submit KYC verification, set staff weekday booking windows, queue NAP directory updates, and track payout statements.",
        highlights: [
          "Isolated Partner/Agency multi-client switcher",
          "Staff availability editor & booking conflict prevention",
          "Transparent partner payout ledger & KYC reviewer workflow",
        ],
        sections: [
          {
            heading: "Tenant Separation",
            body: "Partner operators only see organizations matching their explicit agency/vendor membership.",
          },
          {
            heading: "White-Label & Directories",
            body: "Configure verified business domains and local directory listings securely.",
          },
        ],
      };
    case "security-controls":
      return {
        key,
        eyebrow: "ADMIN GOVERNANCE · SECURITY",
        title: "Platform Security, RBAC & Cryptographic Controls",
        summary:
          "Zero unauthenticated operational data disclosure, mandatory Admin MFA, immutable RBAC approval audits, and write-only AES-256-GCM secret management.",
        highlights: [
          "NO_ROLE & APPROVAL_PENDING accounts enforced read-only at API & DB layers",
          "PostgreSQL FORCE ROW LEVEL SECURITY on all tenant tables",
          "Unique 12-byte IV AES-256-GCM encryption for Stripe/Razorpay/Twilio/MSG91 secrets",
        ],
        sections: [
          {
            heading: "Privilege Escalation Prevention",
            body: "Users cannot self-assign privileged roles; role grants require authorized admin approval.",
          },
          {
            heading: "Secret Non-Disclosure",
            body: "Credential values never return in GET responses across Admin Web or Admin Mobile.",
          },
        ],
      };
    case "operations-scope":
      return {
        key,
        eyebrow: "ADMIN GOVERNANCE · CONTROL PLANE",
        title: "Platform Operations Scope & Runtime Configuration",
        summary:
          "Configure subscription plans, 15-day trials, 80% first-month offers, OTP policies, external billing/SMS providers, Brand Studio footers, and DEV/QA/PROD release gates.",
        highlights: [
          "Live billing, trial & promotional eligibility policy controls",
          "Direct Admin management of Stripe, Razorpay, Twilio & MSG91 providers",
          "Environment-isolated runtime configuration & change impact analysis",
        ],
        sections: [
          {
            heading: "Policy Propagation",
            body: "Admin updates propagate immediately to checkout pricing engines and OTP verification flows.",
          },
          {
            heading: "Release Discipline",
            body: "Change impact analysis and explicit approval gates protect staging and production environments.",
          },
        ],
      };
    case "blog":
      return {
        key,
        eyebrow: "SOCIONAI RESOURCES · BLOG",
        title: "Growth Playbooks, Product Releases & Compliance Notes",
        summary:
          "Read practical guides on local SEO growth, WhatsApp approved templates, multi-tenant AI marketing efficiency, and transparent SaaS billing practices.",
        highlights: [
          "How embedded 15-day trials work inside Month-1 subscriptions",
          "Best practices for 80% Month-1 promotional transparency",
          "Deploying compliant recurring payment mandates across Cards & UPI",
        ],
        sections: [
          {
            heading: "Featured Guide: Compliant Recurring Mandates",
            body: "Why entering a card or bank number never implies auto-debit consent without verified bank authentication.",
          },
          {
            heading: "Engineering Note: Two-Phase FinOps",
            body: "Keep AI token spend accurate using Redis reserve + PostgreSQL settlement.",
          },
        ],
      };
    case "pricing":
      return {
        key,
        eyebrow: `${personaLabel} · PRICING`,
        title: "Transparent Plans, 15-Day Trial & 80% Month-1 Offer",
        summary:
          "Eligible first-time subscribers receive an 80% introductory discount on Month 1 alongside a 15-day trial embedded inside Month 1 — followed by full published pricing from Month 2 onward.",
        highlights: [
          "Starter example: ₹1,000/mo plan → ₹200 Month 1 + GST, then ₹1,000/mo + GST Month 2+",
          "15-day trial activates only after registration, OTP verification, >=1 month plan & verified checkout",
          "Full checkout breakdown of taxes, mandates, EMI disclosures & renewal dates",
        ],
        sections: [
          {
            heading: "Introductory Offer Guardrails",
            body: "One-time promotional eligibility checked on the backend; second-month price is always disclosed clearly.",
          },
          {
            heading: "Payment & Mandate Choices",
            body: "Supports Cards, UPI AutoPay, Bank e-Mandates, Net Banking, provider-confirmed EMI, or manual renewal.",
          },
        ],
      };
    case "security":
      return {
        key,
        eyebrow: `${personaLabel} · TRUST CENTER`,
        title: `${personaLabel} Security Architecture`,
        summary:
          "Protected end-to-end by Argon2id password hashing, TOTP MFA, server-verified visual + audio CAPTCHA, DNS-level SSRF filters, and PostgreSQL FORCE RLS.",
        highlights: [
          "Opaque hashed OTP storage with attempt & resend cooldown caps",
          "Encrypted OAuth & payment-provider credential vault",
          "Immutable security & role assignment audit logging",
        ],
        sections: [
          {
            heading: "Session Security",
            body: "Web uses HttpOnly/SameSite cookies; Mobile uses Expo SecureStore encrypted keychains.",
          },
          {
            heading: "CAPTCHA & Abuse Controls",
            body: "No CAPTCHA answer is ever exposed in API tokens or frontend DOM.",
          },
        ],
      };
    case "about":
      return {
        key,
        eyebrow: `${personaLabel} · ABOUT`,
        title: `About ${personaLabel}`,
        summary:
          "SocionAI unifies omnichannel marketing automation, partner operations, billing governance, and multi-tenant SaaS compliance across web, Android, and iOS.",
        highlights: [
          "Modular monolith backend built with Python FastAPI + PostgreSQL 16 RLS",
          "Strictly isolated Customer, Partner, and Admin portals and mobile apps",
          "Designed for SMBs, multi-location brands, agencies, and enterprise teams",
        ],
        sections: [
          {
            heading: "Architecture Philosophy",
            body: "Backend authorization, pricing, trial eligibility, and mandate states remain single sources of truth.",
          },
        ],
      };
    case "contact":
      return {
        key,
        eyebrow: `${personaLabel} · SUPPORT`,
        title: `${personaLabel} Contact & Support`,
        summary:
          "Reach technical support at support@socionai.com, partner onboarding at partners@socionai.com, or submit a tracked support ticket inside your workspace.",
        highlights: [
          "Customer Workspace Support: support@socionai.com",
          "Partner & Vendor Onboarding: partners@socionai.com",
          "Security Disclosures: security@socionai.com",
        ],
        sections: [
          {
            heading: "In-App Ticketing",
            body: "Signed-in users can file tenant-scoped support tickets with priority SLA tracking.",
          },
        ],
      };
    case "status":
      return {
        key,
        eyebrow: `${personaLabel} · RELIABILITY`,
        title: "Platform & Service Status",
        summary:
          "All SocionAI portals, FastAPI Control Plane (/api/v1/health), PostgreSQL 16 RLS cluster, Redis broker, and Celery Beat billing/OTP workers are monitored continuously.",
        highlights: [
          "Strict environment separation across DEV, QA & PROD",
          "Asynchronous Celery queues for publishing, AI, webhooks & renewal lifecycle",
          "Automated health checks and incident audit logs",
        ],
        sections: [
          {
            heading: "Runtime Subsystems",
            body: "API gateway, database connection pooler, Redis cache, and Mailpit/SMTP capture run isolated health probes.",
          },
        ],
      };
    case "privacy":
      return {
        key,
        eyebrow: "LEGAL & PRIVACY",
        title: `${personaLabel} Privacy Policy`,
        summary:
          "SocionAI follows the Google API Services User Data Policy (including Limited Use). Stored OAuth tokens use AES-256-GCM and tenant data is isolated via PostgreSQL RLS.",
        highlights: [
          "Minimal necessary data collection for OTP verification and billing",
          "Zero selling of personal or connected social channel data",
          "Full GDPR data export & deletion endpoints",
        ],
        sections: [
          {
            heading: "Verification & Payment Privacy",
            body: "OTPs are hashed with CSPRNG salts and raw secrets/payment tokens are never logged.",
          },
        ],
      };
    case "terms":
      return {
        key,
        eyebrow: "LEGAL & TERMS",
        title: `${personaLabel} Terms of Service`,
        summary:
          "Use of SocionAI requires adherence to connected network policies, explicit messaging opt-in, manual review of <3-star replies, and accurate account role usage.",
        highlights: [
          "Introductory 80% discount applies to Month 1 only",
          "Recurring deductions happen strictly under verified payment mandates",
          "Strict prohibition against privilege escalation or multi-account trial abuse",
        ],
        sections: [
          {
            heading: "Subscription Terms",
            body: "15-day trials form part of Month 1 and revert to full plan pricing on Month 2 renewals.",
          },
        ],
      };
    case "refund-policy":
      return {
        key,
        eyebrow: "LEGAL & BILLING",
        title: `${personaLabel} Billing & Refund Policy`,
        summary:
          "SaaS subscriptions, promotional discounts, renewal retries, 7-day grace periods, mandate revocations, and admin-processed refunds follow full ledger traceability.",
        highlights: [
          "Invoices & itemized tax receipts available in Billing History",
          "Customers can cancel auto-renewal or revoke mandates without losing audit records",
          "Refund adjustments processed with mandatory reason & audit ID",
        ],
        sections: [
          {
            heading: "EMI & Installment Notice",
            body: "Installment terms and no-cost EMI availability strictly follow confirmed payment provider rules.",
          },
        ],
      };
    case "data-deletion":
      return {
        key,
        eyebrow: "LEGAL & DATA RIGHTS",
        title: "Data Deletion & Offboarding",
        summary:
          "Disconnect social OAuth channels anytime or invoke automated deletion callbacks and GDPR offboarding exports across your organization.",
        highlights: [
          "Immediate cryptographic revocation of connected channel tokens",
          "Meta signed data-deletion callback endpoint supported",
          "Audited retention & purge records for compliance",
        ],
        sections: [
          {
            heading: "How to Request Deletion",
            body: "Trigger account/data deletion from Security Settings or email privacy@socionai.com.",
          },
        ],
      };
    case "acceptable-use":
      return {
        key,
        eyebrow: "LEGAL & SAFETY",
        title: "Acceptable Use Policy",
        summary:
          "Automated spam, unsolicited WhatsApp broadcasts, fake reviews, rate-limit circumvention, and unauthorized role access are strictly prohibited.",
        highlights: [
          "Respect Instagram 50 posts/24h cap & GBP review rules",
          "No automated brute forcing of OTP or CAPTCHA challenges",
          "Zero cross-tenant scraping or privilege probing",
        ],
        sections: [
          {
            heading: "Enforcement",
            body: "Violations trigger immediate account suspension and immutable security event logging.",
          },
        ],
      };
    case "cookies":
      return {
        key,
        eyebrow: "LEGAL & STORAGE",
        title: "Cookie & Mobile Storage Policy",
        summary:
          "Web portals use strictly necessary HttpOnly, Secure, SameSite=Strict session cookies; mobile apps use hardware-backed Expo SecureStore storage.",
        highlights: [
          "Zero third-party ad-tracking cookies on portals or mobile",
          "Session cookies cleared cleanly upon explicit Sign Out",
          "Theme preference stored locally per user experience",
        ],
        sections: [
          {
            heading: "Authentication State Preservation",
            body: "Deep-link destinations (`?next=...`) restore safely after modal authentication completes.",
          },
        ],
      };
  }
}
