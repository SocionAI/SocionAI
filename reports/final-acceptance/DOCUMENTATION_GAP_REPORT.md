# DOCUMENTATION GAP REPORT

| ID | Document | Observed Discrepancy / Gap | Severity | Recommended Action |
|---|---|---|---|---|
| DOC-01 | `docs/project-management/KNOWN_ISSUES.md` (L28-30) | States host Python is `3.14.7` and recommends `uv` pin to `Python 3.12`, contradicting `.python-version` (`3.15.2`) and `PROMPT_33_AUDIT.md`. | **MEDIUM (P2)** | Update `ISSUE-005` to reflect selected `Python 3.15.2` (`.local/venv-latest`). |
| DOC-02 | `docs/project-management/IMPLEMENTATION_STATUS.md` (L151) | Top summary table still lists `Milestone 9` as `PENDING` (`Scheduled`), even though Milestones 9–30 (Prompts 18–38) are documented below in the same file. | **MEDIUM (P2)** | Update the top milestone summary table to reflect Milestones 9–30 accurately. |
| DOC-03 | `docs/project-management/IMPLEMENTATION_ROADMAP.md` (L27-35) | Summary table still lists Phase 2 as `NEXT MILESTONE` and Phases 3–7 as `Ready` / `Scheduled`. | **LOW (P3)** | Add historical banner or sync status with `IMPLEMENTATION_STATUS.md`. |
| DOC-04 | `Prompts 1–13` Specifications | Individual Prompt 1–13 spec files are not present in `docs/`; traceability relies on `IMPLEMENTATION_STATUS.md`, `API_ARCHITECTURE.md`, and ADRs. | **INFORMATIONAL** | Keep noted in traceability matrix; no fabrication. |
| DOC-05 | `packages/ui/src/brandTokens.ts` vs `brand-guidelines` | `brandTokens.ts` defines `#172b47` / `#185ec9` for the `SocionAI` mark while `globals.css` & `@socion_ai/ui` components use socion_ai `#E32200` / `#100D08` / `#FBEEDB`. | **LOW (P3)** | Document dual-mark token usage in `brand-guidelines` or `brandTokens.ts`. |
