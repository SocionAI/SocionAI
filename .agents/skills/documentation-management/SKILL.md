---
name: documentation-management
description: Enforces continuous documentation synchronization across PRD, SAD, API architecture, database dictionary, ADRs, changelogs, and implementation status tracking.
---

# Documentation Engineering & Traceability Management Skill

## Purpose
Maintains the repository documentation as a living, authoritative engineering contract. Guarantees that every requirement, architectural decision, schema mutation, and milestone is synchronized across `docs/`.

## When to Use
- When introducing a new functional requirement, user story, or acceptance criteria.
- When changing system architecture, deployment topologies, or third-party adapters.
- When adding, modifying, or deprecating API endpoints or database schema models.
- When recording an Architecture Decision Record (ADR).
- When updating task completion status in `docs/project-management/IMPLEMENTATION_STATUS.md`.

## When Not to Use
- For initial product discovery and requirements elicitation (use `product-discovery`).
- For reviewing code quality or PR diffs (use `code-review`).

## Required Documentation References
- [`docs/product/PRD.md`](file:///d:/scratch/Social_Media_Tool/docs/product/PRD.md)
- [`docs/architecture/SAD.md`](file:///d:/scratch/Social_Media_Tool/docs/architecture/SAD.md)
- [`docs/database/DATABASE_DESIGN.md`](file:///d:/scratch/Social_Media_Tool/docs/database/DATABASE_DESIGN.md)
- [`docs/database/DATA_DICTIONARY.md`](file:///d:/scratch/Social_Media_Tool/docs/database/DATA_DICTIONARY.md)
- [`docs/project-management/IMPLEMENTATION_STATUS.md`](file:///d:/scratch/Social_Media_Tool/docs/project-management/IMPLEMENTATION_STATUS.md)
- [`docs/architecture/ARCHITECTURE_DECISIONS.md`](file:///d:/scratch/Social_Media_Tool/docs/architecture/ARCHITECTURE_DECISIONS.md)

---

## Documentation Synchronization Matrix

Whenever code or design changes, the agent must update the matching documentation target:

| Change Event | Required Documentation Action |
| :--- | :--- |
| **New Feature / User Story Added** | Update [`docs/product/PRD.md`](file:///d:/scratch/Social_Media_Tool/docs/product/PRD.md) with unique Requirement ID (`REQ-xxx`). |
| **System Boundary / Queue Modified**| Update [`docs/architecture/SAD.md`](file:///d:/scratch/Social_Media_Tool/docs/architecture/SAD.md) and module catalogs. |
| **API Route / DTO Modified** | Update [`docs/architecture/API_ARCHITECTURE.md`](file:///d:/scratch/Social_Media_Tool/docs/architecture/API_ARCHITECTURE.md). |
| **Database Table / Column Added** | Update [`docs/database/DATABASE_DESIGN.md`](file:///d:/scratch/Social_Media_Tool/docs/database/DATABASE_DESIGN.md) and [`DATA_DICTIONARY.md`](file:///d:/scratch/Social_Media_Tool/docs/database/DATA_DICTIONARY.md). |
| **Architectural Strategy Selected** | Create new file `docs/adr/NNNN-<slug>.md` and register in [`ARCHITECTURE_DECISIONS.md`](file:///d:/scratch/Social_Media_Tool/docs/architecture/ARCHITECTURE_DECISIONS.md). |
| **Milestone / Sprint Completed** | Update [`docs/project-management/IMPLEMENTATION_STATUS.md`](file:///d:/scratch/Social_Media_Tool/docs/project-management/IMPLEMENTATION_STATUS.md). |

---

## Documentation Quality & Non-Superficiality Standard
- Never write placeholder headings, generic summaries, or ungrounded pseudo-code.
- All database entries must include exact SQL types, nullability, foreign key references, and index declarations.
- All API documentation must include request payloads, response envelopes, error codes, and permission requirements.

## Completion Criteria & Expected Deliverables
- Synchronized documentation committed in the exact same git commit or PR as the code change.
- Zero untracked architectural deviations.
- **Token-Efficient Updates:** Inspect and update only affected docs; never regenerate unchanged specifications or print full documents in chat. Document actual verified behavior and real test counts only.
