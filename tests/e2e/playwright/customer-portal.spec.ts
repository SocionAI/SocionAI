/**
 * E2E: Customer & Agency Portal — SocionAI Multi-Tenant Growth Center (http://localhost:3001)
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
import {
  expect,
  test,
  attachRuntimeErrorGuard,
  CUSTOMER_URL,
  ensurePublicPlanAndCoupon,
  openCustomerAuthGate,
  registerCustomerPortalAccount,
  saveEvidenceScreenshot,
  sensitivePortalOptions,
  clickPortalNav,
  completeEmailOtpChallengeIfPrompted,
} from "./fixtures";
import { completePortalCaptcha } from "./portal-captcha";

test.use(sensitivePortalOptions);
test.describe.configure({ retries: 0 });

test.describe("Customer Portal — Complete Multi-Tenant E2E Journey", () => {
  test("1. Brand identity & knockout logo toggle on Customer auth gate", async ({ page }) => {
    const errors = attachRuntimeErrorGuard(page);

    await page.goto(CUSTOMER_URL);
    await openCustomerAuthGate(page);
    await page.waitForSelector('[data-testid="customer-tab-register"]', { timeout: 45_000 });
    await expect(page.getByTestId("environment-banner")).toBeVisible();

    const logo = page.getByTestId("socion-brand-logo");
    await expect(logo).toBeVisible();
    await expect(logo).toHaveAttribute("data-logo-variant", "light-primary");
    await expect(logo).toContainText("SocionAI");

    const toggle = page.getByTestId("theme-toggle").first();
    await toggle.click();
    await expect(page.locator("html")).toHaveClass(/dark/);
    await expect(logo).toHaveAttribute("data-logo-variant", "dark-knockout");
    await expect(logo).toContainText("SocionAI");

    await saveEvidenceScreenshot(page, "07-customer-auth-dark.png");

    await toggle.click();
    await expect(page.locator("html")).not.toHaveClass(/dark/);

    expect(errors).toEqual([]);
  });

  test("2. End-to-End Tenant A Workspace, Billing, Businesses, Brand & Tenant B Isolation", async ({
    page,
    request,
  }) => {
    test.setTimeout(150_000);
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
    await expect(page.getByTestId("customer-user-menu-trigger")).toHaveAttribute(
      "aria-label",
      `Account menu for ${tenantAEmail}`,
    );
    await expect(page.getByTestId("customer-org-switcher")).toHaveCount(0);
    await expect(page.getByTestId("environment-banner")).toBeVisible();

    // ── Step 1b: Customer Growth Dashboard & Centralized Connected Accounts Hub ──
    await expect(page.getByTestId("customer-dashboard-panel")).toBeVisible({ timeout: 15_000 });
    await expect(page.getByTestId("dash-kpi-connected")).toBeVisible({ timeout: 15_000 });
    await saveEvidenceScreenshot(page, "07b-customer-growth-dashboard.png");

    await clickPortalNav(page, "customer-nav", "integrations");
    await expect(page.getByTestId("connected-accounts-hub-panel")).toBeVisible({ timeout: 15_000 });
    await expect(page.getByTestId("hub-provider-facebook")).toBeVisible({ timeout: 15_000 });
    await saveEvidenceScreenshot(page, "07c-customer-connected-accounts-hub.png");

    // ── Step 2: Workspace & Team Tab ─────────────────────────────────────────
    await clickPortalNav(page, "customer-nav", "workspace");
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

    // Inspect the second organization context: agency operations live in the Partner
    // Portal, so the customer shell must not expose an agency workspace for any
    // organization (experience separation rule).
    const agencyOption = orgSwitcher.locator("option", { hasText: secondOrgName }).first();
    const agencyOrgVal = await agencyOption.getAttribute("value");
    expect(agencyOrgVal).toBeTruthy();
    await orgSwitcher.selectOption(agencyOrgVal!);
    await clickPortalNav(page, "customer-nav", "workspace");
    await expect(page.getByTestId("active-org-summary")).toContainText(agencyOrgVal!, {
      timeout: 15_000,
    });
    await expect(page.locator('[data-testid="customer-nav-agency"]')).toHaveCount(0);
    await expect(page.getByTestId("agency-dashboard-panel")).toHaveCount(0);
    await saveEvidenceScreenshot(page, "08b-customer-agency-org-separation.png");

    // Switch active org back to Primary Tenant A (STANDARD)
    await clickPortalNav(page, "customer-nav", "workspace");
    const primaryOption = orgSwitcher.locator("option", { hasText: orgAName }).first();
    const primaryOrgVal = await primaryOption.getAttribute("value");
    expect(primaryOrgVal).toBeTruthy();
    await orgSwitcher.selectOption(primaryOrgVal!);
    await expect(page.getByTestId("active-org-summary")).toContainText("STANDARD", {
      timeout: 15_000,
    });
    await saveEvidenceScreenshot(page, "08-customer-workspace-team.png");

    // ── Step 3: Subscription & Billing Tab ───────────────────────────────────
    await clickPortalNav(page, "customer-nav", "billing");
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
    await clickPortalNav(page, "customer-nav", "businesses");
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

    // Update Customer Brand Guidelines (strictly separate from SocionAI brand)
    await page.fill('[data-testid="brand-primary-color"]', "#0F4C81");
    await page.fill('[data-testid="brand-voice-input"]', "Artisan, warm, neighborhood specialty coffee");
    await page.click('[data-testid="brand-save-btn"]');
    await expect(page.locator("text=#0F4C81")).toBeVisible({ timeout: 15_000 });

    // Submit SocionAI Internal Business Verification
    await page.click('[data-testid="submit-verification-btn"]');
    await expect(page.getByTestId("submit-verification-btn")).toContainText("(1)", {
      timeout: 15_000,
    });
    await saveEvidenceScreenshot(page, "10-customer-business-brand.png");

    // ── Step 4b: Google Business Profile Connect & Discover Check ─────────
    await clickPortalNav(page, "customer-nav", "gbp");
    await expect(page.getByTestId("gbp-command-center")).toBeVisible({ timeout: 15_000 });
    await page.click('[data-testid="gbp-connect-btn"]');
    await expect(page.locator("text=SocionAI Flagship Storefront")).toBeVisible({ timeout: 15_000 });
    await saveEvidenceScreenshot(page, "10b-customer-google-business.png");

    // ── Step 4c: Meta Social (Facebook Pages & Instagram) Connect Check ───
    await clickPortalNav(page, "customer-nav", "meta");
    await expect(page.getByTestId("meta-social-panel")).toBeVisible({ timeout: 15_000 });
    await page.click('[data-testid="meta-connect-btn"]');
    await expect(page.getByText("SocionAI Growth Studio Flagship", { exact: true })).toBeVisible({
      timeout: 15_000,
    });
    await saveEvidenceScreenshot(page, "10c-customer-meta-social.png");

    // ── Step 4d: LinkedIn Professional & Organization Connect Check ────────
    await clickPortalNav(page, "customer-nav", "linkedin");
    await expect(page.getByTestId("linkedin-social-panel")).toBeVisible({ timeout: 15_000 });
    await page.click('[data-testid="linkedin-connect-btn"]');
    await expect(page.getByText("SocionAI Solutions Enterprise", { exact: true }).first()).toBeVisible(
      { timeout: 15_000 }
    );
    await saveEvidenceScreenshot(page, "10d-customer-linkedin.png");

    // ── Step 4e: X (Twitter) API v2 PKCE + BYOK Connect Check ───────────────
    await clickPortalNav(page, "customer-nav", "x");
    await expect(page.getByTestId("x-social-panel")).toBeVisible({ timeout: 15_000 });
    await page.click('[data-testid="x-byok-toggle"]');
    await page.fill('[data-testid="x-byok-client-id"]', `e2e_byok_x_cid_${stamp}`);
    await page.fill('[data-testid="x-byok-client-secret"]', `e2e_byok_x_csec_${stamp}`);
    await page.click('[data-testid="x-connect-btn"]');
    await expect(page.locator("text=SocionAI Official").first()).toBeVisible({ timeout: 15_000 });
    await saveEvidenceScreenshot(page, "10e-customer-x-twitter.png");

    // ── Step 4f: YouTube Data API v3 & Analytics Studio Check ───────────────
    await clickPortalNav(page, "customer-nav", "youtube");
    await expect(page.getByTestId("youtube-panel")).toBeVisible({ timeout: 15_000 });
    await page.click('[data-testid="youtube-connect-btn"]');
    await expect(page.locator("text=SocionAI Growth Studio").first()).toBeVisible({ timeout: 15_000 });
    await page.click('[data-testid="youtube-create-video-btn"]');
    await expect(page.locator("text=SocionAI Marketing Automation Launch").first()).toBeVisible({
      timeout: 15_000,
    });
    await saveEvidenceScreenshot(page, "10f-customer-youtube.png");

    // ── Step 4f2: Pinterest API v5 Studio Check ─────────────────────────────
    await clickPortalNav(page, "customer-nav", "pinterest");
    await expect(page.getByTestId("pinterest-panel")).toBeVisible({ timeout: 15_000 });
    await page.click('[data-testid="pinterest-connect-btn"]');
    await expect(page.locator("text=@socionai_studio_").first()).toBeVisible({ timeout: 15_000 });
    await page.click('[data-testid="pinterest-create-board-btn"]');
    await expect(page.locator("text=Seasonal Brand Lookbook").first()).toBeVisible({
      timeout: 15_000,
    });
    await page.click('[data-testid="pinterest-create-pin-btn"]');
    await expect(page.locator("text=SocionAI Visual Brand Guide").first()).toBeVisible({
      timeout: 15_000,
    });
    await saveEvidenceScreenshot(page, "10f2-customer-pinterest.png");

    // ── Step 4f3: WhatsApp Business Platform Cloud API Check ──────────────
    await clickPortalNav(page, "customer-nav", "whatsapp");
    await expect(page.getByTestId("whatsapp-panel")).toBeVisible({ timeout: 15_000 });
    await page.click('[data-testid="whatsapp-connect-btn"]');
    await expect(page.locator("text=SocionAI Customer Support").first()).toBeVisible({ timeout: 15_000 });
    await page.click('[data-testid="whatsapp-wallet-topup-btn"]');
    await expect(page.getByTestId("whatsapp-wallet-balance")).toContainText("$25.00", {
      timeout: 15_000,
    });
    await page.click('[data-testid="whatsapp-sync-templates-btn"]');
    await expect(page.locator("span").filter({ hasText: "order_status_update" }).first()).toBeVisible({
      timeout: 15_000,
    });
    await page.click('[data-testid="whatsapp-contact-upsert-btn"]');
    await expect(page.locator("span").filter({ hasText: "+15550104422" }).first()).toBeVisible({
      timeout: 15_000,
    });
    await page.click('[data-testid="whatsapp-send-template-btn"]');
    await expect(page.getByTestId("whatsapp-window-badge").first()).toBeVisible({
      timeout: 15_000,
    });
    await page.click('[data-testid="whatsapp-analytics-query-btn"]');
    await expect(page.getByTestId("whatsapp-analytics-summary")).toBeVisible({ timeout: 15_000 });
    await saveEvidenceScreenshot(page, "10f3-customer-whatsapp.png");

    // ── Step 4f4: Google Ads API v26 Studio & Spend Safeguards Check ───────
    await clickPortalNav(page, "customer-nav", "google_ads");
    await expect(page.getByTestId("google-ads-panel")).toBeVisible({ timeout: 15_000 });
    await page.click('[data-testid="google-ads-connect-btn"]');
    await expect(page.locator("text=SocionAI North America Search").first()).toBeVisible({
      timeout: 15_000,
    });
    await page.click('[data-testid="google-ads-map-btn"]');
    await page.click('[data-testid="google-ads-create-campaign-btn"]');
    await expect(page.locator("text=Q4 Enterprise Search Growth").first()).toBeVisible({
      timeout: 15_000,
    });
    await page.click('[data-testid="google-ads-open-activate-modal-btn"]');
    await expect(page.getByTestId("google-ads-spend-confirm-modal")).toBeVisible({
      timeout: 10_000,
    });
    await page.check('[data-testid="google-ads-spend-ack-checkbox"]');
    await page.click('[data-testid="google-ads-confirm-activate-btn"]');
    await expect(page.locator("text=approved & activated").first()).toBeVisible({
      timeout: 15_000,
    });
    await page.click('[data-testid="google-ads-create-adgroup-rsa-btn"]');
    await expect(page.locator("text=PENDING_REVIEW").first()).toBeVisible({ timeout: 15_000 });
    await page.click('[data-testid="google-ads-add-keyword-btn"]');
    await expect(page.locator("text=enterprise marketing automation").first()).toBeVisible({
      timeout: 15_000,
    });
    await page.click('[data-testid="google-ads-sync-conversions-btn"]');
    await expect(page.locator("text=Website Lead Form Submit").first()).toBeVisible({
      timeout: 15_000,
    });
    await page.click('[data-testid="google-ads-run-report-btn"]');
    await expect(page.getByTestId("google-ads-report-summary")).toBeVisible({ timeout: 15_000 });
    await saveEvidenceScreenshot(page, "10f4-customer-google-ads.png");

    // ── Step 4f5: Google Analytics 4 (GA4) Data & Admin Studio Check ────────
    await clickPortalNav(page, "customer-nav", "google_analytics");
    await expect(page.getByTestId("google-analytics-panel")).toBeVisible({ timeout: 15_000 });
    await page.click('[data-testid="ga4-connect-btn"]');
    await expect(page.locator("span", { hasText: "SocionAI Global Storefront" }).first()).toBeVisible({
      timeout: 15_000,
    });
    await page.click('[data-testid="ga4-map-btn"]');
    await page.click('[data-testid="ga4-run-standard-btn"]');
    await expect(page.getByTestId("ga4-report-results")).toBeVisible({ timeout: 15_000 });
    await page.click('[data-testid="ga4-run-realtime-btn"]');
    await expect(page.getByTestId("ga4-realtime-panel")).toBeVisible({ timeout: 15_000 });
    await page.click('[data-testid="ga4-ads-attribution-btn"]');
    await expect(page.getByTestId("ga4-google-ads-attribution")).toBeVisible({ timeout: 15_000 });
    await saveEvidenceScreenshot(page, "10f5-customer-google-analytics.png");

    // ── Step 4f6: AI Content Generation & Creative Studio Check ────────────
    await clickPortalNav(page, "customer-nav", "ai_studio");
    await expect(page.getByTestId("ai-creative-studio-panel")).toBeVisible({ timeout: 15_000 });
    await expect(page.getByTestId("ai-brand-context-preview")).toContainText(bizName, {
      timeout: 15_000,
    });
    await page.click('[data-testid="ai-generate-social-btn"]');
    await expect(page.getByTestId("ai-generated-card-instagram")).toBeVisible({ timeout: 20_000 });
    await expect(page.getByTestId("ai-generated-card-instagram")).toContainText("DRAFT");

    await page.click('[data-testid="ai-studio-subtab-video"]');
    await page.click('[data-testid="ai-request-video-render-btn"]');
    await expect(page.getByTestId("ai-video-capability-notice")).toContainText(
      "AI_VIDEO_CAPABILITY_UNAVAILABLE",
      { timeout: 15_000 }
    );

    await page.click('[data-testid="ai-studio-subtab-image"]');
    await page.click('[data-testid="ai-enhance-image-prompt-btn"]');
    await expect(page.getByTestId("ai-studio-feedback")).toContainText("Enhanced visual prompt", {
      timeout: 15_000,
    });
    await page.click('[data-testid="ai-generate-image-btn"]');
    await expect(page.getByTestId("ai-media-gallery-card")).toContainText("SQUARE_SOCIAL", {
      timeout: 20_000,
    });

    await page.click('[data-testid="ai-studio-subtab-usage"]');
    await expect(page.getByTestId("ai-usage-total-tokens")).toBeVisible({ timeout: 15_000 });
    await saveEvidenceScreenshot(page, "10f6-customer-ai-creative-studio.png");

    // ── Step 4g: Unified Cross-Platform Content Calendar Check ──────────────
    await clickPortalNav(page, "customer-nav", "calendar");
    await expect(page.getByTestId("unified-calendar-panel")).toBeVisible({ timeout: 15_000 });
    await expect(page.locator("text=SocionAI Marketing Automation Launch").first()).toBeVisible({
      timeout: 15_000,
    });
    await saveEvidenceScreenshot(page, "10g-customer-unified-calendar.png");

    // ── Step 4g2: Prompt 28 Publishing Composer, Queue, History & Notifications ──
    await page.click('[data-testid="open-publishing-composer"]');
    await expect(page.getByTestId("publishing-composer-modal")).toBeVisible({ timeout: 15_000 });
    await page.fill('[data-testid="composer-title-input"]', "Playwright Omnichannel Harvest");
    await page.fill(
      '[data-testid="composer-body-input"]',
      "Fresh seasonal roast update scheduled in Asia/Kolkata."
    );
    await page.selectOption('[data-testid="composer-timezone-select"]', "Asia/Kolkata");
    const firstDestCheckbox = page
      .locator(
        '[data-testid="dest-checkbox-google_business_profile"], [data-testid="dest-checkbox-facebook"], [data-testid="dest-checkbox-linkedin"]'
      )
      .first();
    await expect(firstDestCheckbox).toBeVisible({ timeout: 15_000 });
    await firstDestCheckbox.check();
    await page.click('[data-testid="composer-validate-btn"]');
    await expect(page.getByTestId("preflight-validation-panel")).toContainText(
      "Pre-Flight Validation Passed",
      { timeout: 15_000 }
    );
    await page.click('[data-testid="composer-draft-btn"]');
    await expect(page.getByTestId("publishing-composer-modal")).toBeHidden({ timeout: 15_000 });

    await page.click('[data-testid="cal-view-agenda"]');
    await expect(page.locator("text=Playwright Omnichannel Harvest").first()).toBeVisible({
      timeout: 15_000,
    });
    const inspectBtn = page.locator('[data-testid^="inspect-schedule-"]').first();
    await inspectBtn.click();
    await expect(page.getByTestId("publishing-event-drawer")).toBeVisible({ timeout: 15_000 });
    await page.click('[data-testid="cancel-schedule-btn"]');
    await expect(page.getByTestId("socion-confirm-dialog")).toBeVisible({ timeout: 10_000 });
    await page.click('[data-testid="confirm-dialog-confirm"]');
    await expect(page.getByTestId("publishing-event-drawer")).toContainText("CANCELLED", {
      timeout: 15_000,
    });
    await page.click('[data-testid="close-event-drawer"]');

    await page.click('[data-testid="section-tab-queue"]');
    await expect(page.getByTestId("publishing-queue-view")).toBeVisible({ timeout: 15_000 });
    await page.click('[data-testid="section-tab-history"]');
    await expect(page.getByTestId("publishing-history-view")).toBeVisible({ timeout: 15_000 });
    await page.click('[data-testid="section-tab-calendar"]');
    await page.click('[data-testid="publishing-toggle-notifications"]');
    await saveEvidenceScreenshot(page, "10g2-customer-publishing-scheduler.png");

    // ── Step 4b: Content Approval Workflows & Team Collaboration (Prompt 29) ──
    await clickPortalNav(page, "customer-nav", "approvals");
    await expect(page.getByTestId("approvals-panel")).toBeVisible({ timeout: 15_000 });
    await page.click('[data-testid="approvals-subtab-workflows"]');
    await expect(page.getByTestId("workflow-builder-view")).toBeVisible({ timeout: 15_000 });
    await page.click('[data-testid="instantiate-tpl-quick_single_approver"]');
    await expect(page.getByTestId("workflow-builder-view")).toContainText(
      'Created workflow "Quick Single Approver" from template.',
      { timeout: 15_000 }
    );
    await page.click('[data-testid="approvals-subtab-delegations"]');
    await expect(page.getByTestId("delegations-view")).toBeVisible({ timeout: 15_000 });
    await page.click('[data-testid="approvals-subtab-tasks"]');
    await page.click('[data-testid="task-category-pending_my_approval"]');
    await saveEvidenceScreenshot(page, "10h-customer-approvals-workflows.png");

    // ── Step 4c: Unified Social Inbox & Engagement Management (Prompt 30) ───
    await clickPortalNav(page, "customer-nav", "inbox");
    await expect(page.getByTestId("unified-inbox-panel")).toBeVisible({ timeout: 15_000 });
    await page.click('[data-testid="inbox-sync-btn"]');
    await expect(page.getByTestId("inbox-banner-info")).toBeVisible({ timeout: 15_000 });
    await page.click('[data-testid="inbox-subview-capabilities"]');
    await expect(page.getByTestId("inbox-capabilities-view")).toContainText("Pinterest", {
      timeout: 15_000,
    });
    await page.click('[data-testid="inbox-subview-reputation"]');
    await expect(page.getByTestId("inbox-reputation-view")).toBeVisible({ timeout: 15_000 });
    await page.click('[data-testid="inbox-subview-inbox"]');
    await saveEvidenceScreenshot(page, "10i-customer-unified-inbox.png");

    // ── Step 4d: Tenant Support & Diagnostic Tickets (Prompt 31) ─────────────
    await clickPortalNav(page, "customer-nav", "support");
    await expect(page.getByTestId("customer-support-panel")).toBeVisible({ timeout: 15_000 });
    const supportSubject = `Playwright Diagnostic Case ${stamp}`;
    await page.fill(
      '[data-testid="customer-support-panel"] input[type="text"]',
      supportSubject
    );
    await page.fill(
      '[data-testid="customer-support-panel"] textarea',
      "Automated E2E verification of multi-tenant support diagnostics isolation."
    );
    await page.click('[data-testid="customer-support-panel"] button[type="submit"]');
    await expect(page.getByTestId("customer-support-panel")).toContainText(supportSubject, {
      timeout: 15_000,
    });
    await saveEvidenceScreenshot(page, "10j-customer-support-tickets.png");

    // ── Step 4e: Email Verification OTP via Local Capture (:8025) & Campaigns (Prompt 32) ─
    await expect(page.getByTestId("email-verification-banner")).toBeVisible({ timeout: 10_000 });
    await page.click('[data-testid="send-verification-otp-btn"]');
    await expect(page.getByTestId("verify-otp-sent-msg")).toBeVisible({ timeout: 10_000 });

    const mailInboxUrl = process.env.E2E_MAILPIT_URL ?? "http://localhost:8025";
    const mailResp = await request.get(`${mailInboxUrl}/api/v1/messages`);
    expect(mailResp.ok()).toBe(true);
    const mailPayload = (await mailResp.json()) as {
      messages?: Array<{
        ID?: string;
        Subject?: string;
        To?: Array<{ Address?: string }>;
        Text?: string;
        Snippet?: string;
      }>;
    };
    const verifyMsg = (mailPayload.messages ?? []).find(
      (m) =>
        (m.To ?? []).some((t) => t.Address?.toLowerCase() === tenantAEmail.toLowerCase()) &&
        (m.Subject ?? "").toLowerCase().includes("verify your email")
    );
    expect(verifyMsg).toBeTruthy();
    const msgDetailResp = await request.get(`${mailInboxUrl}/api/v1/message/${verifyMsg!.ID}`);
    const detailBody = msgDetailResp.ok()
      ? ((await msgDetailResp.json()) as { Text?: string }).Text ?? ""
      : verifyMsg!.Text ?? verifyMsg!.Snippet ?? "";
    const otpMatch = detailBody.match(/\b(\d{6})\b/);
    expect(otpMatch).toBeTruthy();

    await page.fill('[data-testid="verify-otp-code-input"]', otpMatch![1]);
    await page.click('[data-testid="verify-otp-confirm-btn"]');
    await page.getByTestId("customer-user-menu-trigger").click();
    await expect(page.getByTestId("email-verified-badge")).toBeVisible({ timeout: 15_000 });
    await page.keyboard.press("Escape");

    await clickPortalNav(page, "customer-nav", "campaigns");
    await expect(page.getByTestId("campaigns-workspace-panel")).toBeVisible({ timeout: 15_000 });

    await page.click('[data-testid="launch-campaign-wizard-btn"]');
    const campName = `Playwright Omnichannel ${stamp}`;
    await page.fill('[data-testid="wizard-campaign-name"]', campName);
    await page.click('[data-testid="wizard-step-tab-6"]');
    await page.click('[data-testid="wizard-submit-draft-btn"]');
    await expect(page.getByTestId("campaign-detail-view")).toContainText(campName, {
      timeout: 25_000,
    });

    await page.click('[data-testid="campaign-action-plan"]');
    await expect(page.getByTestId("campaign-detail-view")).toContainText("PLANNED", {
      timeout: 10_000,
    });
    await page.click('[data-testid="campaign-action-approve"]');
    await expect(page.getByTestId("campaign-detail-view")).toContainText("APPROVED", {
      timeout: 10_000,
    });
    await page.click('[data-testid="campaign-action-activate"]');
    await expect(page.getByTestId("campaign-detail-view")).toContainText("ACTIVE", {
      timeout: 10_000,
    });

    await page.click('[data-testid="campaign-detail-tab-analytics"]');
    await page.click('[data-testid="sync-campaign-metrics-btn"]');
    await expect(page.getByTestId("campaign-detail-view")).toContainText("linkedin", {
      timeout: 10_000,
    });
    await saveEvidenceScreenshot(page, "10k-customer-campaign-detail.png");

    await page.click('[data-testid="campaign-detail-tab-audience_utm"]');
    await page.fill('input[placeholder*="Link label"]', "Playwright Bio Link");
    await page.getByRole("button", { name: "Generate Tracked UTM Link" }).click();
    await expect(page.getByTestId("campaign-detail-view")).toContainText("utm_source", {
      timeout: 10_000,
    });

    await page.click('[data-testid="campaign-detail-tab-budget"]');
    await page.fill('input[aria-label="Planned Budget Dollars"]', "1000");
    await page.fill('input[aria-label="Actual Spend Dollars"]', "850");
    await page.click('[data-testid="save-campaign-budget-btn"]');
    await expect(page.getByTestId("campaign-detail-view")).toContainText(
      "Threshold Alert Dispatched",
      { timeout: 10_000 }
    );

    await page.click('[data-testid="campaign-action-clone"]');
    await expect(page.getByTestId("campaign-detail-view")).toContainText("Cloned campaign as draft", {
      timeout: 10_000,
    });

    await page.click('[data-testid="campaign-detail-back"]');
    await expect(page.getByTestId("campaigns-data-table")).toContainText(campName, {
      timeout: 15_000,
    });
    await saveEvidenceScreenshot(page, "10l-customer-campaigns-list.png");

    await page.click('[data-testid="campaigns-subtab-calendar"]');
    await expect(page.getByTestId("campaigns-workspace-panel")).toBeVisible({ timeout: 10_000 });

    await page.click('[data-testid="campaigns-subtab-audiences"]');
    const segName = `PW VIP Segment ${stamp}`;
    await page.fill('[data-testid="audience-segment-name-input"]', segName);
    await page.click('[data-testid="create-audience-segment-btn"]');
    await expect(page.getByTestId("campaigns-workspace-panel")).toContainText(segName, {
      timeout: 10_000,
    });

    await page.click('[data-testid="campaigns-subtab-reports"]');
    await saveEvidenceScreenshot(page, "10m-customer-campaigns-reports.png");

    // Responsive: phone footer holds every section; desktop returns the same nav under the header.
    await page.setViewportSize({ width: 390, height: 844 });
    const mobileNav = page.getByTestId("app-shell-nav");
    await expect(mobileNav).toBeVisible();
    await expect(page.getByTestId("customer-nav-mobile-dashboard")).toBeVisible();
    await expect(page.getByTestId("customer-nav-more")).toBeVisible();
    await page.getByTestId("customer-nav-more").click();
    const collapsedMoreGroups = page.locator('[data-testid^="customer-nav-more-group-"][aria-expanded="false"]');
    while ((await collapsedMoreGroups.count()) > 0 && !(await page.getByTestId("customer-nav-more-item-support").isVisible())) {
      await collapsedMoreGroups.first().click();
    }
    await expect(page.getByTestId("customer-nav-more-item-support")).toBeVisible();
    await page.getByTestId("customer-nav-more-close").click();
    const mobilePosition = await mobileNav.evaluate((el) => getComputedStyle(el).position);
    expect(mobilePosition).toBe("fixed");
    await page.setViewportSize({ width: 1280, height: 800 });
    const desktopPosition = await mobileNav.evaluate((el) => getComputedStyle(el).position);
    expect(desktopPosition).toBe("static");

    // ── Step 5: Subscription Cancel Schedule Check ──────────────────────────
    await clickPortalNav(page, "customer-nav", "billing");
    await page.click('[data-testid="cancel-sub-btn"]');
    await page.click('[data-testid="confirm-dialog-confirm"]');
    await expect(page.getByTestId("current-subscription-card")).toContainText("Yes", {
      timeout: 15_000,
    });

    // ── Step 6: Sign Out & Cross-Tenant Browser Isolation Check (Tenant B) ───
    await page.click('[data-testid="customer-user-menu-trigger"]');
    await page.click('[data-testid="customer-logout-btn"]');
    await openCustomerAuthGate(page);
    await expect(page.getByTestId("customer-tab-register")).toBeVisible({ timeout: 10_000 });

    await registerCustomerPortalAccount(page, {
      email: `cust-b-${stamp}@e2e.example.com`,
      fullName: "Beta Owner",
      orgName: `Beta Bistro ${stamp}`,
      orgType: "STANDARD",
    });

    await clickPortalNav(page, "customer-nav", "businesses");
    const tenantBList = page.getByTestId("customer-businesses-list");
    await expect(tenantBList).toBeVisible({ timeout: 15_000 });
    await expect(tenantBList).not.toContainText(bizName);

    await clickPortalNav(page, "customer-nav", "support");
    await expect(page.getByTestId("customer-support-panel")).toBeVisible({ timeout: 15_000 });
    await expect(page.getByTestId("customer-support-panel")).not.toContainText(supportSubject);

    await clickPortalNav(page, "customer-nav", "campaigns");
    await expect(page.getByTestId("campaigns-workspace-panel")).toBeVisible({ timeout: 15_000 });
    await expect(page.getByTestId("campaigns-workspace-panel")).not.toContainText(campName);
    await saveEvidenceScreenshot(page, "11-customer-tenant-isolation.png");

    await page.click('[data-testid="customer-user-menu-trigger"]');
    await page.click('[data-testid="customer-logout-btn"]');
    await openCustomerAuthGate(page);
    await expect(page.getByTestId("customer-tab-login")).toBeVisible({ timeout: 10_000 });

    // ── Step 7: Forgot Password OTP Reset End-to-End via Live Mail Inbox ───
    await page.click('[data-testid="customer-tab-reset"]');
    await page.fill('[data-testid="customer-reset-email"]', tenantAEmail);
    await completePortalCaptcha(page);
    await page.click('[data-testid="customer-reset-submit"]');

    let resetOtpCode = "";
    await expect
      .poll(
        async () => {
          const r = await request.get(`${mailInboxUrl}/api/v1/messages`);
          if (!r.ok()) return "";
          const payload = (await r.json()) as {
            messages?: Array<{
              ID: string;
              Subject?: string;
              To?: Array<{ Address?: string }>;
              Text?: string;
              Snippet?: string;
            }>;
          };
          const found = (payload.messages ?? []).find(
            (m) =>
              (m.To ?? []).some((t) => t.Address?.toLowerCase() === tenantAEmail.toLowerCase()) &&
              (m.Subject ?? "").toLowerCase().includes("reset")
          );
          if (!found) return "";
          const detailResp = await request.get(`${mailInboxUrl}/api/v1/message/${found.ID}`);
          const textBody = detailResp.ok()
            ? ((await detailResp.json()) as { Text?: string }).Text ?? ""
            : found.Text ?? found.Snippet ?? "";
          const m = textBody.match(/\b(\d{6})\b/);
          if (m) {
            resetOtpCode = m[1];
            return resetOtpCode;
          }
          return "";
        },
        { timeout: 15_000, intervals: [500, 1000] }
      )
      .toMatch(/^\d{6}$/);

    const newResetPass = `SocionReset!${stamp}`;
    await page.fill('[data-testid="password-reset-otp-input"]', resetOtpCode);
    await page.fill('[data-testid="password-reset-new-password"]', newResetPass);
    await completePortalCaptcha(page);
    await page.click('[data-testid="customer-reset-submit"]');
    await expect(page.getByTestId("customer-modal-identifier")).toBeVisible({ timeout: 15_000 });

    await page.fill('[data-testid="customer-modal-identifier"]', tenantAEmail);
    await page.fill('[data-testid="customer-modal-password"]', newResetPass);
    await completePortalCaptcha(page);
    await page.click('[data-testid="customer-modal-submit"]');
    await completeEmailOtpChallengeIfPrompted(page, tenantAEmail, "customer");
    await expect(page.getByTestId("customer-user-menu-trigger")).toBeVisible({ timeout: 15_000 });
    await saveEvidenceScreenshot(page, "12-customer-password-reset-login.png");
    await page.click('[data-testid="customer-user-menu-trigger"]');
    await page.click('[data-testid="customer-logout-btn"]');
    await openCustomerAuthGate(page);
    await expect(page.getByTestId("customer-tab-login")).toBeVisible({ timeout: 10_000 });

    expect(errors).toEqual([]);
  });
});
