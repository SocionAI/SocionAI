# AI Usage, Quotas, Two-Phase FinOps & Cost Policy

**Document ID:** `AI-COST-001`  
**Classification:** SaaS Entitlements, Two-Phase Accounting & Financial Honesty Standard

---

## 1. Subscription Entitlement Keys

Seeded in `FeatureCatalogue` (`scripts/seed_default_accounts.py`) and enforced via `apps/backend/app/core/entitlements.py`:

| Feature Key | Metering Type | Purpose |
| :--- | :--- | :--- |
| `ai.tokens.monthly` | Metered Two-Phase Pool | Monthly prompt + completion token allowance |
| `ai.images.monthly` | Metered Two-Phase Count | Monthly creative image generation allowance |
| `ai.videos.monthly` | Metered Two-Phase Count | Monthly video generation job allowance (gated on capability) |
| `ai.prompts.max` | Active Resource Cap | Maximum saved custom prompt templates per tenant |
| `ai.brand_voices.max` | Active Resource Cap | Maximum custom brand voice profiles per tenant |
| `ai.library_items.max` | Active Resource Cap | Maximum active saved Content Library drafts |

---

## 2. Two-Phase Reservation & Zero-Waste Refund Protocol

1. **Reserve Before Execution:** `reserve_quota(db, org_id, feature_key, estimated_units)` verifies an active subscription and locks estimated token/image/video budget before calling external providers.
2. **Confirm Actual Telemetry:** On success, `confirm_usage(db, reservation_id, actual_units=...)` reconciles the final ledger entry to exact provider `prompt_tokens + completion_tokens` (or actual generated image count) and inserts an immutable `AiUsageRecord`.
3. **Automatic Release on Failure:** Any provider timeout, HTTP 4xx/5xx error, moderation block, validation error, or video capability unavailability triggers `release_reservation(db, reservation_id, organization_id=org_id)` — **zero quota is ever consumed when generation fails or is unavailable**.

---

## 3. Zero-Invention USD Cost Reporting Policy

Unlike static estimates, `AiModel` defines nullable `input_cost_per_1m_usd`, `output_cost_per_1m_usd`, `unit_cost_usd`, and `pricing_verified: bool` (defaulting to `False` in catalog seeds).

- `compute_verified_cost_usd()` returns `(None, False)` whenever `pricing_verified=False`.
- `GET /api/v1/ai/usage` reports exact `prompt_tokens`, `completion_tokens`, `total_tokens`, `image_count`, `video_seconds`, `cost_configured_requests`, and `cost_unconfigured_requests`, returning `verified_cost_usd: null` until verified pricing tables are populated for a model.

---

## 4. Rate Limiting & Concurrency

- Per-tenant sliding minute limit (`socionai:ai:rpm:{organization_id}:{YYYYMMDDHHMM}`) enforced in Redis returning HTTP `429 AI_RATE_LIMIT_EXCEEDED` when exceeded.
- Asynchronous batch generation requests (`async_mode=True`) dispatch `run_ai_generation_job_task` to the dedicated Celery `ai_gen` queue while preserving tenant RLS (`SET LOCAL app.current_organization_id`).
