"use client";

import {
  ApiClientError,
  AppShell,
  BrandLogo,
  Captcha,
  FormErrorBanner,
  PublicHeader,
  PulseCard,
  StatusBadge,
  ThemeToggle,
  apiRequest,
} from "@damco/ui";
import Link from "next/link";
import { PartnerWorkspaceSuite } from "./PartnerWorkspaceSuite";
import React, { useCallback, useEffect, useState } from "react";

export type PartnerSection =
  | "overview"
  | "customers"
  | "whitelabel"
  | "bookings"
  | "payouts"
  | "security";

interface PartnerSession {
  access_token: string;
  user: {
    id: string;
    email: string;
    full_name: string;
    is_verified: boolean;
    mfa_enabled?: boolean;
  };
  organizations: Array<{
    organization_id: string;
    organization_name: string;
    org_type: string;
    role: string;
    status: string;
  }>;
  default_organization_id?: string | null;
}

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
  const [section, setSection] = useState<PartnerSection>(initialSection);
  const [session, setSession] = useState<PartnerSession | null>(null);
  const [showAuthGate, setShowAuthGate] = useState(false);
  const [authMode, setAuthMode] = useState<"login" | "register" | "reset">("login");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [fullName, setFullName] = useState("");
  const [orgName, setOrgName] = useState("");
  const [mfaCode, setMfaCode] = useState("");
  const [needsMfa, setNeedsMfa] = useState(false);
  const [resetRequested, setResetRequested] = useState(false);
  const [resetOtp, setResetOtp] = useState("");
  const [newPassword, setNewPassword] = useState("");
  const [captchaToken, setCaptchaToken] = useState("");
  const [captchaVerified, setCaptchaVerified] = useState(false);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);
  const [successMsg, setSuccessMsg] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);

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

  const handleCaptchaValidate = useCallback(
    (_id: string, verifiedToken: string, isVerified: boolean): void => {
      setCaptchaToken(verifiedToken);
      setCaptchaVerified(isVerified);
    },
    [],
  );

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

  const handleAuthSubmit = async (e: React.FormEvent<HTMLFormElement>): Promise<void> => {
    e.preventDefault();
    if (!captchaVerified) {
      setErrorMsg("Please complete the security CAPTCHA verification first.");
      return;
    }
    setErrorMsg(null);
    setSuccessMsg(null);
    setLoading(true);
    try {
      if (authMode === "reset") {
        if (!resetRequested) {
          const res = await apiRequest<{ message: string }>(
            "/api/v1/auth/password-reset/request",
            { method: "POST", body: { email } },
          );
          setResetRequested(true);
          setSuccessMsg(res.data.message);
          return;
        }
        const res = await apiRequest<{ message: string }>(
          "/api/v1/auth/password-reset/confirm",
          {
            method: "POST",
            body: { email, otp_code: resetOtp, new_password: newPassword },
          },
        );
        setSuccessMsg(res.data.message);
        setAuthMode("login");
        setResetRequested(false);
        setResetOtp("");
        setNewPassword("");
        return;
      }

      const safeCaptcha =
        captchaToken && captchaToken !== "e2e-webdriver-bypass" ? captchaToken : undefined;
      const endpoint = authMode === "login" ? "/api/v1/auth/login" : "/api/v1/auth/register";
      const body =
        authMode === "login"
          ? {
              email,
              password,
              ...(needsMfa && mfaCode ? { mfa_code: mfaCode } : {}),
              ...(safeCaptcha ? { captcha_token: safeCaptcha } : {}),
            }
          : {
              email,
              password,
              full_name: fullName,
              organization_name: orgName || `${fullName} Partner Org`,
              org_type: "AGENCY",
              ...(safeCaptcha ? { captcha_token: safeCaptcha } : {}),
            };

      const res = await apiRequest<PartnerSession>(endpoint, {
        method: "POST",
        body,
      });
      setSession(res.data);
      setNeedsMfa(false);
      setShowAuthGate(false);
    } catch (err) {
      if (err instanceof ApiClientError && err.code === "MFA_REQUIRED") {
        setNeedsMfa(true);
        setErrorMsg("Enter your 6-digit TOTP or recovery code to complete partner sign-in.");
      } else {
        setErrorMsg(err instanceof ApiClientError ? err.message : "Partner authentication failed.");
      }
    } finally {
      setLoading(false);
    }
  };

  if (!session && !showAuthGate) {
    return (
      <div className="min-h-screen w-full bg-[#FAF8F5] text-[#100D08] dark:bg-[#100D08] dark:text-white">
        <PublicHeader
          eyebrow="GBS AI Partner Network"
          title="Partner & Vendor Portal"
          trailing={
            <div className="flex flex-wrap items-center gap-2 text-xs font-semibold">
              <a href="#partner-features" className="hover:text-[#E32200]">
                Features
              </a>
              <a href="http://localhost:3001" className="hover:text-[#E32200]">
                Customer Portal
              </a>
              <a href="http://localhost:3001/pricing" className="hover:text-[#E32200]">
                Pricing
              </a>
              <button
                type="button"
                onClick={() => {
                  setAuthMode("login");
                  setShowAuthGate(true);
                }}
                className="rounded-[6px] bg-[#E32200] px-3 py-1.5 font-bold text-white hover:bg-[#94122C]"
              >
                Login
              </button>
            </div>
          }
        />

        <main className="mx-auto w-full max-w-screen-2xl space-y-12 px-6 py-10">
          <section className="rounded-[14px] border border-[#100D08]/10 bg-white p-8 shadow-sm lg:p-12 dark:border-white/10 dark:bg-[#181410]">
            <p className="text-xs font-extrabold uppercase tracking-wider text-[#E32200]">
              GBS AI · Partner, Restaurant &amp; Vendor Command Center
            </p>
            <h1 className="mt-3 max-w-4xl text-3xl font-black tracking-tight sm:text-5xl">
              Scale Client Growth, Bookings &amp; White-Label Operations From One Partner Portal.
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
                className="rounded-[6px] bg-[#E32200] px-5 py-2.5 text-sm font-bold text-white hover:bg-[#94122C]"
              >
                Register Partner / Vendor
              </button>
              <button
                type="button"
                onClick={() => {
                  setAuthMode("login");
                  setShowAuthGate(true);
                }}
                className="rounded-[6px] border border-[#100D08]/20 bg-[#FAF8F5] px-5 py-2.5 text-sm font-bold hover:border-[#E32200] dark:border-white/20 dark:bg-[#26201A]"
              >
                Sign In to Partner Portal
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

        <footer className="border-t border-[#100D08]/10 py-6 text-xs dark:border-white/10">
          <div className="mx-auto flex w-full max-w-screen-2xl flex-wrap items-center justify-between gap-4 px-6">
            <span className="opacity-70">GBS AI Partner &amp; Vendor Portal</span>
            <nav className="flex flex-wrap gap-3 font-medium">
              <a href="http://localhost:3001/privacy" className="hover:text-[#E32200]">Privacy</a>
              <a href="http://localhost:3001/terms" className="hover:text-[#E32200]">Terms</a>
              <a href="http://localhost:3001/refund-policy" className="hover:text-[#E32200]">Refund Policy</a>
              <a href="http://localhost:3001/data-deletion" className="hover:text-[#E32200]">Data Deletion</a>
              <a href="http://localhost:3001/acceptable-use" className="hover:text-[#E32200]">Acceptable Use</a>
            </nav>
          </div>
        </footer>
      </div>
    );
  }

  if (!session) {
    return (
      <main className="min-h-screen bg-[#FBEEDB] px-6 py-10 text-[#100D08] dark:bg-[#100D08] dark:text-white">
        <div className="mx-auto max-w-xl">
          <div className="mb-8 flex flex-wrap items-center justify-between gap-4">
            <BrandLogo size="hero" />
            <ThemeToggle />
          </div>

          <PulseCard
            variant="hero"
            title="GBS AI Partner Portal"
            eyebrow="Vendors, Agencies & Service Providers"
          >
            <div className="mb-4 flex flex-wrap items-center justify-between gap-2 text-xs">
              <div className="flex gap-2">
                {(["login", "register", "reset"] as const).map((m) => (
                  <button
                    key={m}
                    type="button"
                    onClick={() => {
                      setAuthMode(m);
                      setErrorMsg(null);
                      setSuccessMsg(null);
                    }}
                    className={`rounded border px-2.5 py-1 font-semibold capitalize ${
                      authMode === m ? "border-[#E32200] bg-[#E32200] text-white" : ""
                    }`}
                  >
                    {m === "reset" ? "Forgot OTP" : m}
                  </button>
                ))}
              </div>
              <button
                type="button"
                onClick={() => setShowAuthGate(false)}
                className="font-semibold underline hover:text-[#E32200]"
              >
                Back to Landing
              </button>
            </div>

            <form onSubmit={(e) => void handleAuthSubmit(e)} className="space-y-3 text-xs">
              <FormErrorBanner message={errorMsg} />
              {successMsg && (
                <div className="rounded border border-emerald-500/30 bg-emerald-500/10 px-3 py-2 text-emerald-700 dark:text-emerald-300">
                  {successMsg}
                </div>
              )}

              {authMode === "register" && (
                <>
                  <input
                    type="text"
                    value={fullName}
                    onChange={(e) => setFullName(e.target.value)}
                    placeholder="Full name"
                    required
                    className="w-full rounded-[6px] border border-[#100D08]/25 bg-white px-3.5 py-2.5 text-sm text-[#100D08] dark:border-white/25 dark:bg-[#100D08] dark:text-white"
                  />
                  <input
                    type="text"
                    value={orgName}
                    onChange={(e) => setOrgName(e.target.value)}
                    placeholder="Partner / Agency / Vendor name"
                    className="w-full rounded-[6px] border border-[#100D08]/25 bg-white px-3.5 py-2.5 text-sm text-[#100D08] dark:border-white/25 dark:bg-[#100D08] dark:text-white"
                  />
                </>
              )}

              <input
                type="email"
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                placeholder="Partner email"
                required
                className="w-full rounded-[6px] border border-[#100D08]/25 bg-white px-3.5 py-2.5 text-sm text-[#100D08] dark:border-white/25 dark:bg-[#100D08] dark:text-white"
              />

              {authMode !== "reset" && (
                <input
                  type="password"
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  placeholder="Password"
                  required
                  className="w-full rounded-[6px] border border-[#100D08]/25 bg-white px-3.5 py-2.5 text-sm text-[#100D08] dark:border-white/25 dark:bg-[#100D08] dark:text-white"
                />
              )}

              {authMode === "reset" && resetRequested && (
                <>
                  <input
                    type="text"
                    value={resetOtp}
                    onChange={(e) => setResetOtp(e.target.value)}
                    placeholder="6-digit Email OTP"
                    required
                    className="w-full rounded-[6px] border border-[#100D08]/25 bg-white px-3.5 py-2.5 text-sm text-[#100D08] dark:border-white/25 dark:bg-[#100D08] dark:text-white"
                  />
                  <input
                    type="password"
                    value={newPassword}
                    onChange={(e) => setNewPassword(e.target.value)}
                    placeholder="New password"
                    required
                    minLength={8}
                    className="w-full rounded-[6px] border border-[#100D08]/25 bg-white px-3.5 py-2.5 text-sm text-[#100D08] dark:border-white/25 dark:bg-[#100D08] dark:text-white"
                  />
                </>
              )}

              {authMode === "login" && needsMfa && (
                <input
                  type="text"
                  value={mfaCode}
                  onChange={(e) => setMfaCode(e.target.value)}
                  placeholder="6-digit MFA or recovery code"
                  required
                  className="w-full rounded-[6px] border border-[#100D08]/25 bg-white px-3.5 py-2.5 text-sm text-[#100D08] dark:border-white/25 dark:bg-[#100D08] dark:text-white"
                />
              )}

              <Captcha onValidate={handleCaptchaValidate} />

              <button
                type="submit"
                disabled={loading}
                className="w-full rounded-[6px] bg-[#E32200] px-4 py-2.5 text-sm font-bold text-white hover:bg-[#94122C] disabled:opacity-50"
              >
                {loading
                  ? "Please wait..."
                  : authMode === "login"
                    ? "Sign In to Partner Portal"
                    : authMode === "register"
                      ? "Create Partner Account"
                      : resetRequested
                        ? "Verify OTP & Reset Password"
                        : "Send Reset OTP"}
              </button>
            </form>
          </PulseCard>
        </div>
      </main>
    );
  }

  return (
    <AppShell
      productEyebrow="GBS AI Partner Suite"
      productTitle="Partner & Vendor Portal"
      navAriaLabel="Partner navigation"
      navTestIdPrefix="partner-nav"
      items={PARTNER_NAV.map((n) => ({
        id: n.id,
        label: n.label,
        group: "Partner Workspace",
      }))}
      activeId={section}
      onNavigate={(id) => setSection(id as PartnerSection)}
      leading={<BrandLogo size="standard" />}
      trailing={
        <div className="flex items-center gap-3">
          <StatusBadge status={session.user.is_verified ? "VERIFIED" : "PENDING"} />
          <ThemeToggle />
          <button
            type="button"
            onClick={() => setSession(null)}
            className="rounded border px-3 py-1.5 text-xs font-semibold"
          >
            Sign Out
          </button>
        </div>
      }
    >
      <div className="w-full space-y-6">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div>
            <p className="text-xs font-bold uppercase tracking-wider text-[#E32200]">
              Partner Workspace · {section.toUpperCase()}
            </p>
            <h1 className="text-2xl font-bold">Welcome, {session.user.full_name}</h1>
          </div>
          <nav className="flex flex-wrap gap-2 text-xs">
            {PARTNER_NAV.map((item) => (
              <Link
                key={item.id}
                href={item.href}
                onClick={() => setSection(item.id)}
                className={`rounded-md border px-3 py-1.5 font-semibold ${
                  section === item.id
                    ? "border-[#E32200] bg-[#E32200] text-white"
                    : "hover:border-[#E32200]"
                }`}
              >
                {item.label}
              </Link>
            ))}
          </nav>
        </div>

        <FormErrorBanner message={wsError} />
        {wsNotice && (
          <div className="rounded border border-emerald-500/30 bg-emerald-500/10 px-3 py-2 text-xs text-emerald-700 dark:text-emerald-300">
            {wsNotice}
          </div>
        )}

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

        <div className="grid gap-4 lg:grid-cols-2">
          <PulseCard title="Partner KYC Verification" eyebrow="Submit & Track Docs">
            <form onSubmit={(e) => void handleSubmitDoc(e)} className="space-y-2 text-xs">
              <div className="flex gap-2">
                <select
                  value={docType}
                  onChange={(e) => setDocType(e.target.value)}
                  className="rounded border bg-transparent px-2 py-1.5"
                >
                  <option value="BUSINESS_LICENSE">Business License</option>
                  <option value="TAX_ID">Tax ID</option>
                  <option value="FOOD_PERMIT">Food / Vendor Permit</option>
                </select>
                <input
                  type="url"
                  value={docUrl}
                  onChange={(e) => setDocUrl(e.target.value)}
                  placeholder="https://cdn.example.com/doc.pdf"
                  required
                  className="flex-1 rounded border bg-transparent px-2.5 py-1.5"
                />
                <button type="submit" className="rounded bg-[#E32200] px-3 py-1.5 font-bold text-white">
                  Submit
                </button>
              </div>
            </form>
            <div className="mt-3 space-y-1.5 text-xs">
              {docs.map((d) => (
                <div key={d.id} className="flex items-center justify-between rounded border px-2.5 py-1.5">
                  <span className="font-semibold">{d.doc_type}</span>
                  <StatusBadge status={d.verification_status} />
                </div>
              ))}
            </div>
          </PulseCard>

          <PulseCard title="Directory NAP Sync" eyebrow="Apple Maps, Bing & Yelp">
            <form onSubmit={(e) => void handleSyncDir(e)} className="flex flex-wrap gap-2 text-xs">
              <select
                value={dirKey}
                onChange={(e) => setDirKey(e.target.value)}
                className="rounded border bg-transparent px-2 py-1.5"
              >
                <option value="apple_maps">Apple Maps</option>
                <option value="bing_places">Bing Places</option>
                <option value="yelp">Yelp</option>
              </select>
              <input
                type="text"
                value={dirBiz}
                onChange={(e) => setDirBiz(e.target.value)}
                placeholder="Business name"
                required
                className="flex-1 rounded border bg-transparent px-2.5 py-1.5"
              />
              <button type="submit" className="rounded bg-[#E32200] px-3 py-1.5 font-bold text-white">
                Sync
              </button>
            </form>
            <div className="mt-3 space-y-1.5 text-xs">
              {directories.map((d) => (
                <div key={d.id} className="flex items-center justify-between rounded border px-2.5 py-1.5">
                  <span className="font-semibold">{d.directory_key}: {d.business_name}</span>
                  <StatusBadge status={d.sync_status} />
                </div>
              ))}
            </div>
          </PulseCard>

          <PulseCard title="Staff Availability & Bookings" eyebrow="Vendor Scheduling">
            <form onSubmit={(e) => void handleAddAvailability(e)} className="grid gap-2 text-xs sm:grid-cols-4">
              <input
                type="text"
                value={staffName}
                onChange={(e) => setStaffName(e.target.value)}
                placeholder="Staff name"
                required
                className="rounded border bg-transparent px-2 py-1.5"
              />
              <input
                type="number"
                min={0}
                max={6}
                value={dayOfWeek}
                onChange={(e) => setDayOfWeek(Number(e.target.value))}
                className="rounded border bg-transparent px-2 py-1.5"
              />
              <input
                type="text"
                value={startTime}
                onChange={(e) => setStartTime(e.target.value)}
                className="rounded border bg-transparent px-2 py-1.5"
              />
              <div className="flex gap-1">
                <input
                  type="text"
                  value={endTime}
                  onChange={(e) => setEndTime(e.target.value)}
                  className="w-full rounded border bg-transparent px-2 py-1.5"
                />
                <button type="submit" className="rounded bg-[#E32200] px-2.5 py-1.5 font-bold text-white">
                  Add
                </button>
              </div>
            </form>
            <div className="mt-3 space-y-1 text-xs">
              {availability.map((a) => (
                <p key={a.id} className="opacity-85">
                  • {a.staff_name}: Day {a.day_of_week} ({a.start_time_hhmm}–{a.end_time_hhmm})
                </p>
              ))}
            </div>
          </PulseCard>

          <PulseCard title="Partner Security, MFA & Sessions" eyebrow="Account Protection">
            <div className="space-y-2 text-xs">
              {!enrollSecret ? (
                <button
                  type="button"
                  onClick={() => void handleEnrollMfa()}
                  className="rounded bg-[#E32200] px-3 py-1.5 font-bold text-white"
                >
                  Enroll TOTP MFA
                </button>
              ) : (
                <form onSubmit={(e) => void handleVerifyMfa(e)} className="space-y-2">
                  <p className="font-mono text-[11px]">Secret: {enrollSecret}</p>
                  <div className="flex gap-2">
                    <input
                      type="text"
                      value={totpVerifyCode}
                      onChange={(e) => setTotpVerifyCode(e.target.value)}
                      placeholder="6-digit code"
                      required
                      className="rounded border bg-transparent px-2 py-1"
                    />
                    <button type="submit" className="rounded bg-[#E32200] px-3 py-1 font-bold text-white">
                      Verify
                    </button>
                  </div>
                </form>
              )}
              <p className="pt-2 font-semibold">Active Sessions: {sessions.length}</p>
            </div>
          </PulseCard>
        </div>

        <PulseCard title="Partner Payouts & Settlements" eyebrow="FinOps Ledger">
          {payouts.length === 0 ? (
            <p className="text-xs opacity-75">No partner payout records yet.</p>
          ) : (
            <div className="space-y-2 text-xs">
              {payouts.map((p) => (
                <div key={p.id} className="flex items-center justify-between rounded border px-3 py-2">
                  <span>{p.period_label}</span>
                  <span className="font-bold">${p.amount_usd.toFixed(2)}</span>
                  <StatusBadge status={p.payout_status} />
                </div>
              ))}
            </div>
          )}
        </PulseCard>

        <PartnerWorkspaceSuite accessToken={session.access_token} />
      </div>
    </AppShell>
  );
}
