import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import React, { act } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, describe, expect, it, vi } from "vitest";
import PublicSystemStatusPage from "../app/status/page";

(globalThis as { IS_REACT_ACT_ENVIRONMENT?: boolean }).IS_REACT_ACT_ENVIRONMENT = true;

vi.mock("next/link", () => ({
  default: ({
    href,
    children,
    className,
    ...rest
  }: {
    href: string;
    children: React.ReactNode;
    className?: string;
    [key: string]: unknown;
  }) => (
    <a href={href} className={className} {...rest}>
      {children}
    </a>
  ),
}));

vi.mock("next/navigation", () => ({
  usePathname: () => "/status",
}));

const apiRequestMock = vi.fn();

vi.mock("@socion/ui", async () => {
  const actual = await vi.importActual<typeof import("@socion/ui")>("@socion/ui");
  return {
    ...actual,
    apiRequest: (...args: unknown[]) => apiRequestMock(...args),
  };
});

let container: HTMLDivElement | null = null;
let root: Root | null = null;

function mount(ui: React.ReactElement): HTMLDivElement {
  container = document.createElement("div");
  document.body.appendChild(container);
  root = createRoot(container);
  const client = new QueryClient({
    defaultOptions: { queries: { retry: false } },
  });
  act(() => {
    root?.render(<QueryClientProvider client={client}>{ui}</QueryClientProvider>);
  });
  return container;
}

afterEach(() => {
  if (root) {
    act(() => {
      root?.unmount();
    });
  }
  if (container && container.parentNode) {
    container.parentNode.removeChild(container);
  }
  root = null;
  container = null;
  apiRequestMock.mockReset();
});

async function flushPromises(): Promise<void> {
  await act(async () => {
    await new Promise((r) => setTimeout(r, 20));
  });
}

describe("Customer Portal /status page", () => {
  it("shows loading state then renders PENDING overall status when services are unchecked", async () => {
    let resolveFetch!: (val: unknown) => void;
    apiRequestMock.mockReturnValueOnce(
      new Promise((resolve) => {
        resolveFetch = resolve;
      }),
    );

    const host = mount(<PublicSystemStatusPage />);
    expect(host.textContent).toContain("Checking Platform Status...");

    resolveFetch({
      data: {
        overall_status: "PENDING",
        generated_at: "2026-12-26T17:50:00Z",
        services: [
          {
            service_key: "backend-api",
            display_name: "API Gateway",
            status: "PENDING",
            last_checked_at: null,
            historical_availability_pct: null,
          },
          {
            service_key: "web-customer",
            display_name: "Customer Portal",
            status: "PENDING",
            last_checked_at: null,
            historical_availability_pct: null,
          },
        ],
        active_incidents: [],
        resolved_incidents: [],
        scheduled_maintenance: [],
      },
    });
    await flushPromises();

    expect(host.textContent).toContain("Overall Status: Status Pending — Unable to Verify");
    expect(host.textContent).toContain("Workspace");
    expect(host.textContent).not.toContain("Admin Control Center");
    expect(host.textContent).not.toContain("Customer & Agency Portal");
  });

  it("renders ErrorState with working Retry, prevents duplicate simultaneous refresh, and formats timestamps", async () => {
    apiRequestMock.mockRejectedValueOnce(new Error("Network down"));
    const host = mount(<PublicSystemStatusPage />);
    await flushPromises();

    expect(host.textContent).toContain("Status feed currently unreachable");

    let resolveRetry!: (val: unknown) => void;
    apiRequestMock.mockReturnValueOnce(
      new Promise((resolve) => {
        resolveRetry = resolve;
      }),
    );

    const retryBtn = host.querySelector('[data-testid="error-state-retry"]') as HTMLButtonElement;
    expect(retryBtn).not.toBeNull();
    act(() => {
      retryBtn.click();
    });
    await flushPromises();

    const refreshBtn = Array.from(host.querySelectorAll("button")).find((b) =>
      b.textContent?.includes("Refreshing"),
    ) as HTMLButtonElement;
    expect(refreshBtn).toBeDefined();
    expect(refreshBtn.disabled).toBe(true);
    act(() => {
      refreshBtn.click();
    });
    expect(apiRequestMock).toHaveBeenCalledTimes(2);

    resolveRetry({
      data: {
        overall_status: "OPERATIONAL",
        generated_at: "2026-12-26T18:00:00Z",
        services: [
          {
            service_key: "backend-api",
            display_name: "API Gateway",
            status: "HEALTHY",
            last_checked_at: "2026-12-26T17:59:00Z",
            historical_availability_pct: 99.98,
          },
        ],
        active_incidents: [],
        resolved_incidents: [],
        scheduled_maintenance: [
          {
            id: "m1",
            title: "DB Index Maintenance",
            message: "Zero-downtime index rebuild.",
            status: "SCHEDULED",
            affected_services: ["backend-api"],
            scheduled_start_at: "2026-12-27T02:00:00Z",
            scheduled_end_at: "2026-12-27T03:00:00Z",
          },
        ],
      },
    });
    await flushPromises();

    expect(host.textContent).toContain("Overall Status: Operational");
    expect(host.textContent).toContain("99.98%");
    expect(host.textContent).toContain("DB Index Maintenance");
    expect(host.textContent).not.toContain("2026-12-27T02:00:00Z");
  });
});
