import { test, expect, type Page } from "@playwright/test";

/**
 * Multi-Device Portrait & Landscape Responsiveness + Mobile Menu/Footer Check
 * Target URLs: RESPONSIVE_BASE_URL (default http://localhost:3000)
 * Target Routes: RESPONSIVE_ROUTES (comma-separated, default /)
 */

const BASE_URL = process.env.RESPONSIVE_BASE_URL || "http://localhost:3000";
const ROUTES = (process.env.RESPONSIVE_ROUTES || "/")
  .split(",")
  .map((r) => r.trim())
  .filter(Boolean);

const VIEWPORTS = [
  { name: "mobile-portrait-sm", width: 375, height: 812 },
  { name: "mobile-portrait", width: 390, height: 844 },
  { name: "mobile-landscape-sm", width: 812, height: 375 },
  { name: "mobile-landscape", width: 844, height: 390 },
  { name: "tablet-portrait", width: 768, height: 1024 },
  { name: "tablet-landscape", width: 1024, height: 768 },
  { name: "desktop-md", width: 1280, height: 720 },
  { name: "desktop-lg", width: 1440, height: 900 },
];

async function checkMobileHeaderAndFooterMenus(page: Page) {
  const menuButtons = page.locator(
    'header button[aria-label*="menu" i], header button[aria-expanded], nav button[aria-label*="menu" i], [data-testid*="mobile-menu"], [data-testid*="menu-toggle"]'
  );
  if ((await menuButtons.count()) > 0) {
    const firstBtn = menuButtons.first();
    if (await firstBtn.isVisible()) {
      await firstBtn.click();
      await page.waitForTimeout(150);
      if (await firstBtn.isVisible()) {
        const expanded = await firstBtn.getAttribute("aria-expanded");
        if (expanded === "true") {
          await firstBtn.click();
        }
      }
    }
  }

  const footer = page.locator("footer");
  if ((await footer.count()) > 0) {
    await footer.first().scrollIntoViewIfNeeded();
    const footerItems = footer.locator('button, summary, [aria-expanded], [role="button"], a');
    const count = await footerItems.count();
    for (let i = 0; i < Math.min(count, 4); i++) {
      const el = footerItems.nth(i);
      if (await el.isVisible()) {
        const box = await el.boundingBox();
        expect(box, "Visible footer interactive element must render cleanly").not.toBeNull();
        if (box) {
          expect(box.width).toBeGreaterThan(8);
          expect(box.height).toBeGreaterThan(8);
        }
        const tag = await el.evaluate((n) => n.tagName.toLowerCase());
        if (tag === "button" || tag === "summary") {
          await el.click();
          await page.waitForTimeout(100);
        }
      }
    }
  }
}

for (const vp of VIEWPORTS) {
  test.describe(`Responsive [${vp.name} ${vp.width}x${vp.height}]`, () => {
    for (const route of ROUTES) {
      test(`Route ${route} passes overflow, footer/mobile menu, and console hygiene`, async ({ page }) => {
        const errors: string[] = [];
        const consoleWarnings: string[] = [];
        page.on("pageerror", (err) => errors.push(`pageerror: ${err.message}`));
        page.on("console", (msg) => {
          if (msg.type() === "error") errors.push(`console.error: ${msg.text()}`);
          if (msg.type() === "warning" && /hydration|did not match|warning:/i.test(msg.text())) {
            consoleWarnings.push(msg.text());
          }
        });

        await page.setViewportSize({ width: vp.width, height: vp.height });
        const url = new URL(route, BASE_URL).toString();
        const res = await page.goto(url, { waitUntil: "domcontentloaded" });
        expect(res?.status() ?? 0, `HTTP status for ${url}`).toBeLessThan(500);

        const overflow = await page.evaluate(() => ({
          scrollWidth: document.documentElement.scrollWidth,
          innerWidth: window.innerWidth,
        }));
        expect(
          overflow.scrollWidth,
          `Horizontal overflow on ${route} @ ${vp.width}x${vp.height}`
        ).toBeLessThanOrEqual(overflow.innerWidth + 1);

        if (vp.width <= 844) {
          await checkMobileHeaderAndFooterMenus(page);
        }

        expect(consoleWarnings, `Hydration/React console warnings on ${route}`).toEqual([]);
        expect(errors, `Runtime/console errors on ${route}`).toEqual([]);
      });
    }
  });
}
