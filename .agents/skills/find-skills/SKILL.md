---
name: find-skills
description: Discover, evaluate, and install relevant AI agent skills from SocionAI's repo-local catalog (.agents/skills/INDEX.md) and online open skill registries (skills.sh / vercel-labs/agent-skills) before starting complex work.
---

# Find Skills — SocionAI Discovery & Online Registry Workflow

Use this skill whenever starting a specialized task, encountering a gap in current capabilities, or when the user asks to find/add skills.

## Step 1: Check Repo-Local Skills First
1. Inspect `.agents/skills/INDEX.md` for all **60** installed repo-local skills (`00-core-brain` through `25-enterprise-memory`, domain skills, and stack-specific skills).
2. Always load `.agents/skills/00-core-brain/SKILL.md` first for architectural or multi-layer tasks.
3. Read the matching `SKILL.md` files before modifying code.

## Step 2: Search Online Open Registries (`skills.sh` & Web Search)
If no repo-local skill covers the task cleanly, search online:

```powershell
# Interactive search on skills.sh (Vercel Labs open agent skills CLI)
npx --yes skills find <keyword>

# Example targeted searches for SocionAI's stack:
npx --yes skills find nextjs react performance
npx --yes skills find fastapi postgresql rls
npx --yes skills find expo react-native
npx --yes skills find playwright accessibility
npx --yes skills find ui-ux enterprise saas
```

And supplement with web search queries targeting:
- `site:skills.sh <topic>`
- `site:github.com/vercel-labs/agent-skills <topic>`
- `"SKILL.md" <framework or domain>`

## Step 3: Vet & Curate Before Installing
Before copying any external skill into `.agents/skills/`:
1. **Security & Trust:** Review every line of `SKILL.md` and any bundled scripts — reject untrusted shell commands, credential prompts, or network exfiltration.
2. **Alignment:** Ensure instructions respect `AGENTS.md` (Three-Experience Separation, PostgreSQL RLS, zero secrets, sandbox safety, SocionAI branding with **zero** legacy names).
3. **Repo-Local Only:** Save vetted skills inside `.agents/skills/<skill-name>/SKILL.md` (never reference external local machine paths), register them in `.agents/skills/INDEX.md`, and run `pnpm cspell`.

## Recommended Upstream Skills (from online discovery)
| Registry Package | Focus |
| --- | --- |
| `vercel-labs/agent-skills` (`web-design-guidelines`) | 100+ UI/UX, WCAG accessibility, keyboard focus & form ergonomics rules |
| `vercel-labs/agent-skills` (`vercel-react-best-practices`) | 70+ React/Next.js performance rules (waterfalls, bundle size, re-renders) |
| `vercel-labs/agent-skills` (`building-components`) | Composable component APIs & theming patterns |
| `nextlevelbuilder/ui-ux-pro-max-skill` | Enterprise SaaS color systems, tabular typography & data-dense layouts |
| `Leonxlnx/taste-skill` | Numeric spacing grids, contrast ladders & visual restraint |
