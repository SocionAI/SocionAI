"use client";

import type { AuthSessionData } from "@socion/ts-types";
import {
  ApiClientError,
  AppShell,
  BrandLogo,
  DataTable,
  FormErrorBanner,
  PortalFooter,
  PublicHeader,
  PulseCard,
  StatusBadge,
  UserMenu,
  apiRequest,
  logoutCookieSession,
  type AuthGateSessionPayload,
} from "@socion/ui";
import Link from "next/link";
import { PartnerAccessDenied } from "./PartnerAccessDenied";
import { PartnerAuthGate } from "./PartnerAuthGate";
import { PartnerWorkspaceSuite } from "./PartnerWorkspaceSuite";
import React, { useCallback, useEffect, useId, useState } from "react";

import {
  resolvePartnerAccess,
  scopeSessionToPartnerOrganization,
  type SessionOrganization,
} from "@/lib/partner-access";

export type PartnerSection =
  | "overview"
  | "customers"
  | "whitelabel"
  | "bookings"
  | "payouts"
  | "security";

type PartnerSession = Pick<
  AuthSessionData,
  "access_token" | "user" | "organizations" | "default_organization_id"
>;

interface VerificationDocItem {
  id: string;
  doc_type: string;
  verification_status: string;
}

interface PayoutItem {
  id: string;
  amount_usd: number;
  payout_status: string;
  period_label: string;
}

interface AvailabilityItem {
  id: string;
  staff_name: string;
  day_of_week: number;
  start_time_hhmm: string;
  end_time_hhmm: string;
}

interface DirectoryItem {
  id: string;
  directory_key: string;
  business_name: string;
  sync_status: string;
}

interface SessionItem {
  id: string;
  device_name: string;
  ip_address: string | null;
  is_revoked: boolean;
}

const DAY_NAMES = ["Sun", "Mon", "Tue", "Wed", "Thu", "Fri", "Sat"] as const;

const PARTNER_NAV: Array<{ id: PartnerSection; href: string; label: string }> = [
  { id: "overview", href: "/", label: "Overview" },
  { id: "customers", href: "/customers", label: "Clients & Directories" },
  { id: "whitelabel", href: "/whitelabel", label: "Verification & White-Label" },
  { id: "bookings", href: "/bookings", label: "Bookings & Availability" },
  { id: "payouts", href: "/payouts", label: "Payouts" },
  { id: "security", href: "/settings/security", label: "Security & MFA" },
];

export function PartnerPortalShell({
  initialSection = "overview",
}: {
  initialSection?: PartnerSection;
}): React.ReactElement {
  const formIds = useId();
  const [section, setSection] = useState<PartnerSection>(initialSection);
  const [session, setSession] = useState<PartnerSession | null>(null);
  const [showAuthGate, setShowAuthGate] = useState(false);
  const [accessDenied, setAccessDenied] = useState(false);
  const [authMode, setAuthMode] = useState<"login" | "register" | "reset">("login");

  // Live Partner Workspace state
  const [docs, setDocs] = useState<Array<{ id: string; doc_type: string; verification_status: string }>>([]);
  const [payouts, setPayouts] = useState<Array<{ id: string; amount_usd: number; payout_status: string; period_label: string }>>([]);
  const [availability, setAvailability] = useState<Array<{ id: string; staff_name: string; day_of_week: number; start_time_hhmm: string; end_time_hhmm: string }>>([]);
  const [directories, setDirectories] = useState<Array<{ id: string; directory_key: string; business_name: string; sync_status: string }>>([]);
  const [sessions, setSessions] = useState<Array<{ id: string; device_name: string; ip_address: string | null; is_revoked: boolean }>>([]);

  // Interactive Partner CRUD form state
  const [docType, setDocType] = useState("BUSINESS_LICENSE");
  const [docUrl, setDocUrl] = useState("");
  const [dirKey, setDirKey] = useState("apple_maps");
  const [dirBiz, setDirBiz] = useState("");
  const [staffName, setStaffName] = useState("");
  const [dayOfWeek, setDayOfWeek] = useState(1);
  const [startTime, setStartTime] = useState("09:00");
  const [endTime, setEndTime] = useState("17:00");
  const [enrollSecret, setEnrollSecret] = useState<string | null>(null);
  const [totpVerifyCode, setTotpVerifyCode] = useState("");
  const [wsNotice, setWsNotice] = useState<string | null>(null);
  const [wsError, setWsError] = useState<string | null>(null);
  const [loggingOut, setLoggingOut] = useState(false);
  const [logoutError, setLogoutError] = useState<string | null>(null);

  const handleLogout = async (): Promise<void> => {
    setLoggingOut(true);
    setLogoutError(null);
    try {
      await logoutCookieSession();
      setSession(null);
      setShowAuthGate(true);
    } catch {
      setLogoutError("We couldn't confirm sign-out. Please try again.");
    } finally {
      setLoggingOut(false);
    }
  };

  useEffect(() => {
    let active = true;
    void (async () => {
      try {
        const res = await apiRequest<PartnerSession>("/api/v1/auth/me");
        if (!active) return;
        const decision = resolvePartnerAccess(
          res.data?.user
            ? (res.data as unknown as { organizations?: SessionOrganization[] })
            : null,
        );
        if (decision.allowed && res.data) {
          setAccessDenied(false);
          setSession(scopeSessionToPartnerOrganization(res.data, decision.agencyOrgId));
        } else if (decision.reason === "not-partner") {
          // Authenticated but not a partner: never render the Partner workspace.
          setSession(null);
          setAccessDenied(true);
        }
      } catch {
        // Anonymous visitor stays on public landing / auth gate
      }
    })();
    return () => {
      active = false;
    };
  }, []);

  const acceptPartnerSession = useCallback((payload: AuthGateSessionPayload): boolean => {
    const decision = resolvePartnerAccess(
      payload as unknown as { organizations?: SessionOrganization[] },
    );
    if (!decision.allowed || !payload?.user) {
      setSession(null);
      setAccessDenied(true);
      return false;
    }
    setAccessDenied(false);
    setSession(
      scopeSessionToPartnerOrganization(payload as unknown as PartnerSession, decision.agencyOrgId),
    );
    return true;
  }, []);

  const loadPartnerData = useCallback(async (s: PartnerSession): Promise<void> => {
    const orgId = s.default_organization_id ?? s.organizations[0]?.organization_id;
    try {
      const sessRes = await apiRequest<typeof sessions>("/api/v1/auth/sessions", {
        accessToken: s.access_token,
      });
      setSessions(sessRes.data);
    } catch {
      // ignore
    }
    if (!orgId) return;
    try {
      const [dRes, pRes, aRes, dirRes] = await Promise.all([
        apiRequest<typeof docs>("/api/v1/engagement/partner/verification-docs", {
          accessToken: s.access_token,
          organizationId: orgId,
        }),
        apiRequest<typeof payouts>("/api/v1/engagement/partner/payouts", {
          accessToken: s.access_token,
          organizationId: orgId,
        }),
        apiRequest<typeof availability>("/api/v1/engagement/availability", {
          accessToken: s.access_token,
          organizationId: orgId,
        }),
        apiRequest<typeof directories>("/api/v1/engagement/directories", {
          accessToken: s.access_token,
          organizationId: orgId,
        }),
      ]);
      setDocs(dRes.data);
      setPayouts(pRes.data);
      setAvailability(aRes.data);
      setDirectories(dirRes.data);
    } catch {
      // Keep UI responsive if optional partner records are empty
    }
  }, []);

  useEffect(() => {
    if (session) {
      void loadPartnerData(session);
    }
  }, [session, loadPartnerData]);

  const activeOrgId = session?.default_organization_id ?? session?.organizations[0]?.organization_id ?? null;

  const handleSubmitDoc = async (e: React.FormEvent<HTMLFormElement>): Promise<void> => {
    e.preventDefault();
    if (!session || !activeOrgId) return;
    setWsError(null);
    setWsNotice(null);
    try {
      await apiRequest("/api/v1/engagement/partner/verification-docs", {
        method: "POST",
        accessToken: session.access_token,
        organizationId: activeOrgId,
        body: { doc_type: docType, document_url: docUrl },
      });
      setDocUrl("");
      setWsNotice("Verification document submitted.");
      await loadPartnerData(session);
    } catch (err) {
      setWsError(err instanceof ApiClientError ? err.message : "Failed to submit document.");
    }
  };

  const handleSyncDir = async (e: React.FormEvent<HTMLFormElement>): Promise<void> => {
    e.preventDefault();
    if (!session || !activeOrgId) return;
    setWsError(null);
    setWsNotice(null);
    try {
      await apiRequest("/api/v1/engagement/directories", {
        method: "PUT",
        accessToken: session.access_token,
        organizationId: activeOrgId,
        body: { directory_key: dirKey, business_name: dirBiz },
      });
      setDirBiz("");
      setWsNotice("Directory listing queued for sync.");
      await loadPartnerData(session);
    } catch (err) {
      setWsError(err instanceof ApiClientError ? err.message : "Failed to queue directory sync.");
    }
  };

  const handleAddAvailability = async (e: React.FormEvent<HTMLFormElement>): Promise<void> => {
    e.preventDefault();
    if (!session || !activeOrgId) return;
    setWsError(null);
    setWsNotice(null);
    try {
      await apiRequest("/api/v1/engagement/availability", {
        method: "POST",
        accessToken: session.access_token,
        organizationId: activeOrgId,
        body: {
          staff_name: staffName,
          day_of_week: dayOfWeek,
          start_time_hhmm: startTime,
          end_time_hhmm: endTime,
        },
      });
      setStaffName("");
      setWsNotice("Staff availability rule saved.");
      await loadPartnerData(session);
    } catch (err) {
      setWsError(err instanceof ApiClientError ? err.message : "Failed to save availability.");
    }
  };

  const handleEnrollMfa = async (): Promise<void> => {
    if (!session) return;
    setWsError(null);
    try {
      const res = await apiRequest<{ secret: string }>("/api/v1/auth/mfa/enroll", {
        method: "POST",
        accessToken: session.access_token,
      });
      setEnrollSecret(res.data.secret);
      setWsNotice("Enter the TOTP secret in your authenticator app and verify.");
    } catch (err) {
      setWsError(err instanceof ApiClientError ? err.message : "MFA enroll failed.");
    }
  };

  const handleVerifyMfa = async (e: React.FormEvent<HTMLFormElement>): Promise<void> => {
    e.preventDefault();
    if (!session) return;
    setWsError(null);
    try {
      await apiRequest("/api/v1/auth/mfa/verify", {
        method: "POST",
        accessToken: session.access_token,
        body: { code: totpVerifyCode },
      });
      setEnrollSecret(null);
      setTotpVerifyCode("");
      setWsNotice("Two-factor authentication enabled.");
    } catch (err) {
      setWsError(err instanceof ApiClientError ? err.message : "Invalid TOTP code.");
    }
  };

  if (accessDenied && !session) {
    return (
      <PartnerAccessDenied
        onSignInAsPartner={() => {
          setAccessDenied(false);
          setAuthMode("login");
          setShowAuthGate(true);
        }}
      />
    );
  }

  if (!session && !showAuthGate) {
    return (
      <div className="min-h-screen w-full bg-[#F8FAFC] text-[var(--brand-ink)] dark:bg-[var(--brand-ink)] dark:text-white">
        <PublicHeader
          eyebrow="SocionAI Partner Network"
          title="SocionAI for Partners"
          navItems={[
            { href: "#partner-features", label: "Features" },
            {
              href: process.env.NEXT_PUBLIC_CUSTOMER_PORTAL_URL ?? "http://localhost:3000",
              label: "SocionAI Workspace",
            },
            {
              href: `${process.env.NEXT_PUBLIC_CUSTOMER_PORTAL_URL ?? "http://localhost:3000"}/pricing`,
              label: "Pricing",
            },
          ]}
          primaryAction={{
            label: "Login",
            onClick: () => {
              setAuthMode("login");
              setShowAuthGate(true);
            },
          }}
        />

        <main className="w-full space-y-12 px-4 py-10 sm:px-6 lg:px-10">
          <section className="rounded-[14px] border border-[var(--brand-ink)]/10 bg-white p-8 shadow-sm lg:p-12 dark:border-white/10 dark:bg-[#090D16]">
            <p className="text-xs font-extrabold uppercase tracking-wider text-[var(--brand-primary)]">
              SocionAI · Partner, Restaurant &amp; Vendor Command Center
            </p>
            <h1 className="mt-3 max-w-4xl text-3xl font-black tracking-tight sm:text-5xl">
              Scale Client Growth, Bookings &amp; White-Label Operations From SocionAI for Partners.
            </h1>
            <p className="mt-4 max-w-3xl text-sm leading-relaxed opacity-80 sm:text-base">
              Built for restaurants, local service vendors, marketing agencies, and enterprise
              resellers—manage multi-client accounts, KYC verification, staff availability,
              directory sync, and partner payouts across Web, Android, and iOS.
            </p>
            <div className="mt-6 flex flex-wrap gap-3">
              <button
                type="button"
                onClick={() => {
                  setAuthMode("register");
                  setShowAuthGate(true);
                }}
                className="rounded-[6px] bg-[var(--brand-primary)] px-5 py-2.5 text-sm font-bold text-white hover:bg-[#134E4A]"
              >
                Register Partner / Vendor
              </button>
              <button
                type="button"
                onClick={() => {
                  setAuthMode("login");
                  setShowAuthGate(true);
                }}
                className="rounded-[6px] border border-[var(--brand-ink)]/20 bg-[#F8FAFC] px-5 py-2.5 text-sm font-bold hover:border-[var(--brand-primary)] dark:border-white/20 dark:bg-[#1E293B]"
              >
                Sign In to SocionAI for Partners
              </button>
            </div>
          </section>

          <section id="partner-features" className="grid gap-6 md:grid-cols-3">
            <PulseCard title="Multi-Client & White-Label" eyebrow="Agency & Reseller">
              <p className="text-xs leading-relaxed opacity-80">
                Onboard client organizations with custom domains, partner branding, and PostgreSQL
                RLS tenant isolation.
              </p>
            </PulseCard>
            <PulseCard title="Bookings, Staff & Directories" eyebrow="Restaurants & Vendors">
              <p className="text-xs leading-relaxed opacity-80">
                Configure staff availability rules, appointment slots, consent-gated IVR queues, and
                multi-directory NAP listings.
              </p>
            </PulseCard>
            <PulseCard title="KYC Verification & Payouts" eyebrow="Enterprise FinOps">
              <p className="text-xs leading-relaxed opacity-80">
                Submit business verification documents, track settlement ledgers, and manage Partner
                Android &amp; iOS apps.
              </p>
            </PulseCard>
          </section>
        </main>

        <footer className="border-t border-[var(--brand-ink)]/10 py-6 text-xs dark:border-white/10">
          <div className="flex w-full flex-wrap items-center justify-between gap-4 px-4 sm:px-6 lg:px-10">
            <div className="space-y-1">
              <p className="opacity-70">&copy; {new Date().getFullYear()} SocionAI. All rights reserved.</p>
            </div>
            <nav className="flex flex-wrap gap-3 font-medium">
              <Link href="/privacy" className="hover:text-[var(--brand-primary)]">Privacy</Link>
              <Link href="/terms" className="hover:text-[var(--brand-primary)]">Terms</Link>
              <Link href="/refund-policy" className="hover:text-[var(--brand-primary)]">Refund Policy</Link>
              <Link href="/data-deletion" className="hover:text-[var(--brand-primary)]">Data Deletion</Link>
              <Link href="/acceptable-use" className="hover:text-[var(--brand-primary)]">Acceptable Use</Link>
            </nav>
          </div>
        </footer>
      </div>
    );
  }

  if (!session) {
    return (
      <PartnerAuthGate
        initialMode={authMode}
        onBackToHome={() => setShowAuthGate(false)}
        onAuthenticated={(payload: AuthGateSessionPayload) => {
          if (acceptPartnerSession(payload)) {
            setShowAuthGate(false);
          }
        }}
      />
    );
  }

  return (
    <AppShell
      productEyebrow="SocionAI Partner Suite"
      productTitle="SocionAI for Partners"
      navAriaLabel="Partner navigation"
      navTestIdPrefix="partner-nav"
      items={PARTNER_NAV.map((n) => ({
        id: n.id,
        label: n.label,
        group: "Partner Workspace",
      }))}
      activeId={section}
      onNavigate={(id) => {
        const next = id as PartnerSection;
        setSection(next);
        const match = PARTNER_NAV.find((n) => n.id === next);
        if (match && typeof window !== "undefined" && window.location.pathname !== match.href) {
          window.history.pushState(null, "", match.href);
        }
      }}
      footer={<PortalFooter portalScope="partner" />}
      leading={<BrandLogo size="standard" />}
      trailing={
        <UserMenu
          email={session.user.email}
          displayName={session.user.full_name}
          organizationLabel="Partner Suite"
          roleLabel="PARTNER"
          statusLabel={session.user.is_verified ? "VERIFIED" : "PENDING"}
          statusTone={session.user.is_verified ? "success" : "neutral"}
          triggerTestId="partner-user-menu-trigger"
          emailTestId="partner-user-email"
          logoutTestId="partner-logout-btn"
          signingOut={loggingOut}
          onSignOut={() => void handleLogout()}
        />
      }
    >
      <div className="w-full space-y-6">
        <FormErrorBanner message={logoutError} />
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div>
            <p className="text-xs font-bold uppercase tracking-wider text-[var(--brand-primary)] dark:text-[#2DD4BF]">
              Partner Workspace · {PARTNER_NAV.find((n) => n.id === section)?.label ?? section.toUpperCase()}
            </p>
            <h1 className="text-2xl font-bold">Welcome, {session.user.full_name}</h1>
          </div>
        </div>

        <FormErrorBanner message={wsError} />
        {wsNotice && (
          <div
            role="status"
            className="rounded border border-emerald-500/30 bg-emerald-500/10 px-3 py-2 text-xs text-emerald-700 dark:text-emerald-300"
          >
            {wsNotice}
          </div>
        )}

        {section === "overview" && (
          <>
            <div className="grid gap-4 md:grid-cols-4">
              <PulseCard title="Client Orgs" eyebrow="Tenants">
                <p className="text-2xl font-bold">{session.organizations.length}</p>
              </PulseCard>
              <PulseCard title="Verification Docs" eyebrow="KYC">
                <p className="text-2xl font-bold">{docs.length}</p>
              </PulseCard>
              <PulseCard title="Staff Availability" eyebrow="Bookings">
                <p className="text-2xl font-bold">{availability.length}</p>
              </PulseCard>
              <PulseCard title="Directory Listings" eyebrow="NAP Sync">
                <p className="text-2xl font-bold">{directories.length}</p>
              </PulseCard>
            </div>
            <PartnerWorkspaceSuite accessToken={session.access_token} />
          </>
        )}

        {section === "customers" && (
          <div className="space-y-6">
            <PulseCard title="Client Organizations" eyebrow="Multi-Tenant Portfolio">
              <DataTable
                columns={[
                  { key: "name", header: "Organization", render: (o) => <span className="font-semibold">{o.organization_name}</span> },
                  { key: "type", header: "Type", render: (o) => o.org_type },
                  { key: "role", header: "Role", render: (o) => o.role },
                  { key: "status", header: "Status", render: (o) => <StatusBadge status={o.status} /> },
                ]}
                rows={session.organizations}
                rowKey={(o) => o.organization_id}
                emptyTitle="No client organizations yet"
                emptyDescription="Client organizations you manage will appear here."
                testId="partner-orgs-table"
              />
            </PulseCard>

            <PulseCard title="Directory NAP Sync" eyebrow="Apple Maps, Bing & Yelp">
              <form onSubmit={(e) => void handleSyncDir(e)} className="flex flex-wrap items-end gap-3 text-xs">
                <div>
                  <label htmlFor={`${formIds}-dir-key`} className="mb-1 block font-bold">
                    Directory
                  </label>
                  <select
                    id={`${formIds}-dir-key`}
                    value={dirKey}
                    onChange={(e) => setDirKey(e.target.value)}
                    className="min-h-10 rounded-[6px] border border-[#CBD5E1] bg-white px-2.5 py-1.5 dark:border-[#334155] dark:bg-[#090D16]"
                  >
                    <option value="apple_maps">Apple Maps</option>
                    <option value="bing_places">Bing Places</option>
                    <option value="yelp">Yelp</option>
                  </select>
                </div>
                <div className="min-w-[12rem] flex-1">
                  <label htmlFor={`${formIds}-dir-biz`} className="mb-1 block font-bold">
                    Business Name
                  </label>
                  <input
                    id={`${formIds}-dir-biz`}
                    type="text"
                    value={dirBiz}
                    onChange={(e) => setDirBiz(e.target.value)}
                    placeholder="Business name"
                    required
                    className="min-h-10 w-full rounded-[6px] border border-[#CBD5E1] bg-transparent px-3 py-1.5 dark:border-[#334155]"
                  />
                </div>
                <button
                  type="submit"
                  className="min-h-10 rounded-[6px] bg-[var(--brand-primary)] px-4 py-1.5 font-bold text-white hover:bg-[#115E59]"
                >
                  Sync Listing
                </button>
              </form>
              <div className="mt-4">
                <DataTable<DirectoryItem>
                  columns={[
                    { key: "directory", header: "Directory", render: (d) => <span className="font-semibold">{d.directory_key}</span> },
                    { key: "business", header: "Business", render: (d) => d.business_name },
                    { key: "status", header: "Sync Status", render: (d) => <StatusBadge status={d.sync_status} /> },
                  ]}
                  rows={directories}
                  rowKey={(d) => d.id}
                  emptyTitle="No directory listings synced"
                  testId="partner-directories-table"
                />
              </div>
            </PulseCard>

            <PartnerWorkspaceSuite accessToken={session.access_token} />
          </div>
        )}

        {section === "whitelabel" && (
          <div className="space-y-6">
            <PulseCard title="Partner KYC Verification" eyebrow="Submit & Track Docs">
              <form onSubmit={(e) => void handleSubmitDoc(e)} className="flex flex-wrap items-end gap-3 text-xs">
                <div>
                  <label htmlFor={`${formIds}-doc-type`} className="mb-1 block font-bold">
                    Document Type
                  </label>
                  <select
                    id={`${formIds}-doc-type`}
                    value={docType}
                    onChange={(e) => setDocType(e.target.value)}
                    className="min-h-10 rounded-[6px] border border-[#CBD5E1] bg-white px-2.5 py-1.5 dark:border-[#334155] dark:bg-[#090D16]"
                  >
                    <option value="BUSINESS_LICENSE">Business License</option>
                    <option value="TAX_ID">Tax ID</option>
                    <option value="FOOD_PERMIT">Food / Vendor Permit</option>
                  </select>
                </div>
                <div className="min-w-[14rem] flex-1">
                  <label htmlFor={`${formIds}-doc-url`} className="mb-1 block font-bold">
                    Document URL
                  </label>
                  <input
                    id={`${formIds}-doc-url`}
                    type="url"
                    value={docUrl}
                    onChange={(e) => setDocUrl(e.target.value)}
                    placeholder="https://storage.socionai.com/docs/license.pdf"
                    required
                    className="min-h-10 w-full rounded-[6px] border border-[#CBD5E1] bg-transparent px-3 py-1.5 dark:border-[#334155]"
                  />
                </div>
                <button
                  type="submit"
                  className="min-h-10 rounded-[6px] bg-[var(--brand-primary)] px-4 py-1.5 font-bold text-white hover:bg-[#115E59]"
                >
                  Submit Document
                </button>
              </form>
              <div className="mt-4">
                <DataTable<VerificationDocItem>
                  columns={[
                    { key: "doc_type", header: "Document Type", render: (d) => <span className="font-semibold">{d.doc_type}</span> },
                    { key: "status", header: "Verification Status", render: (d) => <StatusBadge status={d.verification_status} /> },
                  ]}
                  rows={docs}
                  rowKey={(d) => d.id}
                  emptyTitle="No verification documents submitted"
                  testId="partner-kyc-table"
                />
              </div>
            </PulseCard>

            <PulseCard title="White-Label Domain &amp; Branding Readiness" eyebrow="Agency White-Label">
              <p className="text-xs text-[#475569] dark:text-[#94A3B8]">
                Custom CNAME domain verification and partner-scoped brand token overrides are
                provisioned once your Partner KYC status is verified. Active workspace:{" "}
                <strong className="text-[var(--brand-ink)] dark:text-[#F8FAFC]">
                  {session.organizations[0]?.organization_name ?? "Partner Workspace"}
                </strong>
                .
              </p>
            </PulseCard>
          </div>
        )}

        {section === "bookings" && (
          <PulseCard title="Staff Availability &amp; Bookings" eyebrow="Vendor Scheduling">
            <form onSubmit={(e) => void handleAddAvailability(e)} className="grid gap-3 text-xs sm:grid-cols-2 lg:grid-cols-5">
              <div>
                <label htmlFor={`${formIds}-staff-name`} className="mb-1 block font-bold">
                  Staff Name
                </label>
                <input
                  id={`${formIds}-staff-name`}
                  type="text"
                  value={staffName}
                  onChange={(e) => setStaffName(e.target.value)}
                  placeholder="Staff name"
                  required
                  className="min-h-10 w-full rounded-[6px] border border-[#CBD5E1] bg-transparent px-2.5 py-1.5 dark:border-[#334155]"
                />
              </div>
              <div>
                <label htmlFor={`${formIds}-day-of-week`} className="mb-1 block font-bold">
                  Day of Week
                </label>
                <select
                  id={`${formIds}-day-of-week`}
                  value={dayOfWeek}
                  onChange={(e) => setDayOfWeek(Number(e.target.value))}
                  className="min-h-10 w-full rounded-[6px] border border-[#CBD5E1] bg-white px-2.5 py-1.5 dark:border-[#334155] dark:bg-[#090D16]"
                >
                  {DAY_NAMES.map((day, idx) => (
                    <option key={day} value={idx}>
                      {day} ({idx})
                    </option>
                  ))}
                </select>
              </div>
              <div>
                <label htmlFor={`${formIds}-start-time`} className="mb-1 block font-bold">
                  Start Time (HH:MM)
                </label>
                <input
                  id={`${formIds}-start-time`}
                  type="time"
                  value={startTime}
                  onChange={(e) => setStartTime(e.target.value)}
                  required
                  className="min-h-10 w-full rounded-[6px] border border-[#CBD5E1] bg-transparent px-2.5 py-1.5 dark:border-[#334155]"
                />
              </div>
              <div>
                <label htmlFor={`${formIds}-end-time`} className="mb-1 block font-bold">
                  End Time (HH:MM)
                </label>
                <input
                  id={`${formIds}-end-time`}
                  type="time"
                  value={endTime}
                  onChange={(e) => setEndTime(e.target.value)}
                  required
                  className="min-h-10 w-full rounded-[6px] border border-[#CBD5E1] bg-transparent px-2.5 py-1.5 dark:border-[#334155]"
                />
              </div>
              <div className="flex items-end">
                <button
                  type="submit"
                  className="min-h-10 w-full rounded-[6px] bg-[var(--brand-primary)] px-3 py-1.5 font-bold text-white hover:bg-[#115E59]"
                >
                  Add Slot
                </button>
              </div>
            </form>
            <div className="mt-4">
              <DataTable<AvailabilityItem>
                columns={[
                  { key: "staff", header: "Staff", render: (a) => <span className="font-semibold">{a.staff_name}</span> },
                  { key: "day", header: "Day", render: (a) => DAY_NAMES[a.day_of_week] ?? `Day ${a.day_of_week}` },
                  { key: "window", header: "Hours", render: (a) => `${a.start_time_hhmm} – ${a.end_time_hhmm}` },
                ]}
                rows={availability}
                rowKey={(a) => a.id}
                emptyTitle="No staff availability slots yet"
                testId="partner-availability-table"
              />
            </div>
          </PulseCard>
        )}

        {section === "payouts" && (
          <PulseCard title="Partner Payouts &amp; Settlements" eyebrow="FinOps Ledger">
            <DataTable<PayoutItem>
              columns={[
                { key: "period", header: "Period", render: (p) => <span className="font-semibold">{p.period_label}</span> },
                { key: "amount", header: "Amount", align: "right", render: (p) => <span className="font-bold">${p.amount_usd.toFixed(2)}</span> },
                { key: "status", header: "Status", render: (p) => <StatusBadge status={p.payout_status} /> },
              ]}
              rows={payouts}
              rowKey={(p) => p.id}
              exportFilename="partner-payouts"
              emptyTitle="No partner payout records yet"
              emptyDescription="Settlements appear here after client billing cycles close."
              testId="partner-payouts-table"
            />
          </PulseCard>
        )}

        {section === "security" && (
          <div className="space-y-6">
            <PulseCard title="Partner Security &amp; TOTP MFA" eyebrow="Account Protection">
              <div className="space-y-3 text-xs">
                {!enrollSecret ? (
                  <button
                    type="button"
                    onClick={() => void handleEnrollMfa()}
                    className="min-h-10 rounded-[6px] bg-[var(--brand-primary)] px-4 py-1.5 font-bold text-white hover:bg-[#115E59]"
                  >
                    Enroll TOTP MFA
                  </button>
                ) : (
                  <form onSubmit={(e) => void handleVerifyMfa(e)} className="space-y-2">
                    <p className="font-mono text-[11px]">Secret: {enrollSecret}</p>
                    <div className="flex flex-wrap items-end gap-2">
                      <div>
                        <label htmlFor={`${formIds}-totp-code`} className="mb-1 block font-bold">
                          6-Digit TOTP Code
                        </label>
                        <input
                          id={`${formIds}-totp-code`}
                          type="text"
                          value={totpVerifyCode}
                          onChange={(e) => setTotpVerifyCode(e.target.value)}
                          placeholder="123456"
                          required
                          className="min-h-10 rounded-[6px] border border-[#CBD5E1] bg-transparent px-3 py-1 dark:border-[#334155]"
                        />
                      </div>
                      <button
                        type="submit"
                        className="min-h-10 rounded-[6px] bg-[var(--brand-primary)] px-4 py-1 font-bold text-white hover:bg-[#115E59]"
                      >
                        Verify
                      </button>
                    </div>
                  </form>
                )}
              </div>
            </PulseCard>

            <PulseCard title="Active Sessions" eyebrow="Session Audit">
              <DataTable<SessionItem>
                columns={[
                  { key: "device", header: "Device", render: (s) => <span className="font-semibold">{s.device_name}</span> },
                  { key: "ip", header: "IP Address", render: (s) => s.ip_address ?? "Unknown" },
                  { key: "status", header: "Status", render: (s) => <StatusBadge status={s.is_revoked ? "REVOKED" : "ACTIVE"} /> },
                ]}
                rows={sessions}
                rowKey={(s) => s.id}
                emptyTitle="No active sessions recorded"
                testId="partner-sessions-table"
              />
            </PulseCard>
          </div>
        )}
      </div>
    </AppShell>
  );
}
