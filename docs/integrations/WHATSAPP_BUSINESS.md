# WhatsApp Business Platform (Cloud API) Integration Specification

> **Document ID:** `INT-WA-001`  
> **Provider Key:** `whatsapp_business` (`v25.0`)  
> **Compliance Rule:** Strict separation of WhatsApp Business Account (WABA) messaging from Facebook/Instagram social channels  
> **Capability & API Matrix:** See [docs/integrations/whatsapp/api-capabilities.md](./whatsapp/api-capabilities.md)

---

## 1. Key Operational Constraints

1. **24-Hour Customer Service Window:** Free-form text, media, location, contacts, and interactive replies (<= 3 Quick Reply buttons, <= 10 interactive list rows) are permitted ONLY within 24 hours of a customer's latest inbound WhatsApp message. Outside the 24-hour window, Meta rejects non-template sends with error `131047`. SocionAI enforces this check pre-flight (`422 WHATSAPP_24H_WINDOW_CLOSED`).
2. **Pre-Approved Templates & Opt-In:** Outbound messages outside the 24-hour window MUST use Meta `APPROVED` templates (`MARKETING`, `UTILITY`, `AUTHENTICATION`). `MARKETING` templates and broadcast campaigns strictly enforce explicit contact opt-in consent (`OPTED_IN`) and honor inbound `STOP` / `UNSUBSCRIBE` / `END` / `QUIT` / `CANCEL` opt-outs automatically.
3. **Portfolio Messaging Tiers & Pacing:** Limits (`250` unverified -> `2K` / `10K` / `100K` / `UNLIMITED`) apply at the **Meta Business Portfolio** level and scale based on phone quality ratings (`GREEN`, `YELLOW`, `RED`). Standard Cloud API throughput defaults to `80 MPS` (`1,000 MPS` eligible; `20 MPS` Coexistence).
4. **Per-Message Pricing & `131049` Guard (July 2025+):** Meta bills per delivered message by market/category (with legacy `conversation_analytics` sunsetted Nov 1, 2026 in favor of `pricing_analytics`). Delivery drops with `131049` (per-user marketing cap) are NEVER retried immediately (24h contact cooldown) and NEVER debited from the tenant wallet.

---

## 2. Webhook Architecture (`X-Hub-Signature-256`)

- **Endpoints:**
  - `GET /api/v1/integrations/whatsapp/webhooks` & `GET /api/v1/integrations/webhooks/whatsapp_business` — handles `hub.mode=subscribe`, `hub.verify_token`, and echoes `hub.challenge`.
  - `POST /api/v1/integrations/whatsapp/webhooks` & `POST /api/v1/integrations/webhooks/whatsapp_business` — validates `X-Hub-Signature-256` HMAC-SHA256 signature BEFORE trusting JSON payload, enforces 5-minute replay freshness, deduplicates via Redis + database, resolves `WebhookRoutingIndex` tenant RLS context, and processes asynchronously on Celery `sync` queue.
- **Handled Webhook Fields:** `messages`, `statuses` (`sent`, `delivered`, `read`, `failed`), `message_template_status_update`, `phone_number_quality_update`, `account_update`, `account_alerts`, and CTWA/Page CTA `referral` attribution (72h Free Entry Point).
