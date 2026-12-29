import React, { act } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, describe, expect, it, vi } from "vitest";
import { AppShell } from "../components/AppShell";
import { PageLoader } from "../components/LoadingStates";
import { UserMenu } from "../components/UserMenu";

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

    act(() => {
      billing?.dispatchEvent(new MouseEvent("click", { bubbles: true }));
    });
    expect(onNavigate).toHaveBeenCalledWith("billing");
  });

  it("supports grouped sidebar with group icons, expandable submenus, mobile More sheet, and Ctrl+K command palette", () => {
    const onNavigate = vi.fn();
    const view = mount(
      <AppShell
        productEyebrow="Customer Portal"
        productTitle="Acme Corp"
        navAriaLabel="Customer Portal Navigation"
        navTestIdPrefix="customer-nav"
        groupIcons={{
          Overview: <span data-testid="group-icon-overview">O</span>,
          "Studio & Operations": <span data-testid="group-icon-studio">S</span>,
        }}
        items={[
          { id: "dashboard", label: "Dashboard", shortLabel: "Dash", group: "Overview", icon: <span data-testid="icon-dash">*</span> },
          { id: "calendar", label: "Content Calendar", group: "Studio & Operations", keywords: ["schedule"] },
        ]}
        activeId="dashboard"
        onNavigate={onNavigate}
      >
        <p>Main view</p>
      </AppShell>
    );

    expect(view.textContent).toContain("Overview");
    expect(view.textContent).toContain("Studio & Operations");
    expect(view.querySelector('[data-testid="icon-dash"]')).not.toBeNull();
    expect(view.querySelector('[data-testid="group-icon-overview"]')).not.toBeNull();
    expect(view.querySelector('[data-testid="app-shell-sidebar-toggle"]')).toBeNull();

    const studioGroupBtn = view.querySelector<HTMLButtonElement>('[data-testid="customer-nav-group-studio-operations"]');
    expect(studioGroupBtn?.getAttribute("aria-expanded")).toBe("false");
    expect(view.querySelector('[data-testid="customer-nav-calendar"]')).toBeNull();
    act(() => {
      studioGroupBtn?.click();
    });
    expect(studioGroupBtn?.getAttribute("aria-expanded")).toBe("true");
    expect(view.querySelector('[data-testid="customer-nav-calendar"]')).not.toBeNull();
    act(() => {
      studioGroupBtn?.click();
    });
    expect(studioGroupBtn?.getAttribute("aria-expanded")).toBe("false");
    expect(view.querySelector('[data-testid="customer-nav-calendar"]')).toBeNull();
    act(() => {
      studioGroupBtn?.click();
    });
    expect(view.querySelector('[data-testid="customer-nav-calendar"]')).not.toBeNull();

    const moreBtn = view.querySelector<HTMLButtonElement>('[data-testid="customer-nav-more"]');
    expect(moreBtn).not.toBeNull();
    act(() => {
      moreBtn?.click();
    });
    expect(view.querySelector('[data-testid="customer-nav-more-sheet"]')).not.toBeNull();
    act(() => {
      view.querySelector<HTMLButtonElement>('[data-testid="customer-nav-more-item-calendar"]')?.click();
    });
    expect(onNavigate).toHaveBeenCalledWith("calendar");
    expect(view.querySelector('[data-testid="customer-nav-more-sheet"]')).toBeNull();

    act(() => {
      window.dispatchEvent(new KeyboardEvent("keydown", { key: "k", ctrlKey: true, bubbles: true }));
    });
    const palette = view.querySelector('[data-testid="app-shell-command-palette"]');
    expect(palette).not.toBeNull();

    const calendarCmd = view.querySelector('[data-testid="command-item-calendar"]');
    act(() => {
      calendarCmd?.dispatchEvent(new MouseEvent("click", { bubbles: true }));
    });
    expect(onNavigate).toHaveBeenCalledWith("calendar");
    expect(view.querySelector('[data-testid="app-shell-command-palette"]')).toBeNull();
  });

  it("covers the viewport when PageLoader is fullscreen", () => {
    const view = mount(<PageLoader fullscreen title="Loading Platform Console..." />);
    const loader = view.querySelector('[data-testid="page-loader"]');
    expect(loader?.className).toContain("min-h-screen");
    expect(loader?.className).toContain("w-full");
    expect(view.textContent).toContain("Loading Platform Console...");
  });

  it("opens UserMenu dropdown with Hi greeting, ThemeToggle, quick links, Escape close, and signs out", () => {
    const onQuick = vi.fn();
    const onSignOut = vi.fn();
    const view = mount(
      <UserMenu
        email="owner@socionai.example.com"
        displayName="Priya Sharma"
        organizationLabel="SocionAI Demo Retail Group"
        roleLabel="OWNER"
        statusLabel="Verified"
        statusTone="success"
        quickLinks={[{ id: "setup", label: "Setup & Settings", onSelect: onQuick }]}
        onSignOut={onSignOut}
      />
    );

    const trigger = view.querySelector<HTMLButtonElement>('[data-testid="user-menu-trigger"]');
    expect(trigger?.textContent).toContain("Hi, Priya");
    expect(trigger?.getAttribute("aria-expanded")).toBe("false");
    expect(view.querySelector('[data-testid="user-menu-dropdown"]')).toBeNull();

    act(() => {
      trigger?.click();
    });
    expect(trigger?.getAttribute("aria-expanded")).toBe("true");
    expect(view.querySelector('[data-testid="user-menu-email"]')?.textContent).toBe("owner@socionai.example.com");
    expect(view.querySelector('[data-testid="theme-toggle"]')).not.toBeNull();

    act(() => {
      view.querySelector<HTMLButtonElement>('[data-testid="user-menu-link-setup"]')?.click();
    });
    expect(onQuick).toHaveBeenCalledTimes(1);
    expect(view.querySelector('[data-testid="user-menu-dropdown"]')).toBeNull();

    act(() => {
      trigger?.click();
    });
    act(() => {
      window.dispatchEvent(new KeyboardEvent("keydown", { key: "Escape", bubbles: true }));
    });
    expect(view.querySelector('[data-testid="user-menu-dropdown"]')).toBeNull();

    act(() => {
      trigger?.click();
    });
    act(() => {
      view.querySelector<HTMLButtonElement>('[data-testid="user-menu-logout"]')?.click();
    });
    expect(onSignOut).toHaveBeenCalledTimes(1);
  });
});
