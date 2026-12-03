import fs from "node:fs";
import path from "node:path";
import { describe, expect, it } from "vitest";

describe("Mobile CRM Screen & Navigation (Prompt 35)", () => {
  it("registers CRM tab in bottom tab layout and defines mobile CRM screen", () => {
    const layoutPath = path.resolve(__dirname, "../../app/(tabs)/_layout.tsx");
    const screenPath = path.resolve(__dirname, "../../app/(tabs)/crm.tsx");
    const layoutSource = fs.readFileSync(layoutPath, "utf-8");
    const screenSource = fs.readFileSync(screenPath, "utf-8");

    expect(layoutSource).toContain('name="crm"');
    expect(screenSource).toContain("/api/v1/crm/analytics");
    expect(screenSource).toContain("/api/v1/crm/leads");
    expect(screenSource).toContain("/api/v1/crm/activities");
  });
});
