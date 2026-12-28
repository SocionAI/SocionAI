# Unified Social Inbox & Customer Engagement Architecture

**Document ID:** `ARCH-INBOX-001`  
**Module:** `apps/backend/app/modules/inbox/`  
**API Prefix:** `/api/v1/inbox/*`  
**Migration:** [`20261125_0020_unified_social_inbox_schema.py`](file:///d:/GitHub/rakshakar/SocionAI/apps/backend/alembic/versions/20261125_0020_unified_social_inbox_schema.py)  
**ADR Reference:** [ADR-0011](../adr/0011-unified-social-inbox-architecture.md)

---

## 1. Core Architectural Design

```text
  Verified Webhooks & Channel Syncs (Prompts 18–24)
   ├─ GBP Pub/Sub & reviews/sync
   ├─ Meta Feed Comments & Messaging Webhooks (app_review gated)
   ├─ LinkedIn Organization Comments & sync
   ├─ X Mentions & Replies
   ├─ YouTube Video Comments
   └─ WhatsApp Cloud API Webhook & Delivery Receipts
            │
            ▼  (Idempotent Normalizer + Monotonic Timestamp Guard)
  inbox_conversations ──▶ inbox_items (direction, item_type, delivery_status)
            │
            ├──▶ inbox_contacts (conservative verified linking only)
            ├──▶ inbox_internal_notes (@mentions + PublishingNotification, never sent externally)
            ├──▶ inbox_sla_policies (BusinessOperatingHours + BusinessSpecialHours)
            ├──▶ inbox_ai_drafts (AiEngine draft-only + FinOps reserve/settle, zero auto-send)
            └──▶ ApprovalInstance (INBOX_REPLY gate via Prompt 29)
```

---

## 2. Verified Platform Capability Matrix

| Platform | Direct Messages | Comments & Replies | Comment Hide / Delete | Reviews & Owner Reply | Delete Customer Review | Constraints Enforced |
| :--- | :---: | :---: | :---: | :---: | :---: | :--- |
| **Google Business Profile** | No | No | No | Yes | **No (`422`)** | Unverified locations read-only; review deletion blocked |
| **Facebook Pages** | Scope-Gated | Yes | Hide / Delete | Recommendation Sync | No | Requires Meta App Review (`pages_messaging`) + 24h window |
| **Instagram Professional** | Scope-Gated | Yes | Hide / Delete | No | No | Requires App Review (`instagram_manage_messages`) + 24h window |
| **LinkedIn** | **No (`422`)** | Yes | Delete | No | No | No general CRM/DM inbox API (`422` refusal) |
| **X (Twitter)** | Tier-Gated | Mentions / Replies | Hide / Manual Like & Repost | No | No | BYOK paywall tier notes surfaced honestly |
| **YouTube** | **No (`422`)** | Yes | Moderation (`hold`/delete) | No | No | Manual operator reply confirmed; no YouTube DM API |
| **WhatsApp Business** | Yes (24h CSW) | No | No | No | No | Requires `APPROVED` template outside 24h CSW + wallet reserve |
| **Pinterest** | **No (`422`)** | **No (`422`)** | **No** | **No** | **No** | Sync/reply refused honestly (`UNSUPPORTED_PROVIDER_OPERATION`) |

---

## 3. Multi-Tenancy, RBAC & Privacy Boundaries

- All 12 `inbox_*` tables enforce `ENABLE + FORCE ROW LEVEL SECURITY` using `NULLIF(current_setting('app.current_organization_id', true), '')::uuid`.
- All access checks extend the unified `Permission` enum (`inbox:view`, `inbox:reply`, `inbox:assign`, `inbox:notes_manage`, `inbox:labels_manage`, `inbox:sla_manage`, `inbox:ai_assist`, `inbox:contacts_manage`, `inbox:audit_read`) and respect business/branch restrictions via `authorize_business_access`.
- `InboxInternalNote` records (`is_internal=True`) never serialize to any social adapter payload and only alert verified organization members via `PublishingNotification`.
