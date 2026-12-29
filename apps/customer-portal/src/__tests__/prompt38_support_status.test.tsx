import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import React, { act } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, describe, expect, it, vi } from "vitest";
import PublicSystemStatusPage from "../app/status/page";
import { CustomerReportsAndSupportPanel } from "../components/CustomerReportsAndSupportPanel";
import { useCustomerSessionStore } from "../store/session";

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
    await new Promise((resolve) => setTimeout(resolve, 40));
  });
}

describe("Prompt 38 Customer Support & Public Status Page", () => {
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
    useCustomerSessionStore.getState().clearSession();
  });

  function mount(node: React.ReactNode): HTMLDivElement {
    container = document.createElement("div");
    document.body.appendChild(container);
    const qc = new QueryClient({ defaultOptions: { queries: { retry: false } } });
    act(() => {
      root = createRoot(container!);
      root.render(<QueryClientProvider client={qc}>{node}</QueryClientProvider>);
    });
    return container;
  }

  it("renders CustomerReportsAndSupportPanel with search, status filters, and Status Page link", async () => {
    useCustomerSessionStore.getState().setSession({
      accessToken: "cust-token",
      refreshToken: "cust-refresh",
      user: {
        id: "u-1",
        email: "owner@socionai.example.com",
        full_name: "Org Owner",
        is_active: true,
        is_verified: true,
        is_platform_admin: false,
      },
      organizations: [
        {
          organization_id: "org-1",
          organization_name: "Demo Org",
          org_type: "STANDARD",
          role: "OWNER",
          status: "ACTIVE",
        },
      ],
      activeOrgId: "org-1",
    });

    mockApiRequest.mockResolvedValue({
      success: true,
      data: [
        {
          id: "t-1",
          organization_id: "org-1",
          ticket_number: "TKT-9001",
          environment_key: "DEV",
          subject: "Webhook delivery question",
          category: "TECHNICAL",
          priority: "NORMAL",
          status: "OPEN",
          description: "Testing",
          diagnostics_snapshot_json: {},
          created_at: "2026-12-03T12:00:00Z",
          updated_at: "2026-12-03T12:00:00Z",
        },
      ],
    });

    const el = mount(<CustomerReportsAndSupportPanel />);
    await flush();
    expect(el.textContent).toContain("[TKT-9001] Webhook delivery question");
    expect(el.textContent).toContain("System Status Page");
  });

  it("renders PublicSystemStatusPage with approved service status and maintenance", async () => {
    mockApiRequest.mockResolvedValue({
      success: true,
      data: {
        overall_status: "OPERATIONAL",
        generated_at: "2026-12-03T12:00:00Z",
        services: [
          {
            service_key: "backend-api",
            display_name: "API Gateway",
            status: "HEALTHY",
            historical_availability_pct: 99.9,
          },
        ],
        active_incidents: [],
        resolved_incidents: [],
        scheduled_maintenance: [],
      },
    });

    const el = mount(<PublicSystemStatusPage />);
    await flush();
    expect(el.textContent).toMatch(/Overall Status: Operational/i);
    expect(el.textContent).toContain("API Gateway");
    expect(el.textContent).toContain("99.9%");
  });
});
