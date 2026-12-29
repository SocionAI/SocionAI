# ADR-0011: Provider-Normalized Unified Social Inbox, Capability-Gated Engagement & Non-Simulated SLA Architecture

**Status:** Accepted  
**Date:** 2026-11-28  
**Scope:** Prompt 30 — Unified Social Inbox & Customer Engagement Management  

## Context
The SocionAI platform integrates seven customer interaction surfaces (`google_business_profile`, `facebook`, `instagram`, `linkedin`, `x`, `youtube`, `whatsapp_business`) alongside `pinterest`, each governed by materially different API capabilities, App Review scopes (`pages_messaging`, `instagram_manage_messages`), 24-hour customer service windows (WhatsApp & Meta), and moderation limits (e.g., Google Business Profile customer reviews cannot be deleted via API; Pinterest provides no organic DM/comment inbox endpoints).

## Decision
1. **Normalized Projection Layer (`apps/backend/app/modules/inbox/`):** Introduce 12 PostgreSQL RLS-enforced tables (`20261125_0020`) centered on `inbox_conversations`, `inbox_items`, and `inbox_contacts` backed idempotently by verified Prompt 18–24 provider records (`GoogleBusinessReview`, `MetaSocialComment`, `LinkedInComment`, `XMentionAndReply`, `YouTubeComment`, `WhatsAppMessage`) and live webhooks (`GBP Pub/Sub`, `Meta webhook`, `WhatsApp webhook`), enforcing monotonic `occurred_at` progression across out-of-order deliveries.
2. **Strict Capability & App-Review Guard (`capability_guard.py`):** Block unsupported or unverified channel actions cleanly with `422 UNSUPPORTED_PROVIDER_OPERATION` (`pinterest`, `private_inmail`, `youtube` DMs, `delete_customer_review`, unapproved Meta DM scopes, and expired 24-hour messaging windows requiring `APPROVED` WhatsApp templates).
3. **Human-in-the-Loop AI & Approval Coupling (`ai_assistant.py`, `service.py`):** Confine AI Studio engagement to `DRAFT_READY` suggestions, summaries, translations, and lead/sentiment extraction via two-phase FinOps accounting (`_reserve_ai_units` / `confirm_usage`); prohibit auto-sending; route governed replies cleanly into Prompt 29 (`ApprovalTargetType.INBOX_REPLY` -> `submit_for_approval`); isolate `inbox_internal_notes` from external dispatch adapters.
4. **Business-Hours SLA & Conservative Contact Linking (`sla.py`, `normalizer.py`):** Compute SLA deadlines against `BusinessOperatingHours` and `BusinessSpecialHours`, emit deduplicated `PublishingNotification` escalation alerts, and prevent heuristic cross-platform PII merging by requiring explicit operator verification or verified WhatsApp/E.164 phone keys.

## Consequences
- Every platform capability, missing OAuth permission, and delivery failure surfaces honestly to operators without simulated interactions or duplicate notification pipelines.
- Cross-module reuse of `PublishingNotification`, `ApprovalWorkflow`, `AiContentJob`, and `app/core/authorization.py` keeps the modular monolith boundary intact.
