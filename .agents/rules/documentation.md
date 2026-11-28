---
name: documentation
description: Enforces continuous synchronization of PRD, SAD, API, database, and implementation status documents.
always_on: true
---

# Documentation Maintenance Rules

## 1. Continuous Documentation Synchronization
Documentation in this repository is an active engineering contract, not a static artifact. Any implementation or requirement modification must update the corresponding specification file in `docs/` within the same pull request:

| Change Category | Mandatory Documentation Update Target |
| :--- | :--- |
| **Functional Requirements / Scope** | Update [`docs/product/PRD.md`](file:///d:/scratch/Social_Media_Tool/docs/product/PRD.md). |
| **Architecture / System Design** | Update [`docs/architecture/SAD.md`](file:///d:/scratch/Social_Media_Tool/docs/architecture/SAD.md) and [`APPLICATION_ARCHITECTURE.md`](file:///d:/scratch/Social_Media_Tool/docs/architecture/APPLICATION_ARCHITECTURE.md). |
| **API Endpoints / DTOs** | Update [`docs/architecture/API_ARCHITECTURE.md`](file:///d:/scratch/Social_Media_Tool/docs/architecture/API_ARCHITECTURE.md) and OpenAPI schemas. |
| **Database Models / Columns** | Update [`docs/database/DATABASE_DESIGN.md`](file:///d:/scratch/Social_Media_Tool/docs/database/DATABASE_DESIGN.md) and [`DATA_DICTIONARY.md`](file:///d:/scratch/Social_Media_Tool/docs/database/DATA_DICTIONARY.md). |
| **Architectural Decisions** | Create a new ADR in `docs/adr/` and record in [`ARCHITECTURE_DECISIONS.md`](file:///d:/scratch/Social_Media_Tool/docs/architecture/ARCHITECTURE_DECISIONS.md). |
| **Environments, CI/CD & DR** | Update [`ENVIRONMENT_MATRIX.md`](file:///d:/scratch/Social_Media_Tool/docs/deployment/ENVIRONMENT_MATRIX.md), [`CI_CD_AND_RELEASE_GOVERNANCE.md`](file:///d:/scratch/Social_Media_Tool/docs/deployment/CI_CD_AND_RELEASE_GOVERNANCE.md), and [`BACKUP_ROLLBACK_AND_DR.md`](file:///d:/scratch/Social_Media_Tool/docs/deployment/BACKUP_ROLLBACK_AND_DR.md). |
| **Milestone / Task Completion** | Update [`docs/project-management/IMPLEMENTATION_STATUS.md`](file:///d:/scratch/Social_Media_Tool/docs/project-management/IMPLEMENTATION_STATUS.md). |

## 2. Requirement ID Traceability
- Every new requirement must be assigned a unique requirement ID (e.g. `AUTH-001`, `TENANT-001`, `PUB-001`, `AI-001`).
- Code implementations, database migrations, and automated tests must cross-reference the relevant requirement ID in docstrings and commit messages.

## 3. High Fidelity & Non-Superficial Standard
- Never write placeholder headings, generic filler, or undocumented pseudo-code.
- Specifications must include exact schemas, HTTP status codes, error payloads, and concrete data types.
