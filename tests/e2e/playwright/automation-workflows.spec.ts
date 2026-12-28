import type { Locator, Page } from "@playwright/test";
import type {
  AutomationAdminOverviewDTO,
  AutomationRunDetailDTO,
  AutomationWorkflowDTO,
} from "../../../packages/ts-types/src";
import { clickPortalNav, expect, test, sensitivePortalOptions } from "./fixtures";
import { localOrigin } from "./portal-runtime";
import {
  authorWorkflow,
  captureEvidence,
  controlRun,
  customerSetup,
  lifecycle,
  loginSeed,
  publicApi,
  requireIdentifier,
  startRun,
  uiCommand,
  waitForRun,
} from "./automation-browser-helpers";

// Actual production bundles, public API, restricted database and real worker/beat.
// Only public setup data and explicitly captured authenticated screenshots persist.
test.use(sensitivePortalOptions);
test.describe.configure({ retries: 0 });
test.setTimeout(300000);

test.beforeEach(async ({}, testInfo) => {
  testInfo.annotations.push({
    type: "evidence-scope",
    description:
      "Actual isolated DEV portals, public API, database and worker/beat. Public sandbox checkout and internal notifications only; no external provider or QA/PROD approval is established.",
  });
});

async function ensureTheme(page: import("@playwright/test").Page, target: "light" | "dark"): Promise<void> {
  const inlineToggle = page.getByTestId("theme-toggle").first();
  let openedMenu = false;
  if (!(await inlineToggle.isVisible().catch(() => false))) {
    const adminTrigger = page.getByTestId("admin-user-menu-trigger");
    const customerTrigger = page.getByTestId("customer-user-menu-trigger");
    if (await adminTrigger.isVisible().catch(() => false)) {
      await adminTrigger.click();
      openedMenu = true;
    } else if (await customerTrigger.isVisible().catch(() => false)) {
      await customerTrigger.click();
      openedMenu = true;
    }
  }
  const toggle = page.getByTestId("theme-toggle").first();
  const isDark = (await toggle.getAttribute("aria-pressed")) === "true";
  if ((target === "dark" && !isDark) || (target === "light" && isDark)) {
    await toggle.click();
  }
  if (openedMenu) {
    await page.keyboard.press("Escape");
  }
}

test("Customer authors every automation step, validates revisions and manages lifecycle", async ({
  page,
  realApi,
}, testInfo) => {
  const context = await customerSetup(page, realApi, "authoring");
  const name = `Browser authored workflow ${Date.now()}`;
  const workflow = await authorWorkflow(page, realApi, context, name);
  expect(new Set(workflow.draft_graph.nodes.map((node) => node.type))).toEqual(
    new Set([
      "TRIGGER",
      "CONDITION",
      "ACTION",
      "DELAY",
      "APPROVAL",
      "COMPLETE",
      "FAIL",
    ]),
  );
  expect(
    workflow.draft_graph.nodes.some(
      (node) => node.type === "CONDITION" && node.on_true && node.on_false,
    ),
  ).toBe(true);
  await page
    .locator("#automation-workflow-description")
    .fill("An edited revision verified through the actual customer interface.");
  const edited = await uiCommand<AutomationWorkflowDTO>(
    page,
    `/api/v1/automations/workflows/${workflow.id}`,
    "PUT",
    () => page.getByRole("button", { name: "Save draft", exact: true }).click(),
  );
  expect(edited.revision).toBe(workflow.revision + 1);
  await realApi.idle();
  const active = await lifecycle(page, workflow.id, "activate");
  expect(active.active_revision).toBe(edited.revision);
  await realApi.idle();
  expect((await lifecycle(page, workflow.id, "pause")).status).toBe("PAUSED");
  await realApi.idle();
  await ensureTheme(page, "light");
  await expect(page.locator("html")).not.toHaveClass(/dark/);
  await captureEvidence(
    page,
    realApi,
    testInfo,
    "automation-authoring-light-desktop",
  );
  await ensureTheme(page, "dark");
  await expect(page.locator("html")).toHaveClass(/dark/);
  for (const viewport of [
    { width: 390, height: 844, name: "mobile-portrait" },
    { width: 768, height: 1024, name: "tablet-portrait" },
    { width: 844, height: 390, name: "mobile-landscape" },
  ]) {
    await page.setViewportSize(viewport);
    await captureEvidence(
      page,
      realApi,
      testInfo,
      `automation-authoring-dark-${viewport.name}`,
    );
  }
  const duplicate = await lifecycle(page, workflow.id, "duplicate");
  expect(duplicate.id).not.toBe(workflow.id);
  expect(duplicate.status).toBe("DRAFT");
  expect(duplicate.draft_graph.nodes).toHaveLength(7);
  await realApi.idle();
  expect((await lifecycle(page, duplicate.id, "archive")).status).toBe(
    "ARCHIVED",
  );
  await realApi.idle();
  expect(
    (
      await publicApi<AutomationWorkflowDTO>(
        page,
        context.organizationId,
        `/api/v1/automations/workflows/${workflow.id}`,
      )
    ).status,
  ).toBe("PAUSED");
  realApi.assertHealthy();
});

test("Customer executes both branches, approves the real waiting task and retries a failed path", async ({
  page,
  realApi,
}, testInfo) => {
  const context = await customerSetup(page, realApi, "execution");
  const workflow = await authorWorkflow(
    page,
    realApi,
    context,
    `Browser approval execution ${Date.now()}`,
  );
  await lifecycle(page, workflow.id, "activate");
  await realApi.idle();
  const started = await startRun(page, workflow.id, 5);
  const runUrl = page.url();
  const delayed = await waitForRun(page, context, started.id, "WAITING");
  expect(
    delayed.steps.some(
      (step) => step.node_type === "DELAY" && step.status === "WAITING",
    ),
  ).toBe(true);
  const waiting = await waitForRun(
    page,
    context,
    started.id,
    "WAITING_APPROVAL",
  );
  const approvalStep = waiting.steps.find(
    (step) => step.node_type === "APPROVAL",
  );
  const output = approvalStep?.output;
  const instanceId = requireIdentifier(
    output && typeof output === "object" && "approval_instance_id" in output
      ? output.approval_instance_id
      : null,
  );
  await captureEvidence(
    page,
    realApi,
    testInfo,
    "automation-waiting-for-human-approval",
  );
  await clickPortalNav(page, "customer-nav", "approvals");
  await expect(page.getByTestId("approvals-panel")).toBeVisible();
  await realApi.idle();
  await page.getByTestId(`open-review-btn-${instanceId}`).click();
  await expect(page.getByTestId("content-review-drawer")).toBeVisible();
  await realApi.idle();
  await page
    .getByTestId("review-action-comment-input")
    .fill("Approved in the isolated browser verification.");
  await uiCommand(
    page,
    `/api/v1/approvals/instances/${instanceId}/act`,
    "POST",
    () => page.getByTestId("review-approve-btn").click(),
  );
  await expect(page.getByText(/Workflow updated: status is now APPROVED\./i)).toBeVisible();
  await realApi.idle();
  await page.getByTestId("close-review-drawer").click();
  await expect(page.getByTestId("content-review-drawer")).toBeHidden();
  await realApi.idle();
  await page.goto(runUrl);
  await realApi.idle();
  const completed = await waitForRun(page, context, started.id, "COMPLETED");
  expect(completed.run.workflow_revision).toBe(workflow.revision);
  expect(
    ["TRIGGER", "CONDITION", "ACTION", "DELAY", "APPROVAL", "COMPLETE"].every(
      (type) =>
        completed.steps.some(
          (step) => step.node_type === type && step.status === "COMPLETED",
        ),
    ),
  ).toBe(true);
  await expect(
    page
      .getByTestId("automation-run-monitor")
      .getByText("COMPLETED", { exact: true })
      .first(),
  ).toBeVisible({ timeout: 15000 });
  await captureEvidence(
    page,
    realApi,
    testInfo,
    "automation-completed-approved-execution",
  );
  const rejected = await startRun(page, workflow.id, 1);
  const failed = await waitForRun(page, context, rejected.id, "FAILED");
  expect(failed.run.error_code).toBe("WORKFLOW_FAILURE");
  expect(
    failed.steps.some(
      (step) => step.node_type === "FAIL" && step.status === "COMPLETED",
    ),
  ).toBe(true);
  await expect(
    page
      .getByTestId("automation-run-monitor")
      .getByRole("button", { name: "Retry run", exact: true }),
  ).toBeVisible({ timeout: 15000 });
  const retried = await controlRun(page, rejected.id, "retry");
  expect(retried.retry_count).toBe(1);
  expect(
    (await waitForRun(page, context, rejected.id, "FAILED")).run.retry_count,
  ).toBe(1);
  await captureEvidence(
    page,
    realApi,
    testInfo,
    "automation-failed-branch-after-explicit-retry",
  );
  realApi.assertHealthy();
});

test("Customer pauses, reloads, resumes and cancels an actual delayed run while preserving its snapshot", async ({
  page,
  realApi,
}, testInfo) => {
  const context = await customerSetup(page, realApi, "controls", false);
  const workflow = await authorWorkflow(
    page,
    realApi,
    context,
    `Browser controlled execution ${Date.now()}`,
    "delay",
  );
  await lifecycle(page, workflow.id, "activate");
  await realApi.idle();
  const started = await startRun(page, workflow.id, 5);
  const runUrl = page.url();
  const waiting = await waitForRun(page, context, started.id, "WAITING");
  const condition = waiting.steps.find(
    (step) => step.node_type === "CONDITION",
  );
  expect(
    Boolean(
      condition?.output &&
      typeof condition.output === "object" &&
      "matched" in condition.output &&
      condition.output.matched === true,
    ),
  ).toBe(true);
  expect((await controlRun(page, started.id, "pause")).status).toBe("PAUSED");
  await expect(
    page
      .getByTestId("automation-run-monitor")
      .getByText("PAUSED", { exact: true }),
  ).toBeVisible();
  await expect(
    // Shared tables render a hidden mobile card list next to the desktop table, so the
    // rendered status copy is selected explicitly.
    page
      .getByTestId("automation-runs-table")
      .getByText("PAUSED", { exact: true })
      .filter({ visible: true })
      .first(),
  ).toBeVisible();
  await realApi.idle();
  await page.reload();
  await realApi.idle();
  await expect(
    page
      .getByTestId("automation-run-monitor")
      .getByText("PAUSED", { exact: true }),
  ).toBeVisible();
  expect(new URL(page.url()).searchParams.get("run")).toBe(started.id);
  await page
    .getByRole("button", { name: "Edit Long wait", exact: true })
    .click();
  await page.getByLabel(/^Step label/).fill("New draft delay label");
  const edited = await uiCommand<AutomationWorkflowDTO>(
    page,
    `/api/v1/automations/workflows/${workflow.id}`,
    "PUT",
    () => page.getByRole("button", { name: "Save draft", exact: true }).click(),
  );
  expect(edited.revision).toBe(workflow.revision + 1);
  await expect(
    page.getByTestId("automation-workflow-editor"),
  ).toContainText(`Saved revision ${edited.revision}`);
  await realApi.idle();
  await page.goto(runUrl);
  await realApi.idle();
  const snapshot = await publicApi<AutomationRunDetailDTO>(
    page,
    context.organizationId,
    `/api/v1/automations/runs/${started.id}`,
  );
  expect(snapshot.run.workflow_revision).toBe(workflow.revision);
  expect(
    snapshot.steps.some(
      (step) => step.node_type === "DELAY" && step.node_label === "Long wait",
    ),
  ).toBe(true);
  const monitor = page.getByTestId("automation-run-monitor");
  await expect(
    monitor.getByText("Long wait", { exact: true }).filter({ visible: true }).first(),
  ).toBeVisible();
  await expect(
    monitor.getByText("New draft delay label", { exact: true }).filter({ visible: true }),
  ).toHaveCount(0);
  expect((await controlRun(page, started.id, "resume")).status).toBe("QUEUED");
  await expect(
    monitor.getByRole("button", { name: "Cancel run", exact: true }),
  ).toBeVisible();
  await realApi.idle();
  expect((await controlRun(page, started.id, "cancel")).status).toBe(
    "CANCELLED",
  );
  await expect(monitor.getByText("CANCELLED", { exact: true })).toBeVisible();
  await expect(
    page
      .getByTestId("automation-runs-table")
      .getByText("CANCELLED", { exact: true })
      .filter({ visible: true })
      .first(),
  ).toBeVisible();
  await realApi.idle();
  await page.reload();
  await realApi.idle();
  await expect(
    page
      .getByTestId("automation-run-monitor")
      .getByText("CANCELLED", { exact: true }),
  ).toBeVisible();
  await expect(
    page
      .getByTestId("automation-run-monitor")
      .getByRole("button", { name: /^(Pause|Resume|Cancel|Retry) run$/ }),
  ).toHaveCount(0);
  await ensureTheme(page, "dark");
  await page.setViewportSize({ width: 390, height: 844 });
  await captureEvidence(
    page,
    realApi,
    testInfo,
    "automation-cancelled-immutable-run-dark-mobile",
  );
  realApi.assertHealthy();
});

async function assertCounts(
  page: Page,
  panel: Locator,
  data: AutomationAdminOverviewDTO,
): Promise<void> {
  const labels = [
    ["Workflows", "workflows"],
    ["Active workflows", "active_workflows"],
    ["Total runs", "total_runs"],
    ["Queued runs", "queued_runs"],
    ["Pending approvals", "pending_approvals"],
    ["Failed runs", "failed_runs"],
    ["Completed runs", "completed_runs"],
  ] as const;
  for (const [label, key] of labels) {
    expect(Number.isInteger(data[key]) && data[key] >= 0).toBe(true);
    await expect(
      panel
        .locator("dt")
        .filter({ hasText: new RegExp("^" + label + "$") })
        .locator("xpath=following-sibling::dd"),
    ).toHaveText(String(data[key]));
  }
  if (data.partial)
    await expect(panel.getByText(/Partial platform totals/)).toContainText(
      String(data.organizations_scanned),
    );
  else await expect(panel.getByText(/Partial platform totals/)).toHaveCount(0);
  await expect(panel.getByRole("table")).toHaveCount(0);
  await expect(panel.locator('button:not([data-testid="info-hint-trigger"])')).toHaveCount(1);
  await expect(
    panel.getByRole("button", { name: "Refresh totals", exact: true }),
  ).toBeVisible();
  await expect(page.getByTestId("admin-user-menu-trigger")).toBeVisible();
}

test("Administrator sees and refreshes actual platform automation aggregates without tenant editing", async ({
  page,
  realApi,
}, testInfo) => {
  await loginSeed(page, realApi, "admin");
  const environment = await publicApi<{
    environment_tier: string;
    sandbox_mode: boolean;
  }>(page, null, "/api/v1/platform/environment");
  expect({
    tier: environment.environment_tier,
    sandbox: environment.sandbox_mode,
  }).toEqual({ tier: "DEV", sandbox: true });
  const endpoint = "/api/v1/automations/admin/overview";
  const totals = await uiCommand<AutomationAdminOverviewDTO>(
    page,
    endpoint,
    "GET",
    () => clickPortalNav(page, "admin-nav", "automations"),
  );
  expect(Object.keys(totals).sort()).toEqual(
    [
      "workflows",
      "active_workflows",
      "total_runs",
      "queued_runs",
      "failed_runs",
      "completed_runs",
      "pending_approvals",
      "organizations_scanned",
      "partial",
    ].sort(),
  );
  const panel = page.getByTestId("admin-automation-monitor");
  await assertCounts(page, panel, totals);
  const refreshed = await uiCommand<AutomationAdminOverviewDTO>(
    page,
    endpoint,
    "GET",
    () =>
      panel
        .getByRole("button", { name: "Refresh totals", exact: true })
        .click(),
  );
  await assertCounts(page, panel, refreshed);
  await captureEvidence(
    page,
    realApi,
    testInfo,
    "automation-admin-actual-aggregate-totals",
    "admin",
  );
  await ensureTheme(page, "dark");
  await page.setViewportSize({ width: 390, height: 844 });
  await captureEvidence(
    page,
    realApi,
    testInfo,
    "automation-admin-aggregates-dark-mobile",
    "admin",
  );
  expect(new URL(page.url()).origin).toBe(localOrigin("ADMIN_URL").origin);
  realApi.assertHealthy();
});
