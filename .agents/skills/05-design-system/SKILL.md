---
name: 05-design-system
description: SocionAI-OS Skill 05 - Design System Skill. Manages SocionAI CSS design tokens, shared UI components, and brand touchpoint standardization.
---

# Skill 05 — Design System Skill (SocionAI-OS)

## Purpose
Maintains single-source-of-truth for SocionAI visual tokens, CSS variables, shared UI primitives, and design system documentation.

## Responsibilities
• Enforce tokens from `packages/ui/src/theme.css` and `docs/architecture/UI_UX_CONTROLS_LOCK.md`.
• Prevent ad-hoc CSS or inline style duplication.
• Maintain standard component specs for `Button`, `Input`, `Modal`, `Table`, `Badge`, `Card`, `Sidebar`, `Header`, `Captcha`.
• Support partner white-label CSS overrides via tenant CSS variable injection.
