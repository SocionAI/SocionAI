// @vitest-environment jsdom
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import React, { act } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, describe, expect, it, vi } from "vitest";
import { PartnerPortalShell } from "../components/PartnerPortalShell";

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

describe("PartnerPortalShell", () => {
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

  it("renders public landing page with relative compliance links and opens accessible auth gate", async () => {
    mockApiRequest.mockRejectedValue(new Error("unauthenticated"));
    const el = mount(<PartnerPortalShell />);
    await flush();

    expect(el.textContent).toContain("SocionAI for Partners");
    const privacyLink = el.querySelector('a[href="/privacy"]');
    expect(privacyLink).not.toBeNull();
    expect(el.querySelector('a[href^="http://localhost:3001/"]')).toBeNull();

    const signInBtn = Array.from(el.querySelectorAll("button")).find((b) =>
      b.textContent?.includes("Sign In to SocionAI for Partners"),
    );
    expect(signInBtn).toBeDefined();
    await act(async () => {
      signInBtn?.click();
    });
    await flush();

    expect(document.body.querySelector('[data-testid="partner-auth-modal"]')).not.toBeNull();
    expect(document.body.querySelector('[data-testid="partner-modal-password"]')).not.toBeNull();
    expect(document.body.querySelector('[data-testid="partner-modal-submit"]')).not.toBeNull();
  });

  it("hydrates an existing cookie session via /api/v1/auth/me", async () => {
    mockApiRequest.mockImplementation(async (path: string) => {
      if (path === "/api/v1/auth/me") {
        return {
          success: true,
          data: {
            access_token: "cookie-session",
            user: {
              id: "p-1",
              email: "agency@socionai.example.com",
              full_name: "Partner Agency",
              is_verified: true,
            },
            organizations: [
              {
                organization_id: "org-p1",
                organization_name: "Partner Org",
                org_type: "AGENCY",
                role: "OWNER",
                status: "ACTIVE",
              },
            ],
            default_organization_id: "org-p1",
          },
        };
      }
      return { success: true, data: [] };
    });

    const el = mount(<PartnerPortalShell initialSection="customers" />);
    await flush();

    expect(el.textContent).toContain("Welcome, Partner Agency");
    expect(el.textContent).toContain("Partner Operations Expansion");
  });
});
