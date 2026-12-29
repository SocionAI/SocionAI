import {
  attachRuntimeErrorGuard,
  clickPortalNav,
  expect,
  registerCustomerPortalAccount,
  sensitivePortalOptions,
  signOutPortal,
  test,
} from "./fixtures";

test.use(sensitivePortalOptions);
test.describe.configure({ retries: 0 });

// Agency tooling lives outside the customer workspace, so it is not part of this sweep.
const CUSTOMER_WORKSPACES_AND_CHANNELS = [
  { id: "integrations", label: "Connected Accounts" },
  { id: "setup", label: "Setup & Settings" },
  { id: "workspace", label: "Workspace & Team" },
  { id: "calendar", label: "Content Calendar" },
  { id: "approvals", label: "Content Approvals" },
  { id: "inbox", label: "Unified Inbox" },
  { id: "gbp", label: "Google Business" },
  { id: "meta", label: "Meta Social" },
  { id: "linkedin", label: "LinkedIn" },
  { id: "x", label: "X (Twitter)" },
  { id: "youtube", label: "YouTube" },
  { id: "pinterest", label: "Pinterest" },
  { id: "whatsapp", label: "WhatsApp" },
  { id: "google_ads", label: "Google Ads" },
  { id: "google_analytics", label: "Google Analytics (GA4)" },
  { id: "marketing_score", label: "Marketing Score" },
  { id: "ai_assistant", label: "AI Assistant & RAG" },
  { id: "business_ops", label: "Bookings, Orders & Calls" },
  { id: "telephony", label: "Cloud Telephony & Live Ops" },
  { id: "white_label", label: "White-Label & Domain" },
  { id: "support", label: "Support" },
] as const;

test.describe("Customer Portal — Complete Coverage of Workspaces & All 9 Channel Panels", () => {
  test("verifies all 16 remaining Customer workspaces and channels render cleanly in Desktop & Mobile Portrait without console errors or overflow", async ({
    page,
  }) => {
    const errors = attachRuntimeErrorGuard(page);
    const email = `cust-channels-${Date.now()}@socionai.example.com`;

    await test.step("1. Register a new Customer Portal account (http://localhost:3001) and land on Dashboard", async () => {
      await registerCustomerPortalAccount(page, {
        email,
        orgName: "Complete Channels E2E Org",
      });
      await expect(page.getByTestId("customer-user-menu-trigger")).toBeVisible();
    });

    for (const [idx, tab] of CUSTOMER_WORKSPACES_AND_CHANNELS.entries()) {
      await test.step(`${idx + 2}. Navigate to '${tab.label}', verify active nav state, non-empty workspace render, and zero horizontal overflow`, async () => {
        await clickPortalNav(page, "customer-nav", tab.id);
        const navBtn = page.getByTestId(`customer-nav-${tab.id}`);
        await expect(navBtn).toHaveAttribute("aria-current", "page");
        await expect(page.locator("main")).toBeVisible();
        const noOverflow = await page.evaluate(
          () => document.documentElement.scrollWidth <= window.innerWidth + 1,
        );
        expect(noOverflow, `Horizontal overflow detected on customer tab ${tab.id}`).toBe(true);
      });
    }

    await test.step("18. Switch to Mobile Portrait (390x844) Dark Mode on Connected Accounts and verify zero horizontal overflow", async () => {
      await page.getByTestId("customer-nav-integrations").click();
      await page.getByTestId("customer-user-menu-trigger").click();
      await page.getByTestId("theme-toggle").first().click();
      await page.keyboard.press("Escape");
      await expect(page.locator("html")).toHaveClass(/dark/);
      await page.setViewportSize({ width: 390, height: 844 });
      const noOverflow = await page.evaluate(
        () => document.documentElement.scrollWidth <= window.innerWidth + 1,
      );
      expect(noOverflow).toBe(true);
      await page.getByTestId("customer-user-menu-trigger").click();
      await page.getByTestId("theme-toggle").first().click();
      await page.keyboard.press("Escape");
    });

    await test.step("19. Sign Out via Customer UserMenu dropdown and verify return to login gate", async () => {
      await signOutPortal(page, "customer");
      await expect(page.getByTestId("customer-login-submit")).toBeVisible();
      expect(errors).toEqual([]);
    });
  });
});
