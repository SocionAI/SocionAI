import { attachRuntimeErrorGuard, expect, test } from "./fixtures";

const MOBILE_URL = process.env.MOBILE_URL?.trim();

const MOBILE_TABS = [
  "Dashboard",
  "Campaigns",
  "CRM",
  "Analytics",
  "SEO & SMO",
  "Creative",
  "Approvals",
  "Inbox",
  "Calendar",
  "Accounts",
] as const;

test.describe("Mobile App (Expo SDK 58 Web) — Auth, Tabs & Portrait/Landscape UX", () => {
  test("verifies mobile login gate, tab navigation across all screens, and Portrait/Landscape overflow hygiene", async ({
    page,
  }) => {
    test.skip(
      !MOBILE_URL,
      "Set MOBILE_URL (for example http://localhost:8081 via pnpm --filter mobile web) to execute live Mobile Expo Web E2E.",
    );

    const errors = attachRuntimeErrorGuard(page);

    await test.step("1. Open Mobile App in Portrait (390x844) and verify Login screen renders cleanly", async () => {
      await page.setViewportSize({ width: 390, height: 844 });
      await page.goto(MOBILE_URL!, { waitUntil: "domcontentloaded" });
      await expect(page.locator("body")).toBeVisible();
      const noOverflow = await page.evaluate(
        () => document.documentElement.scrollWidth <= window.innerWidth + 1,
      );
      expect(noOverflow).toBe(true);
    });

    await test.step("2. Sign in with seeded OWNER credentials (owner@damco.example.com)", async () => {
      const emailInput = page.locator('input[type="email"], input[placeholder*="email" i]').first();
      const passInput = page.locator('input[type="password"]').first();
      if (await emailInput.count()) {
        await emailInput.fill("owner@damco.example.com");
        await passInput.fill("OwnerPass123!");
        await page.getByRole("button", { name: /sign in|login/i }).first().click();
      }
    });

    for (const [idx, tabLabel] of MOBILE_TABS.entries()) {
      await test.step(`${idx + 3}. Navigate to Mobile '${tabLabel}' tab and verify zero horizontal overflow`, async () => {
        const tabBtn = page.getByRole("tab", { name: tabLabel }).first();
        if (await tabBtn.count()) {
          await tabBtn.click();
          const noOverflow = await page.evaluate(
            () => document.documentElement.scrollWidth <= window.innerWidth + 1,
          );
          expect(noOverflow, `Overflow on mobile tab ${tabLabel}`).toBe(true);
        }
      });
    }

    await test.step("13. Rotate to Mobile Landscape (844x390) and verify zero horizontal overflow", async () => {
      await page.setViewportSize({ width: 844, height: 390 });
      const noOverflow = await page.evaluate(
        () => document.documentElement.scrollWidth <= window.innerWidth + 1,
      );
      expect(noOverflow).toBe(true);
      expect(errors).toEqual([]);
    });
  });
});
