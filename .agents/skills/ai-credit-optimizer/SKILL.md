---
name: ai-credit-optimizer
description: Enforces Social_Media_Tool project-wise token scales (T0-T4), targeted Windows PowerShell/git searches, bounded reads, and filtered test runs without weakening AGENTS.md governance, RLS, security, or Prompt 33 verification.
---

# AI Credit Optimizer (`Social_Media_Tool` / SocionAI)

## Objective

Complete tasks at minimum context, tool-call, and output cost while preserving `AGENTS.md` governance (`Diagnose -> Plan -> Confirm -> Execute -> Test -> Validate`), PostgreSQL RLS, security gates, `cspell`, and required test evidence.

## Project-Wise Token Scales

| Scale | Task Type | Tool-Call Budget | Read Budget | Verification Scope |
| :--- | :--- | :--- | :--- | :--- |
| **`T0`** | Q&A, status check, symbol lookup | `<= 3` calls | `<= 150` lines total | Direct command/file citation only; zero bulk `docs/` reads |
| **`T1`** | Copy/UI tweak, config fix, single-function bug | `<= 6` calls | `<= 250` lines total | Plan/Confirm gate (if code edit) + targeted `ruff` / single test + `cspell` |
| **`T2`** | Single-module backend (`apps/backend/app/modules/<mod>/`) or single UI page | `<= 12` calls | Target module files + matching test only | `uv run pytest <unit_test> -q --tb=short` or `pnpm --filter <app> type-check` |
| **`T3`** | Cross-stack feature (Backend + `packages/ts-types` + Web/Mobile + Alembic + RLS) | Plan/Confirm first, `<= 25` calls | Only affected modules, contracts, and migrations | Filtered backend + frontend tests, RLS test, `ruff`, `pnpm lint`, `cspell` |
| **`T4`** | Release, Compose/scripts, or Prompt 33 audit | Uncapped as needed for safety gates | Targeted audit files; never skip required checks | Follow `release-governance`, `docs/project-management/PROMPT_33_AUDIT.md`, and `scripts/hooks/pre-release-check.ps1` |

## Search & Read Rules

1. **Repo-only scope:** Operate strictly inside this repository root using repo-local `.agents/` skills/rules and repo-relative paths only; never walk to parent/sibling directories or load external/global skills.
2. **Locate before reading:** `rg` is not guaranteed on this Windows host; use `git grep -n` (auto-respects `.gitignore`) or PowerShell `Select-String` with explicit excludes.
3. **Mandatory excluded paths:** Never scan `node_modules`, `.next`, `.turbo`, `dist`, `build`, `.venv`, `.pytest_cache`, `.local`, `htmlcov`, `playwright-report`, `test-results`, `test_result`, `test_result.zip`, `reports`, `pnpm-lock.yaml`, `uv.lock`, or `scripts/seed_dev_demo_data.py`.
4. **Avoid full-doc startup dumps:** Never read `docs/project-management/IMPLEMENTATION_STATUS.md` (1,022 lines) or `PROMPT_33_AUDIT.md` (627 lines) in full. Find target headings/rows with `git grep -n` and read bounded line ranges.
5. **One read per file:** Read with `StartLine`/`EndLine` (`<= 150` lines per block). Batch independent reads and combine multi-hunk edits into one `edit_file` (`Edits` list) call.
6. **Trust hooks:** `.agents/hooks.json` runs `post_tool_validation.py` after `write_file`/`edit_file`; do not re-read a file just to confirm an edit landed.

## Verified Commands (Windows PowerShell 5.1)

```powershell
# Targeted repo search (excludes lockfiles and heavy seed script)
git grep -n "<pattern>" -- ":(exclude)pnpm-lock.yaml" ":(exclude)uv.lock" ":(exclude)scripts/seed_dev_demo_data.py"

# Filtered backend unit test + Python lint
uv run pytest apps/backend/tests/unit/<test_file>.py -q --tb=short
uv run ruff check <changed_paths>

# Filtered JS/TS checks (replace <pkg> with web-admin, web-customer, mobile, @socion/ui, or ts-types)
pnpm --filter <pkg> type-check
pnpm --filter <pkg> lint

# Spell check changed files only
npx cspell lint --no-progress <changed_files>
```

## Non-Negotiable Guardrails

Token optimization must NEVER:
- Skip `AGENTS.md` §1.1 `Diagnose -> Plan -> Confirm` before editing project files.
- Skip PostgreSQL RLS (`tenant_id`), AES-256-GCM unique 12-byte IV checks, SSRF protections, or `cspell`.
- Bypass `release-governance`, pre-deploy DB backups, or `PROMPT_33_AUDIT.md` live verification requirements.
- Claim tests/checks passed without running them after the final edit (`sp-verification-before-completion`), or bypass `repository-sync` dirty-tree safety (`never git reset --hard / clean -fd / blind git add .`).
- Guess around missing requirements/configs/bugs instead of asking clarifying questions with 2–3 options (`sp-brainstorming`) or skip Root-Cause + Ownership (`This Repo` vs `External Team`) diagnostics (`sp-systematic-debugging`).
- Import themes/branding from outside `brand-guidelines`, skip `ui-responsiveness-qa` (Portrait/Landscape + mobile footer menu) on UI changes, or omit the **Token & Context Report** + **Test/Spell/Responsive Summary** footer on replies.
- Print full source files or redundant multi-paragraph recaps into chat.

## Context Hygiene & Mandatory Reply Footer
- **Context Cap (`/compact` or Fresh Chat):** Suggest `/compact` or a new chat after completing a milestone or when context approaches `~100k` tokens to avoid quadratic context replay and cache-TTL re-ingestion spikes.
- **Token & Context Report (Zero-Cost Default):** Report Tier (`T0`–`T4`), local skills used, files/line ranges read, search commands run, excluded dirs skipped, and measured `chars` / `~est_tokens`. Do **not** run extra shell calls to read `transcript.jsonl` on every reply; compute exact `input_tokens` / `cache_read_tokens` / `output_tokens` from `<appDataDir>\brain\<conversation-id>\.system_generated\logs\transcript.jsonl` **only** when the user asks for exact token usage (noting the active in-flight turn is logged after completion).
- **Test, Spell & Root-Cause Report:** `Pass | Fail | Blocked | Not Tested` (`Passed ÷ (Passed + Failed)`), `cspell` status, console/runtime warnings, responsive matrix status, QA artifact paths (`docs/testing/`, `test_result/test_report.html`, `test_result.zip` on `T2` QA/`T3`/`T4`), and Root-Cause / Missing Checkpoint / Ownership / Immediate Fix for any failure.
