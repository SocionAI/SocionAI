import type { RequestOptions } from "@socion/ui";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import React, { act } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { AdminSeoSettingsPanel } from "../components/AdminSeoSettingsPanel";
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

describe("AdminSeoSettingsPanel", () => {
  beforeEach(() => {
    container = document.createElement("div");
    document.body.appendChild(container);
    client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
    useAdminSessionStore.setState({
      user: {
        id: "admin-1",
        email: "admin@socionai.example.com",
        full_name: "Admin",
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
        organizations_configured: 4,
        active_audit_schedules: 7,
        backlink_providers_configured: 1,
        providers: [
          {
            id: "p1",
            provider_key: "sandbox_backlinks",
            display_name: "Sandbox Backlinks",
            api_key_masked: "supe...1234",
            is_enabled: true,
            status: "CONFIGURED",
          },
        ],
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

  it("renders SEO governance metrics and masked provider credentials", async () => {
    await act(async () => {
      root = createRoot(container);
      root.render(
        <QueryClientProvider client={client}>
          <AdminSeoSettingsPanel />
        </QueryClientProvider>,
      );
    });
    await act(async () => {
      await new Promise((r) => setTimeout(r, 40));
    });
    expect(container.textContent).toContain("Sandbox Backlinks");
    expect(container.textContent).toContain("supe...1234");
  });
});
