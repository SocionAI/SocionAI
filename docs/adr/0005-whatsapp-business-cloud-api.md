# ADR-0005: Meta WhatsApp Business Platform (Cloud API v25.0) Architecture & Prepaid Accounting

- **Status:** Accepted
- **Date:** 2026-11-27
- **Requirement IDs:** `INT-WA-001` .. `INT-WA-012`

## Context

Meta WhatsApp Business Platform introduces strict messaging & financial invariants compared to social publishing channels:
1. Embedded Signup onboarding requires backend `/subscribed_apps` linking and 6-digit two-step PIN `/register` execution within 14 days without storing plaintext PINs.
2. Free-form and interactive messages are strictly restricted to active 24-hour Customer Service Windows (`131047` rejection outside 24h) or 72-hour Click-to-WhatsApp Free Entry Points.
3. Meta transitioned from conversation billing to **per-delivered-message pricing** (July 2025) and deprecated `conversation_analytics` in favor of `pricing_analytics` (Nov 2026). Failed sends due to ecosystem marketing frequency limits (`131049`) are unbilled and must not be retried immediately.
4. No standalone `crm`, `inbox`, or `wallet` module existed in `apps/backend/app/modules/`, and `apps/mobile/` is not yet present in the monorepo.

## Decision

1. **Channel Isolation:** Implement `app/modules/integrations/whatsapp/` reusing Prompt 17 OAuth/Vault/Webhook (`TokenVaultService` AES-256-GCM + `WebhookRoutingIndex` + `X-Hub-Signature-256`) while keeping WABA tokens, permissions (`whatsapp_business_management`, `whatsapp_business_messaging`), webhooks, and phone assets strictly separated from Facebook Pages and Instagram.
2. **Domain-Scoped Inbox & Consent Engine:** Enforce pre-flight 24h CSW validation (`422 WHATSAPP_24H_WINDOW_CLOSED`), explicit `OPTED_IN` consent for `MARKETING` templates, and automatic `STOP`/`UNSUBSCRIBE` opt-out transitions cancelling pending campaign sends.
3. **Two-Phase Prepaid Wallet Metering:** Reserve estimated message cost (`RESERVE`) prior to Cloud API dispatch, settle (`SETTLE`) on dispatch/delivery acceptance, and automatically release/refund (`REFUND_131049` / `RELEASE`) while setting a 24h contact marketing cooldown on `131049`.
4. **Cross-Client Readiness:** Expose full typed contracts in `@socion/ts-types` and versioned REST endpoints (`/api/v1/integrations/whatsapp/...`) consumed by `WhatsAppPanel.tsx` and ready for future `apps/mobile/` integration.
