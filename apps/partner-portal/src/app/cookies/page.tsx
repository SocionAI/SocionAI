import { PulseCard } from "@socion/ui";
import { PublicComplianceLayout } from "@/components/PublicComplianceLayout";

export default function PartnerCookiesPage() {
  return (
    <PublicComplianceLayout
      title="Partner Cookie & Mobile Storage Policy"
      eyebrow="Legal & Compliance"
      lastUpdated="December 31, 2026"
    >
      <div className="space-y-6">
        <p className="text-base leading-relaxed text-[#475569] dark:text-[#94A3B8]">
          SocionAI for Partners uses only strictly necessary browser cookies, local UI preferences,
          and encrypted mobile storage required to deliver secure sessions and theme continuity. We
          do not embed third-party ad-tracking cookies inside the partner console.
        </p>

        <section className="grid gap-5 md:grid-cols-3">
          <PulseCard eyebrow="AUTHENTICATION" title="Strictly Necessary Cookies">
            <p className="text-xs leading-relaxed text-[#475569] dark:text-[#94A3B8]">
              Session credentials use HttpOnly, Secure, SameSite=Strict cookies to prevent
              JavaScript token theft and reduce cross-site request forgery risks.
            </p>
          </PulseCard>
          <PulseCard eyebrow="PREFERENCES" title="Theme & Sync Keys">
            <p className="text-xs leading-relaxed text-[#475569] dark:text-[#94A3B8]">
              Lightweight browser storage remembers light/dark appearance preferences and receives
              brand/footer refresh broadcasts when Platform Administration publishes updates.
            </p>
          </PulseCard>
          <PulseCard eyebrow="ANDROID & IOS" title="Expo SecureStore">
            <p className="text-xs leading-relaxed text-[#475569] dark:text-[#94A3B8]">
              Partner Android and iOS apps store session tokens inside OS-backed encrypted storage
              (Keystore / Keychain via Expo SecureStore) and wipe them cleanly on sign-out.
            </p>
          </PulseCard>
        </section>
      </div>
    </PublicComplianceLayout>
  );
}
