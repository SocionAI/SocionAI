---
name: ai-orchestration
description: Governs multi-provider AI routing (Gemini, OpenAI, Claude, Stability, Replicate), model failover, two-phase FinOps token accounting, budget caps, and multi-modal generation.
---

# AI Orchestration & Multi-Provider FinOps Skill

## Purpose
Governs the architecture, execution, and cost management of all Generative AI capabilities across text, image, and video generation. Enforces multi-provider routing, fallback hierarchies, token quotas, and financial accounting.

## Critical Commercial Reality Notice
> [!IMPORTANT]
> **API Billing vs Consumer Subscriptions vs Enterprise Licensing:**  
> A consumer or personal subscription (e.g. ChatGPT Plus, Google One / Gemini Advanced) **never** grants programmatic API access. All programmatic AI generation calls execute via meter-billed developer API keys (Google Vertex AI / Gemini API, OpenAI Platform, Anthropic Console, Stability API, Replicate) and incur per-token or per-image usage charges. Enterprise deployments may negotiate committed use discounts (CUDs) or provision dedicated cloud tenant instances.

## When to Use
- When implementing or configuring LLM provider adapters in `apps/backend/app/modules/ai_engine/`.
- When designing multi-model fallback hierarchies (Gemini ➔ GPT-4o ➔ Claude 3.5).
- When implementing token reservation, real-time Redis metering, and cost calculation.
- When configuring image generation (Stability AI / FLUX) or video scripting/rendering.
- When enforcing tenant-level AI budget caps and emergency circuit breakers.

## When Not to Use
- For general third-party social media OAuth (use `integration-engineering`).
- For standard backend database CRUD routes (use `python-fastapi`).

## Required Documentation References
- [`docs/ai/AI_ORCHESTRATION.md`](file:///d:/scratch/Social_Media_Tool/docs/ai/AI_ORCHESTRATION.md)
- [`docs/ai/AI_PROVIDER_MANAGEMENT.md`](file:///d:/scratch/Social_Media_Tool/docs/ai/AI_PROVIDER_MANAGEMENT.md)
- [`docs/ai/AI_USAGE_AND_COST_MANAGEMENT.md`](file:///d:/scratch/Social_Media_Tool/docs/ai/AI_USAGE_AND_COST_MANAGEMENT.md)
- [`docs/ai/AI_CONTENT_GENERATION.md`](file:///d:/scratch/Social_Media_Tool/docs/ai/AI_CONTENT_GENERATION.md)

---

## Step-by-Step AI Orchestration Workflow

```mermaid
flowchart TD
    REQ["Inbound Generation Request"] --> QUOTA_CHECK{"Check Tenant AI Budget<br/>(Redis monthly meter < cap)"}
    QUOTA_CHECK -- Quota Exceeded --> ERR_QUOTA["Return HTTP 429 (QUOTA_EXHAUSTED)"]
    QUOTA_CHECK -- Budget Available --> RESERVE["1. Two-Phase FinOps: Reserve Estimated Tokens in Redis"]
    RESERVE --> ROUTE["2. Provider Router Dispatches to Primary (Gemini 1.5 Pro)"]
    ROUTE --> EXEC{"Provider Execution"}
    EXEC -- "Timeout (> 8s) or 5xx/429" --> FALLBACK["3. Trigger Fallback (OpenAI GPT-4o)"]
    FALLBACK --> EXEC_FB{"Fallback Execution"}
    EXEC_FB -- Failure --> TERT_FALLBACK["Trigger Tertiary (Claude 3.5 Sonnet)"]
    EXEC -- Success --> SETTLE["4. Two-Phase FinOps: Settle Actual Response Tokens"]
    EXEC_FB -- Success --> SETTLE
    TERT_FALLBACK -- Success --> SETTLE
    SETTLE --> GUARD["5. Post-Generation Safety & C2PA Provenance Tagging"]
    GUARD --> RESP["6. Return Approved Content DTO"]
```

### Technical Standards & Implementation Rules
1. **Two-Phase FinOps Token Settlement (`ARB-AI-001`):**
   - *Phase 1 (Reserve):* Atomically reserve estimated token costs in Redis before initiating the API call.
   - *Phase 2 (Settle):* Reconcile Redis and insert immutable financial records into `ai_generation_logs` using the exact `usage.prompt_tokens` and `usage.completion_tokens` from the provider's HTTP payload.
2. **Provider Health & Circuit Breaking:**
   - Track provider error rates in Redis rolling windows. If error rates exceed 30% over 5 minutes, automatically route to the secondary provider without attempting the degraded primary.
3. **C2PA EU AI Act Watermarking:**
   - Embed C2PA provenance metadata into all generated images and videos prior to publishing.

## Testing & Quality Gates
- Test provider fallback: `uv run pytest apps/backend/tests/unit/test_ai_fallback.py`
- Verify token reconciliation: Ensure zero discrepancy between provider `usage` objects and database ledger records.
