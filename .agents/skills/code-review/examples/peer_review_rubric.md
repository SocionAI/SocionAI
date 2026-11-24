# Peer Code Review Evaluation Rubric

### 1. Architectural Consistency (Weight: 25%)
- Complies with in-process Modular Monolith boundaries.
- No direct database joins across modules.
- New structural components accompanied by an ADR.

### 2. Code Quality & Standards (Weight: 20%)
- Python: 100% type annotations, Pydantic v2 strict models, SQLAlchemy 2.0 `Mapped[...]`.
- TypeScript: Strict typing enabled, zero `any`, shared DTOs from `packages/ts-types`.
- Clean linting output (`ruff check`, `pnpm lint`).

### 3. Security & Multi-Tenancy (Weight: 25%)
- `tenant_id` present on all tenant tables with RLS enabled.
- Zero hardcoded credentials or API tokens.
- SSRF protection on any external HTTP fetching.

### 4. Test Coverage & Verification (Weight: 20%)
- Unit tests cover domain logic; integration tests cover database transactions.
- Verifiable terminal test execution proof provided.

### 5. Documentation Synchronization (Weight: 10%)
- Matching updates in `docs/` committed in the same PR.
- Implementation status updated in `docs/project-management/IMPLEMENTATION_STATUS.md`.
