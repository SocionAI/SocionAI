import { PulseCard } from "@socion/ui";
import { PublicComplianceLayout } from "@/components/PublicComplianceLayout";

export default function AdminCookiesPage() {
  return (
    <PublicComplianceLayout
      title="Administration Cookie & Session Policy"
      eyebrow="Legal & Security"
      lastUpdated="December 31, 2026"
    >
      <div className="space-y-6">
        <p className="text-base leading-relaxed text-[#475569] dark:text-[#94A3B8]">
          The Platform Administration Portal sets only strictly necessary session cookies and local
          UI preferences. No advertising, analytics tracking, or third-party behavioral cookies are
          loaded on administrative routes.
        </p>

        <section className="grid gap-5 md:grid-cols-3">
          <PulseCard eyebrow="SESSION COOKIES" title="HttpOnly & SameSite=Strict">
            <p className="text-xs leading-relaxed text-[#475569] dark:text-[#94A3B8]">
              Authenticated operator sessions use HttpOnly, Secure, SameSite=Strict cookies to
              isolate credentials from client-side scripts and cross-origin requests.
            </p>
          </PulseCard>
          <PulseCard eyebrow="UI PREFERENCES" title="Theme & Cross-Tab Sync">
            <p className="text-xs leading-relaxed text-[#475569] dark:text-[#94A3B8]">
              Local storage retains only light/dark theme preferences and lightweight brand-config
              version signals so open tabs refresh immediately after Brand Studio publishes.
            </p>
          </PulseCard>
          <PulseCard eyebrow="ADMIN MOBILE" title="OS Keychain / Keystore">
            <p className="text-xs leading-relaxed text-[#475569] dark:text-[#94A3B8]">
              Admin Android and iOS apps persist tokens exclusively inside Expo SecureStore and
              clear all credentials on logout or failed session validation.
            </p>
          </PulseCard>
        </section>
      </div>
    </PublicComplianceLayout>
  );
}
