# GEMINI.md — Gemini CLI & Google Antigravity Agent Configuration

Current directives: **SocionAI** identity and latest stable software versions override
historical naming/version examples. Verify maintainer releases and record actual
compatibility results. Follow the [Prompt 33 audit guide](docs/project-management/PROMPT_33_AUDIT.md).
Historical test and deployment claims do not establish current verification.

> **Master Charter:** [AGENTS.md](./AGENTS.md) | **Architecture:** [docs/architecture/](./docs/architecture/) | **Product:** [docs/product/](./docs/product/)

---

## 1. Operating Entry Point & Task-Scoped Context

Do **not** read large documentation files in full on session start. Operate strictly within this repository root using repo-local `.agents/` skills and repo-relative paths only (never parent/sibling/global paths). Apply `.agents/skills/ai-credit-optimizer/SKILL.md` (`T0`–`T4` token scales) and fetch only task-relevant sections via `git grep -n` + bounded line ranges:

1. **Master Charter:** [`AGENTS.md`](./AGENTS.md) (already loaded as rule context; re-read only targeted lines if verifying a specific policy).
2. **Architecture / Product (when designing or changing contracts):** Search targeted headings in [`docs/architecture/SAD.md`](./docs/architecture/SAD.md), [`docs/product/PRD.md`](./docs/product/PRD.md), and [`docs/architecture/RECOMMENDATIONS.md`](./docs/architecture/RECOMMENDATIONS.md).
3. **Implementation Status (only when checking or updating milestone state):** Locate the relevant milestone via `git grep -n` inside [`docs/project-management/IMPLEMENTATION_STATUS.md`](./docs/project-management/IMPLEMENTATION_STATUS.md) (1,022 lines — never read whole file upfront).

---

## 2. Progressive Rules & Skills Directory

- **Always-On Rules (`.agents/rules/`):** `architecture.md`, `development.md`, `experience-separation.md`, `security.md`, `testing.md`, `documentation.md`, `portability.md`.
- **Mandatory Always-On Skills (every task):** Always load and apply **`find-skills`** (check `.agents/skills/INDEX.md` first, then search `skills.sh`/online when a gap exists) and **`ai-credit-optimizer`** (`T0`–`T4` token/credit efficiency).
- **Shared Agent Skills (`.agents/skills/` — see [INDEX.md](./.agents/skills/INDEX.md)):** 60 repo-local skills, starting with `find-skills` and `ai-credit-optimizer` (always-on), `00-core-brain` (orchestration), `web-design-and-performance` (UI/UX, WCAG AA, Next.js 16/React 19), `01-architecture`–`25-enterprise-memory`, `accessibility-*`, `add-localization`, `add-seo`, `ai-seo`, `assess-observability-health`, `billing`, `celery-redis-workers`, `python-fastapi`, `database-engineering`, `frontend-development`, `mobile-development`, `integration-engineering`, `ai-orchestration`, `subscription-engine`, `automated-testing`, `security-review`, `code-review`, `documentation-management`, `release-governance`, and `brand-guidelines`.
- **Gap Questions & Completion Footer:** Stop and ask clarifying questions with options (`(Recommended)` first) whenever requirements, configs, or bugs lack clarity; report Root Cause/Missing Checkpoints/Ownership (`This Repo` vs `External Team`) and end every reply with the **Token & Context Report** + **Test/Spell/Responsive Summary**.

---

## 3. Pre-Flight Directives for Gemini

1. **Inspect Before Proposing:** Check existing code/contracts before proposing changes.
2. **Never Bypass Confirmation:** Stop and present the plan (`Diagnose -> Plan -> Confirm`) before modifying files.
3. **No Hallucinated APIs:** Verify third-party capabilities in `docs/integrations/`.
4. **Enforce Tenancy & Env Governance:** Enforce PostgreSQL RLS, `DEV`/`QA`/`PROD` separation, `platform_ops.analyzer` impact analysis, and verified pre-deploy backups.
5. **Console & `cspell` Hygiene:** Remove warnings/deprecations, run `npx cspell lint` on modified files, and register domain words in `cspell.json`.
6. **Reuse Shared Primitives:** Reuse `app/common/pagination.py`, `@socion/ui` data/filter/loading primitives, `app/common/email.py`, and DEV SMTP capture (`:1025` / `:8025`).
7. **Token Scales (`ai-credit-optimizer`):** Work inside this repository root with repo-local skills only; exclude `node_modules`, `.next`, `.turbo`, `dist`, `build`, `.venv`, `.local`, `reports`, `pnpm-lock.yaml`, and `uv.lock`; use `git grep -n` / `Select-String` (not `rg`); never skip tests, RLS, or security checks.

---

## 4. Common Development Commands

- **JS/TS Monorepo (`pnpm` & Turborepo):** `pnpm install`, `pnpm dev`, `pnpm build`, `pnpm lint`, `pnpm type-check`, `pnpm --filter <pkg> <script>`
- **Python Backend (`uv`):** `uv venv --python 3.15`, `uv pip install -e apps/backend`, `uv run uvicorn apps.backend.app.main:app --reload --port 8000`, `uv run celery -A apps.backend.app.core.celery_app worker -l info`, `uv run alembic upgrade head`, `uv run pytest apps/backend/tests -q --tb=short`
- **Docker:** `docker compose up -d --wait db redis minio`, `docker compose up -d --build --wait`, `docker compose down`, `docker compose logs -f`
