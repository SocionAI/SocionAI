import type { AutomationAdminOverviewDTO } from "@socion/ts-types";
import { ApiClientError, type RequestOptions } from "@socion/ui";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import React, { act } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { AdminAutomationMonitorPanel } from "../components/AdminAutomationMonitorPanel";
import { useAdminSessionStore } from "../store/session";

(
  globalThis as { IS_REACT_ACT_ENVIRONMENT?: boolean }
).IS_REACT_ACT_ENVIRONMENT = true;
const { mockApiRequest } = vi.hoisted(() => ({
  mockApiRequest:
    vi.fn<(path: string, options?: RequestOptions) => Promise<unknown>>(),
}));
vi.mock("../../../../packages/ui/src/api-client", async (importOriginal) => ({
  ...(await importOriginal<
    typeof import("../../../../packages/ui/src/api-client")
  >()),
  apiRequest: mockApiRequest,
}));

const endpoint = "/api/v1/automations/admin/overview";
const counts: AutomationAdminOverviewDTO = {
  workflows: 24,
  active_workflows: 12,
  total_runs: 142,
  queued_runs: 5,
  pending_approvals: 3,
  failed_runs: 2,
  completed_runs: 132,
  organizations_scanned: 8,
  partial: false,
};
const administrator = {
  id: "admin-fixture",
  email: "admin@example.invalid",
  full_name: "Fixture administrator",
  is_active: true,
  is_verified: true,
  is_platform_admin: true,
  platform_role: "SUPER_ADMIN",
};
let root: Root | null;
let container: HTMLDivElement;
let client: QueryClient;

function envelope(data: unknown) {
  return { success: true, data, meta: null };
}

async function settle(): Promise<void> {
  await act(async () => {
    await new Promise((resolve) => setTimeout(resolve, 35));
  });
}

async function mount(): Promise<void> {
  await act(async () => {
    root = createRoot(container);
    root.render(
      <QueryClientProvider client={client}>
        <AdminAutomationMonitorPanel />
      </QueryClientProvider>,
    );
  });
  await settle();
}

function total(label: string): string | null {
  const term = Array.from(container.querySelectorAll("dt")).find(
    (item) => item.textContent === label,
  );
  return term?.nextElementSibling?.textContent ?? null;
}

async function click(name: string): Promise<void> {
  const button = Array.from(container.querySelectorAll("button")).find(
    (item) => item.textContent?.trim() === name,
  );
  if (!button) throw new Error(`Missing monitoring action: ${name}`);
  await act(async () => {
    button.click();
  });
  await settle();
}

beforeEach(() => {
  localStorage.clear();
  useAdminSessionStore.setState({
    hydrated: true,
    user: administrator,
    activeOrgId: null,
    organizations: [],
    accessToken: null,
    refreshToken: null,
  });
  mockApiRequest.mockImplementation(async (path) => {
    if (path !== endpoint)
      throw new Error(
        "Unexpected tenant data request from the aggregate monitor.",
      );
    return envelope(counts);
  });
  client = new QueryClient({
    defaultOptions: { queries: { retryDelay: 0, gcTime: Infinity } },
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
  vi.resetAllMocks();
  vi.useRealTimers();
  localStorage.clear();
});

describe("Administrator automation aggregates", () => {
  it.each(["anonymous", "customer"] as const)(
    "makes no API request for an %s session",
    async (session) => {
      useAdminSessionStore.setState({
        user:
          session === "anonymous"
            ? null
            : {
                ...administrator,
                is_platform_admin: false,
                platform_role: "CUSTOMER",
              },
      });
      await mount();
      expect(mockApiRequest).not.toHaveBeenCalled();
      expect(container.querySelector('[role="alert"]')?.textContent).toContain(
        "Platform monitoring permission",
      );
      expect(container.querySelector("dl")).toBeNull();
    },
  );

  it("renders only the returned aggregate counts without tenant records or mutation controls", async () => {
    mockApiRequest.mockResolvedValue(
      envelope({
        ...counts,
        tenant_records: [
          {
            workflow_name: "Confidential tenant workflow",
            business_id: "private-business",
          },
        ],
        recent_runs: [{ id: "private-run" }],
      }),
    );
    await mount();
    expect(total("Workflows")).toBe("24");
    expect(total("Active workflows")).toBe("12");
    expect(total("Total runs")).toBe("142");
    expect(total("Queued runs")).toBe("5");
    expect(total("Pending approvals")).toBe("3");
    expect(total("Failed runs")).toBe("2");
    expect(total("Completed runs")).toBe("132");
    expect(container.textContent).not.toContain("Confidential tenant workflow");
    expect(container.textContent).not.toContain("private-business");
    expect(container.textContent).not.toContain("private-run");
    expect(container.querySelector("table")).toBeNull();
    expect(
      Array.from(
        container.querySelectorAll('button:not([aria-label^="About "])'),
      ).map((button) => button.textContent?.trim()),
    ).toEqual(["Refresh totals"]);
    expect(
      mockApiRequest.mock.calls.every(
        ([path, options]) =>
          path === endpoint &&
          (options?.method === undefined || options.method === "GET") &&
          !options?.organizationId,
      ),
    ).toBe(true);
  });

  it("marks bounded aggregates as partial and identifies the number of organizations scanned", async () => {
    mockApiRequest.mockResolvedValue(
      envelope({ ...counts, organizations_scanned: 500, partial: true }),
    );
    await mount();
    const notice = Array.from(
      container.querySelectorAll('[role="status"]'),
    ).find((element) =>
      element.textContent?.includes("Partial platform totals"),
    );
    expect(notice?.textContent).toContain("500 organizations");
    expect(notice?.textContent).toContain(
      "Additional organizations are not included",
    );
    expect(total("Workflows")).toBe("24");
  });

  it("shows a safe role restriction and stops retrying or polling after a forbidden response", async () => {
    vi.useFakeTimers({ toFake: ["setInterval", "clearInterval"] });
    mockApiRequest.mockRejectedValue(
      new ApiClientError(
        403,
        "PERMISSION_DENIED",
        "private SQL role and password detail",
      ),
    );
    await mount();
    expect(mockApiRequest).toHaveBeenCalledTimes(1);
    expect(container.querySelector('[role="alert"]')?.textContent).toContain(
      "Your platform role does not include automation monitoring",
    );
    expect(container.textContent).not.toContain("private SQL");
    expect(container.textContent).not.toContain("password");
    await act(async () => {
      await vi.advanceTimersByTimeAsync(15000);
    });
    await settle();
    expect(mockApiRequest).toHaveBeenCalledTimes(1);
  });

  it("recovers from a failed request through the shared retry control without exposing server errors", async () => {
    mockApiRequest.mockRejectedValue(
      new Error("SQL connection password=private"),
    );
    await mount();
    await settle();
    expect(container.querySelector('[role="alert"]')?.textContent).toContain(
      "load automation totals",
    );
    expect(container.textContent).not.toContain("SQL connection");
    expect(container.textContent).not.toContain("password");
    mockApiRequest.mockResolvedValue(envelope(counts));
    await click("Retry");
    expect(total("Total runs")).toBe("142");
    expect(container.querySelector('[role="alert"]')).toBeNull();
  });

  it("refreshes displayed counts using another read of the aggregate endpoint", async () => {
    await mount();
    expect(total("Failed runs")).toBe("2");
    mockApiRequest.mockResolvedValue(
      envelope({ ...counts, failed_runs: 4, total_runs: 144 }),
    );
    await click("Refresh totals");
    expect(total("Failed runs")).toBe("4");
    expect(total("Total runs")).toBe("144");
    expect(mockApiRequest).toHaveBeenCalledTimes(2);
    expect(mockApiRequest.mock.calls.every(([path]) => path === endpoint)).toBe(
      true,
    );
  });
});
