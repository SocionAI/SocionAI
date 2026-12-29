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
