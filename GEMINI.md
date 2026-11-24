# GEMINI.md — Gemini CLI & Google Antigravity Agent Configuration

> **Project:** Enterprise AI Business Growth & Marketing Automation Platform  
> **Master Charter:** [AGENTS.md](./AGENTS.md)  
> **Rules Directory:** [.agents/rules/](./.agents/rules/)  
> **Skills Directory:** [.agents/skills/](./.agents/skills/)  

---

## 1. Operating Rules & Precedence

This repository is governed by the Antigravity Customization System and open Agent Skills standards.

### Universal Precedence Order:
1. **User Direct Instructions** (Session prompt)
2. **Universal Governance Charter** (`AGENTS.md`)
3. **Hierarchical Project Rules** (`.agents/rules/*.md`)
4. **Project Agent Skills** (`.agents/skills/*/SKILL.md`)
5. **Global Configuration** (`~/.gemini/config/`)

---

## 2. Rule Ingestion & Directory Context

When reasoning about tasks or files, automatically adhere to the corresponding rule set:

- **Architecture & System Design:** Refer to `.agents/rules/01-architecture.md`
- **Security, Tenancy & Secrets:** Refer to `.agents/rules/02-security-multitenancy.md`
- **Code Standards (Python / TypeScript / React):** Refer to `.agents/rules/03-code-standards.md`
- **Engineering Lifecycle & Governance:** Refer to `.agents/rules/04-governance.md`

---

## 3. Common Development Commands

### Polyglot Workspace Commands
- **Install JS/TS Dependencies:** `pnpm install`
- **Run All Web & Mobile Portals:** `pnpm dev`
- **Build All Applications:** `pnpm build`
- **Lint All TypeScript Code:** `pnpm lint`
- **Type-Check TypeScript Code:** `pnpm type-check`

### Python Backend Commands (via `uv`)
- **Initialize Python Virtualenv:** `uv venv --python 3.12`
- **Install Backend Dependencies:** `uv pip install -e apps/backend`
- **Run Backend FastAPI Server:** `uv run uvicorn apps.backend.app.main:app --reload --port 8000`
- **Run Celery Worker:** `uv run celery -A apps.backend.app.core.celery_app worker -l info`
- **Run Database Migrations:** `uv run alembic upgrade head`
- **Run Backend Tests:** `uv run pytest apps/backend/tests`

### Docker Infrastructure Commands
- **Start Local Infrastructure:** `docker compose -f infrastructure/docker/docker-compose.yml up -d`
- **Stop Local Infrastructure:** `docker compose -f infrastructure/docker/docker-compose.yml down`
- **View Infrastructure Logs:** `docker compose -f infrastructure/docker/docker-compose.yml logs -f`

---

## 4. Key Boundaries & Reminders
- Never implement business features without user confirmation.
- Respect PostgreSQL Row-Level Security for multi-tenant isolation.
- Use sandbox mocks for social media publishing in test and demo environments.
