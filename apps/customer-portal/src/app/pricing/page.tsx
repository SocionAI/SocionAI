import Link from "next/link";
import React from "react";
import { PublicComplianceLayout } from "@/components/PublicComplianceLayout";

const PLANS = [
  {
    name: "Starter",
    price: "$29 / mo",
    summary: "For single-location businesses getting started with social, GBP, and AI drafts.",
    features: ["1 Business Location", "5 Connected Channels", "50k AI Tokens / mo", "Email & OTP Auth"],
  },
  {
    name: "Growth",
    price: "$99 / mo",
    summary: "For growing brands running multi-channel campaigns, SEO, CRM, and automations.",
    features: ["5 Business Locations", "Unlimited Channels", "500k AI Tokens / mo", "Approval Workflows + MFA"],
  },
  {
    name: "Partner / Enterprise",
    price: "$299 / mo",
    summary: "For agencies, restaurants, vendors, and multi-client partners with white-label.",
    features: ["25+ Client Workspaces", "White-Label Custom Domain", "Dedicated Partner Portal", "Priority SLA & Audit Logs"],
  },
];

export default function PricingPage(): React.ReactElement {
  return (
    <PublicComplianceLayout title="Transparent Plans &amp; Pricing" eyebrow="Subscriptions">
      <p>
        All paid plans include a 14-day refund window on new annual subscriptions and transparent
        cancellation at any time. See our{" "}
        <Link href="/refund-policy" className="font-semibold text-[#E32200] underline">
          Refund &amp; Cancellation Policy
        </Link>
        .
      </p>

      <div className="grid gap-4 md:grid-cols-3">
        {PLANS.map((plan) => (
          <div
            key={plan.name}
            className="rounded-xl border border-[#E5E0D8] bg-white p-5 dark:border-[#26221D] dark:bg-[#141210]"
          >
            <h2 className="text-lg font-bold">{plan.name}</h2>
            <p className="mt-1 text-2xl font-extrabold text-[#E32200]">{plan.price}</p>
            <p className="mt-2 text-xs opacity-80">{plan.summary}</p>
            <ul className="mt-4 space-y-1.5 text-xs">
              {plan.features.map((f) => (
                <li key={f}>• {f}</li>
              ))}
            </ul>
          </div>
        ))}
      </div>
    </PublicComplianceLayout>
  );
}
