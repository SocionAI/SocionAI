/**
 * E2E: Customer & Agency Portal — DAMCO Multi-Tenant Growth Center (http://localhost:3001)
 *
 * Full Coverage Across All Customer Modules:
 *  1. Brand Identity & ThemeToggle: primary light logo <-> dark knockout swap
 *  2. Account & Organization Registration (Tenant A)
 *  3. Workspace & Team Tab: Org summary, Create second AGENCY org, Org Switcher, Team creation, Member invitation
 *  4. Subscription & Billing Tab: Plan catalogue, Promo Coupon checkout, Active Subscription, Usage Ledger, Invoice, Billing Profile
 *  5. Businesses & Brand Tab: Create Business, Manage Business, Create Branch Location, Customer Brand Kit, Submit Internal Verification
 *  6. Subscription Cancellation: schedule cancel at period end
 *  7. Cross-Tenant Isolation Proof in Browser: Register Tenant B -> Tenant A business strictly invisible
 *  8. Sign Out & Session Clear with zero console/page errors
 */
import { expect, test } from "@playwright/test";
import {
  attachRuntimeErrorGuard,
  CUSTOMER_URL,
  ensurePublicPlanAndCoupon,
  registerCustomerPortalAccount,
  saveEvidenceScreenshot,
} from "./fixtures";

test.describe("Customer Portal — Complete Multi-Tenant E2E Journey", () => {
  test("1. Brand identity & knockout logo toggle on Customer auth gate", async ({ page }) => {
    const errors = attachRuntimeErrorGuard(page);

    await page.goto(CUSTOMER_URL);
    await page.waitForSelector('[data-testid="customer-tab-register"]', { timeout: 20_000 });

    const logo = page.getByTestId("damco-brand-logo");
    await expect(logo).toBeVisible();
    await expect(logo).toHaveAttribute("data-logo-variant", "light-primary");
    await expect(logo.locator("img")).toHaveAttribute("src", /logo\.png$/);

    const toggle = page.getByTestId("theme-toggle").first();
    await toggle.click();
    await expect(page.locator("html")).toHaveClass(/dark/);
    await expect(logo).toHaveAttribute("data-logo-variant", "dark-knockout");
    await expect(logo.locator("img")).toHaveAttribute("src", /damco-logo-white\.png$/);

    await saveEvidenceScreenshot(page, "07-customer-auth-dark.png");

    await toggle.click();
    await expect(page.locator("html")).not.toHaveClass(/dark/);

    expect(errors).toEqual([]);
  });

  test("2. End-to-End Tenant A Workspace, Billing, Businesses, Brand & Tenant B Isolation", async ({
    page,
    request,
  }) => {
    const errors = attachRuntimeErrorGuard(page);
    const stamp = Date.now();

    // Seed public commercial plan + promo coupon via Admin API so this spec runs standalone
    const { planCode, couponCode } = await ensurePublicPlanAndCoupon(request);

    // ── Step 1: Register Customer Tenant A ───────────────────────────────────
    const tenantAEmail = `cust-a-${stamp}@e2e.example.com`;
    const orgAName = `Alpha Coffee ${stamp}`;
    await registerCustomerPortalAccount(page, {
      email: tenantAEmail,
      fullName: "Aarav Mehta",
      orgName: orgAName,
      orgType: "STANDARD",
    });
    await expect(page.getByTestId("customer-user-email")).toContainText(tenantAEmail);
    await expect(page.getByTestId("customer-org-switcher")).toBeVisible();

    // ── Step 2: Workspace & Team Tab ─────────────────────────────────────────
    await page.click('[data-testid="customer-nav-workspace"]');
    await expect(page.getByTestId("active-org-summary")).toContainText("STANDARD");

    // Create Team
    const teamName = `Creative Squad ${stamp}`;
    await page.fill('[data-testid="team-name-input"]', teamName);
    await page.click('[data-testid="team-create-btn"]');
    await expect(page.getByTestId("org-teams-list")).toContainText(teamName, {
      timeout: 15_000,
    });

    // Invite Member with valid role (COLLABORATOR)
    const inviteeEmail = `collab-${stamp}@e2e.example.com`;
    await page.fill('[data-testid="invite-email-input"]', inviteeEmail);
    await page.selectOption('[data-testid="invite-role-select"]', "COLLABORATOR");
    await page.click('[data-testid="invite-submit-btn"]');
    await expect(page.getByTestId("last-invite-token")).toBeVisible({ timeout: 15_000 });

    // Create second Organization (AGENCY) and switch back to Alpha Coffee Org
    const secondOrgName = `Alpha Agency ${stamp}`;
    await page.fill('[data-testid="create-org-name"]', secondOrgName);
    await page.click('[data-testid="create-org-submit"]');
    await expect(page.getByTestId("workspace-feedback")).toContainText(secondOrgName, {
      timeout: 15_000,
    });

    const orgSwitcher = page.getByTestId("customer-org-switcher");
    await expect(orgSwitcher).toContainText(orgAName);
    await expect(orgSwitcher).toContainText(secondOrgName);

    // Switch active org back to Primary Tenant A (STANDARD)
    const primaryOption = orgSwitcher.locator("option", { hasText: orgAName }).first();
    const primaryOrgVal = await primaryOption.getAttribute("value");
    expect(primaryOrgVal).toBeTruthy();
    await orgSwitcher.selectOption(primaryOrgVal!);
    await expect(page.getByTestId("active-org-summary")).toContainText("STANDARD", {
      timeout: 15_000,
    });
    await saveEvidenceScreenshot(page, "08-customer-workspace-team.png");

    // ── Step 3: Subscription & Billing Tab ───────────────────────────────────
    await page.click('[data-testid="customer-nav-billing"]');
    await expect(page.getByTestId(`plan-card-${planCode}`)).toBeVisible({ timeout: 15_000 });

    await page.fill('[data-testid="checkout-coupon-input"]', couponCode);
    await page.click(`[data-testid="subscribe-plan-${planCode}"]`);

    await expect(page.getByTestId("billing-feedback")).toContainText("Subscribed cleanly", {
      timeout: 15_000,
    });
    await expect(page.getByTestId("current-subscription-card")).toContainText(planCode, {
      timeout: 15_000,
    });
    await expect(page.getByTestId("usage-summary-list")).toContainText("business.count", {
      timeout: 15_000,
    });
    await expect(page.getByTestId("invoices-list")).toContainText("INV-", { timeout: 15_000 });

    // Update Billing Profile
    await page.fill('[data-testid="billing-legal-name-input"]', "Alpha Holdings Inc.");
    await page.fill('[data-testid="billing-email-input"]', `billing-${stamp}@e2e.example.com`);
    await page.click('[data-testid="save-billing-profile-submit"]');
    await expect(page.getByTestId("billing-feedback")).toContainText("Billing profile saved", {
      timeout: 15_000,
    });
    await saveEvidenceScreenshot(page, "09-customer-billing-usage.png");

    // ── Step 4: Businesses, Branches, Customer Brand & Verification ──────────
    await page.click('[data-testid="customer-nav-businesses"]');
    const bizName = `Apex Roasters ${stamp}`;
    await page.fill('[data-testid="business-name-input"]', bizName);
    await page.click('[data-testid="business-create-submit"]');

    await expect(page.getByTestId("business-feedback")).toContainText(bizName, {
      timeout: 15_000,
    });
    await expect(page.getByTestId("customer-businesses-list")).toContainText(bizName);

    // Add primary branch
    await page.fill('[data-testid="branch-name-input"]', "SoHo Flagship");
    await page.click('[data-testid="branch-create-submit"]');
    await expect(page.getByTestId("business-locations-list")).toContainText("SoHo Flagship", {
      timeout: 15_000,
    });

    // Update Customer Brand Guidelines (strictly separate from DAMCO brand)
    await page.fill('[data-testid="brand-primary-color"]', "#0F4C81");
    await page.fill('[data-testid="brand-voice-input"]', "Artisan, warm, neighborhood specialty coffee");
    await page.click('[data-testid="brand-save-btn"]');
    await expect(page.locator("text=#0F4C81")).toBeVisible({ timeout: 15_000 });

    // Submit DAMCO Internal Business Verification
    await page.click('[data-testid="submit-verification-btn"]');
    await expect(page.getByTestId("submit-verification-btn")).toContainText("(1)", {
      timeout: 15_000,
    });
    await saveEvidenceScreenshot(page, "10-customer-business-brand.png");

    // ── Step 4b: Google Business Profile Connect & Discover Check ─────────
    await page.click('[data-testid="customer-nav-gbp"]');
    await expect(page.getByTestId("gbp-command-center")).toBeVisible({ timeout: 15_000 });
    await page.click('[data-testid="gbp-connect-btn"]');
    await expect(page.locator("text=DAMCO Flagship Storefront")).toBeVisible({ timeout: 15_000 });
    await saveEvidenceScreenshot(page, "10b-customer-google-business.png");

    // ── Step 4c: Meta Social (Facebook Pages & Instagram) Connect Check ───
    await page.click('[data-testid="customer-nav-meta"]');
    await expect(page.getByTestId("meta-social-panel")).toBeVisible({ timeout: 15_000 });
    await page.click('[data-testid="meta-connect-btn"]');
    await expect(page.getByText("DAMCO Growth Studio Flagship", { exact: true })).toBeVisible({
      timeout: 15_000,
    });
    await saveEvidenceScreenshot(page, "10c-customer-meta-social.png");

    // ── Step 4d: LinkedIn Professional & Organization Connect Check ────────
    await page.click('[data-testid="customer-nav-linkedin"]');
    await expect(page.getByTestId("linkedin-social-panel")).toBeVisible({ timeout: 15_000 });
    await page.click('[data-testid="linkedin-connect-btn"]');
    await expect(page.getByText("DAMCO Solutions Enterprise", { exact: true }).first()).toBeVisible(
      { timeout: 15_000 }
    );
    await saveEvidenceScreenshot(page, "10d-customer-linkedin.png");

    // ── Step 4e: X (Twitter) API v2 PKCE + BYOK Connect Check ───────────────
    await page.click('[data-testid="customer-nav-x"]');
    await expect(page.getByTestId("x-social-panel")).toBeVisible({ timeout: 15_000 });
    await page.click('[data-testid="x-byok-toggle"]');
    await page.fill('[data-testid="x-byok-client-id"]', `e2e_byok_x_cid_${stamp}`);
    await page.fill('[data-testid="x-byok-client-secret"]', `e2e_byok_x_csec_${stamp}`);
    await page.click('[data-testid="x-connect-btn"]');
    await expect(page.locator("text=DAMCO Official").first()).toBeVisible({ timeout: 15_000 });
    await saveEvidenceScreenshot(page, "10e-customer-x-twitter.png");

    // ── Step 5: Subscription Cancel Schedule Check ──────────────────────────
    await page.click('[data-testid="customer-nav-billing"]');
    await page.click('[data-testid="cancel-sub-btn"]');
    await expect(page.getByTestId("current-subscription-card")).toContainText("Yes", {
      timeout: 15_000,
    });

    // ── Step 6: Sign Out & Cross-Tenant Browser Isolation Check (Tenant B) ───
    await page.click('[data-testid="customer-logout-btn"]');
    await expect(page.getByTestId("customer-tab-register")).toBeVisible({ timeout: 10_000 });

    await registerCustomerPortalAccount(page, {
      email: `cust-b-${stamp}@e2e.example.com`,
      fullName: "Beta Owner",
      orgName: `Beta Bistro ${stamp}`,
      orgType: "STANDARD",
    });

    await page.click('[data-testid="customer-nav-businesses"]');
    const tenantBList = page.getByTestId("customer-businesses-list");
    await expect(tenantBList).toBeVisible({ timeout: 15_000 });
    await expect(tenantBList).not.toContainText(bizName);
    await saveEvidenceScreenshot(page, "11-customer-tenant-isolation.png");

    await page.click('[data-testid="customer-logout-btn"]');
    await expect(page.getByTestId("customer-tab-login")).toBeVisible({ timeout: 10_000 });

    expect(errors).toEqual([]);
  });
});
