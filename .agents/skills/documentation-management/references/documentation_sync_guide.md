# Documentation Synchronization Matrix & Quick Guide

When introducing changes to the codebase, update the matching documentation specifications:

| Code / Implementation Change | Mandatory Documentation Update Target |
| :--- | :--- |
| **New User Requirement or Scope Change** | [`docs/product/PRD.md`](../../../../docs/product/PRD.md) |
| **Architecture / System Design Change** | [`docs/architecture/SAD.md`](../../../../docs/architecture/SAD.md) |
| **API Endpoint / DTO Contract Mutation** | [`docs/architecture/API_ARCHITECTURE.md`](../../../../docs/architecture/API_ARCHITECTURE.md) |
| **Database Model / Column / Index Mutation** | [`docs/database/DATABASE_DESIGN.md`](../../../../docs/database/DATABASE_DESIGN.md) & [`DATA_DICTIONARY.md`](../../../../docs/database/DATA_DICTIONARY.md) |
| **Architectural Trade-Off / Tech Selection** | New ADR in `docs/adr/` & update [`ARCHITECTURE_DECISIONS.md`](../../../../docs/architecture/ARCHITECTURE_DECISIONS.md) |
| **Milestone / Feature Completion** | [`docs/project-management/IMPLEMENTATION_STATUS.md`](../../../../docs/project-management/IMPLEMENTATION_STATUS.md) |
| **Known Bug / Third-Party Platform Limit** | [`docs/project-management/KNOWN_ISSUES.md`](../../../../docs/project-management/KNOWN_ISSUES.md) |
