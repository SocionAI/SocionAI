---
name: code-review
description: Conducts rigorous peer code reviews across architecture consistency, modular monolith boundaries, performance, type safety, test coverage, and maintainability.
---

# Senior Peer Code Review & Quality Assurance Skill

## Purpose
Directs thorough, structured peer code reviews across backend, frontend, mobile, and infrastructure changes to guarantee architectural alignment, type safety, performance, and long-term maintainability.

## When to Use
- Before marking any implementation task as complete.
- When reviewing a completed milestone or pull request.
- When refactoring existing code or evaluating architectural drift.
- When verifying that a change complies with `AGENTS.md` and project rules.

## When Not to Use
- For automated adversarial security penetration reviews (use `security-review`).
- For updating documentation or PRD files (use `documentation-management`).

## Required Documentation References
- [`AGENTS.md`](file:///d:/scratch/Social_Media_Tool/AGENTS.md)
- [`.agents/rules/architecture.md`](file:///d:/scratch/Social_Media_Tool/.agents/rules/architecture.md)
- [`.agents/rules/development.md`](file:///d:/scratch/Social_Media_Tool/.agents/rules/development.md)
- [`.agents/rules/testing.md`](file:///d:/scratch/Social_Media_Tool/.agents/rules/testing.md)

---

## 7-Pillar Code Review Protocol

```mermaid
flowchart TD
    DIFF["Pull Request / Code Diff"] --> P1["1. Architecture Consistency: Are module boundaries respected?"]
    P1 --> P2["2. Code Quality & Standards: Pydantic v2, Strict TS, zero 'any'"]
    P2 --> P3["3. Security & Multi-Tenancy: RLS active? No hardcoded secrets?"]
    P3 --> P4["4. Performance & Scalability: Zero N+1 queries? Async safety?"]
    P4 --> P5["5. Test Coverage: Are unit & integration tests included?"]
    P5 --> P6["6. Regression Risks: Is backward compatibility preserved?"]
    P6 --> P7["7. Documentation Sync: Are docs updated in the same PR?"]
    P7 --> VERDICT{"Review Verdict"}
    VERDICT -- Passed --> APPROVE["Approve PR & Merge"]
    VERDICT -- Issues Found --> REQUEST_CHANGES["Request Explicit Changes"]
```

### Reviewer Evaluation Checklist
1. **Architecture Consistency:**
   - Did the author introduce premature microservices? (Must remain modular monolith).
   - Did an endpoint in Module A directly query a database table belonging to Module B? (Violation of module boundary law).
2. **Performance & Async Safety:**
   - Are there blocking synchronous calls (e.g. `requests.get()`, `time.sleep()`) inside FastAPI `async def` routes?
   - Are database queries using composite indexes on `(tenant_id, created_at)`?
3. **Type Safety & Reusable Primitives:**
   - Python: 100% type annotations on function arguments and return types; reuse `app/common/pagination.py` (allowlist sort validation) and `app/common/email.py`.
   - TypeScript: Zero `any` types; proper type narrowing on `unknown`; reuse `@damco/ui` table/pagination/filter/loading components & hooks rather than custom per-module reimplementations.
4. **Console Cleanliness & Spell Check (cSpell):**
   - Are there any console errors, deprecation warnings, or unhandled promise rejections?
   - Did the author run `npx cspell lint` and register any legitimate technical/domain words in `cspell.json`?
5. **Test Proof:**
   - Does the submission include verifiable terminal output demonstrating passing automated tests?

## Deliverable Format: Code Review Feedback
All reviews must output findings using the structured review rubric:
- `Summary of Changes`
- `Architectural Alignment [Pass/Fail]`
- `Identified Issues (File, Line, Severity, Rationale, Recommended Fix)`
- `Review Verdict: [Approved / Changes Requested]`
