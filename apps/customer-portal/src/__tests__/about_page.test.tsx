import React, { act } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, describe, expect, it, vi } from "vitest";
import AboutPage from "../app/about/page";

(globalThis as { IS_REACT_ACT_ENVIRONMENT?: boolean }).IS_REACT_ACT_ENVIRONMENT = true;

vi.mock("next/link", () => ({
  default: ({
    href,
    children,
    className,
    ...rest
  }: {
    href: string;
    children: React.ReactNode;
    className?: string;
    [key: string]: unknown;
  }) => (
    <a href={href} className={className} {...rest}>
      {children}
    </a>
  ),
}));

vi.mock("next/navigation", () => ({
  usePathname: () => "/about",
}));

let container: HTMLDivElement | null = null;
let root: Root | null = null;

function mount(ui: React.ReactElement): HTMLDivElement {
  container = document.createElement("div");
  document.body.appendChild(container);
  root = createRoot(container);
  act(() => {
    root?.render(ui);
  });
  return container;
}

afterEach(() => {
  if (root) {
    act(() => {
      root?.unmount();
    });
  }
  if (container && container.parentNode) {
    container.parentNode.removeChild(container);
  }
  root = null;
  container = null;
});

describe("Customer Portal /about page", () => {
  it("renders customer-only mission, verified capabilities, and qualified business identity without partner references", () => {
    const host = mount(<AboutPage />);
    const main = host.querySelector("main");
    const text = main?.textContent || "";

    expect(text).toContain("businesses, marketing teams, and enterprise organizations");
    expect(text).not.toContain("partners");
    expect(text).not.toContain("partnership");
    expect(text).toContain("PostgreSQL Row-Level Security (RLS)");
    expect(text).toContain("Customer Order Forms or Enterprise Agreements");
  });

  it("renders all four accessible links with >= 44px touch targets", () => {
    const host = mount(<AboutPage />);
    const main = host.querySelector("main");
    const expectedPaths = ["/features", "/pricing", "/security", "/contact"];
    for (const href of expectedPaths) {
      const link = main?.querySelector(`a[href="${href}"]`);
      expect(link).not.toBeNull();
      expect(link?.className).toContain("min-h-11");
    }
  });
});
