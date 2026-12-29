import type { RequestOptions } from "@socion/ui";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import React, { act } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { AdminBiPanel } from "../components/AdminBiPanel";
import { useAdminSessionStore } from "../store/session";

(globalThis as { IS_REACT_ACT_ENVIRONMENT?: boolean }).IS_REACT_ACT_ENVIRONMENT = true;

const { mockApiRequest } = vi.hoisted(() => ({
  mockApiRequest: vi.fn<(path: string, options?: RequestOptions) => Promise<unknown>>(),
}));

vi.mock("../../../../packages/ui/src/api-client", async (importOriginal) => ({
  ...(await importOriginal<typeof import("../../../../packages/ui/src/api-client")>()),
  apiRequest: mockApiRequest,
}));

let root: Root | null = null;
let container: HTMLDivElement;
let client: QueryClient;

describe("AdminBiPanel", () => {
  beforeEach(() => {
    container = document.createElement("div");
    document.body.appendChild(container);
    client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
    useAdminSessionStore.setState({
      user: {
        id: "admin-1",
        email: "admin@socionai.example.com",
        full_name: "Platform Admin",
        is_active: true,
        is_verified: true,
        is_platform_admin: true,
        platform_role: "SUPER_ADMIN",
      },
      accessToken: "adm-tok",
      hydrated: true,
    });
    mockApiRequest.mockResolvedValue({
      success: true,
      data: {
        generated_at: "2026-06-10T10:00:00Z",
        period_start: "2026-05-11",
        period_end: "2026-06-10",
        registered_organizations: 12,
        active_tenants: 11,
        active_subscriptions: 9,
        connected_social_accounts: 38,
        connected_accounts_by_platform: [{ provider_key: "gbp", count: 14 }],
        integration_health_summary: [{ health_status: "HEALTHY", count: 36 }],
        analytics_sync_activity: {
          total_runs: 45,
          succeeded: 44,
          failed: 1,
          records_processed: 1200,
        },
        report_generation_activity: {
          total_exports: 19,
          by_format: { PDF: 12, XLSX: 7 },
          report_storage_bytes: 20480,
        },
        ai_usage_summary: { total_requests: 30, sandbox_requests: 30, total_tokens: 9500 },
        storage_consumption_bytes: 51200,
        recent_sync_runs: [],
      },
    });
  });

  afterEach(async () => {
    if (root) {
      await act(async () => {
        root?.unmount();
      });
      root = null;
    }
    container.remove();
    client.clear();
  });

  it("renders cross-tenant platform BI counts cleanly", async () => {
    await act(async () => {
      root = createRoot(container);
      root.render(
        <QueryClientProvider client={client}>
          <AdminBiPanel />
        </QueryClientProvider>,
      );
    });
    await act(async () => {
      await new Promise((r) => setTimeout(r, 40));
    });

    expect(container.textContent).toContain("12 / 11");
    expect(container.textContent).toContain("38");
    expect(container.textContent).toContain("Records Rolled Up: 1200");
  });
});
