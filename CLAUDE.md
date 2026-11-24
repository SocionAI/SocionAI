# CLAUDE.md — Claude Code & Anthropic Agent Configuration

> **Project:** Enterprise AI Business Growth & Marketing Automation Platform  
> **Master AI Engineering Charter:** [AGENTS.md](./AGENTS.md)  
> **Architecture Directory:** [docs/architecture/](./docs/architecture/)  
> **Product Requirements:** [docs/product/](./docs/product/)  

---

## 1. Operating Entry Point & Mandatory Reading Order

When initiating any session or evaluating tasks in this repository, Claude Code must read documentation in this specific sequence:

1. **Master AI Charter:** Read [`AGENTS.md`](./AGENTS.md) for the non-negotiable governance lifecycle (`Diagnose ➔ Plan ➔ Confirm ➔ Execute ➔ Test ➔ Validate`), mandatory rules, coding standards, and tenant isolation requirements.
2. **System Architecture Document:** Read [`docs/architecture/SAD.md`](./docs/architecture/SAD.md) to understand modular monolith boundaries, Celery queues, and data flows.
3. **Product Requirements Document:** Read [`docs/product/PRD.md`](./docs/product/PRD.md) to verify functional requirements, roles, and acceptance criteria.
4. **Implementation & Tracking Status:** Read [`docs/project-management/IMPLEMENTATION_STATUS.md`](./docs/project-management/IMPLEMENTATION_STATUS.md) to check current milestone progress.
5. **Project Rules:** Follow `.agents/rules/*.md` and use `.agents/skills/*/SKILL.md`.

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
