import React from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { describe, expect, it } from "vitest";
import { NavigationFooter, type FooterGroup } from "../components/NavigationFooter";
import { resolvePublicNavigationIcon } from "../components/PublicNavigationIcon";

const groups: FooterGroup[] = [
  { title: "Product", links: [{ href: "/features", label: "Features" }] },
];

describe("NavigationFooter copyright", () => {
  it("preserves the shared default copyright deterministically for SSR", () => {
    const markup = renderToStaticMarkup(<NavigationFooter groups={groups} />);

    expect(markup).toContain(
      `© ${new Date().getUTCFullYear()} SocionAI. All rights reserved.`,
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

describe("NavigationFooter link icons", () => {
  it("renders a navigation icon for links without a configured icon", () => {
    const markup = renderToStaticMarkup(<NavigationFooter groups={groups} />);

    expect(markup).toContain('aria-hidden="true"');
    expect(markup).toContain('href="/features"');
    expect(markup).toContain("<img");
  });

  it("uses different semantic icons for unrelated links and sections", () => {
    expect(resolvePublicNavigationIcon(undefined, "Features", "/features")).toBe(
      "magic",
    );
    expect(resolvePublicNavigationIcon(undefined, "Pricing", "/pricing")).toBe(
      "money",
    );
    expect(resolvePublicNavigationIcon(undefined, "Privacy", "/privacy")).toBe(
      "shield",
    );
    expect(resolvePublicNavigationIcon("document", "Custom guide")).toBe("doc");
  });

  it("wraps the footer BrandLogo in a home link targeting '/'", () => {
    const markup = renderToStaticMarkup(<NavigationFooter groups={groups} />);

    expect(markup).toContain('data-testid="footer-brand-link"');
    expect(markup).toContain('href="/"');
  });

  it("renders footer menu groups expanded by default for mobile visibility", () => {
    const markup = renderToStaticMarkup(<NavigationFooter groups={groups} />);

    expect(markup).toContain('aria-expanded="true"');
    expect(markup).toContain('id="footer-group-product"');
  });
});
