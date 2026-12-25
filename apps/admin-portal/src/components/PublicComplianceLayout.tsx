import Link from "next/link";
import React from "react";

const COMPLIANCE_LINKS = [
  { href: "/privacy", label: "Privacy Policy" },
  { href: "/terms", label: "Platform Terms" },
  { href: "/refund-policy", label: "Billing & Refund Policy" },
  { href: "/data-deletion", label: "Data Deletion" },
  { href: "/acceptable-use", label: "Acceptable Use" },
  { href: "/cookies", label: "Cookie Policy" },
  { href: "/security", label: "Security & SOC" },
  { href: "/pricing", label: "Enterprise Plans" },
  { href: "/about", label: "About" },
  { href: "/contact", label: "Contact" },
  { href: "/status", label: "Status" },
];

export function PublicComplianceLayout({
  title,
  eyebrow,
  lastUpdated = "December 25, 2026",
  children,
}: {
  title: string;
  eyebrow: string;
  lastUpdated?: string;
  children: React.ReactNode;
}): React.ReactElement {
  return (
    <div className="min-h-screen bg-[#FAF8F5] text-[#100D08] dark:bg-[#0B0A09] dark:text-[#F5F2EC]">
      <header className="border-b border-[#E5E0D8] bg-white/80 backdrop-blur dark:border-[#26221D] dark:bg-[#141210]/80">
        <div className="mx-auto flex max-w-5xl flex-wrap items-center justify-between gap-4 px-6 py-4">
          <Link href="/" className="text-base font-bold tracking-tight text-[#E32200]">
            GBS AI Administration
          </Link>
          <nav className="flex flex-wrap items-center gap-4 text-xs font-medium">
            <Link href="/pricing" className="hover:text-[#E32200]">
              Plans
            </Link>
            <Link href="/security" className="hover:text-[#E32200]">
              Security
            </Link>
            <Link href="/privacy" className="hover:text-[#E32200]">
              Privacy
            </Link>
            <Link href="/terms" className="hover:text-[#E32200]">
              Terms
            </Link>
            <Link href="/status" className="hover:text-[#E32200]">
              Status
            </Link>
            <Link href="/contact" className="hover:text-[#E32200]">
              Contact
            </Link>
            <Link href="/" className="rounded bg-[#E32200] px-3 py-1.5 font-bold text-white">
              Admin Sign In
            </Link>
          </nav>
        </div>
      </header>

      <main className="mx-auto max-w-4xl px-6 py-10">
        <p className="text-xs font-bold uppercase tracking-wider text-[#E32200]">{eyebrow}</p>
        <h1 className="mt-1 text-3xl font-bold tracking-tight">{title}</h1>
        <p className="mt-2 text-xs opacity-70">Effective / Last Updated: {lastUpdated}</p>
        <article className="mt-8 space-y-6 text-sm leading-relaxed">{children}</article>
      </main>

      <footer className="mt-16 border-t border-[#E5E0D8] py-8 text-xs dark:border-[#26221D]">
        <div className="mx-auto flex max-w-5xl flex-wrap items-center justify-between gap-4 px-6">
          <p className="opacity-75">
            GBS AI Platform Administration — Multi-Tenant Governance &amp; Compliance
          </p>
          <div className="flex flex-wrap gap-3">
            {COMPLIANCE_LINKS.map((item) => (
              <Link key={item.href} href={item.href} className="hover:text-[#E32200]">
                {item.label}
              </Link>
            ))}
          </div>
        </div>
      </footer>
    </div>
  );
}
