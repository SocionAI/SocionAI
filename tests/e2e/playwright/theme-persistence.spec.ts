import { expect, test, type BrowserContext, type Page } from "@playwright/test";
import { ADMIN_URL, CUSTOMER_URL, openCustomerAuthGate } from "./fixtures";
import { verifyMobileHeaderLayout } from "./portal-runtime";

test.use({ trace: "off", video: "off" });

// These browser cases verify the actual portal bundles with explicit API fixtures.
// They never establish API, database, worker or provider integration health.
const viewports = [
  { width: 390, height: 844 },
  { width: 844, height: 390 },
  { width: 768, height: 1024 },
  { width: 1280, height: 800 },
  { width: 1920, height: 1080 },
];

function watchUnexpectedErrors(page: Page, errors: string[] = []): string[] {
  page.on("pageerror", (error) => errors.push(error.message));
  page.on("console", (message) => {
    // An anonymous cookie session deliberately receives these fixture responses.
    const expectedAnonymousResponse =
      message.type() === "error" &&
      message.text().includes("401") &&
      /\/api\/v1\/auth\/(me|refresh)$/.test(message.location().url);
    if (
      !expectedAnonymousResponse &&
      ["error", "warning"].includes(message.type())
    )
      errors.push(message.text());
  });
  return errors;
}

type UiApiFixture = { data: unknown } | { load: () => Promise<unknown> };
const fixtureApiOrigins = ["http://localhost:8000", "http://127.0.0.1:8000"];
const environmentMetadataFixture = {
  environment: "development",
  environment_tier: "DEV",
  app_name: "SocionAI UI fixture",
  app_version: "ui-test",
  commit_sha: "mocked-metadata",
  release_channel: "dev",
  sandbox_mode: true,
  debug_mode: false,
  feature_flags: {},
};

async function mockRuntime(
  page: Page,
  url: string,
  fixtures: Record<string, UiApiFixture> = {},
): Promise<void> {
  await page.route("**/api/v1/**", async (route) => {
    const source = new URL(route.request().url());
    const pathname = source.pathname;
    if (
      Object.keys(fixtures).length &&
      ![new URL(url).origin, ...fixtureApiOrigins].includes(source.origin)
    ) {
      await route.abort("blockedbyclient");
      throw new Error(
        "An unexpected API origin was blocked in the local OAuth UI fixture.",
      );
    }
    const headers = {
      "Access-Control-Allow-Origin": new URL(url).origin,
      "Access-Control-Allow-Credentials": "true",
      "Access-Control-Allow-Methods": "GET, POST, OPTIONS",
      "Access-Control-Allow-Headers":
        route.request().headers()["access-control-request-headers"] ??
        "content-type",
    };
    if (route.request().method() === "OPTIONS") {
      await route.fulfill({ status: 204, headers });
      return;
    }
    const fixture = fixtures[`${route.request().method()} ${pathname}`];
    if (fixture) {
      const data = "load" in fixture ? await fixture.load() : fixture.data;
      await route.fulfill({
        status: 200,
        headers,
        json: { success: true, data, meta: null },
      });
      return;
    }
    if (["/api/v1/auth/me", "/api/v1/auth/refresh"].includes(pathname)) {
      await route.fulfill({
        status: 401,
        headers,
        json: {
          success: false,
          error: {
            code: "AUTHENTICATION_REQUIRED",
            message: "Sign in to continue.",
          },
        },
      });
      return;
    }
    const data =
      pathname === "/api/v1/platform/environment"
        ? environmentMetadataFixture
        : pathname === "/api/v1/public/bootstrap"
          ? {
              brand: {
                product_name: "SocionAI",
                short_name: "SocionAI",
                tagline: "Socion Agentic Suite",
              },
              cms_pages: [],
              services: [],
            }
          : pathname === "/api/v1/plans"
            ? []
            : pathname === "/api/v1/health/ready"
          ? {
              status: "ready",
              dependencies: {
                database: { healthy: true, status: "UI fixture" },
                redis: { healthy: true, status: "UI fixture" },
              },
            }
          : null;
    expect(
      data,
      `Unexpected API request in isolated UI test: ${pathname}`,
    ).not.toBeNull();
    await route.fulfill({
      status: 200,
      headers,
      json: { success: true, data, meta: null },
    });
  });
}

for (const portal of [
  { name: "Admin", url: ADMIN_URL, gate: "admin-tab-login" },
  { name: "Customer", url: CUSTOMER_URL, gate: "customer-tab-register" },
]) {
  for (const viewport of viewports) {
    test(`${portal.name} theme persistence with mocked metadata at ${viewport.width}x${viewport.height}`, async ({
      page,
    }, testInfo) => {
      const errors = watchUnexpectedErrors(page);
      await page.setViewportSize(viewport);
      await page.emulateMedia({
        colorScheme: "light",
        reducedMotion: "reduce",
      });
      await mockRuntime(page, portal.url);
      await page.goto(portal.url);
      if (portal.name === "Customer") {
        await openCustomerAuthGate(page);
      }
      await expect(page.getByTestId(portal.gate)).toBeVisible();
      await expect(
        page.getByLabel(
          portal.name === "Admin" ? "Admin Email" : "Work Email",
          { exact: true },
        ),
      ).toBeVisible();
      await expect(
        page.getByLabel("Password", { exact: true }),
      ).toHaveAttribute("autocomplete", "current-password");
      await expect(page.getByTestId("environment-banner")).toHaveAttribute(
        "data-env-verified",
        "true",
      );
      await expect(
        page.getByTestId("socion-brand-logo").first(),
      ).toBeVisible();
      const themeToggle = page.getByTestId("theme-toggle").first();
      await themeToggle.click();
      await expect(page.locator("html")).toHaveClass(/dark/);
      await page.reload();
      await expect(page.locator("html")).toHaveClass(/dark/);
      await expect(themeToggle).toHaveAttribute("aria-pressed", "true");
      expect(
        await page
          .locator("section")
          .first()
          .evaluate((surface) => getComputedStyle(surface).transitionDuration),
      ).toBe("0s");
      const screenshot = testInfo.outputPath("dark-responsive.png");
      await page.screenshot({
        path: screenshot,
        fullPage: true,
        animations: "disabled",
      });
      await testInfo.attach("Dark responsive portal", {
        path: screenshot,
        contentType: "image/png",
      });
      expect(
        await page.evaluate(
          () => document.documentElement.scrollWidth <= window.innerWidth + 1,
        ),
      ).toBe(true);
      await themeToggle.focus();
      await expect(themeToggle).toBeFocused();
      await themeToggle.click();
      await expect(page.locator("html")).not.toHaveClass(/dark/);
      await expect(themeToggle).toHaveAttribute("aria-pressed", "false");
      const lightScreenshot = testInfo.outputPath("light-responsive.png");
      await page.screenshot({
        path: lightScreenshot,
        fullPage: true,
        animations: "disabled",
      });
      await testInfo.attach("Light responsive portal", {
        path: lightScreenshot,
        contentType: "image/png",
      });
      if (portal.name === "Admin") {
        await page.getByTestId("admin-tab-bootstrap").click();
        await expect(
          page.getByLabel("Full Name", { exact: true }),
        ).toBeVisible();
        await expect(
          page.getByLabel("Platform Organization Name", { exact: true }),
        ).toBeVisible();
      } else {
        await openCustomerAuthGate(page);
        await page.getByTestId("customer-tab-register").click();
        await expect(
          page.getByLabel("Full Name", { exact: true }),
        ).toBeVisible();
        await expect(
          page.getByLabel("Organization Name", { exact: true }),
        ).toBeVisible();
        await expect(
          page.getByLabel("Workspace Type", { exact: true }),
        ).toBeVisible();
        await page.getByTestId("customer-tab-reset").click();
        await expect(
          page.getByLabel("Work Email", { exact: true }),
        ).toBeVisible();
      }
      expect(errors).toEqual([]);
    });
  }
}

test("Theme preference synchronizes across both portal tabs", async ({
  page,
  context,
}) => {
  const customer = await context.newPage();
  await mockRuntime(page, ADMIN_URL);
  await mockRuntime(customer, CUSTOMER_URL);
  await page.goto(ADMIN_URL);
  await customer.goto(CUSTOMER_URL);
  await expect(page.getByTestId("environment-banner")).toHaveAttribute(
    "data-env-verified",
    "true",
  );
  await expect(customer.getByTestId("environment-banner")).toHaveAttribute(
    "data-env-verified",
    "true",
  );
  await page.bringToFront();
  await page.getByTestId("theme-toggle").first().click();
  await expect(page.locator("html")).toHaveClass(/dark/);
  await customer.bringToFront();
  await expect(customer.locator("html")).toHaveClass(/dark/);
  await customer.getByTestId("theme-toggle").first().click();
  await expect(customer.locator("html")).not.toHaveClass(/dark/);
  await page.bringToFront();
  await expect(page.locator("html")).not.toHaveClass(/dark/);
});

for (const [name, query] of [
  ["missing handoff", ""],
  ["unsolicited handoff", "?state=not-initiated&code=sensitive-callback-code"],
]) {
  test(`Customer OAuth return recovers safely from ${name}`, async ({
    page,
  }, testInfo) => {
    const errors = watchUnexpectedErrors(page);
    await page.setViewportSize({ width: 390, height: 844 });
    await mockRuntime(page, CUSTOMER_URL);
    await page.goto(CUSTOMER_URL + "/integrations/callback" + query);
    await expect(
      page
        .getByRole("region", { name: "Connection could not be verified" })
        .getByRole("alert"),
    ).toBeVisible();
    await expect(
      page.getByRole("button", { name: "Return and try again" }),
    ).toBeVisible();
    expect(new URL(page.url()).search).toBe("");
    await expect(page.getByText("sensitive-callback-code")).toHaveCount(0);
    await page.getByTestId("theme-toggle").first().click();
    await expect(page.locator("html")).toHaveClass(/dark/);
    expect(
      await page.evaluate(
        () => document.documentElement.scrollWidth <= window.innerWidth + 1,
      ),
    ).toBe(true);
    const screenshot = testInfo.outputPath("oauth-return-recovery.png");
    await page.screenshot({ path: screenshot, fullPage: true });
    await testInfo.attach("OAuth return recovery", {
      path: screenshot,
      contentType: "image/png",
    });
    await page.getByRole("button", { name: "Return and try again" }).click();
    await openCustomerAuthGate(page);
    await expect(page.getByTestId("customer-tab-register")).toBeVisible();
    expect(errors).toEqual([]);
  });
}

function authenticatedHubFixtures(
  authorize: () => Promise<unknown>,
  connected = false,
): Record<string, UiApiFixture> {
  const summary = {
    total_providers: 1,
    connected_accounts_count: connected ? 1 : 0,
    healthy_connections_count: connected ? 1 : 0,
    expiring_soon_count: 0,
    attention_required_count: 0,
  };
  return {
    "GET /api/v1/platform/environment": {
      data: { ...environmentMetadataFixture, sandbox_mode: false },
    },
    "GET /api/v1/auth/me": {
      data: {
        user: {
          id: "ui-fixture-user",
          email: "fixture.owner@example.invalid",
          full_name: "UI Fixture Owner",
          is_active: true,
          is_verified: true,
          is_platform_admin: false,
        },
        organizations: [
          {
            organization_id: "ui-fixture-org",
            organization_name: "UI Fixture Workspace",
            org_type: "STANDARD",
            role: "OWNER",
            status: "ACTIVE",
          },
        ],
      },
    },
    "GET /api/v1/platform/dashboard/customer": {
      data: {
        organization: {
          id: "ui-fixture-org",
          name: "UI Fixture Workspace",
          org_type: "STANDARD",
          role: "OWNER",
          status: "ACTIVE",
        },
        businesses_count: 0,
        businesses: [],
        connections_summary: summary,
        publishing: {
          scheduled_count: 0,
          published_count: 0,
          failed_count: 0,
          pending_approval_count: 0,
          upcoming_schedules: [],
          recent_failures: [],
        },
        approvals: { my_pending_tasks: 0, org_in_review: 0 },
        inbox: {
          open_conversations: 0,
          unread_messages: 0,
          sla_breached: 0,
          urgent_items: [],
        },
        ai_usage: { total_requests: 0, total_tokens: 0, total_images: 0 },
        subscription: {
          has_active_subscription: false,
          status: "INACTIVE",
          usage_items_count: 0,
        },
      },
    },
    "GET /api/v1/integrations/overview": {
      data: {
        organization_id: "ui-fixture-org",
        sandbox_mode: false,
        summary,
        providers: [
          {
            provider_id: "ui-fixture-provider",
            provider_key: "facebook",
            name: "Facebook",
            category: "SOCIAL_MEDIA",
            description: "Local browser authorization fixture",
            auth_mechanism: "OAUTH2",
            api_version: "fixture",
            webhook_supported: false,
            webhook_mode: "NONE",
            supports_pkce: true,
            supported_capabilities: [],
            unsupported_capabilities: [],
            connections: connected
              ? [
                  {
                    id: "ui-fixture-connection",
                    business_id: null,
                    display_label: "Local Fixture Page",
                    status: "CONNECTED",
                    health_status: "HEALTHY",
                    credential_source: "OAUTH2",
                    external_accounts: [],
                  },
                ]
              : [],
          },
        ],
      },
    },
    "GET /api/v1/businesses": { data: [] },
    "GET /api/v1/automations/agent/state": {
      data: {
        mode: "off",
        status: "idle",
        last_run_at: null,
        last_run_id: null,
        stages: [],
        attention_items: [],
      },
    },
    "POST /api/v1/integrations/providers/facebook/authorize": {
      load: authorize,
    },
  };
}

async function isolateHubUiFixture(
  context: BrowserContext,
  page: Page,
  authorizationDestination: string,
): Promise<string[]> {
  const errors: string[] = [];
  const attach = (observed: Page): void => {
    watchUnexpectedErrors(observed, errors);
    observed.on("requestfailed", (request) => {
      errors.push(
        `UI fixture network failure: ${request.method()} ${new URL(request.url()).pathname}`,
      );
    });
    observed.on("response", (response) => {
      if (response.status() >= 400)
        errors.push(
          `UI fixture response failure: ${new URL(response.url()).pathname} HTTP ${response.status()}`,
        );
    });
  };
  attach(page);
  context.on("page", attach);
  const allowedOrigins = new Set([
    new URL(CUSTOMER_URL).origin,
    ...fixtureApiOrigins,
  ]);
  for (const origin of allowedOrigins)
    expect(["localhost", "127.0.0.1", "[::1]"]).toContain(
      new URL(origin).hostname,
    );
  await context.route("**/*", async (route) => {
    const requestUrl = new URL(route.request().url());
    if (!allowedOrigins.has(requestUrl.origin)) {
      errors.push(
        "An external browser request was blocked in the local OAuth UI fixture.",
      );
      await route.abort("blockedbyclient");
    } else if (requestUrl.href === authorizationDestination) {
      await route.fulfill({
        status: 200,
        contentType: "text/html",
        body: '<!doctype html><html lang="en"><head><meta charset="utf-8"><title>Local authorization fixture</title><link rel="icon" href="data:,"></head><body><h1>Local provider authorization fixture</h1><p>No external provider was contacted.</p></body></html>',
      });
    } else {
      await route.continue();
    }
  });
  return errors;
}

test.describe("Customer OAuth window with authenticated local API fixtures", () => {
  test.describe.configure({ retries: 0 });
  test.use({
    viewport: { width: 1280, height: 800 },
    reducedMotion: "reduce",
  });

  test("reserves a safe popup before delayed authorization and navigates only to the local fixture", async ({
    page,
    context,
  }, testInfo) => {
    testInfo.annotations.push({
      type: "evidence-scope",
      description:
        "Actual Customer Portal bundle; authenticated API responses and OAuth destination are local fixtures. No real API or provider health is established.",
    });
    const destination = new URL("/ui-fixture/oauth-authorization", CUSTOMER_URL)
      .href;
    const errors = await isolateHubUiFixture(context, page, destination);
    let authorizeCalls = 0;
    let releaseAuthorization!: () => void;
    const authorizationGate = new Promise<void>((resolve) => {
      releaseAuthorization = resolve;
    });
    await mockRuntime(
      page,
      CUSTOMER_URL,
      authenticatedHubFixtures(async () => {
        authorizeCalls += 1;
        await authorizationGate;
        return {
          state: "browser_fixture_oauth_state_nonce",
          authorization_url: destination,
          expires_at: new Date(Date.now() + 60_000).toISOString(),
        };
      }),
    );
    await page.goto(CUSTOMER_URL);
    await expect(page.getByTestId("customer-user-menu-trigger")).toBeVisible();
    await page.getByTestId("dash-quick-connect-btn").click();
    const popupPromise = context.waitForEvent("page");
    await page.getByTestId("hub-connect-facebook").click();
    const popup = await popupPromise;
    try {
      await expect.poll(() => authorizeCalls).toBe(1);
      expect(popup.url()).toBe("about:blank");
      await expect(popup.getByRole("status")).toHaveText(
        "Preparing secure authorization for SocionAI…",
      );
      expect(await popup.evaluate(() => window.opener === null)).toBe(true);
      await expect(popup.locator('meta[name="referrer"]')).toHaveAttribute(
        "content",
        "no-referrer",
      );
      const preparingScreenshot = testInfo.outputPath(
        "oauth-local-fixture-preparing.png",
      );
      await popup.screenshot({ path: preparingScreenshot });
      await testInfo.attach("Local OAuth fixture: reserved window", {
        path: preparingScreenshot,
        contentType: "image/png",
      });
    } finally {
      releaseAuthorization();
    }
    await popup.waitForURL(destination);
    await expect(
      popup.getByRole("heading", {
        name: "Local provider authorization fixture",
      }),
    ).toBeVisible();
    expect(
      await popup.evaluate(() => ({
        noOpener: window.opener === null,
        referrer: document.referrer,
      })),
    ).toEqual({ noOpener: true, referrer: "" });
    await expect(
      page
        .getByRole("status")
        .filter({ hasText: "Opened OAuth authorization for Facebook" }),
    ).toBeVisible();
    expect(errors).toEqual([]);
  });

  test("shows recovery for a blocked popup without requesting authorization", async ({
    page,
    context,
  }, testInfo) => {
    testInfo.annotations.push({
      type: "evidence-scope",
      description:
        "Actual Customer Portal bundle; authenticated API responses are local fixtures and window.open deliberately returns null. No real API or provider health is established.",
    });
    const destination = new URL("/ui-fixture/oauth-authorization", CUSTOMER_URL)
      .href;
    const errors = await isolateHubUiFixture(context, page, destination);
    let authorizeCalls = 0;
    await page.addInitScript(() => {
      window.open = () => null;
    });
    await mockRuntime(
      page,
      CUSTOMER_URL,
      authenticatedHubFixtures(async () => {
        authorizeCalls += 1;
        return {
          state: "blocked_fixture_oauth_state_nonce",
          authorization_url: destination,
          expires_at: new Date(Date.now() + 60_000).toISOString(),
        };
      }),
    );
    await page.goto(CUSTOMER_URL);
    await expect(page.getByTestId("customer-user-menu-trigger")).toBeVisible();
    await page.getByTestId("dash-quick-connect-btn").click();
    await page.getByTestId("hub-connect-facebook").click();
    await expect(
      page.getByRole("alert").filter({ hasText: "Allow popups for SocionAI" }),
    ).toContainText("Allow popups for SocionAI, then select Connect again");
    await expect(page.getByTestId("hub-connect-facebook")).toBeEnabled();
    await expect(
      page.getByText("Opened OAuth authorization for Facebook"),
    ).toHaveCount(0);
    expect(authorizeCalls).toBe(0);
    expect(context.pages()).toHaveLength(1);
    const screenshot = testInfo.outputPath(
      "oauth-local-fixture-popup-blocked.png",
    );
    await page.screenshot({ path: screenshot, fullPage: true });
    await testInfo.attach("Local OAuth fixture: blocked-window recovery", {
      path: screenshot,
      contentType: "image/png",
    });
    expect(errors).toEqual([]);
  });

  test("keeps the disconnect dialog keyboard accessible in dark mobile view without mutating the fixture", async ({
    page,
    context,
  }, testInfo) => {
    testInfo.annotations.push({
      type: "evidence-scope",
      description:
        "Actual Customer Portal and shared ConfirmDialog; authenticated API responses and existing connection are local fixtures. Escape cancels without any API mutation.",
    });
    await page.setViewportSize({ width: 390, height: 844 });
    const destination = new URL("/ui-fixture/oauth-authorization", CUSTOMER_URL)
      .href;
    const errors = await isolateHubUiFixture(context, page, destination);
    const mutations: string[] = [];
    page.on("request", (request) => {
      const pathname = new URL(request.url()).pathname;
      if (
        pathname.startsWith("/api/v1/") &&
        !["GET", "OPTIONS"].includes(request.method())
      )
        mutations.push(`${request.method()} ${pathname}`);
    });
    await mockRuntime(
      page,
      CUSTOMER_URL,
      authenticatedHubFixtures(async () => {
        throw new Error(
          "Authorization is not part of the disconnect-dialog fixture.",
        );
      }, true),
    );
    await page.goto(CUSTOMER_URL);
    await expect(page.getByTestId("customer-user-menu-trigger")).toBeVisible();
    await page.getByTestId("customer-user-menu-trigger").click();
    await page.getByTestId("theme-toggle").first().click();
    await page.keyboard.press("Escape");
    await expect(page.locator("html")).toHaveClass(/dark/);
    await page.getByTestId("dash-quick-connect-btn").click();
    await verifyMobileHeaderLayout(page);
    const trigger = page.getByRole("button", {
      name: "Disconnect",
      exact: true,
    });
    await trigger.click();
    const dialog = page.getByRole("dialog", {
      name: "Disconnect External Integration?",
    });
    const cancel = dialog.getByRole("button", { name: "Cancel", exact: true });
    const confirm = dialog.getByRole("button", {
      name: "Disconnect Account",
      exact: true,
    });
    await expect(cancel).toBeFocused();
    await page.keyboard.press("Tab");
    await expect(confirm).toBeFocused();
    await page.keyboard.press("Tab");
    await expect(cancel).toBeFocused();
    await page.keyboard.press("Shift+Tab");
    await expect(confirm).toBeFocused();
    expect(
      await page.evaluate(
        () => document.documentElement.scrollWidth <= window.innerWidth + 1,
      ),
    ).toBe(true);
    const screenshot = testInfo.outputPath(
      "disconnect-dialog-dark-mobile-fixture.png",
    );
    await page.screenshot({ path: screenshot, fullPage: true });
    await testInfo.attach(
      "Local connection fixture: dark mobile keyboard dialog",
      { path: screenshot, contentType: "image/png" },
    );
    await page.keyboard.press("Escape");
    await expect(dialog).toHaveCount(0);
    await expect(trigger).toBeFocused();
    expect(mutations).toEqual([]);
    expect(errors).toEqual([]);
  });
});
