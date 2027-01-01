import { API_URL, attachRuntimeErrorGuard, expect, test } from "./fixtures";
import { seedAccount } from "./portal-runtime";

const MOBILE_URL = process.env.MOBILE_URL?.trim();

const MOBILE_TABS = [
  "Dash",
  "Campaigns",
  "Inbox",
  "Calendar",
  "More",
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
    const account = seedAccount("customer");

    if (API_URL !== "http://localhost:8000") {
      const mobileOrigin = new URL(MOBILE_URL!).origin;
      await page.route("http://localhost:8000/**", async (route) => {
        const req = route.request();
        if (req.method() === "OPTIONS") {
          await route.fulfill({
            status: 204,
            headers: {
              "access-control-allow-origin": mobileOrigin,
              "access-control-allow-methods": "GET,POST,PUT,PATCH,DELETE,OPTIONS",
              "access-control-allow-headers": "*",
            },
          });
          return;
        }
        const targetUrl = req.url().replace("http://localhost:8000", API_URL);
        const response = await route.fetch({ url: targetUrl });
        await route.fulfill({
          response,
          headers: {
            ...response.headers(),
            "access-control-allow-origin": mobileOrigin,
          },
        });
      });
    }

    await test.step("1. Open Mobile App in Portrait (390x844) and verify Landing + Auth Modal render cleanly", async () => {
      await page.setViewportSize({ width: 390, height: 844 });
      await page.goto(MOBILE_URL!, { waitUntil: "domcontentloaded" });
      await expect(page.getByTestId("mobile-landing-customer-signin")).toBeVisible({ timeout: 25_000 });
      const noOverflow = await page.evaluate(
        () => document.documentElement.scrollWidth <= window.innerWidth + 1,
      );
      expect(noOverflow).toBe(true);
    });

    await test.step("2. Open Auth Modal and sign in with seeded customer credentials", async () => {
      await page.getByTestId("mobile-landing-customer-signin").click();
      await page.getByPlaceholder("Email or verified mobile (+91...)").fill(account.email);
      await page.getByPlaceholder("Password").fill(account.password);
      await page.getByRole("button", { name: "Sign In" }).last().click();
      await expect(page.getByRole("button", { name: "Sign Out" })).toBeVisible({
        timeout: 20_000,
      });
    });

    for (const [idx, tabLabel] of MOBILE_TABS.entries()) {
      await test.step(`${idx + 3}. Navigate to Mobile '${tabLabel}' tab and verify zero horizontal overflow`, async () => {
        const tabBtn = page.getByRole("tab", { name: new RegExp(tabLabel, "i") }).first();
        if (await tabBtn.isVisible().catch(() => false)) {
          await tabBtn.click();
          const noOverflow = await page.evaluate(
            () => document.documentElement.scrollWidth <= window.innerWidth + 1,
          );
          expect(noOverflow, `Overflow on mobile tab ${tabLabel}`).toBe(true);
        }
      });
    }

    await test.step("8. Rotate to Mobile Landscape (844x390) and verify zero horizontal overflow", async () => {
      await page.setViewportSize({ width: 844, height: 390 });
      const noOverflow = await page.evaluate(
        () => document.documentElement.scrollWidth <= window.innerWidth + 1,
      );
      expect(noOverflow).toBe(true);
      expect(errors).toEqual([]);
    });
  });
});
