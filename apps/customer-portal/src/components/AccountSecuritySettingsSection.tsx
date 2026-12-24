"use client";

import {
  ApiClientError,
  FormErrorBanner,
  PulseCard,
  StatusBadge,
  apiRequest,
} from "@damco/ui";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import React, { useState } from "react";
import { useCustomerSessionStore } from "@/store/session";

interface MfaStatusData {
  is_enabled: boolean;
  verified_at: string | null;
  remaining_recovery_codes: number;
}

interface MfaEnrollData {
  secret: string;
  otpauth_uri: string;
  recovery_codes: string[];
}

interface UserSessionData {
  id: string;
  device_name: string;
  ip_address: string | null;
  user_agent: string | null;
  is_revoked: boolean;
  last_active_at: string;
  expires_at: string;
}

export function AccountSecuritySettingsSection(): React.ReactElement {
  const { accessToken, activeOrgId, user } = useCustomerSessionStore();
  const queryClient = useQueryClient();

  const [errorMsg, setErrorMsg] = useState<string | null>(null);
  const [feedback, setFeedback] = useState<string | null>(null);
  const [enrollData, setEnrollData] = useState<MfaEnrollData | null>(null);
  const [mfaCode, setMfaCode] = useState("");
  const [disableCode, setDisableCode] = useState("");
  const [currentPassword, setCurrentPassword] = useState("");
  const [newPassword, setNewPassword] = useState("");

  const mfaQuery = useQuery({
    queryKey: ["account-mfa-status", user?.id],
    enabled: Boolean(user && accessToken),
    queryFn: async () =>
      (
        await apiRequest<MfaStatusData>("/api/v1/auth/mfa/status", {
          accessToken,
        })
      ).data,
  });

  const sessionsQuery = useQuery({
    queryKey: ["account-sessions", user?.id],
    enabled: Boolean(user && accessToken),
    queryFn: async () =>
      (
        await apiRequest<UserSessionData[]>("/api/v1/auth/sessions", {
          accessToken,
        })
      ).data,
  });

  const handleEnrollMfa = async (): Promise<void> => {
    setErrorMsg(null);
    setFeedback(null);
    try {
      const res = await apiRequest<MfaEnrollData>("/api/v1/auth/mfa/enroll", {
        method: "POST",
        accessToken,
      });
      setEnrollData(res.data);
      setFeedback("Scan or enter the TOTP secret in your authenticator app, then verify below.");
    } catch (err) {
      setErrorMsg(err instanceof ApiClientError ? err.message : "Failed to initiate MFA enrollment.");
    }
  };

  const handleVerifyMfa = async (e: React.FormEvent<HTMLFormElement>): Promise<void> => {
    e.preventDefault();
    setErrorMsg(null);
    setFeedback(null);
    try {
      await apiRequest<MfaStatusData>("/api/v1/auth/mfa/verify", {
        method: "POST",
        accessToken,
        body: JSON.stringify({ code: mfaCode }),
      });
      setEnrollData(null);
      setMfaCode("");
      setFeedback("Two-factor authentication is now enabled.");
      await queryClient.invalidateQueries({ queryKey: ["account-mfa-status"] });
    } catch (err) {
      setErrorMsg(err instanceof ApiClientError ? err.message : "Invalid verification code.");
    }
  };

  const handleDisableMfa = async (e: React.FormEvent<HTMLFormElement>): Promise<void> => {
    e.preventDefault();
    setErrorMsg(null);
    setFeedback(null);
    try {
      await apiRequest<MfaStatusData>("/api/v1/auth/mfa/disable", {
        method: "POST",
        accessToken,
        body: JSON.stringify({ code: disableCode }),
      });
      setDisableCode("");
      setFeedback("Two-factor authentication has been disabled.");
      await queryClient.invalidateQueries({ queryKey: ["account-mfa-status"] });
    } catch (err) {
      setErrorMsg(err instanceof ApiClientError ? err.message : "Failed to disable MFA.");
    }
  };

  const handleChangePassword = async (e: React.FormEvent<HTMLFormElement>): Promise<void> => {
    e.preventDefault();
    setErrorMsg(null);
    setFeedback(null);
    try {
      await apiRequest<{ message: string }>("/api/v1/auth/change-password", {
        method: "POST",
        accessToken,
        organizationId: activeOrgId,
        body: JSON.stringify({
          current_password: currentPassword,
          new_password: newPassword,
        }),
      });
      setCurrentPassword("");
      setNewPassword("");
      setFeedback("Password updated successfully.");
    } catch (err) {
      setErrorMsg(err instanceof ApiClientError ? err.message : "Unable to update password.");
    }
  };

  const handleRevokeSession = async (sessionId: string): Promise<void> => {
    setErrorMsg(null);
    try {
      await apiRequest(`/api/v1/auth/sessions/${sessionId}`, {
        method: "DELETE",
        accessToken,
      });
      await queryClient.invalidateQueries({ queryKey: ["account-sessions"] });
    } catch (err) {
      setErrorMsg(err instanceof ApiClientError ? err.message : "Failed to revoke session.");
    }
  };

  const handleRevokeAll = async (): Promise<void> => {
    setErrorMsg(null);
    setFeedback(null);
    try {
      const res = await apiRequest<{ revoked_count: number }>("/api/v1/auth/sessions/revoke-all", {
        method: "POST",
        accessToken,
      });
      setFeedback(`Revoked ${res.data.revoked_count} active session(s).`);
      await queryClient.invalidateQueries({ queryKey: ["account-sessions"] });
    } catch (err) {
      setErrorMsg(err instanceof ApiClientError ? err.message : "Failed to revoke sessions.");
    }
  };

  const mfaEnabled = Boolean(mfaQuery.data?.is_enabled);

  return (
    <div className="space-y-4">
      <FormErrorBanner message={errorMsg} />
      {feedback && (
        <div className="rounded-lg border border-emerald-500/30 bg-emerald-500/10 px-3 py-2 text-xs text-emerald-700 dark:text-emerald-300">
          {feedback}
        </div>
      )}

      <div className="grid gap-4 lg:grid-cols-2">
        <PulseCard title="Two-Factor Authentication (TOTP)" eyebrow="Authenticator App & Recovery">
          <div className="space-y-3 text-xs">
            <div className="flex items-center justify-between">
              <span className="font-semibold">MFA Status</span>
              <StatusBadge status={mfaEnabled ? "ENABLED" : "DISABLED"} />
            </div>

            {!mfaEnabled && !enrollData && (
              <button
                type="button"
                onClick={() => void handleEnrollMfa()}
                className="rounded bg-[#E32200] px-3 py-1.5 font-bold text-white"
              >
                Enable Two-Factor Auth
              </button>
            )}

            {enrollData && (
              <form onSubmit={(e) => void handleVerifyMfa(e)} className="space-y-2 rounded border p-3">
                <p className="font-semibold">Secret Key: <code className="select-all">{enrollData.secret}</code></p>
                <p className="text-[11px] opacity-75">
                  Save these one-time recovery codes: {enrollData.recovery_codes.join(", ")}
                </p>
                <div className="flex gap-2">
                  <input
                    type="text"
                    value={mfaCode}
                    onChange={(e) => setMfaCode(e.target.value)}
                    placeholder="Enter 6-digit code"
                    required
                    className="w-full rounded border bg-transparent px-2 py-1"
                  />
                  <button
                    type="submit"
                    className="rounded bg-[#E32200] px-3 py-1 font-bold text-white"
                  >
                    Verify
                  </button>
                </div>
              </form>
            )}

            {mfaEnabled && (
              <form onSubmit={(e) => void handleDisableMfa(e)} className="space-y-2 rounded border p-3">
                <p className="text-[11px] opacity-75">
                  Remaining recovery codes: {mfaQuery.data?.remaining_recovery_codes ?? 0}
                </p>
                <div className="flex gap-2">
                  <input
                    type="text"
                    value={disableCode}
                    onChange={(e) => setDisableCode(e.target.value)}
                    placeholder="TOTP or recovery code"
                    required
                    className="w-full rounded border bg-transparent px-2 py-1"
                  />
                  <button
                    type="submit"
                    className="rounded border border-rose-500/40 px-3 py-1 font-bold text-rose-600"
                  >
                    Disable MFA
                  </button>
                </div>
              </form>
            )}
          </div>
        </PulseCard>

        <PulseCard title="Password & Policy Security" eyebrow="Policy & History Enforcement">
          <form onSubmit={(e) => void handleChangePassword(e)} className="space-y-2 text-xs">
            <input
              type="password"
              value={currentPassword}
              onChange={(e) => setCurrentPassword(e.target.value)}
              placeholder="Current password"
              required
              className="w-full rounded border bg-transparent px-2.5 py-1.5"
            />
            <input
              type="password"
              value={newPassword}
              onChange={(e) => setNewPassword(e.target.value)}
              placeholder="New password (min 8 chars, upper/lower/digit)"
              required
              minLength={8}
              className="w-full rounded border bg-transparent px-2.5 py-1.5"
            />
            <button
              type="submit"
              className="rounded bg-[#E32200] px-3 py-1.5 font-bold text-white"
            >
              Update Password
            </button>
          </form>
        </PulseCard>
      </div>

      <PulseCard
        title="Active Sessions & Devices"
        eyebrow="Session & Device Control"
        actions={
          <button
            type="button"
            onClick={() => void handleRevokeAll()}
            className="rounded border px-2.5 py-1 text-xs font-semibold"
          >
            Revoke All
          </button>
        }
      >
        <div className="space-y-2 text-xs">
          {(sessionsQuery.data ?? []).length === 0 ? (
            <p className="opacity-70">No recorded sessions yet.</p>
          ) : (
            (sessionsQuery.data ?? []).map((sess) => (
              <div
                key={sess.id}
                className="flex flex-wrap items-center justify-between gap-2 rounded border px-3 py-2"
              >
                <div>
                  <p className="font-semibold">{sess.device_name}</p>
                  <p className="text-[11px] opacity-70">
                    IP: {sess.ip_address ?? "unknown"} · Last active:{" "}
                    {new Date(sess.last_active_at).toLocaleString()}
                  </p>
                </div>
                <div className="flex items-center gap-2">
                  <StatusBadge status={sess.is_revoked ? "REVOKED" : "ACTIVE"} />
                  {!sess.is_revoked && (
                    <button
                      type="button"
                      onClick={() => void handleRevokeSession(sess.id)}
                      className="rounded border px-2 py-1 font-semibold"
                    >
                      Revoke
                    </button>
                  )}
                </div>
              </div>
            ))
          )}
        </div>
      </PulseCard>
    </div>
  );
}
