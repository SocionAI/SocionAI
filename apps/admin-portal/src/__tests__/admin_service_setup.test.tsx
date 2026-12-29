import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import React, { act } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, describe, expect, it, vi } from "vitest";
import { AdminServiceSetupPanel } from "../components/AdminServiceSetupPanel";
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

describe("Admin Setup & Service Connections Panel", () => {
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

  it("renders platform service connections, opens encrypted editor, and triggers test check cleanly", async () => {
    const consoleErr = vi.spyOn(console, "error").mockImplementation(() => {});
    mockApiRequest.mockImplementation(async (path: string, opts?: { method?: string }) => {
      if (path.endsWith("/test") && opts?.method === "POST") {
        return {
          success: true,
          data: {
            service_key: "google_oauth",
            status: "SANDBOX_READY",
            message: "Deterministic Sandbox OAuth active.",
            checked_at: new Date().toISOString(),
          },
        };
      }
      if (opts?.method === "PUT") {
        return { success: true, data: {} };
      }
      return {
        success: true,
        data: [
          {
            service_key: "google_oauth",
            display_name: "Google OAuth App",
            category: "OAUTH_APP",
            description: "Shared Google Cloud OAuth app.",
            mode: "SANDBOX",
            is_enabled: true,
            config_json: { client_id: "google-cid" },
            fields: [{ key: "client_id", label: "OAuth Client ID", kind: "text" }],
            primary_secret_label: "Google Client Secret",
            secondary_secret_label: null,
            has_primary_secret: false,
            has_secondary_secret: false,
            env_configured: false,
            vault_configured: false,
            effective_source: "SANDBOX_FALLBACK",
            callback_url_hint: "http://localhost:3001/integrations/callback/google_business_profile",
          },
          {
            service_key: "smtp_email",
            display_name: "Email & SMTP Gateway",
            category: "EMAIL",
            description: "Transactional and CRM outbound mail.",
            mode: "SANDBOX",
            is_enabled: true,
            config_json: { smtp_host: "mailpit", smtp_port: 1025 },
            fields: [{ key: "smtp_host", label: "SMTP Host", kind: "text" }],
            primary_secret_label: "SMTP Password",
            secondary_secret_label: null,
            has_primary_secret: false,
            has_secondary_secret: false,
            env_configured: true,
            vault_configured: false,
            effective_source: "ENV",
          },
        ],
      };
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
          <AdminServiceSetupPanel />
        </QueryClientProvider>,
      );
    });
    await flush();

    expect(el.textContent).toContain("Google OAuth App");
    expect(el.textContent).toContain("Email & SMTP Gateway");

    const editBtn = el.querySelector('[data-testid="admin-setup-edit-google_oauth"]') as HTMLButtonElement;
    act(() => {
      editBtn.click();
    });
    await flush();
    expect(el.querySelector('[data-testid="admin-setup-save-btn"]')).toBeTruthy();

    const testBtn = el.querySelector('[data-testid="admin-setup-test-google_oauth"]') as HTMLButtonElement;
    await act(async () => {
      testBtn.click();
    });
    await flush();
    expect(el.textContent).toContain("SANDBOX_READY");
    expect(consoleErr).not.toHaveBeenCalled();
    consoleErr.mockRestore();
  });
});
