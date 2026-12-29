# AI Orchestration Engine Architecture

**Document ID:** `AI-ORCH-001`  
**Module:** `apps/backend/app/modules/ai_engine/`  
**Classification:** Enterprise AI Engineering Architecture  
**Scope:** Brand Context Assembly, Confidential Prompt Protection, Guardrails, Failover Routing & Draft Governance

---

## 1. AI Orchestration Engine Overview

The **AI Content Generation & Creative Studio** (`apps/backend/app/modules/ai_engine/`) provides vendor-independent text, structured JSON, and creative image generation for multi-tenant businesses, branches, and agencies. All generated text items remain editable drafts (`status="DRAFT"`, `human_review_required=True`) — Prompt 27 intentionally excludes publishing, calendar scheduling, inbox auto-replies, and automated WhatsApp broadcasts.

```mermaid
flowchart TD
    REQ["Content Request<br/>(Business, Branch, Prompt, Platforms)"] --> SAN["Pre-Generation Input Guardrail<br/>Prompt-Injection & Length Screening"]
    SAN --> RPM["Redis Per-Tenant RPM Rate Limiter"]
    RPM --> CTX["Brand Context Assembler<br/>Business + Branch + Products + BrandVoiceProfile<br/>(Strictly Isolated from SocionAI Branding)"]
    CTX --> ENT["Billing Entitlement Check &<br/>Two-Phase Quota Reservation"]
    ENT --> GW["Vendor-Independent Gateway<br/>(Gemini / OpenAI / Anthropic / Stability / Replicate<br/>or SandboxDeterministicAiAdapter)"]
    GW --> POST["Post-Generation Guardrails<br/>PII Redaction, Forbidden Terms, Claim Flagging,<br/>Character/Hashtag Caps, WhatsApp Draft Notice"]
    POST --> STORE["Persist Draft + Immutable Version v1 +<br/>Confirm Actual Usage Ledger"]
    STORE --> OUT["Return Draft DTOs for Human Review"]
```

---

## 2. Customer Brand Context Assembly vs. Platform Branding

To guarantee generated copy reflects the customer's business rather than SocionAI's corporate identity, `brand_context.py` (`assemble_brand_context`) calls existing public business domain services (`authorize_business_access`, `get_business`, `get_location`, `get_brand_profile`, `list_brand_assets`, `list_products` / `list_branch_products`) combined with tenant `AiBrandVoiceProfile` records:

1. **Identity Separation:** Prompt system directives explicitly prohibit mixing SocionAI's platform branding (`#E32200`, corporate tagline, or platform messaging) into generated customer copy.
2. **Branch & Catalog Specificity:** When `location_id` is supplied, branch-level availability and branch location context (city, state, country, timezone) are injected cleanly.
3. **Previewable Context:** Users can inspect assembled brand facts safely via `GET /api/v1/ai/businesses/{business_id}/brand-context`.
4. **Vector / RAG Scope Honesty:** `AiModality.EMBEDDING` exists in the catalog enum for future expansion, while Prompt 27 relies directly on deterministic structured brand facts (`Business`, branches, products/services, brand profile, brand voice rules) without claiming live vector RAG indexing.

---

## 3. Confidential Prompt Protection & Template Versioning

- **Built-in Platform Prompts (`ai_system_prompt_templates`):** Platform `system_instructions` are resolved strictly server-side during generation and **never returned** in any Customer or Admin API response (`confidential_system_prompt_hidden=True`).
- **Custom Tenant Prompts (`ai_prompt_templates` + `ai_prompt_template_versions`):** Tenants with `ai:prompts_manage` can create reusable templates with variables (`{topic}`, `{platform}`, `{audience}`, `{tone}`, `{language}`). Any optional `system_instructions` supplied by an authorized manager is encrypted at rest using **AES-256-GCM** and omitted from read responses.
- **Safe Interpolation:** `_render_safe_template()` uses sanitized exact placeholder substitution (`{key}`) rather than Python `str.format()`, eliminating format-string attribute-traversal attacks.
- **Immutable History & Rollback:** Updating a template appends an immutable `AiPromptTemplateVersion`; `POST /api/v1/ai/prompts/{id}/rollback` restores any historical version cleanly.
