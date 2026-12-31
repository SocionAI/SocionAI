import { Icon3D, PulseCard } from "@socion/ui";
import Link from "next/link";
import { PublicComplianceLayout } from "@/components/PublicComplianceLayout";

export default function CustomerAiArchitecturePage() {
  return (
    <PublicComplianceLayout
      title="AI Metering, Provider Routing & Approval Workflow"
      eyebrow="AI Studio Architecture"
      lastUpdated="December 31, 2026"
    >
      <div className="space-y-8" data-testid="customer-ai-architecture-page">
        <section className="space-y-3">
          <p className="text-base leading-relaxed">
            SocionAI separates creative generation, budget control, and publication approval into
            distinct auditable stages so marketing teams never ship off-brand copy or hit
            unexpected token overages.
          </p>
        </section>

        <section className="grid gap-5 md:grid-cols-2 lg:grid-cols-3">
          <PulseCard eyebrow="FINOPS STAGE 1" title="Two-Phase Redis Reserve & Settle">
            <div className="mb-3">
              <Icon3D name="hourglass" size="h-9 w-9" />
            </div>
            <p className="text-sm leading-relaxed text-[#475569] dark:text-[#94A3B8]">
              Every prompt reserves estimated budget in Redis before model invocation, then settles
              against PostgreSQL using exact provider prompt and completion token counts.
            </p>
          </PulseCard>

          <PulseCard eyebrow="RESILIENCE" title="Deterministic Provider Failover">
            <div className="mb-3">
              <Icon3D name="robot" size="h-9 w-9" />
            </div>
            <p className="text-sm leading-relaxed text-[#475569] dark:text-[#94A3B8]">
              Automatic health checks route generations across Google Gemini, OpenAI, and Anthropic
              Claude while tagging generated assets with C2PA provenance metadata.
            </p>
          </PulseCard>

          <PulseCard eyebrow="GOVERNANCE" title="Human-in-the-Loop Approvals">
            <div className="mb-3">
              <Icon3D name="check" size="h-9 w-9" />
            </div>
            <p className="text-sm leading-relaxed text-[#475569] dark:text-[#94A3B8]">
              Low-rating review replies (under 3 stars) and scheduled campaigns pass through
              role-verified team sign-off before any external social API call executes.
            </p>
          </PulseCard>
        </section>

        <section className="rounded-xl border border-[#CBD5E1] bg-white p-6 dark:border-[#334155] dark:bg-[#111827]">
          <h2 className="text-lg font-bold">End-to-End Request Flow</h2>
          <ol className="mt-4 grid gap-4 md:grid-cols-4">
            {[
              {
                step: "1. Tenant Context",
                detail: "Verified JWT sets PostgreSQL SET LOCAL app.current_tenant_id on the active DB transaction.",
              },
              {
                step: "2. Quota Reserve",
                detail: "Monthly plan token balance and active subscription status are verified before generation starts.",
              },
              {
                step: "3. Multi-Modal Generation",
                detail: "Selected LLM produces campaign variants grounded in your Brand Kit voice and approved guidelines.",
              },
              {
                step: "4. Approval & Dispatch",
                detail: "Approved items queue into Celery workers with idempotency keys and retry backoff.",
              },
            ].map((stage) => (
              <li
                key={stage.step}
                className="rounded-lg border border-[#CBD5E1] bg-[#F8FAFC] p-4 dark:border-[#334155] dark:bg-[#090D16]"
              >
                <p className="text-xs font-extrabold text-[#0F766E] uppercase dark:text-[#2DD4BF]">
                  {stage.step}
                </p>
                <p className="mt-1.5 text-xs leading-relaxed text-[#475569] dark:text-[#94A3B8]">
                  {stage.detail}
                </p>
              </li>
            ))}
          </ol>
        </section>

        <div className="flex flex-wrap gap-3">
          <Link
            href="/integrations-overview"
            className="inline-flex min-h-10 items-center rounded-lg border border-[#CBD5E1] px-4 py-2 text-sm font-semibold hover:border-[#0F766E] dark:border-[#334155]"
          >
            Inspect Channel Integrations
          </Link>
          <Link
            href="/pricing"
            className="inline-flex min-h-10 items-center rounded-lg bg-[#0F766E] px-4 py-2 text-sm font-bold text-white hover:bg-[#115E59]"
          >
            Explore Subscription Plans
          </Link>
        </div>
      </div>
    </PublicComplianceLayout>
  );
}
