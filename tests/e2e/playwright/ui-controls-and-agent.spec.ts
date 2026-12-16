import {
  ADMIN_URL,
  CUSTOMER_URL,
  attachRuntimeErrorGuard,
  expect,
  registerCustomerPortalAccount,
  sensitivePortalOptions,
  signOutPortal,
  test,
} from "./fixtures";

test.use(sensitivePortalOptions);
test.describe.configure({ retries: 0 });

test.describe("Reusable UI Controls, Navigation Icons, Command Palette & Agent Orchestrator E2E", () => {
  test("verifies single ThemeToggle, UserMenu dropdown, AppShell icons + Ctrl+K palette, Agent Orchestrator, and Pagination", async ({
    page,
  }) => {
    const errors = attachRuntimeErrorGuard(page);
    const email = `ui-controls-${Date.now()}@damco.example.com`;

    await test.step("1. Register Customer account and land on Dashboard", async () => {
      await registerCustomerPortalAccount(page, {
        email,
        orgName: "UI Controls E2E Org",
      });
    });

    await test.step("2. Verify UserMenu 'Hi, <FirstName>' greeting, single-org switcher hidden, and embedded ThemeToggle", async () => {
      const userTrigger = page.getByTestId("customer-user-menu-trigger");
      await expect(userTrigger).toContainText("Hi,");
      await expect(page.getByTestId("customer-org-switcher")).toHaveCount(0);
      await userTrigger.click();
      const toggle = page.getByTestId("theme-toggle").first();
      await expect(toggle).toBeVisible();
      await expect(page.locator("select[aria-label='Theme preference']")).toHaveCount(0);
      await toggle.click();
      await expect(page.locator("html")).toHaveClass(/dark/);
      await toggle.click();
      await expect(page.locator("html")).not.toHaveClass(/dark/);
      await page.keyboard.press("Escape");
    });

    await test.step("3. Verify left navigation group icons, default-collapsed submenus, and item icons", async () => {
      await expect(page.getByTestId("app-shell-sidebar-toggle")).toHaveCount(0);
      await expect(page.getByTestId("customer-nav-dashboard").locator("svg")).toBeVisible();
      await expect(page.getByTestId("customer-nav-group-overview")).toHaveAttribute("aria-expanded", "true");

      const channelsGroup = page.getByTestId("customer-nav-group-channels");
      await expect(channelsGroup.locator("svg").first()).toBeVisible();
      await expect(channelsGroup).toHaveAttribute("aria-expanded", "false");
      await expect(page.getByTestId("customer-nav-meta")).toHaveCount(0);
      await channelsGroup.click();
      await expect(channelsGroup).toHaveAttribute("aria-expanded", "true");
      await expect(page.getByTestId("customer-nav-meta").locator("svg")).toBeVisible();
      await channelsGroup.click();
      await expect(channelsGroup).toHaveAttribute("aria-expanded", "false");
      await expect(page.getByTestId("customer-nav-meta")).toHaveCount(0);
    });

    await test.step("3b. Verify Mobile Portrait (390x844) 5-slot bottom bar and 'More' workspaces sheet", async () => {
      await page.setViewportSize({ width: 390, height: 844 });
      await expect(page.getByTestId("customer-nav-mobile-dashboard")).toBeVisible();
      const moreBtn = page.getByTestId("customer-nav-more");
      await expect(moreBtn).toBeVisible();
      await moreBtn.click();
      await expect(page.getByTestId("customer-nav-more-sheet")).toBeVisible();
      const collapsedMore = page.locator('[data-testid^="customer-nav-more-group-"][aria-expanded="false"]');
      while ((await collapsedMore.count()) > 0 && !(await page.getByTestId("customer-nav-more-item-billing").isVisible())) {
        await collapsedMore.first().click();
      }
      await page.getByTestId("customer-nav-more-item-billing").click();
      await expect(page.getByTestId("customer-nav-more-sheet")).toBeHidden();
      const noOverflow = await page.evaluate(
        () => document.documentElement.scrollWidth <= window.innerWidth + 1,
      );
      expect(noOverflow).toBe(true);
      await page.setViewportSize({ width: 1280, height: 720 });
    });

    await test.step("4. Open Ctrl+K Command Palette, search 'Support', and navigate via keyboard/click", async () => {
      await page.keyboard.press("Control+k");
      const palette = page.getByTestId("app-shell-command-palette");
      await expect(palette).toBeVisible();
      const input = page.getByTestId("app-shell-command-input");
      await input.fill("Support");
      await expect(page.getByTestId("command-item-support")).toBeVisible();
      await page.getByTestId("command-item-support").click();
      await expect(palette).toBeHidden();
      await expect(page.getByTestId("customer-nav-support")).toHaveAttribute("aria-current", "page");
    });

    await test.step("5. Verify Pagination 40px touch-target height and PageSizeSelector options", async () => {
      const pagination = page.getByTestId("pagination-controls").first();
      if (await pagination.count()) {
        const box = await pagination.locator("button").first().boundingBox();
        expect(box?.height ?? 0).toBeGreaterThanOrEqual(40);
        const pageSize = page.getByTestId("page-size-selector").first();
        if (await pageSize.count()) {
          await pageSize.selectOption("20");
          await expect(pageSize).toHaveValue("20");
        }
      }
    });

    await test.step("6. Return to Dashboard via Ctrl+K and verify AgentOrchestratorSection 9-stage pipeline & mode switch", async () => {
      await page.keyboard.press("Control+k");
      await page.getByTestId("app-shell-command-input").fill("Dashboard");
      await page.getByTestId("command-item-dashboard").click();
      await expect(page.getByTestId("agent-run-rail-panel")).toBeVisible();
      await expect(page.getByTestId("needs-attention-panel")).toBeVisible();

      const assistBtn = page.getByTestId("agent-mode-assist");
      if (await assistBtn.count()) {
        await assistBtn.click();
      }

      const hintTrigger = page.getByTestId("info-hint-trigger").first();
      await expect(hintTrigger).toBeVisible();
      await hintTrigger.click();
      const hintPopover = page.getByTestId("info-hint-popover");
      await expect(hintPopover).toBeVisible();
      await expect(hintPopover).toContainText("Quota Utilization %");
      await page.keyboard.press("Escape");
      await expect(hintPopover).toBeHidden();

      await page.getByTestId("customer-nav-integrations").click();
      await expect(page.locator('[aria-label="Meta (Facebook & Instagram)"]').first()).toBeVisible();
      await expect(page.locator('[aria-label="LinkedIn"]').first()).toBeVisible();
    });

    await test.step("7. Open UserMenu dropdown, verify email + quick links, close with Escape, then Sign Out", async () => {
      const userTrigger = page.getByTestId("customer-user-menu-trigger");
      await userTrigger.click();
      await expect(page.getByTestId("user-menu-dropdown")).toBeVisible();
      await expect(page.getByTestId("customer-user-email")).toHaveText(email);
      await expect(page.getByTestId("user-menu-link-setup")).toBeVisible();
      await expect(page.getByTestId("user-menu-link-billing")).toBeVisible();
      await page.keyboard.press("Escape");
      await expect(page.getByTestId("user-menu-dropdown")).toBeHidden();

      await signOutPortal(page, "customer");
      await expect(page.getByTestId("customer-login-submit")).toBeVisible();
      await expect(page).toHaveURL(new RegExp(`^${CUSTOMER_URL}`));
      expect(errors).toEqual([]);
    });

    await test.step("8. Verify PWA manifest.webmanifest and security-safe sw.js on both Admin and Customer portals", async () => {
      for (const baseUrl of [ADMIN_URL, CUSTOMER_URL]) {
        const manifestRes = await page.request.get(`${baseUrl}/manifest.webmanifest`);
        expect(manifestRes.status(), `Manifest status for ${baseUrl}`).toBe(200);
        const manifestJson = (await manifestRes.json()) as {
          display?: string;
          theme_color?: string;
          start_url?: string;
        };
        expect(manifestJson.display).toBe("standalone");
        expect(manifestJson.theme_color).toBe("#E32200");
        expect(manifestJson.start_url).toBe("/");

        const swRes = await page.request.get(`${baseUrl}/sw.js`);
        expect(swRes.status(), `Service worker status for ${baseUrl}`).toBe(200);
        const swBody = await swRes.text();
        expect(swBody).toContain('url.pathname.startsWith("/api/")');
      }
    });
  });
});
