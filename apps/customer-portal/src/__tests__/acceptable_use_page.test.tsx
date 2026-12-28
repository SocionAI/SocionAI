import React, { act } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, describe, expect, it, vi } from "vitest";
import AcceptableUsePage from "../app/acceptable-use/page";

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
  usePathname: () => "/acceptable-use",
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

describe("Customer Portal /acceptable-use page", () => {
  it("uses customer-only wording with no Partner/Vendor workflow references", () => {
    const host = mount(<AcceptableUsePage />);
    const main = host.querySelector("main");
    const text = main?.textContent || "";

    expect(text).toContain("Workspace users and customer organizations");
    expect(text).not.toContain("partners");
    expect(text).not.toContain("Partner Portal");
    expect(text).not.toContain("Vendor");
  });

  it("covers unlawful content, phishing, malware, security probing, Pinterest, and TikTok", () => {
    const host = mount(<AcceptableUsePage />);
    const text = host.querySelector("main")?.textContent || "";

    expect(text).toContain("Pinterest");
    expect(text).toContain("TikTok");
    expect(text).toContain("Meta, YouTube, X, LinkedIn");
    expect(text).toContain("unlawful");
    expect(text).toContain("phishing");
    expect(text).toContain("malware");
    expect(text).toContain("Unauthorized Security Probing");
    expect(text).toContain("SSRF");
  });

  it("preserves human-in-the-loop safeguards and distinguishes temporary suspension from permanent termination", () => {
    const host = mount(<AcceptableUsePage />);
    const text = host.querySelector("main")?.textContent || "";

    expect(text).toContain("low-rating review replies");
    expect(text).toContain("WhatsApp template broadcasts");
    expect(text).toContain("documented opt-in consent");
    expect(text).toContain("approval workflows");
    expect(text).toContain("temporary workspace suspension");
    expect(text).toContain("permanent account termination");
    expect(text).not.toContain("guaranteed automatic");
  });

  it("renders semantic headings, Deep Slate dark-mode classes, reduced-motion class, and 44px policy links", () => {
    const host = mount(<AcceptableUsePage />);
    const main = host.querySelector("main");
    expect(host.querySelector("h1")?.textContent).toContain("Acceptable Use");
    expect(main?.querySelectorAll("h2").length).toBe(4);
    expect(main?.querySelector(".socion-hero-enter")).not.toBeNull();

    const cards = Array.from(main?.querySelectorAll("section.rounded-xl") || []);
    expect(cards.length).toBe(4);
    for (const card of cards) {
      expect(card.className).toContain("dark:bg-[#111827]");
      expect(card.className).toContain("dark:border-[#334155]");
    }

    const expectedPaths = ["/terms", "/privacy", "/security", "/contact?topic=security"];
    for (const href of expectedPaths) {
      const link = main?.querySelector(`a[href="${href}"]`);
      expect(link).not.toBeNull();
      expect(link?.className).toContain("min-h-11");
      expect(link?.getAttribute("aria-label")).toBeTruthy();
    }
  });
});
