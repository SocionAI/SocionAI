// @vitest-environment jsdom
import React from "react";
import { createRoot } from "react-dom/client";
import { act } from "react";
import { describe, expect, it, vi } from "vitest";

(globalThis as { IS_REACT_ACT_ENVIRONMENT?: boolean }).IS_REACT_ACT_ENVIRONMENT = true;
import {
  InfoHint,
  ProviderBrandIcon,
  PulseCard,
  SearchableMultiSelect,
  UserMenu,
} from "../index";

describe("Plan 5 & Plan 6 UI Controls", () => {
  it("renders UserMenu with formatted role pill and switch-style Appearance row", () => {
    const container = document.createElement("div");
    document.body.appendChild(container);
    const root = createRoot(container);

    act(() => {
      root.render(
        <UserMenu
          email="admin@socionai.example.com"
          displayName="SocionAI Platform Administrator"
          organizationLabel="Platform Control Center"
          roleLabel="SUPER_ADMIN"
          statusLabel="ACTIVE"
          onSignOut={() => undefined}
        />,
      );
    });

    const trigger = container.querySelector<HTMLButtonElement>('[data-testid="user-menu-trigger"]');
    expect(trigger?.textContent).toContain("Hi, SocionAI");

    act(() => {
      trigger?.click();
    });

    const dropdown = container.querySelector('[data-testid="user-menu-dropdown"]');
    expect(dropdown?.textContent).toContain("Super Admin");
    expect(dropdown?.textContent).toContain("Appearance");
    const toggle = dropdown?.querySelector<HTMLButtonElement>('[data-testid="theme-toggle"]');
    expect(toggle).not.toBeNull();

    act(() => {
      root.unmount();
    });
    container.remove();
  });

  it("renders PulseCard hint (?) popover with What, When, Why, and Formula and closes on Escape", () => {
    const container = document.createElement("div");
    document.body.appendChild(container);
    const root = createRoot(container);

    act(() => {
      root.render(
        <PulseCard
          title="Monthly Recurring Revenue"
          hint={{
            what: "Active subscription revenue normalized monthly.",
            when: "Updated on invoice payment or plan change.",
            why: "Measures predictable SaaS retention.",
            formula: "SUM(monthly_fee) + SUM(annual_fee / 12)",
          }}
        >
          <p>$12,450</p>
        </PulseCard>,
      );
    });

    const hintBtn = container.querySelector<HTMLButtonElement>('[data-testid="info-hint-trigger"]');
    expect(hintBtn?.getAttribute("aria-expanded")).toBe("false");

    act(() => {
      hintBtn?.click();
    });

    expect(hintBtn?.getAttribute("aria-expanded")).toBe("true");
    const popover = container.querySelector('[data-testid="info-hint-popover"]');
    expect(popover?.getAttribute("role")).toBe("dialog");
    expect(popover?.textContent).toContain("Active subscription revenue normalized monthly.");
    expect(popover?.textContent).toContain("SUM(monthly_fee) + SUM(annual_fee / 12)");

    act(() => {
      window.dispatchEvent(new KeyboardEvent("keydown", { key: "Escape" }));
    });

    expect(container.querySelector('[data-testid="info-hint-popover"]')).toBeNull();

    act(() => {
      root.unmount();
    });
    container.remove();
  });

  it("renders ProviderBrandIcon and SearchableMultiSelect with search filtering", () => {
    const container = document.createElement("div");
    document.body.appendChild(container);
    const root = createRoot(container);
    const onChange = vi.fn();

    act(() => {
      root.render(
        <div>
          <ProviderBrandIcon providerKey="meta" />
          <ProviderBrandIcon providerKey="linkedin" />
          <SearchableMultiSelect
            label="Channels"
            options={[
              { value: "meta", label: "Meta Social" },
              { value: "linkedin", label: "LinkedIn" },
              { value: "youtube", label: "YouTube" },
            ]}
            selectedValues={[]}
            onChange={onChange}
          />
          <InfoHint hint="Test hint" label="Channels" />
        </div>,
      );
    });

    expect(container.querySelector('[aria-label="Meta (Facebook & Instagram)"]')).not.toBeNull();
    expect(container.querySelector('[aria-label="LinkedIn"]')).not.toBeNull();

    const trigger = container.querySelector<HTMLButtonElement>('[data-testid="searchable-multi-select"]');
    act(() => {
      trigger?.click();
    });

    const options = container.querySelectorAll('[role="option"]');
    expect(options.length).toBe(3);

    const firstCheckbox = options[0]?.querySelector<HTMLInputElement>('input[type="checkbox"]');
    act(() => {
      firstCheckbox?.click();
    });
    expect(onChange).toHaveBeenCalledWith(["meta"]);

    act(() => {
      root.unmount();
    });
    container.remove();
  });
});
