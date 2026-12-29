# CLAUDE.md — Claude Code & Anthropic Agent Configuration

> **Project:** Enterprise AI Business Growth & Marketing Automation Platform (**SocionAI**)  
> **Master Charter:** [AGENTS.md](./AGENTS.md) | **Architecture:** [docs/architecture/](./docs/architecture/) | **Product:** [docs/product/](./docs/product/)

---

## 1. Operating Entry Point & Task-Scoped Context

Do **not** read large documentation files in full on session start. Operate strictly within this repository root using repo-local `.agents/` skills and repo-relative paths only (never parent/sibling/global paths). Apply [`.agents/skills/ai-credit-optimizer/SKILL.md`](./.agents/skills/ai-credit-optimizer/SKILL.md) (`T0`–`T4` token scales) and inspect only task-relevant sections via `git grep -n` + bounded line ranges:

1. **Master Charter:** Read [`AGENTS.md`](./AGENTS.md) once per session for governance (`Diagnose -> Plan -> Confirm -> Execute -> Test -> Validate`), coding standards, and RLS rules.
2. **Architecture / Product (when designing or changing contracts):** Search targeted sections in [`docs/architecture/SAD.md`](./docs/architecture/SAD.md) and [`docs/product/PRD.md`](./docs/product/PRD.md).
3. **Implementation Status (only when checking or updating milestone state):** Search inside [`docs/project-management/IMPLEMENTATION_STATUS.md`](./docs/project-management/IMPLEMENTATION_STATUS.md) by milestone heading instead of reading the entire file.
4. **Mandatory Always-On Skills & Index:** **Always load and follow `find-skills` and `ai-credit-optimizer` on every task**, plus `.agents/rules/*.md` and [`.agents/skills/INDEX.md`](./.agents/skills/INDEX.md) (**60** repo-local skills — start with `00-core-brain` for architecture/multi-layer work, and apply `web-design-and-performance` for UI/UX/a11y/Next.js 16).
5. **Deploy & Repo Helpers:** Use `.\setup_local.ps1` / `.\enterprise.ps1` for local dev and `.\Deploy-To-GitHub.ps1` for manual GitHub operations; follow `docs/deployment/RENDER_DEPLOYMENT_GUIDE.md` or `VERCEL_DEPLOYMENT_GUIDE.md` / `VPS_DEPLOYMENT_GUIDE.md` cleanly.
6. **Zero Assumptions & Reporting Footer:** Clarify gaps with 2–3 options (`(Recommended)` first) before coding; report Root Cause + Ownership + Fix on failures/warnings; end replies with the **Token & Context Report** + **Test/Spell/Responsive Summary**.

---

## 2. Common Development Commands

### Windows Enterprise CLI Commands (`enterprise.ps1`)
- **Start Local Environment:** `powershell -ExecutionPolicy Bypass -File .\enterprise.ps1 -Action start`
- **Check Service Health:** `powershell -ExecutionPolicy Bypass -File .\enterprise.ps1 -Action status`
- **Run Quality & Unit Tests:** `powershell -ExecutionPolicy Bypass -File .\enterprise.ps1 -Action test`
- **Run Full-Stack E2E & HTML Report:** `powershell -ExecutionPolicy Bypass -File .\enterprise.ps1 -Action e2e`
- **Stop Services:** `powershell -ExecutionPolicy Bypass -File .\enterprise.ps1 -Action stop`
- **Tail Logs:** `powershell -ExecutionPolicy Bypass -File .\enterprise.ps1 -Action logs -Service backend -Tail`

### Docker Infrastructure Commands
- **Start All Services:** `docker compose up -d`
- **Start DB & Redis Only:** `docker compose up -d db redis minio`
- **Stop All Services:** `docker compose down`

### Pre-Commit & Quality Verification
- **Run Pre-Commit Gate:** `powershell -ExecutionPolicy Bypass -File .\scripts\hooks\pre-commit.ps1`
- **Run Full Quality Gate:** `powershell -ExecutionPolicy Bypass -File .\scripts\hooks\pre-release-check.ps1`
