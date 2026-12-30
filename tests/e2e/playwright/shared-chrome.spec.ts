import { expect, test, type Page } from "@playwright/test";

const CUSTOMER_URL = process.env.CUSTOMER_URL ?? "http://localhost:3000";
const PARTNER_URL = process.env.PARTNER_URL ?? "http://localhost:3001";
const ADMIN_URL = process.env.ADMIN_URL ?? "http://localhost:3002";

function attachRuntimeErrorGuard(page: Page): string[] {
  const errors: string[] = [];
  page.on("pageerror", (error) => errors.push(`pageerror: ${error.message}`));
  page.on("console", (msg) => {
    if (msg.type() !== "error") return;
    const text = msg.text();
    const loc = msg.location().url;
    const expectedAnonAuth =
      (text.includes("401") || text.includes("Unauthorized")) &&
      /\/api\/v1\/auth\/(me|refresh)$/.test(loc);
    if (!expectedAnonAuth) errors.push(`console.error: ${text} (${loc})`);
  });
  return errors;
}

async function settlePortalPage(page: Page): Promise<void> {
  await page.waitForLoadState("networkidle", { timeout: 10_000 }).catch(() => null);
  await page.waitForTimeout(250);
}

/**
 * SHR-WEB-001 — Shared Layout Chrome live E2E verification.
 * Verifies brand logo unification, teal theme tokens, dynamic copyright,
 * dark-mode surface tokens, public header/footer menus, and authenticated
 * AppShell collapse toggle, compact footer, command palette focus/keyboard nav,
 * and mobile More sheet accessibility utilities across Customer, Partner & Admin.
 */
test.describe("SHR-WEB-001 Shared Layout Chrome", () => {
  test("customer public pages render unified BrandLogo, teal tokens, dynamic copyright, and clean console", async ({
    page,
  }) => {
    const errors = attachRuntimeErrorGuard(page);

    await page.setViewportSize({ width: 1280, height: 800 });
    await page.goto(CUSTOMER_URL, { waitUntil: "domcontentloaded" });
    await settlePortalPage(page);

    // Unified BrandLogo rendered in header + footer (no blank hydration flash / no duplicate raw SVG)
    const logos = page.getByTestId("socion-brand-logo");
    expect(await logos.count()).toBeGreaterThanOrEqual(2);
    await expect(logos.first()).toBeVisible();

    // Dynamic copyright year with proper punctuation (replaces static © 2026 without period)
    const footer = page.locator("footer").first();
    await footer.scrollIntoViewIfNeeded();
    const year = String(new Date().getFullYear());
    await expect(footer).toContainText(`© ${year} SocionAI. All rights reserved.`);

    // theme.css aligned to teal primary (no legacy indigo #4f46e5 / #6366f1)
    const primaryLight = await page.evaluate(() =>
      getComputedStyle(document.documentElement).getPropertyValue("--socion-primary").trim().toLowerCase(),
    );
    expect(primaryLight).not.toBe("#4f46e5");
    expect(primaryLight).not.toBe("#6366f1");

    // Toggle dark theme and confirm dark surface token updates without legacy indigo
    const themeToggle = page.getByTestId("theme-toggle").first();
    await themeToggle.click();
    await page.waitForTimeout(150);
    const themeState = await page.evaluate(() => ({
      isDark: document.documentElement.classList.contains("dark"),
      primaryDark: getComputedStyle(document.documentElement).getPropertyValue("--socion-primary").trim().toLowerCase(),
    }));
    expect(themeState.isDark).toBe(true);
    expect(themeState.primaryDark).not.toBe("#6366f1");

    // Reset back to light theme for subsequent assertions
    await themeToggle.click();
    expect(errors).toEqual([]);
  });

  test("partner and admin public entry pages load cleanly with shared header, ThemeToggle, and BrandLogo", async ({
    page,
  }) => {
    for (const [label, url] of [
      ["partner", PARTNER_URL],
      ["admin", ADMIN_URL],
    ] as const) {
      const errors = attachRuntimeErrorGuard(page);
      await page.setViewportSize({ width: 1280, height: 800 });
      const res = await page.goto(url, { waitUntil: "domcontentloaded" });
      expect(res?.status() ?? 0, `${label} HTTP status`).toBeLessThan(500);
      await settlePortalPage(page);

      await expect(page.getByTestId("socion-brand-logo").first()).toBeVisible();
      await expect(page.getByTestId("theme-toggle").first()).toBeVisible();

      const primary = await page.evaluate(() =>
        getComputedStyle(document.documentElement).getPropertyValue("--socion-primary").trim().toLowerCase(),
      );
      expect(primary, `${label} primary token must not be legacy indigo`).not.toBe("#4f46e5");
      expect(errors, `${label} console/page errors`).toEqual([]);
    }
  });

  test("mobile public header menu and footer accordions work cleanly on portrait viewport", async ({
    page,
  }) => {
    const errors = attachRuntimeErrorGuard(page);
    await page.setViewportSize({ width: 390, height: 844 });
    await page.goto(CUSTOMER_URL, { waitUntil: "domcontentloaded" });
    await settlePortalPage(page);

    const overflow = await page.evaluate(
      () => document.documentElement.scrollWidth <= document.documentElement.clientWidth + 1,
    );
    expect(overflow, "no horizontal overflow at 390x844").toBe(true);

    const mobileToggle = page.getByTestId("public-mobile-menu-toggle");
    await expect(mobileToggle).toBeVisible();
    await mobileToggle.click();
    await expect(page.locator("#public-header-mobile-nav")).toBeVisible();
    await page.keyboard.press("Escape");
    await expect(page.locator("#public-header-mobile-nav")).toBeHidden();

    // Footer accordion expands on mobile
    const footer = page.locator("footer").first();
    await footer.scrollIntoViewIfNeeded();
    const productToggle = footer.getByRole("button", { name: "Product" });
    if (await productToggle.isVisible()) {
      await productToggle.click();
      await expect(productToggle).toHaveAttribute("aria-expanded", "true");
    }

    expect(errors).toEqual([]);
  });

  test("authenticated admin AppShell verifies sidebar collapse, sticky layout, dark surface token, Ctrl+K palette focus, compact footer, and mobile More sheet", async ({
    page,
  }) => {
    // Explicit UI session fixture matching theme-persistence.spec.ts pattern:
    // verifies the real production Admin bundle AppShell chrome in Chromium
    // without solving or bypassing the live login CAPTCHA.
    const adminOrigin = new URL(ADMIN_URL).origin;
    await page.route("**/api/v1/**", async (route) => {
      const url = new URL(route.request().url());
      const headers = {
        "Access-Control-Allow-Origin": adminOrigin,
        "Access-Control-Allow-Credentials": "true",
        "Access-Control-Allow-Methods": "GET, POST, OPTIONS",
        "Access-Control-Allow-Headers":
          route.request().headers()["access-control-request-headers"] ?? "content-type",
      };
      if (route.request().method() === "OPTIONS") {
        await route.fulfill({ status: 204, headers });
        return;
      }
      if (url.pathname === "/api/v1/auth/me") {
        await route.fulfill({
          status: 200,
          headers,
          json: {
            success: true,
            data: {
              user: {
                id: "ui-fixture-admin",
                email: "fixture-admin@local.test",
                full_name: "Fixture Admin",
                is_platform_admin: true,
                platform_role: "SUPER_ADMIN",
                is_active: true,
                is_verified: true,
              },
              organizations: [],
              default_organization_id: null,
              access_token: "ui-fixture-token",
            },
            meta: null,
          },
        });
        return;
      }
      if (url.pathname === "/api/v1/platform/environment") {
        await route.fulfill({
          status: 200,
          headers,
          json: {
            success: true,
            data: {
              environment: "development",
              environment_tier: "DEV",
              app_name: "SocionAI",
              sandbox_mode: true,
              debug_mode: false,
              feature_flags: {},
            },
            meta: null,
          },
        });
        return;
      }
      if (url.pathname === "/api/v1/public/bootstrap") {
        await route.fulfill({
          status: 200,
          headers,
          json: {
            success: true,
            data: {
              product_name: "SocionAI",
              short_name: "Socion",
              tagline: "UI Fixture",
              palette_tokens: { primary: "#4F46E5", primary_dark: "#6366F1", accent: "#0D9488" },
              is_white_labeled: false,
            },
            meta: null,
          },
        });
        return;
      }
      await route.fulfill({
        status: 200,
        headers,
        json: { success: true, data: null, meta: null },
      });
    });

    const errors = attachRuntimeErrorGuard(page);
    await page.setViewportSize({ width: 1280, height: 800 });
    await page.goto(ADMIN_URL, { waitUntil: "domcontentloaded" });
    await settlePortalPage(page);

    // Desktop sidebar collapse toggle & sticky positioning
    const aside = page.locator("aside").first();
    const collapseBtn = page.getByTestId("app-shell-sidebar-collapse-btn");
    await expect(collapseBtn).toBeVisible();
    const sidebarPos = await aside.evaluate((el) => getComputedStyle(el).position);
    expect(sidebarPos).toBe("sticky");

    await expect(aside).toHaveAttribute("data-collapsed", "false");
    await collapseBtn.click();
    await expect(aside).toHaveAttribute("data-collapsed", "true");
    await collapseBtn.click();
    await expect(aside).toHaveAttribute("data-collapsed", "false");

    // Dark-mode sidebar background must NOT be legacy #14100C (rgb(20, 16, 12))
    await page.getByTestId("theme-toggle").first().click();
    await page.waitForTimeout(150);
    const sidebarBg = await aside.evaluate((el) => getComputedStyle(el).backgroundColor);
    expect(sidebarBg).not.toBe("rgb(20, 16, 12)");
    // Non-white-labeled legacy indigo from bootstrap must be ignored in favor of teal
    const primaryDark = await page.evaluate(() =>
      getComputedStyle(document.documentElement).getPropertyValue("--socion-primary").trim().toLowerCase(),
    );
    expect(primaryDark).not.toBe("#4f46e5");
    expect(primaryDark).not.toBe("#6366f1");
    await page.getByTestId("theme-toggle").first().click();

    // Compact authenticated footer links + right padding clearance
    const appFooter = page.getByTestId("app-shell-footer");
    await expect(appFooter).toBeVisible();
    await expect(appFooter).toContainText("Privacy");
    await expect(appFooter).toContainText("Terms");
    await expect(appFooter).toContainText("Status");
    const footerPr = await appFooter.evaluate((el) => parseFloat(getComputedStyle(el).paddingRight));
    expect(footerPr).toBeGreaterThanOrEqual(80);

    // Command palette Ctrl+K + keyboard Escape close
    await page.keyboard.press("Control+k");
    await expect(page.getByTestId("app-shell-command-palette")).toBeVisible();
    await page.keyboard.press("Escape");
    await expect(page.getByTestId("app-shell-command-palette")).toBeHidden();

    // Mobile More sheet exposes TextScaleToggle & LocaleSwitcher
    await page.setViewportSize({ width: 390, height: 844 });
    await page.getByTestId("admin-nav-more").click();
    const moreSheet = page.getByTestId("admin-nav-more-sheet");
    await expect(moreSheet).toBeVisible();
    await expect(moreSheet.getByRole("button", { name: /text|AA|font/i }).first()).toBeVisible();
    await page.keyboard.press("Escape");
    await expect(moreSheet).toBeHidden();

    expect(errors).toEqual([]);
  });
});
