"use client";

import type { AuthSessionData } from "@damco/ts-types";
import { apiRequest, ApiClientError, BrandLogo, PulseCard, ThemeToggle } from "@damco/ui";
import React, { useState } from "react";
import { useCustomerSessionStore } from "@/store/session";

export function CustomerAuthGate(): React.ReactElement {
  const setSession = useCustomerSessionStore((s) => s.setSession);
  const [mode, setMode] = useState<"login" | "register">("login");

  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [fullName, setFullName] = useState("");
  const [orgName, setOrgName] = useState("");
  const [orgType, setOrgType] = useState<"STANDARD" | "AGENCY">("STANDARD");
  const [submitting, setSubmitting] = useState(false);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  const handleSubmit = async (e: React.FormEvent<HTMLFormElement>): Promise<void> => {
    e.preventDefault();
    setSubmitting(true);
    setErrorMsg(null);
    try {
      const endpoint = mode === "login" ? "/api/v1/auth/login" : "/api/v1/auth/register";
      const payload =
        mode === "login"
          ? { email, password }
          : {
              email,
              password,
              full_name: fullName,
              organization_name: orgName || `${fullName} Workspace`,
              org_type: orgType,
            };

      const res = await apiRequest<AuthSessionData>(endpoint, {
        method: "POST",
        body: payload,
      });

      setSession({
        accessToken: res.data.access_token,
        refreshToken: res.data.refresh_token,
        user: res.data.user,
        organizations: res.data.organizations,
        activeOrgId: res.data.default_organization_id,
      });
    } catch (err) {
      if (err instanceof ApiClientError) {
        setErrorMsg(err.message);
      } else {
        setErrorMsg("Unable to reach authentication service.");
      }
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <main className="min-h-screen bg-[#FBEEDB] px-6 py-10 text-[#100D08] dark:bg-[#100D08] dark:text-white">
      <div className="mx-auto max-w-xl">
        <div className="mb-8 flex flex-wrap items-center justify-between gap-4">
          <BrandLogo size="hero" />
          <ThemeToggle />
        </div>

        <PulseCard
          variant="hero"
          eyebrow="CUSTOMER & AGENCY COMMAND CENTER"
          title={
            mode === "login" ? "Sign In to Your Workspace" : "Create Account & Organization"
          }
        >
          <p className="mb-6 text-base text-[#100D08]/80 dark:text-white/80">
            Manage multi-tenant organizations, teams, business locations, brand identity, and
            subscription billing from a single portal.
          </p>

          <div className="mb-6 flex gap-2">
            <button
              type="button"
              data-testid="customer-tab-login"
              onClick={() => {
                setMode("login");
                setErrorMsg(null);
              }}
              className={`rounded-md px-4 py-2 text-sm font-bold uppercase tracking-wider transition-colors ${
                mode === "login"
                  ? "bg-[#100D08] text-white dark:bg-[#E32200] dark:text-white"
                  : "bg-[#FBEEDB] text-[#100D08] hover:bg-[#100D08]/10 dark:bg-[#241E18] dark:text-white"
              }`}
            >
              Sign In
            </button>
            <button
              type="button"
              data-testid="customer-tab-register"
              onClick={() => {
                setMode("register");
                setErrorMsg(null);
              }}
              className={`rounded-md px-4 py-2 text-sm font-bold uppercase tracking-wider transition-colors ${
                mode === "register"
                  ? "bg-[#100D08] text-white dark:bg-[#E32200] dark:text-white"
                  : "bg-[#FBEEDB] text-[#100D08] hover:bg-[#100D08]/10 dark:bg-[#241E18] dark:text-white"
              }`}
            >
              Create Account
            </button>
          </div>

          {errorMsg && (
            <div
              role="alert"
              data-testid="customer-auth-error"
              className="mb-5 rounded-[6px] bg-[#E32200] px-4 py-3 text-sm font-bold text-white"
            >
              {errorMsg}
            </div>
          )}

          <form onSubmit={handleSubmit} className="space-y-4">
            {mode === "register" && (
              <>
                <div>
                  <label className="mb-1 block text-xs font-bold uppercase tracking-wider">
                    Full Name
                  </label>
                  <input
                    type="text"
                    required
                    minLength={2}
                    data-testid="customer-register-fullname"
                    value={fullName}
                    onChange={(e) => setFullName(e.target.value)}
                    placeholder="Priya Sharma"
                    className="w-full rounded-[6px] border border-[#100D08]/25 bg-white px-3.5 py-2.5 text-base text-[#100D08] dark:border-white/25 dark:bg-[#100D08] dark:text-white"
                  />
                </div>
                <div className="grid gap-4 sm:grid-cols-2">
                  <div>
                    <label className="mb-1 block text-xs font-bold uppercase tracking-wider">
                      Organization Name
                    </label>
                    <input
                      type="text"
                      required
                      minLength={2}
                      data-testid="customer-register-org"
                      value={orgName}
                      onChange={(e) => setOrgName(e.target.value)}
                      placeholder="Acme Retail Group"
                      className="w-full rounded-[6px] border border-[#100D08]/25 bg-white px-3.5 py-2.5 text-base text-[#100D08] dark:border-white/25 dark:bg-[#100D08] dark:text-white"
                    />
                  </div>
                  <div>
                    <label className="mb-1 block text-xs font-bold uppercase tracking-wider">
                      Workspace Type
                    </label>
                    <select
                      data-testid="customer-register-orgtype"
                      value={orgType}
                      onChange={(e) => setOrgType(e.target.value as "STANDARD" | "AGENCY")}
                      className="w-full rounded-[6px] border border-[#100D08]/25 bg-white px-3.5 py-2.5 text-base text-[#100D08] dark:border-white/25 dark:bg-[#100D08] dark:text-white"
                    >
                      <option value="STANDARD">Standard Business</option>
                      <option value="AGENCY">Marketing Agency</option>
                    </select>
                  </div>
                </div>
              </>
            )}

            <div>
              <label className="mb-1 block text-xs font-bold uppercase tracking-wider">
                Work Email
              </label>
              <input
                type="email"
                required
                data-testid={
                  mode === "login" ? "customer-login-email" : "customer-register-email"
                }
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                placeholder="owner@company.com"
                className="w-full rounded-[6px] border border-[#100D08]/25 bg-white px-3.5 py-2.5 text-base text-[#100D08] dark:border-white/25 dark:bg-[#100D08] dark:text-white"
              />
            </div>

            <div>
              <label className="mb-1 block text-xs font-bold uppercase tracking-wider">
                Password
              </label>
              <input
                type="password"
                required
                minLength={8}
                data-testid={
                  mode === "login" ? "customer-login-password" : "customer-register-password"
                }
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                placeholder="Minimum 8 characters"
                className="w-full rounded-[6px] border border-[#100D08]/25 bg-white px-3.5 py-2.5 text-base text-[#100D08] dark:border-white/25 dark:bg-[#100D08] dark:text-white"
              />
            </div>

            <button
              type="submit"
              disabled={submitting}
              data-testid={
                mode === "login" ? "customer-login-submit" : "customer-register-submit"
              }
              className="w-full rounded-[6px] bg-[#E32200] px-5 py-3 text-base font-bold text-white transition-colors hover:bg-[#94122C] disabled:opacity-50"
            >
              {submitting
                ? "Processing..."
                : mode === "login"
                  ? "Sign In"
                  : "Register & Launch Workspace"}
            </button>
          </form>
        </PulseCard>
      </div>
    </main>
  );
}
