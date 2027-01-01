import { Icon3D, PulseCard, type Icon3DName } from "@socion/ui";
import Link from "next/link";
import { CustomerProviderLogo } from "@/components/CustomerProviderLogo";
import { PublicComplianceLayout } from "@/components/PublicComplianceLayout";

const CHANNELS: Array<{
  provider: string;
  name: string;
  scope: string;
  mode: string;
  notes: string;
}> = [
  {
    provider: "google_business_profile",
    name: "Google Business Profile",
    scope: "OAuth 2.0 + Cloud Pub/Sub",
    mode: "Verified locations + review workflows",
    notes: "Sync verified store locations, publish local updates, and queue replies under 3 stars for manual sign-off.",
  },
  {
    provider: "meta",
    name: "Meta & Instagram Graph",
    scope: "OAuth 2.0 + Container polling",
    mode: "50-post/24h safety guardrail",
    notes: "Wait for Instagram container FINISHED state before publish while respecting Meta daily API publishing caps.",
  },
  {
    provider: "linkedin",
    name: "LinkedIn Marketing",
    scope: "Organization URN OAuth",
    mode: "B2B post & analytics sync",
    notes: "Publish page updates, track organization impressions, and coordinate campaign approvals.",
  },
  {
    provider: "x",
    name: "X (Twitter)",
    scope: "BYOK + OAuth 2.0 PKCE",
    mode: "Tenant-scoped credentials",
    notes: "Support customer-provided credentials on standard tiers with per-workspace rate-limit accounting.",
  },
  {
    provider: "youtube",
    name: "YouTube Studio",
    scope: "OAuth 2.0 + Resumable Upload",
    mode: "Video & Shorts publishing",
    notes: "Stage metadata, C2PA provenance tags, and pre-signed S3 video transfers cleanly.",
  },
  {
    provider: "whatsapp_business",
    name: "WhatsApp Business",
    scope: "Approved Templates + Wallet",
    mode: "Prepaid opt-in delivery",
    notes: "Enforce explicit opt-in verification and approved template dispatch against prepaid message balances.",
  },
];

const SECURITY_CONTROLS: Array<{ icon: Icon3DName; eyebrow: string; title: string; body: string }> = [
  {
    icon: "shield",
    eyebrow: "TOKEN VAULT",
    title: "AES-256-GCM Per-Call Encryption",
    body: "Every OAuth access token, refresh token, and provider credential uses authenticated AES-256-GCM encryption with unique 12-byte random IVs.",
  },
  {
    icon: "globe",
    eyebrow: "NETWORK GUARD",
    title: "Strict SSRF & Webhook Signatures",
    body: "Outbound callbacks block RFC 1918, loopback, and metadata CIDRs while inbound webhooks require HMAC signature + 5-minute replay validation.",
  },
  {
    icon: "hourglass",
    eyebrow: "SANDBOX SAFETY",
    title: "Zero Live Calls in DEV/Test",
    body: "SandboxMockAdapter simulates OAuth handshakes, container publishing, SMS OTP, and checkout webhooks without touching production social APIs.",
  },
];

export default function CustomerIntegrationsOverviewPage() {
  return (
    <PublicComplianceLayout
      title="Channel Integrations & OAuth Architecture"
      eyebrow="Platform Capabilities"
      lastUpdated="December 31, 2026"
    >
      <div className="space-y-8" data-testid="customer-integrations-overview-page">
        <section className="space-y-3">
          <p className="text-base leading-relaxed">
            SocionAI connects your organization&apos;s verified social, search, advertising, and
            messaging channels through a unified <strong>ChannelAdapterPort</strong> architecture.
            Every integration follows verified vendor contracts, encrypted token storage, and
            PostgreSQL Row-Level Security isolation.
          </p>
        </section>

        <section className="grid gap-5 md:grid-cols-2 lg:grid-cols-3">
          {CHANNELS.map((item) => (
            <PulseCard
              key={item.provider}
              eyebrow={item.scope}
              title={item.name}
              icon={<CustomerProviderLogo providerKey={item.provider} size="md" />}
            >
              <div className="mb-3 flex items-center gap-2">
                <span className="rounded-full bg-[#0F766E]/10 px-2.5 py-0.5 text-[11px] font-bold text-[#0F766E] dark:bg-[#2DD4BF]/15 dark:text-[#2DD4BF]">
                  {item.mode}
                </span>
              </div>
              <p className="text-sm leading-relaxed text-[#475569] dark:text-[#94A3B8]">
                {item.notes}
              </p>
            </PulseCard>
          ))}
        </section>

        <section className="grid gap-5 md:grid-cols-3">
          {SECURITY_CONTROLS.map((ctrl) => (
            <PulseCard
              key={ctrl.title}
              eyebrow={ctrl.eyebrow}
              title={ctrl.title}
              icon={<Icon3D name={ctrl.icon} size="h-9 w-9" />}
            >
              <p className="text-sm leading-relaxed text-[#475569] dark:text-[#94A3B8]">
                {ctrl.body}
              </p>
            </PulseCard>
          ))}
        </section>

        <PulseCard
          eyebrow="GET STARTED"
          title="Ready to connect your channels?"
          icon={<Icon3D name="rocket" size="h-8 w-8" />}
          compact
          actions={
            <div className="flex flex-wrap gap-3">
              <Link
                href="/features"
                className="inline-flex min-h-10 items-center rounded-lg border border-[#CBD5E1] px-4 py-2 text-sm font-semibold hover:border-[#0F766E] dark:border-[#334155]"
              >
                Explore All Features
              </Link>
              <Link
                href="/pricing"
                className="inline-flex min-h-10 items-center rounded-lg bg-[#0F766E] px-4 py-2 text-sm font-bold text-white hover:bg-[#115E59]"
              >
                View Plans &amp; Trial
              </Link>
            </div>
          }
        >
          <p className="text-sm text-[#475569] dark:text-[#94A3B8]">
            Sign in or create an account to launch OAuth channel onboarding inside your isolated workspace.
          </p>
        </PulseCard>
      </div>
    </PublicComplianceLayout>
  );
}
