import React, { useEffect, useState } from "react";
import {
  SafeAreaView,
  ScrollView,
  StyleSheet,
  Text,
  TextInput,
  TouchableOpacity,
  View,
} from "react-native";
import { MobileApiError, type MobilePersona, type MobilePlatformTarget } from "../apiClient";
import {
  type MobileAuthSession,
  type MobileCaptchaChallenge,
  confirmMobilePasswordReset,
  fetchMobileCaptchaChallenge,
  loginMobileUser,
  registerMobileUser,
  requestMobilePasswordReset,
  verifyMobileCaptchaChallenge,
} from "../authHelpers";

export interface MobileTabDef {
  id: string;
  label: string;
  render: (session: MobileAuthSession) => React.ReactNode;
}

export function MobileAuthScaffold({
  title,
  persona,
  platform,
  apiBaseUrl,
  tabs,
}: {
  title: string;
  persona: MobilePersona;
  platform: MobilePlatformTarget;
  apiBaseUrl: string;
  tabs: MobileTabDef[];
}): React.ReactElement {
  const [session, setSession] = useState<MobileAuthSession | null>(null);
  const [authMode, setAuthMode] = useState<"login" | "register" | "reset">("login");
  const [activeTab, setActiveTab] = useState<string>(tabs[0]?.id ?? "home");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [fullName, setFullName] = useState("");
  const [orgName, setOrgName] = useState("");
  const [mfaCode, setMfaCode] = useState("");
  const [needsMfa, setNeedsMfa] = useState(false);
  const [resetRequested, setResetRequested] = useState(false);
  const [resetOtp, setResetOtp] = useState("");
  const [newPassword, setNewPassword] = useState("");
  const [captcha, setCaptcha] = useState<MobileCaptchaChallenge | null>(null);
  const [captchaAnswer, setCaptchaAnswer] = useState("");
  const [verifiedCaptchaToken, setVerifiedCaptchaToken] = useState<string | null>(null);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);
  const [infoMsg, setInfoMsg] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);

  const refreshCaptcha = (): void => {
    setVerifiedCaptchaToken(null);
    setCaptchaAnswer("");
    void fetchMobileCaptchaChallenge(apiBaseUrl)
      .then(setCaptcha)
      .catch(() => setCaptcha(null));
  };

  useEffect(() => {
    refreshCaptcha();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [apiBaseUrl]);

  const handleVerifyCaptcha = async (): Promise<void> => {
    if (!captcha || !captchaAnswer.trim()) {
      setErrorMsg("Enter the 6-character security code.");
      return;
    }
    setErrorMsg(null);
    try {
      const res = await verifyMobileCaptchaChallenge(apiBaseUrl, captcha.token, captchaAnswer);
      if (res.valid) {
        setVerifiedCaptchaToken(res.verified_token);
        setInfoMsg("CAPTCHA verified.");
      }
    } catch {
      setVerifiedCaptchaToken(null);
      setErrorMsg("Incorrect CAPTCHA code. Please try again.");
      refreshCaptcha();
    }
  };

  const handleSubmit = async (): Promise<void> => {
    if (captcha && !verifiedCaptchaToken) {
      setErrorMsg("Please verify the security CAPTCHA first.");
      return;
    }
    setErrorMsg(null);
    setInfoMsg(null);
    setLoading(true);
    try {
      if (authMode === "reset") {
        if (!resetRequested) {
          const res = await requestMobilePasswordReset(apiBaseUrl, email);
          setResetRequested(true);
          setInfoMsg(res.message);
          return;
        }
        const res = await confirmMobilePasswordReset(apiBaseUrl, email, resetOtp, newPassword);
        setInfoMsg(res.message);
        setAuthMode("login");
        setResetRequested(false);
        return;
      }

      const data =
        authMode === "login"
          ? await loginMobileUser(apiBaseUrl, {
              email,
              password,
              ...(needsMfa && mfaCode ? { mfa_code: mfaCode } : {}),
              ...(verifiedCaptchaToken ? { captcha_token: verifiedCaptchaToken } : {}),
            })
          : await registerMobileUser(apiBaseUrl, {
              email,
              password,
              full_name: fullName,
              organization_name: orgName || `${fullName} Workspace`,
              org_type: persona === "partner" ? "AGENCY" : "STANDARD",
              ...(verifiedCaptchaToken ? { captcha_token: verifiedCaptchaToken } : {}),
            });

      setSession(data);
      setNeedsMfa(false);
    } catch (err) {
      if (err instanceof MobileApiError && err.code === "MFA_REQUIRED") {
        setNeedsMfa(true);
        setErrorMsg("Enter your 6-digit TOTP or recovery code.");
      } else {
        setErrorMsg(err instanceof Error ? err.message : "Authentication failed.");
      }
    } finally {
      setLoading(false);
    }
  };

  if (!session) {
    return (
      <SafeAreaView style={styles.container}>
        <ScrollView contentContainerStyle={styles.authScroll}>
          <View style={styles.authCard}>
            <Text style={styles.eyebrow}>
              GBS AI · {persona.toUpperCase()} · {platform.toUpperCase()}
            </Text>
            <Text style={styles.title}>{title}</Text>

            <View style={styles.modeRow}>
              {(["login", "register", "reset"] as const).map((m) => (
                <TouchableOpacity
                  key={m}
                  onPress={() => {
                    setAuthMode(m);
                    setErrorMsg(null);
                    setInfoMsg(null);
                  }}
                  style={[styles.modePill, authMode === m ? styles.tabPillActive : undefined]}
                >
                  <Text style={[styles.tabText, authMode === m ? styles.tabTextActive : undefined]}>
                    {m === "reset" ? "Forgot OTP" : m === "register" ? "Register" : "Sign In"}
                  </Text>
                </TouchableOpacity>
              ))}
            </View>

            {errorMsg ? <Text style={styles.error}>{errorMsg}</Text> : null}
            {infoMsg ? <Text style={styles.info}>{infoMsg}</Text> : null}

            {authMode === "register" ? (
              <>
                <TextInput
                  style={styles.input}
                  placeholder="Full Name"
                  value={fullName}
                  onChangeText={setFullName}
                />
                <TextInput
                  style={styles.input}
                  placeholder="Organization / Brand Name"
                  value={orgName}
                  onChangeText={setOrgName}
                />
              </>
            ) : null}

            <TextInput
              style={styles.input}
              placeholder="Email"
              autoCapitalize="none"
              value={email}
              onChangeText={setEmail}
            />

            {authMode !== "reset" ? (
              <TextInput
                style={styles.input}
                placeholder="Password"
                secureTextEntry
                value={password}
                onChangeText={setPassword}
              />
            ) : null}

            {authMode === "reset" && resetRequested ? (
              <>
                <TextInput
                  style={styles.input}
                  placeholder="6-digit Email OTP"
                  value={resetOtp}
                  onChangeText={setResetOtp}
                />
                <TextInput
                  style={styles.input}
                  placeholder="New Password"
                  secureTextEntry
                  value={newPassword}
                  onChangeText={setNewPassword}
                />
              </>
            ) : null}

            {authMode === "login" && needsMfa ? (
              <TextInput
                style={styles.input}
                placeholder="6-digit MFA code"
                value={mfaCode}
                onChangeText={setMfaCode}
              />
            ) : null}

            {captcha ? (
              <View style={styles.captchaBox}>
                <View style={styles.captchaHeader}>
                  <Text style={styles.captchaLabel}>Security CAPTCHA</Text>
                  <TouchableOpacity onPress={refreshCaptcha}>
                    <Text style={styles.captchaLink}>Refresh</Text>
                  </TouchableOpacity>
                </View>
                <Text style={styles.captchaHint}>
                  Audio WAV: {apiBaseUrl.replace(/\/$/, "")}/api/v1/auth/captcha/audio/
                  {captcha.challenge_id}
                </Text>
                <View style={styles.captchaRow}>
                  <TextInput
                    style={[styles.input, { flex: 1 }]}
                    placeholder="Type 6 characters"
                    value={captchaAnswer}
                    onChangeText={setCaptchaAnswer}
                  />
                  <TouchableOpacity
                    style={styles.verifyBtn}
                    onPress={() => void handleVerifyCaptcha()}
                  >
                    <Text style={styles.buttonText}>
                      {verifiedCaptchaToken ? "Verified ✓" : "Verify"}
                    </Text>
                  </TouchableOpacity>
                </View>
              </View>
            ) : null}

            <TouchableOpacity
              style={styles.button}
              disabled={loading}
              onPress={() => void handleSubmit()}
            >
              <Text style={styles.buttonText}>
                {loading
                  ? "Please wait..."
                  : authMode === "login"
                    ? "Sign In"
                    : authMode === "register"
                      ? "Create Account"
                      : resetRequested
                        ? "Confirm OTP & Reset"
                        : "Send Reset OTP"}
              </Text>
            </TouchableOpacity>
          </View>
        </ScrollView>
      </SafeAreaView>
    );
  }

  const currentTab = tabs.find((t) => t.id === activeTab) ?? tabs[0];

  return (
    <SafeAreaView style={styles.shell}>
      <View style={styles.header}>
        <View>
          <Text style={styles.eyebrow}>
            {persona.toUpperCase()} · {platform.toUpperCase()}
          </Text>
          <Text style={styles.headerTitle}>{session.user.full_name}</Text>
        </View>
        <TouchableOpacity style={styles.signOutBtn} onPress={() => setSession(null)}>
          <Text style={styles.signOutText}>Sign Out</Text>
        </TouchableOpacity>
      </View>

      <ScrollView horizontal showsHorizontalScrollIndicator={false} style={styles.tabBar}>
        {tabs.map((tab) => {
          const active = tab.id === currentTab?.id;
          return (
            <TouchableOpacity
              key={tab.id}
              onPress={() => setActiveTab(tab.id)}
              style={[styles.tabPill, active ? styles.tabPillActive : undefined]}
            >
              <Text style={[styles.tabText, active ? styles.tabTextActive : undefined]}>
                {tab.label}
              </Text>
            </TouchableOpacity>
          );
        })}
      </ScrollView>

      <ScrollView contentContainerStyle={styles.content}>
        {currentTab ? currentTab.render(session) : null}
      </ScrollView>
    </SafeAreaView>
  );
}

const styles = StyleSheet.create({
  container: { flex: 1, backgroundColor: "#FAF8F5" },
  authScroll: { flexGrow: 1, justifyContent: "center", padding: 20 },
  shell: { flex: 1, backgroundColor: "#FAF8F5" },
  authCard: {
    padding: 20,
    borderRadius: 12,
    backgroundColor: "#FFFFFF",
    borderWidth: 1,
    borderColor: "#E5E0D8",
    gap: 10,
  },
  modeRow: { flexDirection: "row", gap: 8, marginBottom: 4 },
  modePill: {
    paddingHorizontal: 10,
    paddingVertical: 5,
    borderRadius: 6,
    borderWidth: 1,
    borderColor: "#D6CFC4",
  },
  captchaBox: {
    padding: 10,
    borderRadius: 8,
    borderWidth: 1,
    borderColor: "#E5E0D8",
    backgroundColor: "#FAF8F5",
    gap: 6,
  },
  captchaHeader: { flexDirection: "row", justifyContent: "space-between", alignItems: "center" },
  captchaLabel: { fontSize: 11, fontWeight: "700", color: "#100D08" },
  captchaLink: { fontSize: 11, fontWeight: "700", color: "#E32200" },
  captchaHint: { fontSize: 10, color: "#4A453E" },
  captchaRow: { flexDirection: "row", gap: 8, alignItems: "center" },
  verifyBtn: { backgroundColor: "#E32200", borderRadius: 8, paddingHorizontal: 12, paddingVertical: 10 },
  header: {
    flexDirection: "row",
    justifyContent: "space-between",
    alignItems: "center",
    paddingHorizontal: 16,
    paddingVertical: 12,
    backgroundColor: "#FFFFFF",
    borderBottomWidth: 1,
    borderBottomColor: "#E5E0D8",
  },
  headerTitle: { fontSize: 17, fontWeight: "700", color: "#100D08" },
  signOutBtn: { borderWidth: 1, borderColor: "#D6CFC4", borderRadius: 6, paddingHorizontal: 10, paddingVertical: 6 },
  signOutText: { fontSize: 12, fontWeight: "600", color: "#100D08" },
  tabBar: { maxHeight: 48, paddingHorizontal: 12, paddingVertical: 8, backgroundColor: "#FFFFFF" },
  tabPill: {
    marginRight: 8,
    paddingHorizontal: 12,
    paddingVertical: 6,
    borderRadius: 16,
    borderWidth: 1,
    borderColor: "#D6CFC4",
  },
  tabPillActive: { backgroundColor: "#E32200", borderColor: "#E32200" },
  tabText: { fontSize: 12, fontWeight: "600", color: "#100D08" },
  tabTextActive: { color: "#FFFFFF" },
  content: { padding: 16, gap: 12 },
  eyebrow: { fontSize: 11, fontWeight: "700", color: "#E32200" },
  title: { fontSize: 20, fontWeight: "700", color: "#100D08", marginBottom: 4 },
  error: { fontSize: 12, color: "#94122C", fontWeight: "600" },
  info: { fontSize: 12, color: "#166534", fontWeight: "600" },
  input: { borderWidth: 1, borderColor: "#D6CFC4", borderRadius: 8, padding: 10, fontSize: 14, backgroundColor: "#FFFFFF" },
  button: { backgroundColor: "#E32200", borderRadius: 8, padding: 12, alignItems: "center" },
  buttonText: { color: "#FFFFFF", fontWeight: "700", fontSize: 13 },
});
