import { ApiClientError, type RequestOptions } from "@socion/ui";
import { webcrypto } from "node:crypto";
import type {
  AutomationCapabilitiesDTO,
  AutomationGraphDTO,
  AutomationRunDetailDTO,
  AutomationWorkflowDTO,
} from "@socion/ts-types";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import React, { act } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { AutomationWorkspacePanel } from "../components/automation/AutomationWorkspacePanel";
import { AutomationWorkflowEditor } from "../components/automation/AutomationWorkflowEditor";
import { AutomationRunMonitor } from "../components/automation/AutomationRunMonitor";
import { useCustomerSessionStore } from "../store/session";

(
  globalThis as { IS_REACT_ACT_ENVIRONMENT?: boolean }
).IS_REACT_ACT_ENVIRONMENT = true;
const { mockApiRequest, mockPaginatedRequest } = vi.hoisted(() => ({
  mockApiRequest:
    vi.fn<(path: string, options?: RequestOptions) => Promise<unknown>>(),
  mockPaginatedRequest:
    vi.fn<(path: string, options?: RequestOptions) => Promise<unknown>>(),
}));
vi.mock("../../../../packages/ui/src/api-client", async (importOriginal) => ({
  ...(await importOriginal<
    typeof import("../../../../packages/ui/src/api-client")
  >()),
  apiRequest: mockApiRequest,
  paginatedRequest: mockPaginatedRequest,
}));

const organizationId = "11111111-1111-4111-8111-111111111111";
const businessId = "22222222-2222-4222-8222-222222222222";
const workflowId = "33333333-3333-4333-8333-333333333333";
const runId = "44444444-4444-4444-8444-444444444444";
const graph: AutomationGraphDTO = {
  trigger: "manual",
  nodes: [
    {
      id: "start",
      type: "TRIGGER",
      label: "Start",
      config: {},
      next: "finish",
    },
    { id: "finish", type: "COMPLETE", label: "Complete", config: {} },
  ],
};
const workflow: AutomationWorkflowDTO = {
  id: workflowId,
  business_id: businessId,
  name: "Weekly review",
  description: "Review drafts safely",
  status: "DRAFT",
  revision: 7,
  active_revision: null,
  draft_graph: graph,
  owner_user_id: "user-1",
  created_at: "2026-12-01T10:00:00Z",
  updated_at: "2026-12-01T10:00:00Z",
};
const capabilities: AutomationCapabilitiesDTO = {
  triggers: [
    { key: "manual", label: "Manual start", available: true },
    {
      key: "schedule",
      label: "Scheduled start",
      available: false,
      reason: "Scheduling is unavailable in this workspace.",
    },
  ],
  actions: [
    { key: "notification", label: "Notify workspace", available: true },
  ],
  permissions: { view: true, manage: true, execute: true },
  limits: { max_nodes: 40, max_attempts: 3 },
};
let currentCapabilities = structuredClone(capabilities);
let root: Root | null;
let container: HTMLDivElement;
let client: QueryClient;

function runDetail(
  status = "COMPLETED",
  retryCount = 0,
): AutomationRunDetailDTO {
  return {
    run: {
      id: runId,
      workflow_id: workflowId,
      workflow_revision: 7,
      status,
      cursor: "finish",
      started_at: "2026-12-01T10:00:00Z",
      completed_at: status === "RUNNING" ? null : "2026-12-01T10:01:00Z",
      error_code: status === "FAILED" ? "INTERNAL_ERROR" : null,
      retry_count: retryCount,
      created_at: "2026-12-01T10:00:00Z",
    },
    steps: [
      {
        node_id: "finish",
        node_label: "Finish safely",
        node_type: "COMPLETE",
        status,
        attempts: 1,
        error_code: null,
        output: {
          confidential_note: "SQL connection password must remain private",
        },
        started_at: "2026-12-01T10:00:00Z",
        completed_at: status === "RUNNING" ? null : "2026-12-01T10:01:00Z",
      },
    ],
  };
}

function envelope(data: unknown) {
  return { success: true, data, meta: null };
}

function pagination(page: number, size: number, total: number) {
  return {
    page,
    page_size: size,
    total_items: total,
    total_pages: Math.ceil(total / size),
    has_next: page * size < total,
    has_previous: page > 1,
  };
}

async function apiResponse(
  path: string,
  options?: RequestOptions,
): Promise<unknown> {
  const pathname = new URL(path, "http://localhost").pathname;
  if (pathname === "/api/v1/automations/capabilities")
    return envelope(currentCapabilities);
  if (pathname === "/api/v1/automations/dashboard")
    return envelope({
      workflows: 1,
      total_runs: 0,
      active_workflows: 0,
      failed_runs: 0,
      pending_approvals: 0,
      completed_runs: 0,
      recent_runs: [],
    });
  if (pathname === `/api/v1/automations/workflows/${workflowId}`) {
    if (options?.method === "PUT")
      return envelope({ ...workflow, revision: 8 });
    return envelope(workflow);
  }
  if (pathname === `/api/v1/automations/runs/${runId}`)
    return envelope({
      run: {
        id: runId,
        workflow_id: workflowId,
        status: "COMPLETED",
        cursor: "finish",
        started_at: "2026-12-01T10:00:00Z",
        completed_at: "2026-12-01T10:01:00Z",
        error_code: null,
        retry_count: 0,
        created_at: "2026-12-01T10:00:00Z",
      },
      steps: [],
    });
  if (pathname === "/api/v1/automations/validate")
    return envelope({ valid: true });
  if (
    pathname === "/api/v1/automations/workflows" &&
    options?.method === "POST"
  )
    return envelope(workflow);
  throw new Error(
    `Unexpected automation API operation: ${options?.method ?? "GET"} ${pathname}`,
  );
}

async function paginatedResponse(
  path: string,
  options?: RequestOptions,
): Promise<unknown> {
  const pathname = new URL(path, "http://localhost").pathname;
  const page = Number(options?.query?.page ?? 1);
  const size = Number(options?.query?.page_size ?? 20);
  if (pathname === "/api/v1/businesses")
    return {
      items: [{ id: businessId, name: "Fixture business", status: "ACTIVE" }],
      pagination: pagination(page, size, 1),
    };
  if (pathname === "/api/v1/automations/workflows") {
    const items =
      page === 1
        ? Array.from({ length: size }, (_, index) => ({
            ...workflow,
            id:
              index === 0
                ? workflowId
                : `33333333-3333-4333-8333-${String(index).padStart(12, "0")}`,
            name: index === 0 ? "Weekly review" : `Review flow ${index + 1}`,
          }))
        : [{ ...workflow, name: "Follow-up flow" }];
    return { items, pagination: pagination(page, size, size + 1) };
  }
  if (pathname === "/api/v1/automations/runs")
    return { items: [], pagination: pagination(page, size, 0) };
  throw new Error(`Unexpected automation list: ${pathname}`);
}

async function mountComponent(node: React.ReactNode): Promise<void> {
  await act(async () => {
    root = createRoot(container);
    root.render(
      <QueryClientProvider client={client}>{node}</QueryClientProvider>,
    );
  });
  await settle();
}

async function mountWorkspace(): Promise<void> {
  await mountComponent(<AutomationWorkspacePanel />);
  await settle();
}

function button(name: string): HTMLButtonElement {
  const found = Array.from(container.querySelectorAll("button")).find(
    (item) =>
      (item.getAttribute("aria-label") ?? item.textContent)?.trim() === name,
  );
  if (!found) throw new Error(`Missing button: ${name}`);
  return found;
}

type Control = HTMLInputElement | HTMLSelectElement | HTMLTextAreaElement;
function control(label: string): Control {
  const direct = Array.from(
    container.querySelectorAll<Control>("input, select, textarea"),
  ).find((item) => item.getAttribute("aria-label") === label);
  if (direct) return direct;
  const wrapper = Array.from(container.querySelectorAll("label")).find(
    (item) => item.textContent?.replaceAll("*", "").trim() === label,
  );
  const found = wrapper?.htmlFor
    ? document.getElementById(wrapper.htmlFor)
    : wrapper?.querySelector("input, select, textarea");
  if (!(
    found instanceof HTMLInputElement ||
    found instanceof HTMLSelectElement ||
    found instanceof HTMLTextAreaElement
  ))
    throw new Error(`Missing labeled control: ${label}`);
  return found;
}

async function change(label: string, value: string): Promise<void> {
  const element = control(label);
  const prototype =
    element instanceof HTMLSelectElement
      ? HTMLSelectElement.prototype
      : element instanceof HTMLTextAreaElement
        ? HTMLTextAreaElement.prototype
        : HTMLInputElement.prototype;
  await act(async () => {
    Object.getOwnPropertyDescriptor(prototype, "value")?.set?.call(
      element,
      value,
    );
    element.dispatchEvent(
      new Event(element instanceof HTMLSelectElement ? "change" : "input", {
        bubbles: true,
      }),
    );
  });
}

async function click(name: string): Promise<void> {
  await act(async () => {
    button(name).click();
  });
  await settle();
}

async function submitEditor(): Promise<void> {
  const form = container.querySelector("form");
  expect(form).not.toBeNull();
  await act(async () => {
    form?.dispatchEvent(
      new Event("submit", { bubbles: true, cancelable: true }),
    );
  });
  await settle();
}

async function settle(): Promise<void> {
  await act(async () => {
    await new Promise((resolve) => setTimeout(resolve, 35));
  });
}

beforeEach(() => {
  vi.stubGlobal("crypto", webcrypto);
  window.history.replaceState(null, "", "/");
  localStorage.clear();
  currentCapabilities = structuredClone(capabilities);
  useCustomerSessionStore.setState({
    hydrated: true,
    activeOrgId: organizationId,
    accessToken: null,
    refreshToken: null,
    user: {
      id: "user-1",
      email: "owner@example.invalid",
      full_name: "Fixture owner",
      is_active: true,
      is_verified: true,
      is_platform_admin: false,
    },
    organizations: [
      {
        organization_id: organizationId,
        organization_name: "Fixture workspace",
        org_type: "STANDARD",
        role: "OWNER",
        status: "ACTIVE",
      },
    ],
  });
  mockApiRequest.mockImplementation(apiResponse);
  mockPaginatedRequest.mockImplementation(paginatedResponse);
  client = new QueryClient({
    defaultOptions: { queries: { retry: false }, mutations: { retry: false } },
  });
  root = null;
  container = document.createElement("div");
  document.body.appendChild(container);
});

afterEach(() => {
  act(() => root?.unmount());
  root = null;
  client.clear();
  container.remove();
  vi.restoreAllMocks();
  vi.unstubAllGlobals();
  vi.resetAllMocks();
  vi.useRealTimers();
  window.history.replaceState(null, "", "/");
  localStorage.clear();
});

describe("Customer automation workspace", () => {
  it("treats an actual capabilities403 as an access restriction without protected data requests or a futile retry", async () => {
    mockApiRequest.mockRejectedValue(
      new ApiClientError(
        403,
        "PERMISSION_DENIED",
        "Private SQL policy details",
      ),
    );
    await mountWorkspace();
    expect(container.querySelector('[role="alert"]')?.textContent).toMatch(
      /permission|access/i,
    );
    expect(container.textContent).not.toContain("Private SQL");
    expect(
      container.querySelector('[data-testid="error-state-retry"]'),
    ).toBeNull();
    expect(mockPaginatedRequest).not.toHaveBeenCalled();
    expect(
      mockApiRequest.mock.calls.every(
        ([path]) => path === "/api/v1/automations/capabilities",
      ),
    ).toBe(true);
  });

  it("restores the workflow and execution monitor from their URL identifiers", async () => {
    window.history.replaceState(
      null,
      "",
      `/?tab=automations&workflow=${workflowId}&run=${runId}`,
    );
    await mountWorkspace();
    expect(control("Workflow name").value).toBe("Weekly review");
    expect(
      container.querySelector('[data-testid="automation-run-monitor"]'),
    ).not.toBeNull();
    expect(mockPaginatedRequest).toHaveBeenCalledWith(
      "/api/v1/automations/runs",
      expect.objectContaining({
        organizationId,
        query: expect.objectContaining({ workflow_id: workflowId }),
      }),
    );
    expect(new URL(window.location.href).searchParams.get("run")).toBe(runId);
  });

  it("requires a discard decision before switching away from an unsaved workflow", async () => {
    window.history.replaceState(
      null,
      "",
      `/?tab=automations&workflow=${workflowId}`,
    );
    await mountWorkspace();
    await change("Workflow name", "Keep this unfinished draft");
    await click("New workflow");
    expect(container.querySelector('[role="dialog"]')).not.toBeNull();
    expect(new URL(window.location.href).searchParams.get("workflow")).toBe(
      workflowId,
    );
    await click("Cancel");
    expect(control("Workflow name").value).toBe("Keep this unfinished draft");
    await click("Back to all workflows");
    await click("Discard changes");
    expect(
      container.querySelector('[data-testid="automation-workflow-editor"]'),
    ).toBeNull();
    expect(new URL(window.location.href).searchParams.has("workflow")).toBe(
      false,
    );
  });

  it("replaces old organization rows even when the next organization capabilities are cached", async () => {
    const nextOrganizationId = "66666666-6666-4666-8666-666666666666";
    client.setQueryData(
      ["automation-capabilities", nextOrganizationId, "user-1"],
      capabilities,
    );
    mockPaginatedRequest.mockImplementation(async (path, options) =>
      options?.organizationId === nextOrganizationId
        ? {
            items: [{ ...workflow, name: "Second workspace workflow" }],
            pagination: pagination(1, 10, 1),
          }
        : paginatedResponse(path, options),
    );
    await mountWorkspace();
    expect(container.textContent).toContain("Weekly review");
    await act(async () => {
      useCustomerSessionStore.setState({ activeOrgId: nextOrganizationId });
    });
    await settle();
    await settle();
    expect(container.textContent).toContain("Second workspace workflow");
    expect(container.textContent).not.toContain("Weekly review");
    expect(mockPaginatedRequest).toHaveBeenCalledWith(
      "/api/v1/automations/workflows",
      expect.objectContaining({ organizationId: nextOrganizationId }),
    );
  });

  it("does not request protected workflow or run data when viewing is forbidden", async () => {
    currentCapabilities.permissions = {
      view: false,
      manage: false,
      execute: false,
    };
    await mountWorkspace();
    expect(mockPaginatedRequest).not.toHaveBeenCalled();
    expect(
      mockApiRequest.mock.calls.some(([path]) => path.endsWith("/dashboard")),
    ).toBe(false);
    expect(container.querySelector("table")).toBeNull();
    expect(
      Array.from(container.querySelectorAll("button")).some((button) =>
        /create workflow|new workflow|run workflow/i.test(
          button.textContent ?? "",
        ),
      ),
    ).toBe(false);
    expect(container.textContent).toMatch(/permission|access|available/i);
  });

  it("shows actual workflow rows but hides manage and execute controls for a viewer", async () => {
    currentCapabilities.permissions = {
      view: true,
      manage: false,
      execute: false,
    };
    await mountWorkspace();
    expect(container.querySelector("table")).not.toBeNull();
    expect(container.textContent).toContain("Weekly review");
    const buttons = Array.from(container.querySelectorAll("button"));
    expect(
      buttons.some((button) =>
        /create workflow|new workflow|run workflow|activate|archive|duplicate/i.test(
          button.textContent ?? "",
        ),
      ),
    ).toBe(false);
    expect(mockPaginatedRequest).toHaveBeenCalledWith(
      "/api/v1/automations/workflows",
      expect.objectContaining({ organizationId }),
    );
  });

  it("requests the next server page with the selected organization and preserves sort options", async () => {
    await mountWorkspace();
    const first = mockPaginatedRequest.mock.calls.find(
      ([path]) => path === "/api/v1/automations/workflows",
    )?.[1];
    const next = Array.from(
      container.querySelectorAll<HTMLButtonElement>(
        'button[aria-label="Next page"]',
      ),
    ).find((button) => !button.disabled);
    expect(next).toBeDefined();
    await act(async () => {
      next?.click();
    });
    await settle();
    expect(container.textContent).toContain("Follow-up flow");
    expect(mockPaginatedRequest).toHaveBeenCalledWith(
      "/api/v1/automations/workflows",
      expect.objectContaining({
        organizationId,
        query: expect.objectContaining({
          page: 2,
          page_size: first?.query?.page_size,
          sort_by: first?.query?.sort_by,
          sort_order: first?.query?.sort_order,
        }),
      }),
    );
  });

  it("offers recovery for failed workflow lists without exposing internal failure details", async () => {
    mockPaginatedRequest.mockRejectedValue(
      new Error("database password=private; SQL execution failed"),
    );
    await mountWorkspace();
    expect(container.textContent).not.toContain("password");
    expect(container.textContent).not.toContain("SQL execution");
    expect(container.textContent).toMatch(/could|unable|try again/i);
    expect(container.querySelector('[role="alert"]')).not.toBeNull();
  });
});

describe("Automation draft and execution contracts", () => {
  it("limits approval choices to active global or current-business workflows and blocks an unavailable saved choice", async () => {
    const globalId = "90000000-0000-4000-8000-000000000001";
    const currentId = "90000000-0000-4000-8000-000000000002";
    const savedInvalidId = "90000000-0000-4000-8000-000000000003";
    const otherId = "90000000-0000-4000-8000-000000000004";
    const inactiveId = "90000000-0000-4000-8000-000000000005";
    const choices = [
      {
        id: globalId,
        name: "Global approval",
        is_active: true,
        business_id: null,
      },
      {
        id: currentId,
        name: "Current business approval",
        is_active: true,
        business_id: businessId,
      },
      {
        id: savedInvalidId,
        name: "Previously saved inactive approval",
        is_active: false,
        business_id: businessId,
      },
      {
        id: otherId,
        name: "Other business approval",
        is_active: true,
        business_id: "aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa",
      },
      {
        id: inactiveId,
        name: "Inactive approval",
        is_active: false,
        business_id: null,
      },
    ];
    mockApiRequest.mockImplementation(async (path, options) =>
      path === "/api/v1/approvals/workflows"
        ? envelope(choices)
        : apiResponse(path, options),
    );
    const draft: AutomationGraphDTO = {
      trigger: "manual",
      nodes: [
        {
          id: "start",
          type: "TRIGGER",
          label: "Start",
          config: {},
          next: "review",
        },
        {
          id: "review",
          type: "APPROVAL",
          label: "Human review",
          config: { workflow_id: savedInvalidId },
          next: "finish",
        },
        { id: "finish", type: "COMPLETE", label: "Complete", config: {} },
      ],
    };
    await mountComponent(
      <AutomationWorkflowEditor
        workflow={{ ...workflow, draft_graph: draft }}
        capabilities={capabilities}
        onSaved={vi.fn()}
        onRun={vi.fn()}
      />,
    );
    await click("Edit Human review");
    const selector = control("Approval workflow") as HTMLSelectElement;
    const options = Array.from(selector.options);
    expect(
      options.some((option) => option.value === globalId && !option.disabled),
    ).toBe(true);
    expect(
      options.some((option) => option.value === currentId && !option.disabled),
    ).toBe(true);
    expect(
      options.some(
        (option) => option.value === otherId || option.value === inactiveId,
      ),
    ).toBe(false);
    expect(
      options.find((option) => option.value === savedInvalidId)?.disabled,
    ).toBe(true);
    expect(
      options.find((option) => option.value === savedInvalidId)?.textContent,
    ).toContain("unavailable");
    await submitEditor();
    expect(container.querySelector('[role="alert"]')?.textContent).toMatch(
      /approval workflow/i,
    );
    expect(
      mockApiRequest.mock.calls.some(
        ([, request]) => request?.method === "PUT",
      ),
    ).toBe(false);
    await change("Approval workflow", currentId);
    await submitEditor();
    expect(mockApiRequest).toHaveBeenCalledWith(
      `/api/v1/automations/workflows/${workflowId}`,
      expect.objectContaining({
        method: "PUT",
        body: expect.objectContaining({
          graph: expect.objectContaining({
            nodes: expect.arrayContaining([
              expect.objectContaining({
                type: "APPROVAL",
                config: { workflow_id: currentId },
              }),
            ]),
          }),
        }),
      }),
    );
  });

  it("reuses the actual intent UUID after a transport failure and renews it after a successful run request", async () => {
    const keys: string[] = [];
    const onRun = vi.fn();
    mockApiRequest.mockImplementation(async (path, options) => {
      if (path !== `/api/v1/automations/workflows/${workflowId}/runs`)
        return apiResponse(path, options);
      keys.push(new Headers(options?.headers).get("Idempotency-Key") ?? "");
      if (keys.length === 1)
        throw new TypeError("Transport failed before a response was received");
      return envelope(runDetail("QUEUED").run);
    });
    await mountComponent(
      <AutomationWorkflowEditor
        workflow={{ ...workflow, status: "ACTIVE", active_revision: 7 }}
        capabilities={capabilities}
        onSaved={vi.fn()}
        onRun={onRun}
      />,
    );
    await click("Run workflow");
    await click("Start run");
    expect(onRun).not.toHaveBeenCalled();
    expect(keys[0]).toMatch(
      /^[a-f0-9]{8}-[a-f0-9]{4}-[a-f0-9]{4}-[a-f0-9]{4}-[a-f0-9]{12}$/i,
    );
    await click("Start run");
    expect(keys[1]).toBe(keys[0]);
    expect(onRun).toHaveBeenCalledTimes(1);
    await click("Run workflow");
    await click("Start run");
    expect(keys[2]).toMatch(
      /^[a-f0-9]{8}-[a-f0-9]{4}-[a-f0-9]{4}-[a-f0-9]{4}-[a-f0-9]{12}$/i,
    );
    expect(keys[2]).not.toBe(keys[1]);
    expect(onRun).toHaveBeenCalledTimes(2);
    const starts = mockApiRequest.mock.calls.filter(([path]) =>
      path.endsWith(`/${workflowId}/runs`),
    );
    expect(starts).toHaveLength(3);
    expect(
      starts.every(
        ([, options]) =>
          JSON.stringify(options?.body) === JSON.stringify({ facts: {} }),
      ),
    ).toBe(true);
  });

  it("requires business scope and a valid name, and sends an empty description as a string", async () => {
    await mountComponent(
      <AutomationWorkflowEditor
        workflow={null}
        capabilities={capabilities}
        onSaved={vi.fn()}
        onRun={vi.fn()}
      />,
    );
    expect((control("Workflow name") as HTMLInputElement).minLength).toBe(2);
    expect((control("Workflow name") as HTMLInputElement).maxLength).toBe(160);
    expect((control("Description") as HTMLTextAreaElement).maxLength).toBe(
      1000,
    );
    expect((control("Business") as HTMLSelectElement).required).toBe(true);
    await change("Workflow name", "Valid workflow");
    await submitEditor();
    expect(container.querySelector('[role="alert"]')?.textContent).toContain(
      "Choose a business",
    );
    expect(
      mockApiRequest.mock.calls.some(
        ([path, options]) =>
          path.endsWith("/workflows") && options?.method === "POST",
      ),
    ).toBe(false);
    await change("Business", businessId);
    await change("Workflow name", "X");
    await submitEditor();
    expect(container.querySelector('[role="alert"]')?.textContent).toContain(
      "between two and 160",
    );
    expect(
      mockApiRequest.mock.calls.some(
        ([path, options]) =>
          path.endsWith("/workflows") && options?.method === "POST",
      ),
    ).toBe(false);
    await change("Workflow name", "Valid workflow");
    await submitEditor();
    expect(mockApiRequest).toHaveBeenCalledWith(
      "/api/v1/automations/workflows",
      expect.objectContaining({
        method: "POST",
        body: expect.objectContaining({
          business_id: businessId,
          name: "Valid workflow",
          description: "",
        }),
      }),
    );
  });

  it("can choose a business from a later server page instead of a fixed initial subset", async () => {
    mockPaginatedRequest.mockImplementation(async (path, options) => {
      if (path !== "/api/v1/businesses")
        return paginatedResponse(path, options);
      const page = Number(options?.query?.page ?? 1);
      return {
        items:
          page === 1
            ? Array.from({ length: 10 }, (_, index) => ({
                id: `88888888-8888-4888-8888-${String(index).padStart(12, "0")}`,
                name: `Earlier business ${index + 1}`,
                status: "ACTIVE",
              }))
            : [{ id: businessId, name: "Fixture business", status: "ACTIVE" }],
        pagination: pagination(page, 10, 11),
      };
    });
    await mountComponent(
      <AutomationWorkflowEditor
        workflow={null}
        capabilities={capabilities}
        onSaved={vi.fn()}
        onRun={vi.fn()}
      />,
    );
    expect(
      Array.from((control("Business") as HTMLSelectElement).options).some(
        (option) => option.value === businessId,
      ),
    ).toBe(false);
    const businessChoices = container.querySelector(
      '[aria-label="Business choices"]',
    );
    const next = businessChoices?.querySelector<HTMLButtonElement>(
      'button[aria-label="Next page"]',
    );
    expect(next?.disabled).toBe(false);
    await act(async () => {
      next?.click();
    });
    await settle();
    await change("Business", businessId);
    expect(control("Business").value).toBe(businessId);
    expect(mockPaginatedRequest).toHaveBeenCalledWith(
      "/api/v1/businesses",
      expect.objectContaining({
        organizationId,
        query: expect.objectContaining({ page: 2 }),
      }),
    );
  });

  it("creates a named draft with the chosen business and an idempotent request", async () => {
    const onSaved = vi.fn();
    await mountComponent(
      <AutomationWorkflowEditor
        workflow={null}
        capabilities={capabilities}
        onSaved={onSaved}
        onRun={vi.fn()}
      />,
    );
    await change("Workflow name", "Daily review");
    await change("Business", businessId);
    await change("Description", "Review before publishing");
    await submitEditor();
    expect(mockApiRequest).toHaveBeenCalledWith(
      "/api/v1/automations/workflows",
      expect.objectContaining({
        method: "POST",
        organizationId,
        includeIdempotencyKey: true,
        body: expect.objectContaining({
          name: "Daily review",
          business_id: businessId,
          description: "Review before publishing",
          graph: expect.objectContaining({
            trigger: "manual",
            nodes: expect.arrayContaining([
              expect.objectContaining({ type: "TRIGGER" }),
              expect.objectContaining({ type: "COMPLETE" }),
            ]),
          }),
        }),
      }),
    );
    expect(onSaved).toHaveBeenCalledWith(workflow);
    expect(container.querySelector('[role="status"]')?.textContent).toContain(
      "draft saved",
    );
  });

  it("saves edits against the loaded revision while retaining fixed business scope", async () => {
    const onSaved = vi.fn();
    await mountComponent(
      <AutomationWorkflowEditor
        workflow={workflow}
        capabilities={capabilities}
        onSaved={onSaved}
        onRun={vi.fn()}
      />,
    );
    expect(control("Business").matches(":disabled")).toBe(true);
    await change("Workflow name", "Updated weekly review");
    await submitEditor();
    expect(mockApiRequest).toHaveBeenCalledWith(
      `/api/v1/automations/workflows/${workflowId}`,
      expect.objectContaining({
        method: "PUT",
        organizationId,
        includeIdempotencyKey: true,
        body: expect.objectContaining({
          expected_revision: 7,
          name: "Updated weekly review",
          graph,
        }),
      }),
    );
    expect(onSaved).toHaveBeenCalledWith(
      expect.objectContaining({ revision: 8 }),
    );
  });

  it("blocks incomplete branches before sending graph validation to the server", async () => {
    const invalid: AutomationGraphDTO = {
      trigger: "manual",
      nodes: [
        {
          id: "start",
          type: "TRIGGER",
          label: "Start",
          config: {},
          next: "decide",
        },
        {
          id: "decide",
          type: "CONDITION",
          label: "Decide",
          config: {
            mode: "all",
            rules: [{ field: "rating", operator: "gte", value: 4 }],
          },
          on_true: "finish",
        },
        { id: "finish", type: "COMPLETE", label: "Complete", config: {} },
      ],
    };
    await mountComponent(
      <AutomationWorkflowEditor
        workflow={{ ...workflow, draft_graph: invalid }}
        capabilities={capabilities}
        onSaved={vi.fn()}
        onRun={vi.fn()}
      />,
    );
    await click("Validate workflow");
    expect(container.querySelector('[role="alert"]')?.textContent).toContain(
      "Connect both condition branches",
    );
    expect(
      mockApiRequest.mock.calls.some(
        ([path]) => path === "/api/v1/automations/validate",
      ),
    ).toBe(false);
  });

  it("preserves unsaved input and offers revision recovery without leaking server details", async () => {
    mockApiRequest.mockImplementation(async (path, options) => {
      if (options?.method === "PUT")
        throw new ApiClientError(
          409,
          "CONFLICT_ERROR",
          "SQL database password=private",
        );
      return apiResponse(path, options);
    });
    const onSaved = vi.fn();
    await mountComponent(
      <AutomationWorkflowEditor
        workflow={workflow}
        capabilities={capabilities}
        onSaved={onSaved}
        onRun={vi.fn()}
      />,
    );
    await change("Workflow name", "Keep this local draft");
    await submitEditor();
    expect(control("Workflow name").value).toBe("Keep this local draft");
    expect(container.querySelector('[role="alert"]')?.textContent).toMatch(
      /another|reload|newer|changed/i,
    );
    expect(container.textContent).not.toContain("SQL database");
    expect(container.textContent).not.toContain("password");
    expect(onSaved).not.toHaveBeenCalled();
  });

  it("keeps workflow execution hidden for viewers and disabled while an executable draft is dirty", async () => {
    const active = {
      ...workflow,
      status: "ACTIVE" as const,
      active_revision: 7,
    };
    await mountComponent(
      <AutomationWorkflowEditor
        workflow={active}
        capabilities={capabilities}
        onSaved={vi.fn()}
        onRun={vi.fn()}
      />,
    );
    await change("Workflow name", "Unsaved revision");
    expect(button("Run workflow").disabled).toBe(true);
    act(() => root?.unmount());
    root = null;
    await mountComponent(
      <AutomationWorkflowEditor
        workflow={active}
        capabilities={{
          ...capabilities,
          permissions: { view: true, manage: false, execute: false },
        }}
        onSaved={vi.fn()}
        onRun={vi.fn()}
      />,
    );
    expect(
      Array.from(container.querySelectorAll("button")).some(
        (item) => item.textContent?.trim() === "Run workflow",
      ),
    ).toBe(false);
    expect(control("Workflow name").matches(":disabled")).toBe(true);
  });

  it("keeps local edits until an explicitly confirmed saved-workflow reload succeeds", async () => {
    let failReload = true;
    const refreshed = {
      ...workflow,
      revision: 9,
      name: "Refreshed server draft",
    };
    mockApiRequest.mockImplementation(async (path, options) => {
      if (path === `/api/v1/automations/workflows/${workflowId}`) {
        if (failReload) throw new Error("Private connection failure");
        return envelope(refreshed);
      }
      return apiResponse(path, options);
    });
    const onSaved = vi.fn();
    await mountComponent(
      <AutomationWorkflowEditor
        workflow={workflow}
        capabilities={capabilities}
        onSaved={onSaved}
        onRun={vi.fn()}
      />,
    );
    await change("Workflow name", "Keep my local changes");
    await click("Reload saved draft");
    expect(container.querySelector('[role="dialog"]')).not.toBeNull();
    expect(mockApiRequest).not.toHaveBeenCalled();
    await click("Cancel");
    expect(control("Workflow name").value).toBe("Keep my local changes");
    await click("Reload saved draft");
    await click("Reload saved workflow");
    expect(control("Workflow name").value).toBe("Keep my local changes");
    expect(container.querySelector('[role="alert"]')?.textContent).toContain(
      "local changes are still here",
    );
    expect(onSaved).not.toHaveBeenCalled();
    failReload = false;
    await click("Reload saved draft");
    await click("Reload saved workflow");
    expect(control("Workflow name").value).toBe("Refreshed server draft");
    expect(onSaved).toHaveBeenCalledWith(refreshed);
    expect(mockApiRequest).toHaveBeenCalledWith(
      `/api/v1/automations/workflows/${workflowId}`,
      expect.objectContaining({ organizationId }),
    );
  });

  it("rejects unsupported facts and sends typed allowed facts only after explicit execution", async () => {
    const onRun = vi.fn();
    mockApiRequest.mockImplementation(async (path, options) =>
      path === `/api/v1/automations/workflows/${workflowId}/runs`
        ? envelope(runDetail("QUEUED").run)
        : apiResponse(path, options),
    );
    await mountComponent(
      <AutomationWorkflowEditor
        workflow={{ ...workflow, status: "ACTIVE", active_revision: 7 }}
        capabilities={capabilities}
        onSaved={vi.fn()}
        onRun={onRun}
      />,
    );
    await click("Run workflow");
    await change("Run facts new field name", "unsupported_fact");
    await click("Add field");
    await click("Start run");
    expect(container.querySelector('[role="alert"]')?.textContent).toContain(
      "supported run facts",
    );
    expect(
      mockApiRequest.mock.calls.some(([path]) =>
        path.endsWith(`/${workflowId}/runs`),
      ),
    ).toBe(false);
    await click("Remove Run facts field unsupported_fact");
    await change("Run facts new field name", "rating");
    await click("Add field");
    await change("Run facts: rating value type", "number");
    await change("Run facts: rating value", "5");
    await click("Start run");
    expect(mockApiRequest).toHaveBeenCalledWith(
      `/api/v1/automations/workflows/${workflowId}/runs`,
      expect.objectContaining({
        method: "POST",
        organizationId,
        includeIdempotencyKey: true,
        body: { facts: { rating: 5 } },
      }),
    );
    expect(onRun).toHaveBeenCalledWith(
      expect.objectContaining({ status: "QUEUED", workflow_id: workflowId }),
    );
  });
});

describe("Automation run monitoring", () => {
  it("does not offer retry for a blocked execution", async () => {
    mockApiRequest.mockImplementation(async (path, options) =>
      path === `/api/v1/automations/runs/${runId}`
        ? envelope(runDetail("BLOCKED"))
        : apiResponse(path, options),
    );
    await mountComponent(
      <AutomationRunMonitor runId={runId} capabilities={capabilities} />,
    );
    expect(container.textContent).toContain("BLOCKED");
    expect(
      Array.from(container.querySelectorAll("button")).some(
        (item) => item.textContent?.trim() === "Retry run",
      ),
    ).toBe(false);
  });

  it("prevents replay of an action whose external outcome is uncertain", async () => {
    const uncertain = runDetail("FAILED");
    uncertain.steps[0] = {
      ...uncertain.steps[0]!,
      node_type: "ACTION",
      error_code: "ACTION_OUTCOME_UNCERTAIN",
    };
    mockApiRequest.mockImplementation(async (path, options) =>
      path === `/api/v1/automations/runs/${runId}`
        ? envelope(uncertain)
        : apiResponse(path, options),
    );
    await mountComponent(
      <AutomationRunMonitor runId={runId} capabilities={capabilities} />,
    );
    expect(button("Retry run").disabled).toBe(true);
    expect(container.textContent).toMatch(/review|uncertain/i);
    expect(container.textContent).not.toContain("ACTION_OUTCOME_UNCERTAIN");
  });

  it("shows safe step status while withholding raw outputs and internal error details", async () => {
    mockApiRequest.mockImplementation(async (path, options) =>
      path === `/api/v1/automations/runs/${runId}`
        ? envelope(runDetail("FAILED"))
        : apiResponse(path, options),
    );
    await mountComponent(
      <AutomationRunMonitor runId={runId} capabilities={capabilities} />,
    );
    expect(container.textContent).toContain("Finish safely");
    expect(container.textContent).toContain("Workflow revision 7");
    expect(container.textContent).toContain("FAILED");
    expect(container.textContent).not.toContain("INTERNAL_ERROR");
    expect(container.textContent).not.toContain("confidential_note");
    expect(container.textContent).not.toContain("SQL connection");
    expect(container.textContent).not.toContain("password");
  });

  it("offers safe recovery when run details cannot be loaded", async () => {
    mockApiRequest.mockRejectedValue(
      new Error("private SQL error and password"),
    );
    await mountComponent(
      <AutomationRunMonitor runId={runId} capabilities={capabilities} />,
    );
    expect(container.textContent).toContain("load this run");
    expect(container.textContent).not.toContain("private SQL");
    expect(container.textContent).not.toContain("password");
    expect(container.querySelector('[role="alert"]')).not.toBeNull();
  });

  it("requires confirmation for cancellation and sends an idempotent control request", async () => {
    let status = "RUNNING";
    mockApiRequest.mockImplementation(async (path, options) => {
      if (path === `/api/v1/automations/runs/${runId}/control`) {
        status = "CANCELLED";
        return envelope(runDetail(status).run);
      }
      if (path === `/api/v1/automations/runs/${runId}`)
        return envelope(runDetail(status));
      return apiResponse(path, options);
    });
    await mountComponent(
      <AutomationRunMonitor runId={runId} capabilities={capabilities} />,
    );
    await click("Cancel run");
    expect(container.querySelector('[role="dialog"]')).not.toBeNull();
    expect(
      mockApiRequest.mock.calls.some(([path]) => path.endsWith("/control")),
    ).toBe(false);
    await click("Cancel");
    expect(
      mockApiRequest.mock.calls.some(([path]) => path.endsWith("/control")),
    ).toBe(false);
    await click("Cancel run");
    await click("Confirm run change");
    expect(mockApiRequest).toHaveBeenCalledWith(
      `/api/v1/automations/runs/${runId}/control`,
      expect.objectContaining({
        method: "POST",
        organizationId,
        includeIdempotencyKey: true,
        body: { action: "cancel" },
      }),
    );
    expect(container.textContent).toContain("CANCELLED");
  });

  it("disables exhausted retries and hides execution controls for read-only access", async () => {
    mockApiRequest.mockImplementation(async (path, options) =>
      path === `/api/v1/automations/runs/${runId}`
        ? envelope(runDetail("FAILED", 3))
        : apiResponse(path, options),
    );
    await mountComponent(
      <AutomationRunMonitor runId={runId} capabilities={capabilities} />,
    );
    expect(button("Retry run").disabled).toBe(true);
    act(() => root?.unmount());
    root = null;
    await mountComponent(
      <AutomationRunMonitor
        runId={runId}
        capabilities={{
          ...capabilities,
          permissions: { view: true, manage: false, execute: false },
        }}
      />,
    );
    expect(
      Array.from(container.querySelectorAll("button")).some((item) =>
        /Retry run|Pause run|Resume run|Cancel run/.test(
          item.textContent ?? "",
        ),
      ),
    ).toBe(false);
  });

  it("stops automatic status requests when a running execution becomes terminal", async () => {
    vi.useFakeTimers({ toFake: ["setInterval", "clearInterval"] });
    let detailCalls = 0;
    mockApiRequest.mockImplementation(async (path, options) => {
      if (path === `/api/v1/automations/runs/${runId}`) {
        detailCalls += 1;
        return envelope(runDetail(detailCalls === 1 ? "RUNNING" : "COMPLETED"));
      }
      return apiResponse(path, options);
    });
    await mountComponent(
      <AutomationRunMonitor runId={runId} capabilities={capabilities} />,
    );
    expect(detailCalls).toBe(1);
    await act(async () => {
      await vi.advanceTimersByTimeAsync(2100);
    });
    await settle();
    expect(detailCalls).toBe(2);
    expect(container.textContent).toContain("COMPLETED");
    await act(async () => {
      await vi.advanceTimersByTimeAsync(10000);
    });
    await settle();
    expect(detailCalls).toBe(2);
  });
});
