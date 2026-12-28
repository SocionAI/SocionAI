import React, { useEffect, useState } from "react";
import {
  Linking,
  SafeAreaView,
  ScrollView,
  StyleSheet,
  Text,
  TextInput,
  TouchableOpacity,
  View,
} from "react-native";
import {
  MobileApiError,
  configureMobileAuthRefresh,
  mobileApiRequest,
  type MobilePersona,
  type MobilePlatformTarget,
} from "../apiClient";
import {
  clearStoredMobileSession,
  getStoredMobileSession,
  saveStoredMobileSession,
} from "../secureSession";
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

type PublicPageKey =
  | "privacy"
  | "terms"
  | "refund-policy"
  | "data-deletion"
  | "acceptable-use"
  | "cookies"
  | "security"
  | "pricing"
  | "about"
  | "contact"
  | "status";

const PUBLIC_PAGES: Array<{ key: PublicPageKey; label: string }> = [
  { key: "privacy", label: "Privacy" },
  { key: "terms", label: "Terms" },
  { key: "refund-policy", label: "Refunds" },
  { key: "data-deletion", label: "Data Deletion" },
  { key: "acceptable-use", label: "Acceptable Use" },
  { key: "cookies", label: "Cookies" },
  { key: "security", label: "Security" },
  { key: "pricing", label: "Pricing" },
  { key: "about", label: "About" },
  { key: "contact", label: "Contact" },
  { key: "status", label: "Status" },
];

function getPublicPageContent(persona: MobilePersona, key: PublicPageKey): { title: string; body: string } {
  const personaName = persona === "admin" ? "Platform Administration" : persona === "partner" ? "Partner & Vendor" : "Customer Workspace";
  switch (key) {
    case "privacy":
      return {
        title: `${personaName} Privacy Policy`,
        body: "SocionAI adheres to the Google API Services User Data Policy (including Limited Use). OAuth tokens are encrypted with AES-256-GCM and all tenant records are isolated via PostgreSQL FORCE ROW LEVEL SECURITY.",
      };
    case "terms":
      return {
        title: `${personaName} Terms of Service`,
        body: "Use of SocionAI requires compliance with Google Business Profile, Meta, LinkedIn, X, YouTube, and WhatsApp policies, including manual approval for <3-star review replies and explicit messaging opt-in.",
      };
    case "refund-policy":
      return {
        title: `${personaName} Billing & Refund Policy`,
        body: "Commercial SaaS subscriptions, prepaid messaging wallets, and partner payout settlements follow documented billing cycles with full audit ledger traceability.",
      };
    case "data-deletion":
      return {
        title: "Data Deletion & GDPR Offboarding",
        body: "You may revoke connected OAuth channels anytime or trigger deletion via POST /api/v1/integrations/meta/data-deletion and GDPR compliance export.",
      };
    case "acceptable-use":
      return {
        title: "Acceptable Use Policy",
        body: "Automated spam, fake review generation, non-consented voice recording, and bypassing platform rate caps (e.g. Instagram 50 posts/24h) are strictly prohibited.",
      };
    case "cookies":
      return {
        title: "Cookie & Mobile Storage Policy",
        body: "Uses strictly necessary HttpOnly/Secure/SameSite=Strict cookies on web and Expo SecureStore encrypted token storage on iOS/Android.",
      };
    case "security":
      return {
        title: `${personaName} Security Architecture`,
        body: "Protected by Argon2id hashing, TOTP MFA with 8 hashed recovery codes, dynamic SVG + spoken audio CAPTCHA, SSRF DNS validation, and PostgreSQL RLS.",
      };
    case "pricing":
      return {
        title: `${personaName} Plans & Tiers`,
        body: "Supports Enterprise SSO, Commercial Multi-Tenant SaaS, Partner/Agency tiers, and Sandbox evaluation with two-phase AI FinOps token accounting.",
      };
    case "about":
      return {
        title: `About SocionAI (${personaName})`,
        body: "Enterprise omnichannel marketing, CRM, bookings, partner operations, and AI automation suite by SocionAI.",
      };
    case "contact":
      return {
        title: `${personaName} Contact & Support`,
        body: "Reach support via the in-app Help Desk tickets or email support@socionai.com (partners@socionai.com for vendor onboarding).",
      };
    case "status":
      return {
        title: "Service & API Status",
        body: "All SocionAI portals, FastAPI Control Plane (/api/v1/health), PostgreSQL 16 RLS, Redis, and Celery workers are monitored continuously.",
      };
  }
}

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
  const [activePublicPage, setActivePublicPage] = useState<PublicPageKey | null>(null);

  const refreshCaptcha = (): void => {
    setVerifiedCaptchaToken(null);
    setCaptchaAnswer("");
    void fetchMobileCaptchaChallenge(apiBaseUrl)
      .then(setCaptcha)
      .catch(() => setCaptcha(null));
  };

  useEffect(() => {
    let active = true;
    void (async () => {
      const stored = await getStoredMobileSession(persona);
      if (active && stored) {
        setSession(stored);
      }
    })();
    refreshCaptcha();
    return () => {
      active = false;
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [apiBaseUrl, persona]);

  useEffect(() => {
    if (!session?.refresh_token) {
      configureMobileAuthRefresh(null);
      return;
    }
    configureMobileAuthRefresh(async () => {
      try {
        const refreshed = await mobileApiRequest<MobileAuthSession>(
          apiBaseUrl,
          "/api/v1/auth/refresh",
          {
            method: "POST",
            body: { refresh_token: session.refresh_token },
          },
        );
        setSession(refreshed);
        await saveStoredMobileSession(persona, refreshed);
        return refreshed.access_token;
      } catch {
        setSession(null);
        await clearStoredMobileSession(persona);
        return null;
      }
    });
    return () => {
      configureMobileAuthRefresh(null);
    };
  }, [apiBaseUrl, persona, session?.refresh_token]);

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
      await saveStoredMobileSession(persona, data);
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
              SocionAI · {persona.toUpperCase()} · {platform.toUpperCase()}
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
                  <View style={{ flexDirection: "row", gap: 12 }}>
                    <TouchableOpacity
                      onPress={() => {
                        const audioUrl = `${apiBaseUrl.replace(/\/$/, "")}/api/v1/auth/captcha/audio/${encodeURIComponent(captcha.token)}`;
                        if (typeof globalThis.Audio === "function") {
                          const player = new globalThis.Audio(audioUrl);
                          void player.play();
                        } else {
                          void Linking.openURL(audioUrl);
                        }
                      }}
                    >
                      <Text style={styles.captchaLink}>Listen (Audio)</Text>
                    </TouchableOpacity>
                    <TouchableOpacity onPress={refreshCaptcha}>
                      <Text style={styles.captchaLink}>Refresh</Text>
                    </TouchableOpacity>
                  </View>
                </View>
                <Text style={styles.captchaHint}>
                  Challenge ID: {captcha.challenge_id}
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

            <View style={styles.publicFooter}>
              <Text style={styles.publicFooterLabel}>Public, Legal &amp; Compliance Pages</Text>
              <View style={styles.publicLinksWrap}>
                {PUBLIC_PAGES.map((p) => (
                  <TouchableOpacity
                    key={p.key}
                    onPress={() => setActivePublicPage(activePublicPage === p.key ? null : p.key)}
                    style={[styles.publicPill, activePublicPage === p.key && styles.publicPillActive]}
                  >
                    <Text style={[styles.publicPillText, activePublicPage === p.key && styles.publicPillTextActive]}>
                      {p.label}
                    </Text>
                  </TouchableOpacity>
                ))}
              </View>
              {activePublicPage ? (
                <View style={styles.publicPageCard}>
                  <Text style={styles.publicPageTitle}>
                    {getPublicPageContent(persona, activePublicPage).title}
                  </Text>
                  <Text style={styles.publicPageBody}>
                    {getPublicPageContent(persona, activePublicPage).body}
                  </Text>
                </View>
              ) : null}
            </View>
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
        <TouchableOpacity
          style={styles.signOutBtn}
          onPress={() => {
            const activeToken = session.access_token;
            setSession(null);
            void clearStoredMobileSession(persona);
            void mobileApiRequest(apiBaseUrl, "/api/v1/auth/logout", {
              method: "POST",
              accessToken: activeToken,
            }).catch(() => undefined);
          }}
        >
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
  container: { flex: 1, backgroundColor: "#F8FAFC" },
  authScroll: { flexGrow: 1, justifyContent: "center", padding: 20 },
  shell: { flex: 1, backgroundColor: "#F8FAFC" },
  authCard: {
    padding: 20,
    borderRadius: 12,
    backgroundColor: "#FFFFFF",
    borderWidth: 1,
    borderColor: "#CBD5E1",
    gap: 10,
  },
  modeRow: { flexDirection: "row", gap: 8, marginBottom: 4 },
  modePill: {
    paddingHorizontal: 10,
    paddingVertical: 5,
    borderRadius: 6,
    borderWidth: 1,
    borderColor: "#CBD5E1",
  },
  captchaBox: {
    padding: 10,
    borderRadius: 8,
    borderWidth: 1,
    borderColor: "#CBD5E1",
    backgroundColor: "#F8FAFC",
    gap: 6,
  },
  captchaHeader: { flexDirection: "row", justifyContent: "space-between", alignItems: "center" },
  captchaLabel: { fontSize: 11, fontWeight: "700", color: "#0F172A" },
  captchaLink: { fontSize: 11, fontWeight: "700", color: "#0F766E" },
  captchaHint: { fontSize: 10, color: "#475569" },
  captchaRow: { flexDirection: "row", gap: 8, alignItems: "center" },
  verifyBtn: { backgroundColor: "#0F766E", borderRadius: 8, paddingHorizontal: 12, paddingVertical: 10 },
  header: {
    flexDirection: "row",
    justifyContent: "space-between",
    alignItems: "center",
    paddingHorizontal: 16,
    paddingVertical: 12,
    backgroundColor: "#FFFFFF",
    borderBottomWidth: 1,
    borderBottomColor: "#CBD5E1",
  },
  headerTitle: { fontSize: 17, fontWeight: "700", color: "#0F172A" },
  signOutBtn: { borderWidth: 1, borderColor: "#CBD5E1", borderRadius: 6, paddingHorizontal: 10, paddingVertical: 6 },
  signOutText: { fontSize: 12, fontWeight: "600", color: "#0F172A" },
  tabBar: { maxHeight: 48, paddingHorizontal: 12, paddingVertical: 8, backgroundColor: "#FFFFFF" },
  tabPill: {
    marginRight: 8,
    paddingHorizontal: 12,
    paddingVertical: 6,
    borderRadius: 16,
    borderWidth: 1,
    borderColor: "#CBD5E1",
  },
  tabPillActive: { backgroundColor: "#0F766E", borderColor: "#0F766E" },
  tabText: { fontSize: 12, fontWeight: "600", color: "#0F172A" },
  tabTextActive: { color: "#FFFFFF" },
  content: { padding: 16, gap: 12 },
  eyebrow: { fontSize: 11, fontWeight: "700", color: "#0F766E" },
  title: { fontSize: 20, fontWeight: "700", color: "#0F172A", marginBottom: 4 },
  error: { fontSize: 12, color: "#94122C", fontWeight: "600" },
  info: { fontSize: 12, color: "#166534", fontWeight: "600" },
  input: { borderWidth: 1, borderColor: "#CBD5E1", borderRadius: 8, padding: 10, fontSize: 14, backgroundColor: "#FFFFFF" },
  button: { backgroundColor: "#0F766E", borderRadius: 8, padding: 12, alignItems: "center" },
  buttonText: { color: "#FFFFFF", fontWeight: "700", fontSize: 13 },
  publicFooter: {
    marginTop: 8,
    paddingTop: 10,
    borderTopWidth: 1,
    borderTopColor: "#CBD5E1",
    gap: 8,
  },
  publicFooterLabel: { fontSize: 11, fontWeight: "700", color: "#475569" },
  publicLinksWrap: { flexDirection: "row", flexWrap: "wrap", gap: 6 },
  publicPill: {
    paddingHorizontal: 8,
    paddingVertical: 4,
    borderRadius: 6,
    borderWidth: 1,
    borderColor: "#CBD5E1",
    backgroundColor: "#F8FAFC",
  },
  publicPillActive: { backgroundColor: "#0F766E", borderColor: "#0F766E" },
  publicPillText: { fontSize: 11, fontWeight: "600", color: "#0F172A" },
  publicPillTextActive: { color: "#FFFFFF" },
  publicPageCard: {
    padding: 10,
    borderRadius: 8,
    borderWidth: 1,
    borderColor: "#CBD5E1",
    backgroundColor: "#F8FAFC",
    gap: 4,
  },
  publicPageTitle: { fontSize: 13, fontWeight: "700", color: "#0F172A" },
  publicPageBody: { fontSize: 12, color: "#475569", lineHeight: 17 },
});
