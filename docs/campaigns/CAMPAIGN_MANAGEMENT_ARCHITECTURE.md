# Campaign Management & Omnichannel Marketing Orchestration Architecture

**Document ID:** `ARCH-CAMP-032`  
**Module Path:** `apps/backend/app/modules/campaigns/`  
**Migration:** `20261129_0022_campaign_management_and_otp_schema.py`  
**ADR Reference:** [ADR-0013](../adr/0013-campaign-management-reusable-ui-and-email-otp.md)

---

## 1. Domain Overview & Bounded Integration

The Campaign Management module coordinates omnichannel marketing initiatives without duplicating third-party channel adapters, AI generation logic, approval engines, or billing ledgers:

- **Channel Capability Honesty (`catalog.py`):** Exposes 12 validated objectives (`BRAND_AWARENESS` through `CUSTOMER_RETENTION`) and honest capabilities across `google_business_profile`, `meta_facebook`, `meta_instagram`, `linkedin`, `x`, `youtube`, `pinterest`, `whatsapp_business`, `google_ads`, and `google_analytics`.
- **Upstream Reuse:**
  - `integrations`: Binds connected accounts (`IntegrationConnection`), `GoogleAdsCampaign`, `WhatsAppCampaign`, and `GoogleAnalyticsMetricRecord`.
  - `ai_engine` & `publishing`: Attaches `AiGeneratedContent`, `AiGeneratedMediaAsset`, `PublishingMediaAsset`, and `ContentSchedule` (`campaign_label` linkage).
  - `approvals`: Registers `ApprovalTargetType.CAMPAIGN` into multi-stage workflows and synchronizes approval outcomes via `handle_campaign_approval_transition()`.
  - `inbox` & `whatsapp`: Audience segment estimator queries `InboxContact` joined with `WhatsAppContact.opt_in_status`, tracking `opted_in_count` and `suppressed_count`.
  - `billing`: Enforces `campaigns.max`, `campaigns.active.max`, `campaigns.budget_controls.enabled`, `campaigns.analytics.enabled`, and `campaigns.export.enabled` (preserving Multi-Tenancy Architecture internal enterprise mode).
  - `publishing/notifications` + `common/email`: Emits deduplicated `CAMPAIGN_BUDGET_THRESHOLD` (80% threshold) and `CAMPAIGN_BUDGET_EXHAUSTED` (100%) alerts with transactional email dispatch.

---

## 2. 11-State Lifecycle State Machine

```text
DRAFT -> PLANNED | PENDING_APPROVAL | CANCELLED | ARCHIVED
PLANNED -> DRAFT | PENDING_APPROVAL | APPROVED | SCHEDULED | ACTIVE | CANCELLED | ARCHIVED
PENDING_APPROVAL -> APPROVED | PLANNED | DRAFT | CANCELLED | FAILED
APPROVED -> SCHEDULED | ACTIVE | PLANNED | CANCELLED | ARCHIVED
SCHEDULED -> ACTIVE | PAUSED | PLANNED | CANCELLED | FAILED
ACTIVE -> PAUSED | COMPLETED | CANCELLED | FAILED
PAUSED -> ACTIVE | COMPLETED | CANCELLED | ARCHIVED
COMPLETED -> ARCHIVED
CANCELLED -> ARCHIVED | DRAFT
FAILED -> PLANNED | DRAFT | CANCELLED | ARCHIVED
```

- New campaigns always initialize in `DRAFT` (never auto-activated).
- Launching to `SCHEDULED` or `ACTIVE` fails closed (`422 CAMPAIGN_NO_CHANNELS`) if zero channels are attached, and fails closed (`422 CAMPAIGN_APPROVAL_REQUIRED`) when `approval_required=True` and `approval_status != "APPROVED"`.

---

## 3. PostgreSQL RLS Data Model (13 Tenant Tables)

All 13 tables enforce `organization_id` + `ENABLE ROW LEVEL SECURITY` + `FORCE ROW LEVEL SECURITY` + composite `(organization_id, created_at DESC)` indexes and FK B-tree indexes:

1. `campaigns`
2. `campaign_channels`
3. `campaign_asset_links`
4. `campaign_audience_segments`
5. `campaign_audience_links`
6. `campaign_budgets`
7. `campaign_budget_allocations`
8. `campaign_utm_configs`
9. `campaign_metric_snapshots`
10. `campaign_status_history`
11. `campaign_tasks`
12. `campaign_comments`
13. `campaign_activities`
