import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import React, { act } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, describe, expect, it, vi } from "vitest";
import { AdminCrmPanel } from "../components/AdminCrmPanel";
import { useAdminSessionStore } from "../store/session";

(globalThis as { IS_REACT_ACT_ENVIRONMENT?: boolean }).IS_REACT_ACT_ENVIRONMENT = true;

const { mockApiRequest } = vi.hoisted(() => ({
  mockApiRequest: vi.fn(),
}));

vi.mock("@socion/ui", async (importOriginal) => {
  const actual = await importOriginal<typeof import("@socion/ui")>();
  return {
    ...actual,
    apiRequest: mockApiRequest,
  };
});

async function flush(): Promise<void> {
  await act(async () => {
    await new Promise((r) => setTimeout(r, 40));
  });
}

describe("Admin CRM Governance Panel", () => {
  let root: Root | null = null;
  let container: HTMLDivElement | null = null;

  afterEach(() => {
    if (root) {
      act(() => {
        root?.unmount();
      });
      root = null;
    }
    if (container) {
      container.remove();
      container = null;
    }
    vi.clearAllMocks();
    useAdminSessionStore.getState().clearSession();
  });

  it("renders aggregate non-PII CRM governance metrics without console errors", async () => {
    const consoleErr = vi.spyOn(console, "error").mockImplementation(() => {});
    mockApiRequest.mockResolvedValue({
      success: true,
      data: {
        organizations_total: 4,
        crm_enabled_organizations: 3,
        total_contacts: 142,
        total_leads: 58,
        qualified_leads: 21,
        converted_leads: 14,
        total_opportunities: 19,
        won_opportunities: 7,
        active_pipelines: 4,
        active_segments: 9,
        import_jobs_total: 3,
        export_jobs_total: 5,
        privacy_notice: "Aggregated non-PII CRM governance counts across active organizations.",
      },
    });

    useAdminSessionStore.setState({
      accessToken: "admin-tok",
      hydrated: true,
      user: {
        id: "admin-1",
        email: "admin@socionai.example.com",
        full_name: "Platform Admin",
        is_active: true,
        is_verified: true,
        is_platform_admin: true,
        platform_role: "SUPER_ADMIN",
      },
    });

    container = document.createElement("div");
    document.body.appendChild(container);
    const qc = new QueryClient({ defaultOptions: { queries: { retry: false } } });
    const el = container;
    act(() => {
      root = createRoot(el);
      root.render(
        <QueryClientProvider client={qc}>
          <AdminCrmPanel />
        </QueryClientProvider>,
      );
    });
    await flush();

    expect(el.querySelector('[data-testid="admin-crm-panel"]')).toBeTruthy();
    expect(el.querySelector('[data-testid="admin-crm-orgs"]')?.textContent).toContain("3 / 4");
    expect(el.querySelector('[data-testid="admin-crm-contacts"]')?.textContent).toContain("142");
    expect(el.querySelector('[data-testid="admin-crm-leads"]')?.textContent).toContain("58 (21 / 14)");
    expect(el.querySelector('[data-testid="admin-crm-opps"]')?.textContent).toContain("19 (7)");
    expect(consoleErr).not.toHaveBeenCalled();
    consoleErr.mockRestore();
  });
});
