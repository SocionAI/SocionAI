import { describe, expect, it } from "vitest";
import { readCustomerDestination, readCustomerLocation } from "../utils/session-destination";

describe("customer sign-in destinations", () => {
  it("resumes a protected Inbox link", () => {
    const location = new URL("https://customer.example/?auth=required&next=%2Finbox");
    expect(readCustomerLocation(location, "dashboard")).toMatchObject({ needsSignIn: true, resumeHref: "/inbox" });
  });

  it("resumes a protected WhatsApp link", () => {
    const location = new URL("https://customer.example/?auth=required&next=%2Fwhatsapp");
    expect(readCustomerLocation(location, "dashboard")).toMatchObject({ needsSignIn: true, resumeHref: "/whatsapp" });
  });

  it("preserves known plan and cycle fields without treating them as payment confirmation", () => {
    expect(readCustomerDestination("/?tab=billing&plan=PRO&cycle=MONTHLY&unknown=ignored")).toEqual({
      href: "/?tab=billing&plan=PRO&cycle=MONTHLY", needsSignIn: true,
    });
  });

  it.each(["//other.example/inbox", "/%2F/inbox", "/admin", "/partner", "/inbox/../dashboard"])(
    "ignores destinations outside the customer allowlist (%s)",
    (input) => {
      const location = new URL("https://customer.example/?auth=required");
      location.searchParams.set("next", input);
      expect(readCustomerLocation(location, "dashboard").resumeHref).toBe("/");
    },
  );
});
