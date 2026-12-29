# Meta WhatsApp Business Platform (Cloud API) Integration Guide

> **Module:** `apps/backend/app/modules/integrations/whatsapp/`  
> **Provider Key:** `whatsapp_business` (`v25.0`)  
> **UI Surface:** Customer Portal (`WhatsAppPanel.tsx`) & Shared DTOs (`@socion/ts-types`)

---

## 1. Architecture Overview

SocionAI integrates the Meta WhatsApp Business Platform via the unified Prompt 17 Integration Framework (`OAuthAuthorizationSession`, `IntegrationConnection`, `TokenVaultService` AES-256-GCM encrypted vault, `WebhookRoutingIndex`, `IntegrationAuditLog`, and Celery queues), strictly isolated from Facebook Page and Instagram assets:

- **Onboarding (`Embedded Signup` & `System User / OAuth`):** Exchanges authorization codes or validates system user tokens, discovers WABAs & phone numbers, subscribes the app (`/{waba_id}/subscribed_apps`), and executes 2FA PIN phone registration (`/{phone_number_id}/register`) within the 14-day window without persisting plaintext PINs.
- **Unified Team Inbox & 24h Customer Service Window Engine:** Tracks contacts, explicit opt-in consent, inbound customer messages, automatic `STOP` opt-outs, 24-hour CSW timers, 72-hour Click-to-WhatsApp Free Entry Points, free-form/media/interactive messaging inside the window, and approved-template-only enforcement outside the window.
- **Template Studio & Scheduled Campaigns:** Creates/syncs `MARKETING`, `UTILITY`, and `AUTHENTICATION` templates (`HEADER`/`BODY`/`FOOTER`/`BUTTONS`/`FLOW`), validates opt-in consent before broadcast queuing, dispatches via Celery `publishing` workers, and honors `131049` frequency caps without auto-retry or billing.
- **Prepaid Messaging Wallet & `pricing_analytics`:** Uses two-phase **Reserve -> Settle / Release** accounting aligned with Meta's July 2025 per-delivered-message pricing model and Nov 2026 `pricing_analytics` endpoint.
- **Client Coverage Note:** Full web UI is implemented in `apps/web-customer/src/components/WhatsAppPanel.tsx`. Because `apps/mobile/` is not yet initialized in the monorepo, shared TypeScript contracts in `packages/ts-types/` and versioned REST endpoints (`/api/v1/integrations/whatsapp/...`) expose full API parity for future Expo mobile screens.

See [api-capabilities.md](./api-capabilities.md) for verified API scopes, media limits, webhooks, and error code mappings.
