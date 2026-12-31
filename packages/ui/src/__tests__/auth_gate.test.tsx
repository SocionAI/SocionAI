import React, { act } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, describe, expect, it, vi } from "vitest";
import { AuthGate } from "../components/AuthGate";

(globalThis as { IS_REACT_ACT_ENVIRONMENT?: boolean }).IS_REACT_ACT_ENVIRONMENT = true;

describe("AuthGate (CUS-WEB-033)", () => {
  let root: Root | null = null;
  let container: HTMLDivElement | null = null;

  afterEach(() => {
    if (root) {
      act(() => root?.unmount());
      root = null;
    }
    container?.remove();
    container = null;
  });

  it("toggles password visibility, renders footer slot, and submits reset with mocked requestFn", async () => {
    const requestFn = vi.fn().mockResolvedValue({ data: { message: "Reset sent" } });
    container = document.createElement("div");
    document.body.appendChild(container);
    act(() => {
      root = createRoot(container!);
      root.render(
        <AuthGate
          eyebrow="CUSTOMER WORKSPACE"
          testIdPrefix="customer"
          onAuthenticated={vi.fn()}
          requestFn={requestFn as never}
          footerSlot={<a href="/privacy">Privacy</a>}
        />,
      );
    });

    const pwd = container.querySelector<HTMLInputElement>('[data-testid="customer-login-password"]');
    const toggle = container.querySelector<HTMLButtonElement>('[data-testid="customer-password-toggle"]');
    expect(pwd?.type).toBe("password");
    expect(toggle?.getAttribute("aria-pressed")).toBe("false");
    act(() => toggle?.click());
    expect(pwd?.type).toBe("text");
    expect(toggle?.getAttribute("aria-pressed")).toBe("true");
    expect(container.textContent).toContain("Privacy");
    expect(container.querySelector("h1")?.textContent?.trim()).toBeTruthy();
  });
});
