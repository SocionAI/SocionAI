# WhatsApp Business Cloud API Integration Architecture

**Document ID:** `INT-WA-001`  
**Classification:** Official Third-Party Messaging Specification  
**API Target:** Meta WhatsApp Business Cloud API (Graph API v21.0)  
**Lifecycle Status:** Phase 2 Core Channel  

---

## 1. Cloud API Architecture & Communication Rules

WhatsApp Business operates via Meta's **Cloud API**, hosted on Meta's global infrastructure:

```mermaid
flowchart TD
    subgraph ConversationModel["WhatsApp 24-Hour Messaging Window"]
        INBOUND["Customer Sends Inbound Message<br/>('Hi, what are your store hours?')"] --> OPEN_WINDOW["24-Hour Service Window Opens"]
        OPEN_WINDOW --> FREEFORM["Free-Form AI or Agent Messages Allowed<br/>(Zero template approval required)"]
        OPEN_WINDOW -- "24 Hours Pass Without Customer Reply" --> CLOSE_WINDOW["Window Closes"]
        CLOSE_WINDOW --> TEMPLATE_ONLY["Template Messages ONLY Required<br/>(Marketing, Utility, Authentication)"]
    end
```

---

## 2. Inbound Webhooks & Message Ingestion

Inbound messages, delivery status updates, and customer read receipts arrive via webhooks:
- **Webhook Endpoint:** `POST /api/v1/channels/whatsapp/webhooks`
- **Verification Handshake:** `GET /api/v1/channels/whatsapp/webhooks` with `hub.verify_token` and `hub.challenge`.
- **Payload Processing:** Inbound messages are enqueued to the Celery `webhooks` queue, parsed, and logged under `reputation_conversations`.

---

## 3. Meta Business Verification & Phone Number Tiers

- **Prerequisites:** Organization must complete **Meta Business Verification** and provide a dedicated, non-personal phone number.
- **Messaging Limits:**
  - *Tier 1:* 1,000 unique business-initiated customers / 24 hours.
  - *Tier 2:* 10,000 unique customers / 24 hours.
  - *Tier 3:* 100,000 unique customers / 24 hours.
  - *Tier 4:* Unlimited business-initiated conversations.

---

## 4. Confirmed vs Unsupported Capabilities

### Confirmed Capabilities:
- ✅ Send pre-approved WhatsApp template messages for order alerts, appointment reminders, and promotions.
- ✅ Ingest real-time inbound customer messages and deliver automated AI conversational responses within the 24-hour service window.
- ✅ Track delivery confirmation (`sent`, `delivered`, `read`).
- ✅ Support rich interactive elements: Quick-Reply buttons, Call-to-Action URL buttons, and PDF catalog attachments.

### Unsupported / Prohibited Capabilities:
- ❌ **Unsolicited Mass Outbound Spamming:** Prohibited by WhatsApp Commercial Terms. High spam block rates trigger automatic phone number quality score downgrades and permanent number bans.
- ❌ **Free-Form Outbound Outside 24 Hours:** Prohibited. Messages sent after 24 hours without an approved Meta template fail with error code `131047`.
