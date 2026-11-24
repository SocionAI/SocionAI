---
name: product-discovery
description: Analyzes business requirements, decomposes scope into numbered requirement IDs, formulates user stories with acceptance criteria, maintains assumptions, and prioritizes MVP features.
---

# Product Discovery & Requirements Engineering Skill

## Purpose
Guides the systematic discovery, elicitation, structuring, and prioritization of business and product requirements for the Enterprise AI Marketing Platform.

## When to Use
- When initiating a new feature, customer journey, or capability request.
- When decomposing high-level user prompts into testable, numbered requirement IDs.
- When scoping an MVP release versus Phase 2 / Phase 3 expansion tiers.
- When resolving ambiguities in user workflows or business models.

## When Not to Use
- For low-level code implementation, refactoring, or bug fixes (use domain-specific engineering skills).
- For database schema migrations (use `database-engineering`).
- For third-party API endpoint verification (use `api-research`).

## Required Documentation References
- [`docs/product/PRODUCT_VISION.md`](file:///d:/scratch/Social_Media_Tool/docs/product/PRODUCT_VISION.md)
- [`docs/product/PRD.md`](file:///d:/scratch/Social_Media_Tool/docs/product/PRD.md)
- [`docs/product/BUSINESS_MODEL.md`](file:///d:/scratch/Social_Media_Tool/docs/product/BUSINESS_MODEL.md)
- [`docs/product/USER_PERSONAS.md`](file:///d:/scratch/Social_Media_Tool/docs/product/USER_PERSONAS.md)

---

## Step-by-Step Workflow

```mermaid
flowchart TD
    INPUT["User Request / Business Need"] --> ELICIT["1. Elicit & Decompose Requirements"]
    ELICIT --> ID_ASSIGN["2. Assign Unique Requirement ID (e.g., PUB-005)"]
    ID_ASSIGN --> STORY["3. Formulate User Story & Persona Mapping"]
    STORY --> CRITERIA["4. Define Measurable Acceptance Criteria (Given/When/Then)"]
    CRITERIA --> ASSUMP["5. Log Assumptions & Constraints"]
    ASSUMP --> TRIAGE["6. Prioritize Scope (MVP vs Phase 2/3)"]
    TRIAGE --> PRD_SYNC["7. Sync docs/product/PRD.md"]
```

### 1. Requirement ID Assignment
All requirements must receive a permanent, unique prefix and sequence:
- `AUTH-xxx`: Identity, access, and permissions.
- `TENANT-xxx`: Multi-tenancy, organizations, and brand scoping.
- `CHAN-xxx`: Channel connectivity and account management.
- `PUB-xxx`: Content creation, composer, and scheduling.
- `REP-xxx`: Reputation, reviews, and sentiment analysis.
- `AI-xxx`: Generative AI, prompt management, and guardrails.
- `SUB-xxx`: Subscriptions, metering, and billing.

### 2. User Story Specification Template
```markdown
### `[REQ-ID]`: [Short Imperative Title]
- **User Story:** As a `[Persona Name]`, I want to `[action/capability]` so that `[business benefit]`.
- **Target Persona:** Reference from `docs/product/USER_PERSONAS.md`.
- **Target Horizon:** `MVP` | `Phase 2` | `Phase 3` | `Enterprise`.
- **Acceptance Criteria:**
  - [ ] **Given** `[initial state]`, **When** `[action occurs]`, **Then** `[expected outcome]`.
- **Assumptions & Dependencies:** Note any unverified external constraints.
```

## Security & Compliance Requirements
- Verify that requirements do not request black-hat social automation, mass unsolicited messaging, or unauthorized scraping.
- Ensure all customer data processing aligns with GDPR Data Minimization principles.

## Completion Criteria & Expected Deliverables
- Numbered requirement entries formatted in the standard specification template.
- Synchronization of [`docs/product/PRD.md`](file:///d:/scratch/Social_Media_Tool/docs/product/PRD.md) and [`docs/project-management/IMPLEMENTATION_STATUS.md`](file:///d:/scratch/Social_Media_Tool/docs/project-management/IMPLEMENTATION_STATUS.md).
