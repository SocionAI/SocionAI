import React, { act } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, describe, expect, it, vi } from "vitest";
import { EnvironmentBanner } from "../components/EnvironmentBanner";

(globalThis as { IS_REACT_ACT_ENVIRONMENT?: boolean }).IS_REACT_ACT_ENVIRONMENT = true;

async function flushMicrotasks(): Promise<void> {
  await act(async () => {
    await new Promise((resolve) => setTimeout(resolve, 35));
  });
}

describe("EnvironmentBanner", () => {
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
    vi.restoreAllMocks();
  });

  it("renders QA environment banner fetched from /api/v1/platform/environment", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn().mockResolvedValue({
        ok: true,
        status: 200,
        json: async () => ({
          success: true,
          data: {
            environment: "qa",
            environment_tier: "QA",
            app_name: "DAMCO Enterprise Platform",
            app_version: "1.31.5",
            commit_sha: "abc1234567890",
            release_channel: "qa",
            sandbox_mode: true,
            debug_mode: false,
            feature_flags: {},
          },
          meta: null,
        }),
      })
    );

    container = document.createElement("div");
    document.body.appendChild(container);
    act(() => {
      root = createRoot(container!);
      root.render(<EnvironmentBanner />);
    });
    await flushMicrotasks();

    const banner = container.querySelector('[data-testid="environment-banner"]');
    expect(banner?.getAttribute("data-env-tier")).toBe("QA");
    expect(container.textContent).toContain("ENV: QA");
    expect(container.textContent).toContain("v1.31.5");
    expect(container.textContent).toContain("SHA:abc1234567");
  });

  it("renders PROD styling when production banner payload arrives", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn().mockResolvedValue({
        ok: true,
        status: 200,
        json: async () => ({
          success: true,
          data: {
            environment: "production",
            environment_tier: "PROD",
            app_name: "DAMCO Enterprise Platform",
            app_version: "2.0.0",
            commit_sha: "prodsha999",
            release_channel: "stable",
            sandbox_mode: false,
            debug_mode: false,
            feature_flags: {},
          },
          meta: null,
        }),
      })
    );

    container = document.createElement("div");
    document.body.appendChild(container);
    act(() => {
      root = createRoot(container!);
      root.render(<EnvironmentBanner />);
    });
    await flushMicrotasks();

    const banner = container.querySelector('[data-testid="environment-banner"]');
    expect(banner?.getAttribute("data-env-tier")).toBe("PROD");
    expect(container.textContent).toContain("Production Environment");
    expect(container.textContent).not.toContain("SANDBOX");
  });
});
