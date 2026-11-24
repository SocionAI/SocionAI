---
name: brand-guidelines
description: Governs official DAMCO visual identity, brand palette, typography, logo usage, "The Pulse" motif, and UI/marketing styling standards across web, mobile, and documentation.
---

# DAMCO Brand Guidelines & Visual Identity Skill

## Purpose
Enforces the official **DAMCO** corporate design system (*"Ensuring Your Success, Always."*) across `apps/web-admin/`, `apps/web-customer/`, `apps/mobile/`, `packages/ui/`, and all generated reports or UI surfaces.

## Official Brand Assets
Canonical logo files are stored in `.agents/skills/brand-guidelines/assets/`:
- **Primary Tagline Logo (Light Surfaces):** `assets/logo.png`
- **Knockout White Logo (Dark Surfaces):** `assets/Damco-Logo_New-Tagline_white.png`

Web applications mirror these files into `public/branding/` (`logo.png` and `damco-logo-white.png`) so Next.js standalone builds serve them with zero broken image paths.

## Logo Usage & Clear Space Rules
1. **Primary Logo (`logo.png`):** Use on White (`#FFFFFF`) or Cream (`#FBEEDB`) backgrounds. Minimum height **36 px** (standard) / **60 px** (tagline variant).
2. **Knockout Logo (`Damco-Logo_New-Tagline_white.png`):** Use exclusively on dark surfaces (`#100D08`, `#E32200`, `#94122C`, `#330033`).
3. **Clear Space:** Maintain surrounding clear space equal to at least the full height of the globe icon.
4. **Prohibited Treatments:**
   - Never stretch, skew, distort aspect ratio, or recolor logo marks.
   - Never apply drop shadows, glows, strokes, or gradients over the logo.
   - Never place the full-color logo on busy or dark low-contrast backgrounds.

## Official Color Tokens

| Token | Name | HEX | Usage |
| :--- | :--- | :---: | :--- |
| `--brand-primary` | **Damco Red** | `#E32200` | Primary brand accent, primary CTA buttons, active focus states |
| `--brand-black` | **Black** | `#100D08` | Primary high-contrast light-mode ink, dark-mode primary surface |
| `--brand-cream` | **Cream** | `#FBEEDB` | Warm neutral surface cards, subtle highlight containers |
| `--brand-white` | **White** | `#FFFFFF` | Light-mode canvas, card backgrounds, reverse text on dark fills |
| `--brand-burgundy` | **Burgundy** | `#94122C` | Secondary deep accent, duotone icon split, hover states |
| `--brand-orange` | **Orange** | `#CA3F16` | Supporting charts, warning notices |
| `--brand-yellow` | **Yellow** | `#FF9408` | Pending status badges, warm highlights (use `#100D08` text) |
| `--brand-plum` | **Plum** | `#330033` | Chart comparisons, subtle dark accent |
| `--brand-purple` | **Purple** | `#721562` | Multi-series data visualization categories |

### Contrast & Surface Laws
- Text on surfaces must always meet WCAG AA contrast using `#100D08` on light surfaces (`#FFFFFF`, `#FBEEDB`, `#FF9408`) and `#FFFFFF` on dark surfaces (`#100D08`, `#E32200`, `#94122C`, `#CA3F16`, `#330033`, `#721562`).
- **Solid-Fill Law:** Never combine brand colors into gradients; surfaces and badges must use solid fills.

## Typography & Hierarchy
- **Headings & Callouts:** `Meiryo` (fallback `"Meiryo UI", "Segoe UI", system-ui, sans-serif`) — Regular (`400`) or Bold (`700`) for emphasized titles.
- **Body, Tables & Forms:** `Calibri` (fallback `"Carlito", "Segoe UI", system-ui, sans-serif`) — Light (`300`) / Regular (`400`), Bold (`700`) for ALL-CAPS eyebrows and table headers.
- **Minimum Body Size:** `16px` (`1rem`) for digital reading comfort.

## Graphic Motif: "The Pulse"
- Two overlapping rounded rectangles connected at a single corner, with one rectangle proportioned smaller than the other.
- Corner radii: `30px` for large hero/callout containers; `6px`–`10px` for compact UI cards and badges.

## Reference Specification
- [`docs/branding/DAMCO_BRAND_GUIDELINES.md`](file:///d:/scratch/Social_Media_Tool/docs/branding/DAMCO_BRAND_GUIDELINES.md)
