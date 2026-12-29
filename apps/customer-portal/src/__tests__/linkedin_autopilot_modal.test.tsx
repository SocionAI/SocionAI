import React, { act } from "react";
import { createRoot, type Root } from "react-dom/client";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { LinkedInAutopilotPresetModal } from "../components/automation/LinkedInAutopilotPresetModal";

(
  globalThis as { IS_REACT_ACT_ENVIRONMENT?: boolean }
).IS_REACT_ACT_ENVIRONMENT = true;

const mockApiRequest = vi.fn();

vi.mock("@socion/ui", async () => {
  const actual = await vi.importActual<typeof import("@socion/ui")>("@socion/ui");
  return {
    ...actual,
    apiRequest: (...args: unknown[]) => mockApiRequest(...args),
  };
});

vi.mock("@/store/session", () => ({
  useCustomerSessionStore: () => ({
    user: { id: "user-1", email: "user@example.com" },
    accessToken: "token-123",
    activeOrgId: "org-1",
  }),
}));

describe("LinkedInAutopilotPresetModal", () => {
  let root: Root | null = null;
  let container: HTMLDivElement | null = null;

  beforeEach(() => {
    mockApiRequest.mockReset();
    mockApiRequest.mockImplementation(async (path: string) => {
      if (path === "/api/v1/businesses") {
        return { data: [{ id: "biz-1", name: "SocionAI Corp" }] };
      }
      if (path === "/api/v1/integrations/linkedin/status") {
        return { data: { connected: true } };
      }
      if (path === "/api/v1/integrations/linkedin/organizations") {
        return {
          data: [
            {
              id: "li-org-1",
              localized_name: "SocionAI Official",
              can_publish_org_posts: true,
            },
          ],
        };
      }
      if (path === "/api/v1/integrations/linkedin/members") {
        return { data: [] };
      }
      if (path === "/api/v1/automations/presets/linkedin-autopilot") {
        return {
          data: {
            id: "wf-1",
            name: "LinkedIn AI Autopilot",
            status: "ACTIVE",
            revision: 1,
          },
        };
      }
      return { data: [] };
    });
  });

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
  });

  it("submits LinkedIn AI Autopilot preset configuration", async () => {
    const queryClient = new QueryClient({
      defaultOptions: { queries: { retry: false } },
    });
    const onCreated = vi.fn();
    const onClose = vi.fn();

    container = document.createElement("div");
    document.body.appendChild(container);
    root = createRoot(container);

    await act(async () => {
      root?.render(
        <QueryClientProvider client={queryClient}>
          <LinkedInAutopilotPresetModal open onClose={onClose} onCreated={onCreated} />
        </QueryClientProvider>,
      );
    });

    await act(async () => {
      await new Promise((r) => setTimeout(r, 30));
    });

    const select = container.querySelector<HTMLSelectElement>(
      '[data-testid="linkedin-autopilot-destination-select"]',
    );
    expect(select?.value).toBe("ORGANIZATION:li-org-1");

    const submitBtn = container.querySelector<HTMLButtonElement>(
      '[data-testid="linkedin-autopilot-submit-btn"]',
    );
    expect(submitBtn).not.toBeNull();

    await act(async () => {
      submitBtn?.click();
      await new Promise((r) => setTimeout(r, 30));
    });

    expect(onCreated).toHaveBeenCalledTimes(1);
    const postCall = mockApiRequest.mock.calls.find(
      (c) => c[0] === "/api/v1/automations/presets/linkedin-autopilot",
    );
    expect(postCall).toBeDefined();
    expect(postCall?.[1]).toMatchObject({
      method: "POST",
      body: {
        business_id: "biz-1",
        destination_ref_id: "li-org-1",
        target_type: "ORGANIZATION",
        cadence: "daily",
        require_approval: true,
      },
    });
  });
});
