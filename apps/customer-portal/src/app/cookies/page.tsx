import React from "react";
import { PublicComplianceLayout } from "@/components/PublicComplianceLayout";

export default function CookiePolicyPage(): React.ReactElement {
  return (
    <PublicComplianceLayout title="Cookie &amp; Session Policy" eyebrow="Privacy &amp; Storage">
      <section className="space-y-2">
        <h2 className="text-lg font-bold">1. Essential Authentication Cookies</h2>
        <p>
          GBS AI uses strictly necessary <code>HttpOnly</code>, <code>SameSite=Strict</code>{" "}
          cookies to maintain authenticated sessions, prevent cross-site request forgery (CSRF),
          and remember your theme preference.
        </p>
      </section>

      <section className="space-y-2">
        <h2 className="text-lg font-bold">2. Managing Preferences</h2>
        <p>
          You can clear or block cookies in your browser settings. Disabling strictly necessary
          session cookies will prevent portal sign-in.
        </p>
      </section>
    </PublicComplianceLayout>
  );
}
