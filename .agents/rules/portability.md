---
name: portability
description: Enforces vendor-neutral standards, open Agent Skills specifications, and model-independent instructions.
always_on: true
---

# Portability & Agent Neutrality Rules

## 1. Open Agent Skills Standard
- All specialized runbooks and capabilities must adhere to the vendor-neutral **Agent Skills Standard**:
  - Located under `.agents/skills/<skill-name>/SKILL.md`.
  - Must include standard YAML frontmatter (`name:`, `description:`).
  - Must contain self-contained markdown instructions executable by any LLM.
- Prohibit proprietary runtime extensions or vendor-locked command syntaxes within shared skills.

## 2. Tool-Independent Development Standards
- Build, lint, test, and run instructions must utilize cross-platform CLI standards:
  - Node.js / TypeScript: `pnpm`
  - Python: `uv`
  - Infrastructure: `docker compose`
  - Version Control: `git`
- Never assume an AI agent has access to a specific proprietary IDE API or GUI sidecar pane.

## 3. Model & AI Vendor Neutrality
- The repository instructions and skills must remain 100% compatible across:
  - **Google Antigravity IDE**
  - **Gemini CLI**
  - **OpenAI Codex**
  - **Claude Code**
  - **Cursor & Open-Source Coding Agents**
- Never include hardcoded model-specific prompt hacks or proprietary agent assumptions in core project rules.

## 4. Documented Fallback Procedures
- When an advanced IDE feature (e.g. visual sidecar preview, generative UI widget) is unavailable in a CLI environment, the skill or rule must provide an explicit CLI fallback procedure (e.g. terminal logs, standard browser preview URL).
