---
name: governance-rules
description: Mandatory Diagnose-Plan-Confirm-Execute engineering governance lifecycle.
---

# Governance & Verification Rules

## 1. The Mandatory Lifecycle
Every feature, bugfix, schema change, or refactoring must follow:
1. **Diagnose:** Inspect the existing code, dependencies, schemas, and configurations.
2. **Plan:** Create a milestone-based implementation plan specifying every file to change and commands to run.
3. **Confirm:** Present the plan to the user and await explicit confirmation.
4. **Execute:** Implement the changes systematically.
5. **Test & Validate:** Execute tests, type checks, and linting. Report verifiable results.

## 2. Verification Protocol
- Never claim success without executing tests.
- Minimum verification gates:
  - Backend: `pytest`, `ruff check`, `mypy`
  - Frontend: `pnpm lint`, `pnpm type-check`, `pnpm build`
