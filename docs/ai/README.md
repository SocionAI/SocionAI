# AI Content Generation & Creative Studio Documentation Index

**Module Path:** `apps/backend/app/modules/ai_engine/`  
**API Prefix:** `/api/v1/ai/*`  
**Customer Portal Tab:** `AI Creative Studio` (`AiCreativeStudioPanel.tsx`)  
**Admin Console Tab:** `AI Governance` (`AiGovernancePanel.tsx`)  
**Architecture Decision:** [ADR-0008 / ADR-0011](../adr/0008-ai-creative-studio-and-finops.md)

---

## 1. Documentation Suite

| Document | Scope |
| :--- | :--- |
| [AI Orchestration Engine](./AI_ORCHESTRATION.md) | Brand Context Assembler, Confidential Prompt Protection, Template Versioning |
| [AI Provider Management](./AI_PROVIDER_MANAGEMENT.md) | Vendor-Independent Port, Failover Gateway, AES-256-GCM BYOK Keys, SSRF & Video Gate |
| [AI Content Generation & Guardrails](./AI_CONTENT_GENERATION.md) | Multi-Platform Constraints, Blog/SEO/WhatsApp/Scripts, 19 Refinements, Silo S3 Images |
| [AI Usage & Cost Management](./AI_USAGE_AND_COST_MANAGEMENT.md) | Two-Phase Quota Reservations, Refunds, Nullable Verified Cost Policy, RPM Throttle |

---

## 2. Role-Based Access Control (RBAC) Matrix

| Permission | Roles Granted | Scope |
| :--- | :--- | :--- |
| `ai:view` | `OWNER`, `ADMIN`, `MANAGER`, `MEMBER`, `COLLABORATOR`, `VIEWER` | View provider status, library drafts, brand context, usage |
| `ai:generate_copy` | `OWNER`, `ADMIN`, `MANAGER`, `MEMBER`, `COLLABORATOR` | Generate copy, scripts, blogs, test prompts, AI refinements |
| `ai:generate_media` | `OWNER`, `ADMIN`, `MANAGER`, `MEMBER`, `COLLABORATOR` | Generate creative images & submit gated video requests |
| `ai:library_manage` | `OWNER`, `ADMIN`, `MANAGER`, `MEMBER` | Edit drafts, manage folders, delete drafts/media, link brand assets |
| `ai:prompts_manage` | `OWNER`, `ADMIN`, `MANAGER` | Create/update/rollback custom prompt templates & brand voices |
| `ai:providers_manage` | `OWNER`, `ADMIN` | Store/rotate AES-256-GCM provider keys, custom URLs & health tests |

---

## 3. Verified Boundaries & Known Limitations (Prompt 27 Honesty Record)

1. **Draft-Only Scope:** All generated copy outputs persist with `status="DRAFT"` and `human_review_required=True`. Prompt 27 intentionally omits scheduling, content calendar auto-publish, inbox auto-reply, and campaign launch workflows.
2. **WhatsApp Template Compliance:** WhatsApp copy outputs are labeled editable draft suggestions and explicitly warn operators that live broadcasts require Meta Business template approval and prepaid wallet confirmation.
3. **Video Synthesis Gate:** No default configured vendor supports live video rendering; `POST /api/v1/ai/generate/video` returns HTTP `422 AI_VIDEO_CAPABILITY_UNAVAILABLE` cleanly while refunding any quota reservation. Video Scripts & Scene Storyboards remain fully supported.
4. **Pricing Verification:** Provider model USD rate fields (`pricing_verified=False`) are never invented; `GET /api/v1/ai/usage` reports exact tokens/images and returns `verified_cost_usd: null` until verified pricing tables are entered.
5. **Mobile Monorepo Scope:** `apps/mobile/` does not exist in this repository (`apps/` contains `backend`, `web-admin`, and `web-customer` only); all API contracts and `@socion/ts-types` are mobile-ready.
6. **Live Vendor Verification:** HTTP contracts for Gemini, OpenAI, Anthropic, Stability AI, and Replicate were verified with `httpx.MockTransport` and full unit/E2E suites ran in Sandbox mode (`SandboxDeterministicAiAdapter`). Real live vendor API runs require valid organization BYOK keys or deployment environment credentials.
