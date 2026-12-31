import { describe, expect, it } from "vitest";
import { validateSafeRedirectPath } from "../components/AuthModal";

describe("AuthModal safe redirect validation", () => {
  it("allows validated same-origin relative paths", () => {
    expect(validateSafeRedirectPath("/dashboard?tab=billing")).toBe("/dashboard?tab=billing");
    expect(validateSafeRedirectPath("/customers")).toBe("/customers");
  });

  it("blocks open-redirect payloads", () => {
    expect(validateSafeRedirectPath("https://evil.example.com/phish")).toBeNull();
    expect(validateSafeRedirectPath("//evil.example.com")).toBeNull();
    expect(validateSafeRedirectPath("/\\evil.example.com")).toBeNull();
    expect(validateSafeRedirectPath("")).toBeNull();
    expect(validateSafeRedirectPath(null)).toBeNull();
  });
});
