import type { RequestOptions } from "@socion/ui";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import React, { act } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { AdminCreativeStudioPanel } from "../components/AdminCreativeStudioPanel";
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

describe("AdminCreativeStudioPanel", () => {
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
    mockApiRequest.mockImplementation(async (path: string) => {
      if (path === "/api/v1/platform/creative-studio/system-templates") {
        return {
          success: true,
          data: [
            {
              id: "st-1",
              template_key: "sys_social_post",
              name: "Social Post Square",
              category: "SOCIAL_POST",
              target_platform: "instagram",
              width: 1080,
              height: 1080,
              version: 1,
              is_active: true,
            },
          ],
        };
      }
      if (path === "/api/v1/ai/admin/overview") {
        return {
          success: true,
          data: {
            sandbox_mode: true,
            providers: [
              {
                id: "prov-1",
                provider_key: "stability",
                display_name: "Stability AI",
                vendor_name: "Stability",
                supports_text: false,
                supports_structured_json: false,
                supports_image: true,
                supports_video: false,
                health_status: "HEALTHY",
                env_key_present: false,
                default_timeout_seconds: 30,
                default_priority: 20,
              },
            ],
          },
        };
      }
      return { success: true, data: {} };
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

  it("renders built-in system design templates and AI provider creative capabilities", async () => {
    await act(async () => {
      root = createRoot(container);
      root.render(
        <QueryClientProvider client={client}>
          <AdminCreativeStudioPanel />
        </QueryClientProvider>
      );
    });
    await act(async () => {
      await new Promise((r) => setTimeout(r, 40));
    });

    expect(container.querySelector('[data-testid="admin-creative-studio-panel"]')).toBeTruthy();
    expect(container.textContent).toContain("Social Post Square");
    expect(container.textContent).toContain("sys_social_post");
    expect(container.textContent).toContain("Stability AI");
  });
});
