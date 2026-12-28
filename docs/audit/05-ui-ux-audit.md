# 05 — UI/UX, Accessibility & Responsive Audit

## Responsive Layout Matrix
- **`responsive-layout.spec.ts` (24/24 Passed):** Verified `admin /`, `customer /`, and `customer /status` across 8 viewports (`375x812`, `390x844`, `812x375`, `844x390`, `768x1024`, `1024x768`, `1280x720`, `1440x900`) with zero horizontal overflow, working mobile/footer menus, and clean console output.
- **Partner Portal (`:3001`) Live Browser Audit:** Verified `1280x800` and `390x844` viewports — zero horizontal overflow (`scrollWidth === innerWidth`), 0 broken images, clean Light/Dark theme toggle, and 0 console errors.

## Accessibility & Branding Findings
- **Form Labeling (`ISS-03`):** Partner Portal login/register/reset inputs previously relied only on `placeholder` attributes. Added explicit `aria-label` attributes to all inputs in `PartnerPortalShell.tsx`.
- **BrandLogo Component (`ISS-09`):** `BrandLogo` renders an inline SVG/wordmark `<div>` (`data-testid="socion-brand-logo"`), not an `<img>`. Updated `cookie-portal-workflows.spec.ts` to assert `toBeVisible()`.
- **Theme Persistence (`ISS-10`):** Admin theme persistence across all 5 viewports passed (`5/5`) after stubbing `/api/v1/public/bootstrap`. Customer OAuth popup tests in `theme-persistence.spec.ts` still reference legacy `"SocionAI"` copy instead of `"SocionAI"`.
