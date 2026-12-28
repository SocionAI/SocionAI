import React, { useCallback, useEffect, useState } from "react";
import { StyleSheet, Text, TextInput, TouchableOpacity, View } from "react-native";
import { MobileApiError, mobileApiRequest } from "../apiClient";

interface MfaStatus {
  is_enabled: boolean;
  remaining_recovery_codes: number;
}

interface MfaEnroll {
  secret: string;
  recovery_codes: string[];
}

interface SessionItem {
  id: string;
  device_name: string;
  ip_address: string | null;
  is_revoked: boolean;
  last_active_at: string;
}

export function MobileSecurityPanel({
  apiBaseUrl,
  accessToken,
  organizationId,
}: {
  apiBaseUrl: string;
  accessToken: string;
  organizationId?: string | null;
}): React.ReactElement {
  const [mfa, setMfa] = useState<MfaStatus | null>(null);
  const [enroll, setEnroll] = useState<MfaEnroll | null>(null);
  const [mfaCode, setMfaCode] = useState("");
  const [sessions, setSessions] = useState<SessionItem[]>([]);
  const [currPw, setCurrPw] = useState("");
  const [newPw, setNewPw] = useState("");
  const [msg, setMsg] = useState<string | null>(null);
  const [err, setErr] = useState<string | null>(null);

  const loadSecurity = useCallback(async () => {
    try {
      const [mfaRes, sessRes] = await Promise.all([
        mobileApiRequest<MfaStatus>(apiBaseUrl, "/api/v1/auth/mfa/status", { accessToken }),
        mobileApiRequest<SessionItem[]>(apiBaseUrl, "/api/v1/auth/sessions", { accessToken }),
      ]);
      setMfa(mfaRes);
      setSessions(sessRes);
    } catch (e) {
      setErr(e instanceof MobileApiError ? e.message : "Unable to load security settings.");
    }
  }, [apiBaseUrl, accessToken]);

  useEffect(() => {
    void loadSecurity();
  }, [loadSecurity]);

  const handleEnroll = async (): Promise<void> => {
    setErr(null);
    setMsg(null);
    try {
      const res = await mobileApiRequest<MfaEnroll>(apiBaseUrl, "/api/v1/auth/mfa/enroll", {
        method: "POST",
        accessToken,
      });
      setEnroll(res);
      setMsg("Enter the TOTP secret in your authenticator app and verify below.");
    } catch (e) {
      setErr(e instanceof MobileApiError ? e.message : "MFA enrollment failed.");
    }
  };

  const handleVerifyMfa = async (): Promise<void> => {
    setErr(null);
    setMsg(null);
    try {
      await mobileApiRequest(apiBaseUrl, "/api/v1/auth/mfa/verify", {
        method: "POST",
        accessToken,
        body: { code: mfaCode },
      });
      setEnroll(null);
      setMfaCode("");
      setMsg("Two-factor authentication enabled.");
      await loadSecurity();
    } catch (e) {
      setErr(e instanceof MobileApiError ? e.message : "Invalid MFA code.");
    }
  };

  const handleChangePassword = async (): Promise<void> => {
    setErr(null);
    setMsg(null);
    try {
      await mobileApiRequest(apiBaseUrl, "/api/v1/auth/change-password", {
        method: "POST",
        accessToken,
        organizationId,
        body: { current_password: currPw, new_password: newPw },
      });
      setCurrPw("");
      setNewPw("");
      setMsg("Password updated.");
    } catch (e) {
      setErr(e instanceof MobileApiError ? e.message : "Password update failed.");
    }
  };

  const handleRevokeAll = async (): Promise<void> => {
    setErr(null);
    try {
      await mobileApiRequest(apiBaseUrl, "/api/v1/auth/sessions/revoke-all", {
        method: "POST",
        accessToken,
      });
      setMsg("All active sessions revoked.");
      await loadSecurity();
    } catch (e) {
      setErr(e instanceof MobileApiError ? e.message : "Failed to revoke sessions.");
    }
  };

  return (
    <View style={styles.wrap}>
      {err ? <Text style={styles.err}>{err}</Text> : null}
      {msg ? <Text style={styles.ok}>{msg}</Text> : null}

      <View style={styles.card}>
        <Text style={styles.heading}>Two-Factor Authentication (TOTP)</Text>
        <Text style={styles.meta}>Status: {mfa?.is_enabled ? "ENABLED" : "DISABLED"}</Text>
        {!mfa?.is_enabled && !enroll ? (
          <TouchableOpacity style={styles.btn} onPress={() => void handleEnroll()}>
            <Text style={styles.btnText}>Enable MFA</Text>
          </TouchableOpacity>
        ) : null}
        {enroll ? (
          <View style={styles.stack}>
            <Text style={styles.meta}>Secret: {enroll.secret}</Text>
            <Text style={styles.meta}>Recovery: {enroll.recovery_codes.join(", ")}</Text>
            <TextInput
              style={styles.input}
              placeholder="6-digit TOTP code"
              value={mfaCode}
              onChangeText={setMfaCode}
            />
            <TouchableOpacity style={styles.btn} onPress={() => void handleVerifyMfa()}>
              <Text style={styles.btnText}>Verify &amp; Activate</Text>
            </TouchableOpacity>
          </View>
        ) : null}
      </View>

      <View style={styles.card}>
        <Text style={styles.heading}>Change Password</Text>
        <TextInput
          style={styles.input}
          placeholder="Current password"
          secureTextEntry
          value={currPw}
          onChangeText={setCurrPw}
        />
        <TextInput
          style={styles.input}
          placeholder="New password"
          secureTextEntry
          value={newPw}
          onChangeText={setNewPw}
        />
        <TouchableOpacity style={styles.btn} onPress={() => void handleChangePassword()}>
          <Text style={styles.btnText}>Update Password</Text>
        </TouchableOpacity>
      </View>

      <View style={styles.card}>
        <View style={styles.rowBetween}>
          <Text style={styles.heading}>Active Sessions ({sessions.length})</Text>
          <TouchableOpacity onPress={() => void handleRevokeAll()}>
            <Text style={styles.link}>Revoke All</Text>
          </TouchableOpacity>
        </View>
        {sessions.slice(0, 5).map((s) => (
          <Text key={s.id} style={styles.meta}>
            • {s.device_name} ({s.ip_address ?? "unknown"}) — {s.is_revoked ? "REVOKED" : "ACTIVE"}
          </Text>
        ))}
      </View>
    </View>
  );
}

const styles = StyleSheet.create({
  wrap: { gap: 12 },
  card: { backgroundColor: "#FFFFFF", borderRadius: 10, padding: 14, borderWidth: 1, borderColor: "#CBD5E1", gap: 8 },
  stack: { gap: 8 },
  rowBetween: { flexDirection: "row", justifyContent: "space-between", alignItems: "center" },
  heading: { fontSize: 15, fontWeight: "700", color: "#0F172A" },
  meta: { fontSize: 12, color: "#475569" },
  err: { fontSize: 12, color: "#94122C", fontWeight: "600" },
  ok: { fontSize: 12, color: "#166534", fontWeight: "600" },
  input: { borderWidth: 1, borderColor: "#CBD5E1", borderRadius: 8, padding: 9, fontSize: 13 },
  btn: { backgroundColor: "#0F766E", borderRadius: 8, padding: 10, alignItems: "center" },
  btnText: { color: "#FFFFFF", fontWeight: "700", fontSize: 13 },
  link: { color: "#0F766E", fontWeight: "700", fontSize: 12 },
});
