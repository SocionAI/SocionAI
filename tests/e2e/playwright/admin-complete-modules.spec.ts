import {
  adminLogin,
  attachRuntimeErrorGuard,
  clickPortalNav,
  expect,
  sensitivePortalOptions,
  signOutPortal,
  test,
} from "./fixtures";

test.use(sensitivePortalOptions);
test.describe.configure({ retries: 0 });

const REMAINING_ADMIN_TABS = [
  { id: "monitoring_logs", label: "Services, APM & Logs" },
  { id: "incidents_alerts", label: "Incidents & Status" },
  { id: "jobs_integrations", label: "Jobs, Integrations & Usage" },
  { id: "security_audit", label: "Security & Audit" },
  { id: "support_dr", label: "Support, SLA, DR & Config" },
  { id: "releases", label: "Releases, Approvals & Deploy" },
  { id: "ops", label: "Monitoring, Tests & Users" },
  { id: "ai_governance", label: "AI Providers & Models" },
  { id: "service_setup", label: "Setup & Service Connections" },
] as const;

test.describe("Admin Console — Complete Coverage of All Governance, Operations & AI Tabs", () => {
  test("verifies all 9 remaining Admin tabs load cleanly, enforce zero horizontal overflow, and preserve theme/nav state", async ({
    page,
  }) => {
    const errors = attachRuntimeErrorGuard(page);

    await test.step("1. Sign in to Admin Console (http://localhost:3000) with seeded PLATFORM_ADMIN credentials", async () => {
      await adminLogin(page);
      await expect(page.getByTestId("admin-user-menu-trigger")).toBeVisible();
    });

    for (const [idx, tab] of REMAINING_ADMIN_TABS.entries()) {
      await test.step(`${idx + 2}. Open '${tab.label}' tab, verify active nav state, zero horizontal overflow, and clean main content`, async () => {
        await clickPortalNav(page, "admin-nav", tab.id);
        const navBtn = page.getByTestId(`admin-nav-${tab.id}`);
        await expect(navBtn).toHaveAttribute("aria-current", "page");
        await expect(page.locator("main")).toBeVisible();
        const noOverflow = await page.evaluate(
          () => document.documentElement.scrollWidth <= window.innerWidth + 1,
        );
        expect(noOverflow, `Horizontal overflow detected on admin tab ${tab.id}`).toBe(true);
      });
    }

    await test.step("11. Toggle Dark Mode inside Admin UserMenu and verify layout remains overflow-free", async () => {
      await page.getByTestId("admin-user-menu-trigger").click();
      const toggle = page.getByTestId("theme-toggle").first();
      await toggle.click();
      await expect(page.locator("html")).toHaveClass(/dark/);
      await page.keyboard.press("Escape");
      const noOverflow = await page.evaluate(
        () => document.documentElement.scrollWidth <= window.innerWidth + 1,
      );
      expect(noOverflow).toBe(true);
      await page.getByTestId("admin-user-menu-trigger").click();
      await toggle.click();
      await expect(page.locator("html")).not.toHaveClass(/dark/);
      await page.keyboard.press("Escape");
    });

    await test.step("12. Open Admin UserMenu dropdown and Sign Out cleanly", async () => {
      await signOutPortal(page, "admin");
      await expect(page.getByTestId("admin-modal-submit")).toBeVisible();
      expect(errors).toEqual([]);
    });
  });
});
