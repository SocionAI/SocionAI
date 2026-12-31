import { randomUUID } from "node:crypto";
import type { Page, Response, TestInfo } from "@playwright/test";
import type {
  AutomationCapabilitiesDTO,
  AutomationRunDTO,
  AutomationRunDetailDTO,
  AutomationWorkflowDTO,
  UserMeData,
} from "../../../packages/ts-types/src";
import {
  clickPortalNav,
  completeEmailOtpChallengeIfPrompted,
  expect,
  fillCredentialInput,
  openCustomerAuthGate,
  registerCustomerPortalAccount,
} from "./fixtures";
import { completePortalCaptcha } from "./portal-captcha";
import {
  localOrigin,
  seedAccount,
  type Portal,
  type PortalRuntime,
} from "./portal-runtime";

const apiOrigin = "http://localhost:8000";
const uuid = /^[a-f0-9]{8}-[a-f0-9]{4}-[a-f0-9]{4}-[a-f0-9]{4}-[a-f0-9]{12}$/i;
export interface AutomationBrowserContext {
  organizationId: string;
  userId: string;
  businessId: string;
  businessName: string;
  approvalWorkflowId: string | null;
}

export function requireIdentifier(value: unknown): string {
  if (typeof value !== "string" || !uuid.test(value))
    throw new Error("The real API did not return a valid resource identifier.");
  return value;
}

/** The browser keeps its actual HttpOnly cookies; failures expose status only. */
export async function publicApi<T>(
  page: Page,
  organizationId: string | null,
  path: string,
  method: "GET" | "POST" = "GET",
  body?: unknown,
): Promise<T> {
  const target = new URL(path, apiOrigin);
  if (
    target.origin !== apiOrigin ||
    !target.pathname.startsWith("/api/v1/") ||
    (target.pathname.startsWith("/api/v1/auth/") &&
      (target.pathname !== "/api/v1/auth/me" || method !== "GET"))
  )
    throw new Error(
      "Only supported local public API setup operations are permitted.",
    );
  let result: { status: number; ok: boolean; data?: unknown };
  try {
    result = await page.evaluate(
      async ({ origin, path, method, body, organizationId, key }) => {
        const controller = new AbortController();
        const timer = setTimeout(() => controller.abort(), 30000);
        try {
          const headers: Record<string, string> = {};
          if (organizationId) headers["X-Organization-ID"] = organizationId;
          if (method === "POST") {
            headers["Content-Type"] = "application/json";
            headers["Idempotency-Key"] = key;
          }
          const response = await fetch(origin + path, {
            method,
            headers,
            credentials: "include",
            cache: "no-store",
            signal: controller.signal,
            ...(body === undefined ? {} : { body: JSON.stringify(body) }),
          });
          if (!response.ok) return { status: response.status, ok: false };
          const value: unknown = await response.json();
          return value && typeof value === "object" && "data" in value
            ? { status: response.status, ok: true, data: value.data }
            : { status: response.status, ok: false };
        } catch {
          return { status: 0, ok: false };
        } finally {
          clearTimeout(timer);
        }
      },
      {
        origin: apiOrigin,
        path,
        method,
        body,
        organizationId,
        key: randomUUID(),
      },
    );
  } catch {
    throw new Error(
      "Local public API setup transport failed; sensitive details were removed.",
    );
  }
  if (!result.ok)
    throw new Error(
      `Public setup failed: ${method} ${target.pathname}, HTTP ${result.status}.`,
    );
  return result.data as T;
}

export async function responseData<T>(response: Response): Promise<T> {
  try {
    const value: unknown = await response.json();
    if (value && typeof value === "object" && "data" in value)
      return value.data as T;
  } catch {
    /* Never expose a raw server body. */
  }
  throw new Error("The real API response did not match its public envelope.");
}

export async function uiCommand<T>(
  page: Page,
  path: string,
  method: "GET" | "POST" | "PUT",
  action: () => Promise<unknown>,
  expectedStatus = 200,
): Promise<T> {
  const pending = page
    .waitForResponse(
      (response) =>
        new URL(response.url()).pathname === path &&
        response.request().method() === method,
      { timeout: 30000 },
    )
    .catch(() => null);
  await action();
  const response = await pending;
  expect(
    response?.status() ?? 0,
    `Actual ${method} ${path} response status`,
  ).toBe(expectedStatus);
  if (!response)
    throw new Error("The browser action did not reach the real API.");
  return responseData<T>(response);
}

export async function loginSeed(
  page: Page,
  runtime: PortalRuntime,
  portal: Portal,
): Promise<void> {
  const account = seedAccount(portal);
  await page.setViewportSize({ width: 1280, height: 900 });
  await page.emulateMedia({ reducedMotion: "reduce", colorScheme: "light" });
  await page.goto(
    localOrigin(portal === "customer" ? "CUSTOMER_URL" : "ADMIN_URL").origin,
  );
  if (portal === "customer") {
    await openCustomerAuthGate(page);
  } else {
    const adminSignIn = page.getByTestId("admin-landing-signin-btn");
    if (await adminSignIn.isVisible().catch(() => false)) {
      await adminSignIn.click();
    }
  }
  await expect(page.getByTestId(`${portal}-modal-submit`)).toBeVisible();
  await runtime.idle();
  runtime.assertHealthy();
  runtime.setPhase("authenticated");
  const login = page
    .waitForResponse(
      (response) =>
        new URL(response.url()).pathname === "/api/v1/auth/login" &&
        response.request().method() === "POST",
      { timeout: 30000 },
    )
    .catch(() => null);
  try {
    await fillCredentialInput(
      page,
      `[data-testid="${portal}-modal-identifier"]`,
      account.email,
    );
    await fillCredentialInput(
      page,
      `[data-testid="${portal}-modal-password"]`,
      account.password,
    );
    await completePortalCaptcha(page);
    await page.getByTestId(`${portal}-modal-submit`).click();
  } catch {
    throw new Error(
      "Seeded browser sign-in failed; credential details were removed.",
    );
  } finally {
    await fillCredentialInput(
      page,
      `[data-testid="${portal}-modal-password"]`,
      "",
    ).catch(() => undefined);
  }
  expect(
    (await login)?.status() ?? 0,
    "Seeded sign-in must reach the actual API",
  ).toBe(200);
  await completeEmailOtpChallengeIfPrompted(page, account.email, portal);
  await expect(page.getByTestId(`${portal}-user-menu-trigger`)).toBeVisible({
    timeout: 30000,
  });
  await runtime.idle();
  runtime.assertHealthy();
}

interface PublicPlan {
  id: string;
  code: string;
  is_active: boolean;
  is_public: boolean;
  features: {
    feature_key: string;
    is_enabled: boolean;
    is_unlimited: boolean;
    allowance: number;
  }[];
}
export async function ensureSandboxPlan(
  page: Page,
  organizationId: string,
): Promise<void> {
  const environment = await publicApi<{
    environment_tier: string;
    sandbox_mode: boolean;
  }>(page, organizationId, "/api/v1/platform/environment");
  expect({
    tier: environment.environment_tier,
    sandbox: environment.sandbox_mode,
  }).toEqual({ tier: "DEV", sandbox: true });
  const plans = await publicApi<PublicPlan[]>(
    page,
    organizationId,
    "/api/v1/plans",
  );
  const required = [
    "business.count",
    "approvals.workflows.max",
    "approvals.submissions.monthly",
    "automation.runs.monthly",
  ];
  const businessQuota = await publicApi<{
    is_unlimited: boolean;
    consumed: number | null;
  }>(page, organizationId, "/api/v1/entitlements/check/business.count");
  const businessAllowance = (plan: PublicPlan): number => {
    const feature = plan.features.find(
      (candidate) => candidate.feature_key === "business.count",
    );
    if (!feature) return 0;
    return feature.is_unlimited ? Number.POSITIVE_INFINITY : feature.allowance;
  };
  // This invocation owns a fresh tenant; still require a plan with business capacity.
  const hasBusinessHeadroom = (plan: PublicPlan): boolean =>
    businessQuota.is_unlimited ||
    businessAllowance(plan) > (businessQuota.consumed ?? 0);
  const adequate = (plan: PublicPlan): boolean =>
    plan.is_active &&
    plan.is_public &&
    hasBusinessHeadroom(plan) &&
    required.every((key) =>
      plan.features.some(
        (feature) =>
          feature.feature_key === key &&
          feature.is_enabled &&
          (feature.is_unlimited || feature.allowance > 0),
      ),
    );
  const current = await publicApi<{
    plan_id: string;
    plan_code?: string;
    status: string;
  } | null>(page, organizationId, "/api/v1/subscriptions/current");
  if (
    current &&
    ["ACTIVE", "TRIALING"].includes(current.status) &&
    plans.some(
      (plan) =>
        (plan.id === current.plan_id || plan.code === current.plan_code) &&
        adequate(plan),
    )
  )
    return;
  const plan =
    plans.find(
      (candidate) =>
        candidate.code === "STARTER_MONTHLY" && adequate(candidate),
    ) ?? plans.find(adequate);
  if (!plan)
    throw new Error(
      "No real public sandbox plan provides the required approval and automation entitlements with remaining business headroom.",
    );
  const local = localOrigin("CUSTOMER_URL").origin + "/?tab=automations";
  const checkout = await publicApi<{ status: string }>(
    page,
    organizationId,
    "/api/v1/subscriptions/checkout",
    "POST",
    {
      plan_code: plan.code,
      billing_cycle: "MONTHLY",
      payment_provider: "mock",
      success_url: local,
      cancel_url: local,
    },
  );
  expect(["ACTIVE", "TRIALING"]).toContain(checkout.status);
  const activated = await publicApi<{ plan_id: string; status: string } | null>(
    page,
    organizationId,
    "/api/v1/subscriptions/current",
  );
  expect(activated?.plan_id).toBe(plan.id);
  expect(["ACTIVE", "TRIALING"]).toContain(activated?.status);
}

export async function customerSetup(
  page: Page,
  runtime: PortalRuntime,
  label: string,
  approval = true,
): Promise<AutomationBrowserContext> {
  await registerCustomerPortalAccount(page, {
    email: `automation-${randomUUID()}@e2e.example.com`,
    fullName: "Automation Browser Owner",
    orgName: `Automation ${label} ${randomUUID()}`,
  });
  const organizationId = requireIdentifier(
    await page.evaluate(() => {
      const raw = window.localStorage.getItem("socionai_customer_session");
      if (!raw) return "";
      try {
        return String(
          (JSON.parse(raw) as { activeOrgId?: string }).activeOrgId ?? "",
        );
      } catch {
        return "";
      }
    }),
  );
  const profile = await publicApi<UserMeData>(
    page,
    organizationId,
    "/api/v1/auth/me",
  );
  const userId = requireIdentifier(profile.user.id);
  expect(
    profile.organizations.some(
      (organization) =>
        organization.organization_id === organizationId &&
        organization.role === "OWNER",
    ),
  ).toBe(true);
  await ensureSandboxPlan(page, organizationId);
  const businessName = `Browser automation ${label} ${Date.now()}-${randomUUID().slice(0, 6)}`;
  const business = await publicApi<{ id: string }>(
    page,
    organizationId,
    "/api/v1/businesses",
    "POST",
    {
      organization_id: organizationId,
      name: businessName,
      timezone: "UTC",
      country: "US",
    },
  );
  const businessId = requireIdentifier(business.id);
  let approvalWorkflowId: string | null = null;
  if (approval) {
    const workflow = await publicApi<{ id: string }>(
      page,
      organizationId,
      "/api/v1/approvals/workflows",
      "POST",
      {
        name: `Human review ${label} ${Date.now()}`,
        business_id: businessId,
        allow_self_approval: true,
        is_active: true,
        stages: [
          {
            stage_order: 1,
            stage_key: "human_review",
            name: "Human review",
            reviewer_targets: [{ target_type: "USER", target_id: userId }],
          },
        ],
      },
    );
    approvalWorkflowId = requireIdentifier(workflow.id);
  }
  const capabilities = await publicApi<AutomationCapabilitiesDTO>(
    page,
    organizationId,
    "/api/v1/automations/capabilities",
  );
  expect(capabilities.permissions).toEqual({
    view: true,
    manage: true,
    execute: true,
  });
  expect(
    capabilities.triggers.some(
      (trigger) => trigger.key === "manual" && trigger.available,
    ),
  ).toBe(true);
  expect(
    capabilities.actions.some(
      (action) => action.key === "notification" && action.available,
    ),
  ).toBe(true);
  await runtime.idle();
  runtime.assertHealthy();
  return {
    organizationId,
    userId,
    businessId,
    businessName,
    approvalWorkflowId,
  };
}

async function editStep(page: Page, label: string): Promise<void> {
  await page
    .getByRole("button", { name: `Edit ${label}`, exact: true })
    .click();
}
async function addStep(page: Page, type: string, label: string): Promise<void> {
  await page.getByLabel("Add step type", { exact: true }).selectOption(type);
  await page.getByRole("button", { name: "Add step", exact: true }).click();
  await page.getByLabel(/^Step label/).fill(label);
}

export async function authorWorkflow(
  page: Page,
  runtime: PortalRuntime,
  context: AutomationBrowserContext,
  name: string,
  mode: "approval" | "delay" = "approval",
): Promise<AutomationWorkflowDTO> {
  if (mode === "approval" && !context.approvalWorkflowId)
    throw new Error(
      "An actual approval workflow is required for this browser journey.",
    );
  await clickPortalNav(page, "customer-nav", "automations");
  await runtime.idle();
  await page.getByRole("button", { name: "New workflow", exact: true }).click();
  await runtime.idle();
  const editor = page.getByTestId("automation-workflow-editor");
  await editor.locator("#automation-workflow-name").fill(name);
  const businessSearch = page
    .waitForResponse(
      (response) =>
        new URL(response.url()).pathname === "/api/v1/businesses" &&
        new URL(response.url()).searchParams.get("search") ===
          context.businessName,
    )
    .catch(() => null);
  await editor
    .getByLabel("Search businesses", { exact: true })
    .fill(context.businessName);
  expect((await businessSearch)?.status() ?? 0).toBe(200);
  await runtime.idle();
  await editor
    .locator("#automation-workflow-business")
    .selectOption(context.businessId);
  await editor
    .locator("#automation-workflow-description")
    .fill(
      "Real isolated browser verification of bounded marketing automation.",
    );
  await addStep(page, "CONDITION", "Check rating");
  if (mode === "approval") await addStep(page, "ACTION", "Notify owner");
  await addStep(
    page,
    "DELAY",
    mode === "approval" ? "Wait briefly" : "Long wait",
  );
  if (mode === "approval") await addStep(page, "APPROVAL", "Human review");
  await addStep(page, "FAIL", "Stop safely");
  await editStep(page, "Start");
  await page.getByLabel("Trigger", { exact: true }).selectOption("manual");
  await page
    .getByLabel("Next step", { exact: true })
    .selectOption({ label: "Check rating" });
  await editStep(page, "Check rating");
  await page.getByLabel("Rule 1 fact name", { exact: true }).fill("rating");
  await page
    .getByLabel("Rule 1 comparison", { exact: true })
    .selectOption("gte");
  await page
    .getByLabel("Rule 1 comparison value type", { exact: true })
    .selectOption("number");
  await page.getByLabel("Rule 1 comparison value", { exact: true }).fill("4");
  await page.getByLabel("On match", { exact: true }).selectOption({
    label: mode === "approval" ? "Notify owner" : "Long wait",
  });
  await page
    .getByLabel("Otherwise", { exact: true })
    .selectOption({ label: "Stop safely" });
  if (mode === "approval") {
    await editStep(page, "Notify owner");
    await page
      .getByLabel("Action", { exact: true })
      .selectOption("notification");
    await page
      .getByLabel("Action data: title value", { exact: true })
      .fill("Automation review requested");
    await page
      .getByLabel("Action data: message value", { exact: true })
      .fill("This isolated workflow is waiting for its configured review.");
    await page
      .getByLabel("Next step", { exact: true })
      .selectOption({ label: "Wait briefly" });
    await page
      .getByLabel("On failure", { exact: true })
      .selectOption({ label: "Stop safely" });
  }
  await editStep(page, mode === "approval" ? "Wait briefly" : "Long wait");
  await page
    .getByLabel("Wait time (seconds)", { exact: true })
    .fill(mode === "approval" ? "3" : "300");
  await page
    .getByLabel("Next step", { exact: true })
    .selectOption({ label: mode === "approval" ? "Human review" : "Complete" });
  if (mode === "approval") {
    await editStep(page, "Human review");
    await page
      .getByLabel("Approval workflow", { exact: true })
      .selectOption(context.approvalWorkflowId!);
    await page
      .getByLabel("Next step", { exact: true })
      .selectOption({ label: "Complete" });
  }
  const validated = await uiCommand<{ valid: boolean }>(
    page,
    "/api/v1/automations/validate",
    "POST",
    () =>
      editor
        .getByRole("button", { name: "Validate workflow", exact: true })
        .click(),
  );
  expect(validated.valid).toBe(true);
  const workflow = await uiCommand<AutomationWorkflowDTO>(
    page,
    "/api/v1/automations/workflows",
    "POST",
    () =>
      editor.getByRole("button", { name: "Save draft", exact: true }).click(),
    201,
  );
  requireIdentifier(workflow.id);
  expect(workflow.business_id).toBe(context.businessId);
  expect(workflow.status).toBe("DRAFT");
  await expect
    .poll(() => new URL(page.url()).searchParams.get("workflow"))
    .toBe(workflow.id);
  await runtime.idle();
  return workflow;
}

export async function lifecycle(
  page: Page,
  workflowId: string,
  action: "activate" | "pause" | "duplicate" | "archive",
): Promise<AutomationWorkflowDTO> {
  const label = {
    activate: "Activate workflow",
    pause: "Pause workflow",
    duplicate: "Duplicate workflow",
    archive: "Archive workflow",
  }[action];
  const updated = await uiCommand<AutomationWorkflowDTO>(
    page,
    `/api/v1/automations/workflows/${workflowId}/lifecycle`,
    "POST",
    async () => {
      await page.getByRole("button", { name: label, exact: true }).click();
      await page
        .getByRole("dialog")
        .getByRole("button", { name: "Confirm workflow change", exact: true })
        .click();
    },
  );
  await expect
    .poll(() => new URL(page.url()).searchParams.get("workflow"))
    .toBe(updated.id);
  await expect(
    page
      .getByTestId("automation-workflow-editor")
      .getByText(updated.status, { exact: true }),
  ).toBeVisible();
  return updated;
}

export async function startRun(
  page: Page,
  workflowId: string,
  rating: number,
): Promise<AutomationRunDTO> {
  await page.getByRole("button", { name: "Run workflow", exact: true }).click();
  const facts = page.getByRole("region", { name: "Run workflow facts" });
  await facts
    .getByLabel("Run facts new field name", { exact: true })
    .fill("rating");
  await facts.getByRole("button", { name: "Add field", exact: true }).click();
  await facts
    .getByLabel("Run facts: rating value type", { exact: true })
    .selectOption("number");
  await facts
    .getByLabel("Run facts: rating value", { exact: true })
    .fill(String(rating));
  const run = await uiCommand<AutomationRunDTO>(
    page,
    `/api/v1/automations/workflows/${workflowId}/runs`,
    "POST",
    () => facts.getByRole("button", { name: "Start run", exact: true }).click(),
    201,
  );
  requireIdentifier(run.id);
  await expect(page.getByTestId("automation-run-monitor")).toBeVisible();
  await expect
    .poll(() => new URL(page.url()).searchParams.get("run"))
    .toBe(run.id);
  return run;
}

export async function waitForRun(
  page: Page,
  context: AutomationBrowserContext,
  runId: string,
  status: string,
  timeout = 120000,
): Promise<AutomationRunDetailDTO> {
  let result: AutomationRunDetailDTO | undefined;
  await expect
    .poll(
      async () => {
        result = await publicApi<AutomationRunDetailDTO>(
          page,
          context.organizationId,
          `/api/v1/automations/runs/${runId}`,
        );
        return result.run.status;
      },
      {
        timeout,
        intervals: [5000],
        message: `The real worker must reach ${status}`,
      },
    )
    .toBe(status);
  if (!result) throw new Error("The actual execution detail was unavailable.");
  return result;
}

export async function controlRun(
  page: Page,
  runId: string,
  action: "pause" | "resume" | "cancel" | "retry",
): Promise<AutomationRunDTO> {
  const label = {
    pause: "Pause run",
    resume: "Resume run",
    cancel: "Cancel run",
    retry: "Retry run",
  }[action];
  return uiCommand<AutomationRunDTO>(
    page,
    `/api/v1/automations/runs/${runId}/control`,
    "POST",
    async () => {
      await page
        .getByTestId("automation-run-monitor")
        .getByRole("button", { name: label, exact: true })
        .click();
      await page
        .getByRole("dialog")
        .getByRole("button", { name: "Confirm run change", exact: true })
        .click();
    },
  );
}

export async function captureEvidence(
  page: Page,
  runtime: PortalRuntime,
  testInfo: TestInfo,
  name: string,
  portal: Portal = "customer",
): Promise<void> {
  await expect(page.getByTestId(`${portal}-user-menu-trigger`)).toBeVisible();
  await expect(page.getByTestId(`${portal}-login-password`)).toHaveCount(0);
  expect(
    await page.evaluate(
      () => document.documentElement.scrollWidth <= window.innerWidth + 1,
    ),
  ).toBe(true);
  await runtime.idle();
  runtime.assertHealthy();
  const screenshot = testInfo.outputPath(`${name}.png`);
  await page.screenshot({ path: screenshot, fullPage: true });
  await testInfo.attach(name, { path: screenshot, contentType: "image/png" });
}
