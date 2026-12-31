---
name: brand-guidelines
description: Governs official SocionAI visual identity, brand palette, typography, logo usage, "The Pulse" motif, and UI/marketing styling standards across web, mobile, and documentation.
---

# SocionAI Brand Guidelines & Visual Identity Skill

**Authority:** Canonical Brand Design Specification (`SocionAI` — *"Ensuring Your Success, Always."*)

## 1. Purpose
Enforces the official **SocionAI** corporate design system across `apps/admin-portal/`, `apps/partner-portal/`, `apps/customer-portal/`, `apps/{customer,partner,admin}-{android,ios}-app/`, `packages/ui/`, `packages/mobile-core/`, and all generated reports or UI surfaces.

> [!IMPORTANT]
> **Active Runtime Identity (Approved):** Live SocionAI portals and mobile apps use the **SocionAI Teal Palette** (`#0F766E` / `#2DD4BF` / `#0F172A` / `#F8FAFC` / `#090D16`) and the inline SVG **"Synaptic Orbit" Brand Mark** rendered by `packages/ui/src/components/BrandLogo.tsx` (with tokens in `packages/ui/src/brandTokens.ts`). Historical `#E32200` references below are retained strictly for archive reference and superseded by the approved Teal system.
> **Platform vs. Customer Brand Separation:** SocionAI branding applies strictly to SocionAI platform UI, administration consoles, and official reports. Customer businesses manage their own independent brand identities via `BusinessBrandProfile` and `BusinessBrandAsset`.

## 2. Official Brand Assets (Skill Directory)
Canonical logo files live inside this skill under `.agents/skills/brand-guidelines/assets/`:
- **Primary Tagline Logo (Light Surfaces):** `assets/logo.png` — Full-color globe in SocionAI Red (`#E32200`) & Black (`#100D08`), upward red arrow, black wordmark, dark tagline.
- **Knockout White Logo (Dark Surfaces):** `assets/SocionAI-Logo_New-Tagline_white.png` — Monochromatic pure white (`#FFFFFF`) tagline logo on transparent background.

Runtime web applications mirror these canonical files into `apps/web-admin/public/branding/` and `apps/web-customer/public/branding/` (`logo.png` and `socionai-logo-white.png`) so Next.js standalone builds serve them directly.

## 3. Logo Variations, Sizing & Clear Space Rules
1. **Primary Logo (`logo.png`):** Use on White (`#FFFFFF`) or Cream (`#FBEEDB`) backgrounds. Minimum height **36 px** (standard navbar) / **60 px** (hero / tagline variant).
2. **Knockout Logo (`SocionAI-Logo_New-Tagline_white.png`):** Use exclusively on dark surfaces (`#100D08`, `#E32200`, `#94122C`, `#330033`).
3. **Clear Space:** Maintain surrounding clear space on all four sides equal to at least the **full height of the globe icon**. No text, buttons, or borders may encroach inside this buffer.
4. **Prohibited Treatments (Strictly Forbidden):**
   - Never use the logo with white text and red accents.
   - Never stretch, squash, skew, or distort aspect ratio or alter relative element scale/position.
   - Never recolor logo marks to unapproved colors.
   - Never apply drop shadows, bevels, glows, strokes, or gradients over the logo.
   - Never place the full-color logo on busy, low-contrast, or unapproved photographic backgrounds.

## 4. Official Color Palette

### Primary & Supporting Color Tokens

| Token | Name | HEX | RGB | CMYK | Usage |
| :--- | :--- | :---: | :---: | :---: | :--- |
| `--brand-primary` | **SocionAI Red** | `#E32200` | `227, 34, 0` | `5, 98, 100, 1` | Primary brand accent, CTA buttons, active focus states |
| `--brand-black` | **Black** | `#100D08` | `16, 13, 8` | `71, 66, 68, 84` | High-contrast light-mode ink, dark-mode primary surface |
| `--brand-cream` | **Cream** | `#FBEEDB` | `251, 238, 219` | `1, 5, 13, 0` | Warm neutral surface cards, highlight containers |
| `--brand-white` | **White** | `#FFFFFF` | `255, 255, 255` | `0, 0, 0, 0` | Light-mode canvas, card backgrounds, dark-surface text |
| `--brand-burgundy` | **Burgundy** | `#94122C` | `148, 18, 44` | `27, 100, 81, 26` | Secondary deep accent, duotone icon split, hover states |
| `--brand-orange` | **Orange** | `#CA3F16` | `202, 63, 22` | `15, 88, 100, 4` | Supporting charts, alert notices, status highlights |
| `--brand-yellow` | **Yellow** | `#FF9408` | `255, 148, 8` | `0, 50, 100, 0` | Pending status badges, warm highlights (black `#100D08` text) |
| `--brand-plum` | **Plum** | `#330033` | `51, 0, 51` | `72, 92, 44, 62` | Chart comparisons, subtle dark accent |
| `--brand-purple` | **Purple** | `#721562` | `114, 21, 98` | `59, 100, 30, 17` | Multi-series data visualization categories |

### Contrast & Surface Laws
- **Text Contrast (WCAG AA):** Always use `#100D08` text on light surfaces (`#FFFFFF`, `#FBEEDB`, `#FF9408`) and `#FFFFFF` text on dark surfaces (`#100D08`, `#E32200`, `#94122C`, `#CA3F16`, `#330033`, `#721562`).
- **Solid-Fill Law:** Never combine brand colors into gradients; surfaces and badges must use solid fills.

## 5. Typography & Hierarchy
- **Headings & Callouts:** `Meiryo` (fallback `"Meiryo UI", "Segoe UI", system-ui, sans-serif`) — Regular (`400`) or Bold (`700`) for emphasized titles (`4x` body size for H1 headings, `2x` body size for subheadings).
- **Body, Tables & Forms:** `Calibri` (fallback `"Carlito", "Segoe UI", system-ui, sans-serif`) — Light (`300`) / Regular (`400`), Bold (`700`) for ALL-CAPS eyebrows (`1x` body size) and table headers.
- **Minimum Body Size:** `16px` (`1rem`) for digital reading comfort (minimum `8pt` for print).

## 6. Graphic Motif: "The Pulse"
- **Anatomy:** Two overlapping rounded rectangles connected at a single top-right corner, with one rectangle proportioned smaller than the other.
- **Corner Radii:** `30px` for large hero/callout containers; `6px`–`10px` for compact UI cards and badges.
- **Iconography:** Solid duotone styling split evenly between SocionAI Red (`#E32200`) and Burgundy (`#94122C`) on light backgrounds, or pure white (`#FFFFFF`) on dark backgrounds, framed in 1:1 square containers.

## 7. Reusable Data Tables, Forms & State Surfaces
- **Data Tables & Pagination:** Header row uses `#FBEEDB` (`Cream`) with `#100D08` uppercase bold text in Light mode and `#1C1813` with `#FFFFFF` text in Dark mode; active page/primary actions use solid SocionAI Red (`#E32200`) with `#FFFFFF` text (zero gradients).
- **Status Badges & Alert Banners:** Pending states use Yellow (`#FF9408`) with `#100D08` text; errors/destructive actions use SocionAI Red (`#E32200`) with `#FFFFFF` text; secondary emphasis uses Burgundy (`#94122C`).
- **Accessibility & Touch Targets:** Minimum `40px` control heights for pagination buttons, filter dropdowns, and mobile bottom navigation tabs; full `aria-label` and focus rings (`#E32200`).
