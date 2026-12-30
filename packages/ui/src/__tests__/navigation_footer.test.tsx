import React from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { describe, expect, it } from "vitest";
import { NavigationFooter, type FooterGroup } from "../components/NavigationFooter";

const groups: FooterGroup[] = [
  { title: "Product", links: [{ href: "/features", label: "Features" }] },
];

describe("NavigationFooter copyright", () => {
  it("preserves the shared default copyright", () => {
    const markup = renderToStaticMarkup(<NavigationFooter groups={groups} />);

    expect(markup).toContain(
      `© ${new Date().getFullYear()} SocionAI. All rights reserved.`,
    );
  });

  it("renders a customer-specific copyright override", () => {
    const markup = renderToStaticMarkup(
      <NavigationFooter
        groups={groups}
        copyrightText="© 2026 SocionAI All rights reserved."
      />,
    );

    expect(markup).toContain("© 2026 SocionAI All rights reserved.");
  });
});

describe("NavigationFooter brand title", () => {
  it("preserves the default title for other callers", () => {
    const markup = renderToStaticMarkup(<NavigationFooter groups={groups} />);

    expect(markup).toContain(">SocionAI</p>");
  });

  it("omits the standalone title when explicitly null", () => {
    const markup = renderToStaticMarkup(
      <NavigationFooter
        groups={groups}
        brandTitle={null}
        description="Customer footer description"
      />,
    );

    expect(markup).not.toContain(">SocionAI</p>");
    expect(markup).toContain("SocionAI</span>");
    expect(markup).toContain("Social Media Marketing AI");
    expect(markup).toContain("Customer footer description");
    expect(markup).toContain('data-testid="socion-brand-logo"');
  });
});
