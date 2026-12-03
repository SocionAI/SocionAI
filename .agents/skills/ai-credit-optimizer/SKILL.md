---
name: ai-credit-optimizer
description: Minimize AI token and tool consumption during coding, debugging, documentation, and repository maintenance while preserving correctness, security, required testing, and project-specific deployment safeguards.
---

# AI credit optimizer

## Objective

Complete the requested work with the smallest reasonable amount of model context, tool calls, repeated analysis, and generated text. Optimize for total task cost, not merely fewer tool calls: a cheap skipped check that causes rework is not an optimization.

## Working rules

### 1. Scope before exploration

1. Restate the requested outcome internally as a small set of acceptance criteria.
2. Inspect repository instructions first (`AGENTS.md`, `CLAUDE.md`, `GEMINI.md`, relevant skill files, and package/project scripts) only where present and applicable.
3. Identify the smallest set of files and tests likely to implement or validate the change.
4. Use targeted search (`rg`, filename search, symbols, focused file ranges) instead of dumping the whole repository.
5. Expand exploration only when evidence shows dependencies, shared behavior, or hidden coupling.

### 2. Reuse context and avoid repetition

- Reuse already-established architecture, decisions, file paths, and test results while they remain valid.
- Keep a concise task note containing goal, files inspected/changed, decisions, commands/results, and unresolved items. Refresh it when code changes invalidate earlier findings.
- Do not re-read or re-summarize large files without a reason.
- Do not regenerate code, documentation, or test cases that already meet the requirement.
- Do not repeatedly ask for information already present in the current task or repository.
- Batch closely related reads and independent checks where practical.
- Prefer precise diffs and small patches over whole-file rewrites.

### 3. Efficient tool use

- Choose the least expensive tool that can reliably complete the operation.
- Prefer local search, scripts, and deterministic checks for repetitive work.
- Avoid broad web research unless current external facts are required.
- Avoid repeated status checks that provide no new evidence; use checkpoints after meaningful phases.
- Do not run duplicate tests when a single run covers the same code and environment.
- Capture concise command output (for example, test summaries) while retaining logs when failures need diagnosis.
- Do not spawn parallel operations that compete for the same files, database, environment, or deployment target.

### 4. Code and documentation efficiency

- Make the smallest change that satisfies acceptance criteria.
- Reuse established components, utilities, test fixtures, and project conventions.
- Update only documentation affected by the change; keep cross-referenced docs and scripts consistent.
- Do not introduce a new dependency, framework, abstraction, or generated artifact without a clear need.
- Do not add verbose comments that merely restate code.
- For Excel/test documentation, update only impacted rows/sheets and preserve historical execution evidence.

## Quality is not optional

Credit optimization must never:
- skip required security, privacy, data-integrity, migration, build, or regression checks;
- claim an unexecuted test passed;
- replace real verification with assumptions;
- hide failures or suppress relevant logs;
- weaken validation, authorization, approvals, or deployment safeguards;
- use stale test results after relevant code has changed;
- bypass the project's deployment skill or release gates;
- modify unrelated files to save time.

If full testing is too expensive or unavailable, run the highest-value safe checks, state exactly what was and was not tested, and explain the remaining risk.

## Deployment caution

Deployment tasks are high impact. Read and follow the exact environment deployment skill. Never omit required artifact provenance, build arguments, image gates, migration checks, identity checks, backups, live verification, or explicit authorization because they consume time or tokens. Do not rebuild or promote artifacts contrary to the runbook.

## Response efficiency

- Keep progress updates and final reports concise and evidence-based.
- Avoid repeating the prompt or providing lengthy generic explanations.
- Report only meaningful implementation details, tests, blockers, and next action.
- Ask one focused clarification only when a missing fact blocks safe progress.
