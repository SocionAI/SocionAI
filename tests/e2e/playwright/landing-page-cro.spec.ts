import { CUSTOMER_URL, clickPortalNav, expect, sensitivePortalOptions, test } from "./fixtures";
import { loginSeed } from "./automation-browser-helpers";

test.use(sensitivePortalOptions);
test.describe.configure({ retries: 0 });
test.setTimeout(180_000);

test("Landing Page CRO UI, Automation Preset creation, and Portrait/Landscape responsiveness", async ({
  page,
  realApi,
}) => {
  await loginSeed(page, realApi, "customer");

  // Inspect existing workspace business state without fabricating subscriptions or fake businesses.
  const workspaceState = await page.evaluate(async () => {
    const apiBase = "http://localhost:8000";
    const meRes = await fetch(`${apiBase}/api/v1/auth/me`, { credentials: "include" });
    if (!meRes.ok) throw new Error(`auth/me failed: ${meRes.status}`);
    const meJson = (await meRes.json()) as {
      data: { default_organization_id?: string | null; organizations?: Array<{ organization_id: string }> };
    };
    const orgId = meJson.data.default_organization_id ?? meJson.data.organizations?.[0]?.organization_id;
    if (!orgId) throw new Error("No organization_id available for CRO test");
    const listRes = await fetch(`${apiBase}/api/v1/businesses`, {
      credentials: "include",
      headers: { "X-Organization-ID": orgId },
    });
    if (!listRes.ok) throw new Error(`list businesses failed: ${listRes.status}`);
    const listJson = (await listRes.json()) as { data?: Array<{ id: string }> };
    return { orgId, hasBusiness: (listJson.data ?? []).length > 0 };
  });

  let createdWorkflowId: string | null = null;
  let createdWorkflowRevision = 1;
  try {
    // 1. Verify SEO -> Landing Page CRO view & Portrait/Landscape responsiveness
    await clickPortalNav(page, "customer-nav", "seo");
    await expect(page.getByTestId("seo-workspace-panel")).toBeVisible({ timeout: 30_000 });
    await realApi.idle();
    await page.getByTestId("seo-tab-landing_page_cro").click();
    await expect(page.getByTestId("landing-page-cro-view")).toBeVisible({ timeout: 20_000 });
    await expect(page.locator("#cro-landing-url")).toBeVisible();
    await expect(page.getByTestId("run-landing-page-cro-btn")).toBeVisible();

    await page.setViewportSize({ width: 390, height: 844 });
    const portraitOverflow = await page.evaluate(
      () => document.documentElement.scrollWidth > window.innerWidth,
    );
    expect(portraitOverflow).toBe(false);

    await page.setViewportSize({ width: 1280, height: 800 });
    const landscapeOverflow = await page.evaluate(
      () => document.documentElement.scrollWidth > window.innerWidth,
    );
    expect(landscapeOverflow).toBe(false);

    // 2. Verify Automation -> Landing Page CRO preset modal (live create if business exists, honest empty-state guard otherwise)
    await clickPortalNav(page, "customer-nav", "automations");
    await expect(page.getByTestId("open-landing-page-cro-preset-btn")).toBeVisible({ timeout: 30_000 });
    await page.getByTestId("open-landing-page-cro-preset-btn").click();
    await expect(page.getByRole("dialog")).toBeVisible({ timeout: 10_000 });

    const submitBtn = page.getByRole("button", { name: "Create CRO Workflow" });
    if (workspaceState.hasBusiness) {
      await page.getByPlaceholder("https://example.com/landing").fill("https://example.com/e2e-cro");
      const createRespPromise = page.waitForResponse(
        (resp) =>
          resp.url().includes("/api/v1/automations/presets/landing-page-cro") &&
          resp.request().method() === "POST",
      );
      await submitBtn.click();
      const createResp = await createRespPromise;
      expect(createResp.status()).toBe(201);
      const createdBody = (await createResp.json().catch(() => null)) as {
        data?: { id?: string; revision?: number };
      } | null;
      createdWorkflowId = createdBody?.data?.id ?? null;
      createdWorkflowRevision = createdBody?.data?.revision ?? 1;
    } else {
      await expect(page.locator("option", { hasText: "No businesses configured yet" })).toBeAttached();
      await expect(
        page.getByText("Create a business profile under Businesses & Brand before creating a CRO workflow."),
      ).toBeVisible();
      await expect(submitBtn).toBeDisabled();
      await page.getByRole("button", { name: "Close" }).click();
    }

    await realApi.idle();
    realApi.assertHealthy();
  } finally {
    if (createdWorkflowId) {
      await page
        .evaluate(
          async ({ orgId, workflowId, revision }) => {
            await fetch(`http://localhost:8000/api/v1/automations/workflows/${workflowId}/lifecycle`, {
              method: "POST",
              credentials: "include",
              headers: {
                "Content-Type": "application/json",
                "X-Organization-ID": orgId,
                "Idempotency-Key": crypto.randomUUID(),
              },
              body: JSON.stringify({ action: "archive", expected_revision: revision }),
            }).catch(() => undefined);
          },
          {
            orgId: workspaceState.orgId,
            workflowId: createdWorkflowId,
            revision: createdWorkflowRevision,
          },
        )
        .catch(() => undefined);
    }
  }
});

test("Public Homepage, Pricing, Security & Contact interactive UX and overflow check", async ({
  page,
  realApi,
}) => {
  await page.goto(CUSTOMER_URL);
  await expect(page.getByTestId("public-marketing-landing")).toBeVisible({ timeout: 20_000 });

  // Interactive Workspace Preview tabs
  await page.getByRole("tab", { name: "AI Studio" }).click();
  await expect(page.getByText("AI Creative Studio • On-Brand Content")).toBeVisible();
  await page.getByRole("tab", { name: "Approvals" }).click();
  await expect(page.getByText("Review & Publish Guardrails", { exact: true })).toBeVisible();

  // Interactive Human Approval Workflow Demo (Simulated)
  await page.getByRole("button", { name: "Simulate Approve & Queue" }).click();
  await expect(page.getByText("Simulated: Approved & queued (no external dispatch)")).toBeVisible();

  // Monthly / 12-Month Total toggle
  await page.getByTestId("billing-cycle-yearly").click();
  await expect(page.getByText(/12-month cost projection: \$/).first()).toBeVisible();

  // /pricing
  await page.waitForLoadState("networkidle");
  await page.goto(`${CUSTOMER_URL}/pricing`);
  await expect(page.getByText("Feature & Quota Comparison")).toBeVisible();
  await expect(page.getByText("Additional Usage & Overage Charges")).toBeVisible();

  // /security
  await page.waitForLoadState("networkidle");
  await page.goto(`${CUSTOMER_URL}/security`);
  await expect(page.getByText("Security Architecture Overview")).toBeVisible();
  await expect(page.getByText("Data Retention, Encryption & Compliance Workflows")).toBeVisible();

  // /contact
  await page.waitForLoadState("networkidle");
  await page.goto(`${CUSTOMER_URL}/contact`);
  await page.getByPlaceholder("Alex Rivera").fill("E2E Reviewer");
  await page.getByPlaceholder("alex@company.com").fill("e2e@socionai.example.com");
  await page.getByPlaceholder("Tell us how we can help...").fill("Verifying contact form submission.");
  await page.getByRole("button", { name: "Submit Inquiry" }).click();
  await expect(page.getByText(/Inquiry .*recorded for e2e@socionai\.example\.com/)).toBeVisible();

  await realApi.idle();
  realApi.assertHealthy();
});
