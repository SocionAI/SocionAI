import React, { act } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, describe, expect, it, vi } from "vitest";
import { AppShell } from "../components/AppShell";
import { PageLoader } from "../components/LoadingStates";

(globalThis as { IS_REACT_ACT_ENVIRONMENT?: boolean }).IS_REACT_ACT_ENVIRONMENT = true;

describe("AppShell and fullscreen PageLoader", () => {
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
  });

  function mount(node: React.ReactElement): HTMLDivElement {
    container = document.createElement("div");
    document.body.appendChild(container);
    const el = container;
    act(() => {
      root = createRoot(el);
      root.render(node);
    });
    return el;
  }

  it("renders every section in one full-width nav and reports the active item", () => {
    const onNavigate = vi.fn();
    const view = mount(
      <AppShell
        productEyebrow="Platform Administration"
        productTitle="Control Center"
        navAriaLabel="Admin Console Navigation"
        navTestIdPrefix="admin-nav"
        items={[
          { id: "overview", label: "Platform Overview" },
          { id: "billing", label: "Plans & Coupons" },
        ]}
        activeId="overview"
        onNavigate={onNavigate}
      >
        <p>Workspace body</p>
      </AppShell>
    );

    const nav = view.querySelector('[data-testid="app-shell-nav"]');
    expect(nav).not.toBeNull();
    expect(nav?.getAttribute("aria-label")).toBe("Admin Console Navigation");
    expect(nav?.className).toContain("fixed");
    expect(nav?.className).toContain("md:static");
    expect(nav?.className).toContain("w-full");
    expect(nav?.className).toContain("safe-area-inset-bottom");

    const overview = view.querySelector('[data-testid="admin-nav-overview"]');
    const billing = view.querySelector('[data-testid="admin-nav-billing"]');
    expect(overview?.getAttribute("aria-current")).toBe("page");
    expect(overview?.className).toContain("min-h-10");
    expect(billing?.getAttribute("aria-current")).toBeNull();
    expect(view.textContent).toContain("Workspace body");
    expect(view.textContent).toContain("Control Center");

    act(() => {
      billing?.dispatchEvent(new MouseEvent("click", { bubbles: true }));
    });
    expect(onNavigate).toHaveBeenCalledWith("billing");
  });

  it("covers the viewport when PageLoader is fullscreen", () => {
    const view = mount(<PageLoader fullscreen title="Loading Platform Console..." />);
    const loader = view.querySelector('[data-testid="page-loader"]');
    expect(loader?.className).toContain("min-h-screen");
    expect(loader?.className).toContain("w-full");
    expect(view.textContent).toContain("Loading Platform Console...");
  });
});
