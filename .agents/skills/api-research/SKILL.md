---
name: api-research
description: Conducts rigorous investigation of third-party APIs (Google, Meta, LinkedIn, X, WhatsApp), verifies official endpoints, OAuth scopes, quotas, and records verifiable capability evidence.
---

# Third-Party API Research & Verification Skill

## Purpose
Guarantees that all external platform integrations (social networks, search engines, ad platforms, messaging APIs) are grounded in official documentation and verified API contracts. Never assume an endpoint exists.

## When to Use
- Before designing or implementing adapters for Google Business Profile, Meta, LinkedIn, X, WhatsApp, Google Ads, or GA4.
- When validating OAuth permission scopes, token expiration lifecycles, and refresh protocols.
- When calculating rate limits, commercial API pricing, or batch upload quotas.
- When resolving third-party API deprecations or version upgrades.

## When Not to Use
- For designing internal FastAPI REST routes (use `python-fastapi`).
- For general software architecture patterns (use `solution-architecture`).

## Required Documentation References
- [`docs/integrations/GOOGLE_BUSINESS_PROFILE.md`](file:///d:/scratch/Social_Media_Tool/docs/integrations/GOOGLE_BUSINESS_PROFILE.md)
- [`docs/integrations/META.md`](file:///d:/scratch/Social_Media_Tool/docs/integrations/META.md)
- [`docs/integrations/LINKEDIN.md`](file:///d:/scratch/Social_Media_Tool/docs/integrations/LINKEDIN.md)
- [`docs/integrations/X_PLATFORM.md`](file:///d:/scratch/Social_Media_Tool/docs/integrations/X_PLATFORM.md)
- [`docs/integrations/WHATSAPP_BUSINESS.md`](file:///d:/scratch/Social_Media_Tool/docs/integrations/WHATSAPP_BUSINESS.md)

---

## Step-by-Step API Research Protocol

```mermaid
flowchart TD
    PLATFORM["Select Target External Platform"] --> DOCS["1. Consult Official Documentation & API Version"]
    DOCS --> AUTH_INSPECT["2. Verify OAuth 2.0 Flow & Required Scopes"]
    AUTH_INSPECT --> QUOTA_INSPECT["3. Audit Rate Limits & Commercial Pricing Tiers"]
    QUOTA_INSPECT --> CAPABILITY["4. Distinguish Confirmed vs Unsupported Operations"]
    CAPABILITY --> EVIDENCE["5. Record Contract in docs/integrations/<platform>.md"]
```

### Verification Criteria Checklist:
1. **API Version Pinning:** Identify exact active API version (e.g. Meta Graph API `v21.0`, Google Ads `v18`, X API `v2`).
2. **App Review & Whitelisting:** Note if the permission requires manual developer platform review (e.g., Meta App Review, Google Business Profile manual project approval, LinkedIn MDP).
3. **Webhook Protocol:** Verify whether notifications use standard HTTP webhooks (Meta, WhatsApp) or Cloud Pub/Sub topics (Google Business Profile).
4. **Unsupported Capabilities:** Explicitly record what the API **cannot** do (e.g. personal Facebook profile posting, direct review deletion, Instagram Stories with link stickers).

## Technical & Compliance Standards
- Never store live credentials, client secrets, or refresh tokens in documentation or agent context.
- Always document sandbox availability. If no official sandbox exists (e.g. Google Business Profile), specify mock adapter requirements.

## Completion Criteria & Expected Deliverables
- Updated integration specification in `docs/integrations/<platform>.md`.
- Documented list of required OAuth scopes, rate limits, and unsupported features.
