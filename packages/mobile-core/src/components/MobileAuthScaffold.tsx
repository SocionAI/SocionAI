import React, { createContext, useContext, useEffect, useState } from "react";
import {
  ActivityIndicator,
  Linking,
  SafeAreaView,
  ScrollView,
  StyleSheet,
  Text,
  TextInput,
  TouchableOpacity,
  View,
  useColorScheme,
} from "react-native";
import {
  getSocionTheme,
  type MobileColorScheme,
  type SocionThemePalette,
} from "../theme/socionTheme";
import {
  MobileApiError,
  configureMobileAuthRefresh,
  mobileApiRequest,
  type MobilePersona,
  type MobilePlatformTarget,
} from "../apiClient";
import { getAndroidSafeAreaStyle } from "./MobileUiPrimitives";
import {
  clearStoredMobileSession,
  getStoredMobileSession,
  saveStoredMobileSession,
} from "../secureSession";
import {
  type MobileAuthChallenge,
  type MobileAuthSession,
  type MobileCaptchaChallenge,
  confirmMobilePasswordReset,
  fetchMobileCaptchaChallenge,
  isMobileAuthChallenge,
  loginMobileUser,
  registerMobileUser,
  requestMobilePasswordReset,
  sendMobileChallengeOtp,
  verifyMobileCaptchaChallenge,
  verifyMobileChallengeOtp,
} from "../authHelpers";
import { MobileCaptcha } from "./MobileCaptcha";
import { MobileOtpInput } from "./MobileOtpInput";
import { useMobileBrandBootstrap } from "../hooks/useMobileBrandBootstrap";
import { MobileAuthModal } from "./MobileAuthModal";
import { MobileFooterSection } from "./MobileFooterSection";
import { MobilePersonaLanding } from "./MobilePersonaLanding";
import { MobilePublicPageModal } from "./MobilePublicPageModal";
import {
  getMobilePublicPage,
  normalizeMobilePageKey,
  type MobilePublicPageKey,
} from "./mobilePublicPages";

const PUBLIC_PAGES: Array<{ key: MobilePublicPageKey; label: string }> = [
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

function getPublicPageContent(persona: MobilePersona, key: MobilePublicPageKey): { title: string; body: string } {
  const def = getMobilePublicPage(persona, key);
  return { title: def.title, body: def.summary };
}

function mobileTabIcon(id: string, label: string): string {
  const key = `${id} ${label}`.toLowerCase();
  if (key.includes("home") || key.includes("overview") || key.includes("dashboard")) return "⌂";
  if (key.includes("studio") || key.includes("content")) return "✎";
  if (key.includes("inbox") || key.includes("message")) return "✉";
  if (key.includes("growth") || key.includes("analytics")) return "↗";
  if (key.includes("security") || key.includes("audit")) return "◇";
  if (key.includes("account") || key.includes("profile")) return "●";
  if (key.includes("tenant")) return "▦";
  if (key.includes("booking") || key.includes("availability")) return "◷";
  if (key.includes("directory")) return "☷";
  return "•";
}

export interface MobileTabDef {
  id: string;
  label: string;
  render: (session: MobileAuthSession) => React.ReactNode;
}

const MobileThemeContext = createContext<SocionThemePalette>(getSocionTheme("light"));

/** Returns the active Light/Dark palette provided by `MobileAuthScaffold`. */
export function useMobileTheme(): SocionThemePalette {
  return useContext(MobileThemeContext);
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
  const [showAuth, setShowAuth] = useState(false);
  const [authMode, setAuthMode] = useState<"login" | "register" | "reset">("login");
  const brand = useMobileBrandBootstrap(apiBaseUrl, persona);
  const allowedModes: ReadonlyArray<"login" | "register" | "reset"> =
    persona === "admin" ? ["login", "reset"] : ["login", "register", "reset"];
  const [activeTab, setActiveTab] = useState<string>(tabs[0]?.id ?? "home");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [fullName, setFullName] = useState("");
  const [orgName, setOrgName] = useState("");
  const [challengeState, setChallengeState] = useState<MobileAuthChallenge | null>(null);
  const [challengeOtp, setChallengeOtp] = useState("");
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
  const [signingOut, setSigningOut] = useState(false);
  const [activePublicPage, setActivePublicPage] = useState<MobilePublicPageKey | null>(null);
  const [authFooterModalPage, setAuthFooterModalPage] = useState<MobilePublicPageKey | null>(null);
  const systemScheme = useColorScheme();
  const [colorScheme, setColorScheme] = useState<MobileColorScheme>(
    systemScheme === "dark" ? "dark" : "light",
  );
  const theme = getSocionTheme(colorScheme);
  const toggleTheme = (): void => {
    setColorScheme((prev) => (prev === "dark" ? "light" : "dark"));
  };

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

      if (isMobileAuthChallenge(data)) {
        setChallengeState(data);
        setChallengeOtp("");
        setInfoMsg(
          `Enter the 6-digit OTP sent to ${data.email_verified ? (data.masked_phone ?? "your mobile") : data.masked_email}.`,
        );
        return;
      }

      if (persona === "admin" && !data.user.is_platform_admin) {
        setErrorMsg("This account is not authorized for Platform Administration.");
        return;
      }
      if (persona === "partner") {
        const hasPartnerOrg = (data.organizations ?? []).some(
          (org) => String((org as { org_type?: string }).org_type ?? "").toUpperCase() === "AGENCY",
        );
        if (!hasPartnerOrg) {
          setErrorMsg("This account does not belong to a registered Partner or Agency organization.");
          return;
        }
      }
      setSession(data);
      await saveStoredMobileSession(persona, data);
      setNeedsMfa(false);
      setShowAuth(false);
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
      <MobileThemeContext.Provider value={theme}>
        <MobilePersonaLanding
          persona={persona}
          platform={platform}
          apiBaseUrl={apiBaseUrl}
          brand={brand}
          theme={theme}
          colorScheme={colorScheme}
          onToggleTheme={toggleTheme}
          onOpenSignIn={() => {
            setAuthMode("login");
            setShowAuth(true);
          }}
          onOpenRegister={
            persona === "admin"
              ? undefined
              : () => {
                  setAuthMode("register");
                  setShowAuth(true);
                }
          }
        />
        <MobileAuthModal
          visible={showAuth}
          onClose={() => setShowAuth(false)}
          apiBaseUrl={apiBaseUrl}
          persona={persona}
          platform={platform}
          theme={theme}
          initialMode={authMode}
          onAuthenticated={async (data) => {
            setSession(data);
            await saveStoredMobileSession(persona, data);
            setShowAuth(false);
          }}
        />
      </MobileThemeContext.Provider>
    );
  }

  if (!session) {
    return (
      <MobileThemeContext.Provider value={theme}>
      <SafeAreaView
        style={[
          styles.container,
          getAndroidSafeAreaStyle(),
          { backgroundColor: theme.canvas },
        ]}
      >
        <ScrollView contentContainerStyle={styles.authScroll} keyboardShouldPersistTaps="handled">
          <View style={[styles.authCard, { backgroundColor: theme.surface, borderColor: theme.border }]}>
            <TouchableOpacity
              accessibilityRole="button"
              accessibilityLabel="Back to landing"
              onPress={() => setShowAuth(false)}
              style={{ alignSelf: "flex-start", paddingVertical: 4, marginBottom: 4 }}
            >
              <Text style={[styles.signOutText, { color: theme.primary }]}>← Back to Landing</Text>
            </TouchableOpacity>
            <View style={{ flexDirection: "row", justifyContent: "space-between", alignItems: "center" }}>
              <Text style={[styles.eyebrow, { color: theme.primary }]}>
                SocionAI · {persona.toUpperCase()} · {platform.toUpperCase()}
              </Text>
              <TouchableOpacity
                accessibilityRole="button"
                accessibilityLabel={colorScheme === "dark" ? "Switch to light mode" : "Switch to dark mode"}
                onPress={toggleTheme}
                style={[styles.signOutBtn, { borderColor: theme.border }]}
              >
                <Text accessible={false} style={[styles.signOutText, { color: theme.textPrimary }]}>
                  {colorScheme === "dark" ? "☼" : "☾"}
                </Text>
                <Text style={[styles.signOutText, { color: theme.textPrimary }]}>
                  {colorScheme === "dark" ? "Light" : "Dark"}
                </Text>
              </TouchableOpacity>
            </View>
            <Text style={[styles.title, { color: theme.textPrimary }]}>{title}</Text>

            <View style={styles.modeRow}>
              {allowedModes.map((m) => (
                <TouchableOpacity
                  key={m}
                  onPress={() => {
                    setAuthMode(m);
                    setErrorMsg(null);
                    setInfoMsg(null);
                  }}
                  style={[
                    styles.modePill,
                    { borderColor: theme.border },
                    authMode === m
                      ? { backgroundColor: theme.primary, borderColor: theme.primary }
                      : undefined,
                  ]}
                >
                  <Text
                    accessible={false}
                    style={[
                      styles.tabText,
                      { color: authMode === m ? theme.white : theme.primary },
                    ]}
                  >
                    {m === "reset" ? "↻" : m === "register" ? "+" : "↪"}
                  </Text>
                  <Text
                    style={[
                      styles.tabText,
                      { color: theme.textPrimary },
                      authMode === m ? styles.tabTextActive : undefined,
                    ]}
                  >
                    {m === "reset" ? "Forgot OTP" : m === "register" ? "Register" : "Sign In"}
                  </Text>
                </TouchableOpacity>
              ))}
            </View>

            {errorMsg ? <Text style={[styles.error, { color: theme.danger }]}>{errorMsg}</Text> : null}
            {infoMsg ? <Text style={[styles.info, { color: theme.success }]}>{infoMsg}</Text> : null}

            {authMode === "register" ? (
              <>
                <TextInput
                  style={[styles.input, { borderColor: theme.border, backgroundColor: theme.surfaceMuted, color: theme.textPrimary }]}
                  placeholder="Full Name"
                  placeholderTextColor={theme.textMuted}
                  value={fullName}
                  onChangeText={setFullName}
                />
                <TextInput
                  style={[styles.input, { borderColor: theme.border, backgroundColor: theme.surfaceMuted, color: theme.textPrimary }]}
                  placeholder="Organization / Brand Name"
                  placeholderTextColor={theme.textMuted}
                  value={orgName}
                  onChangeText={setOrgName}
                />
              </>
            ) : null}

            <TextInput
              style={[styles.input, { borderColor: theme.border, backgroundColor: theme.surfaceMuted, color: theme.textPrimary }]}
              placeholder="Email"
              placeholderTextColor={theme.textMuted}
              autoCapitalize="none"
              value={email}
              onChangeText={setEmail}
            />

            {authMode !== "reset" ? (
              <TextInput
                style={[styles.input, { borderColor: theme.border, backgroundColor: theme.surfaceMuted, color: theme.textPrimary }]}
                placeholder="Password"
                placeholderTextColor={theme.textMuted}
                secureTextEntry
                value={password}
                onChangeText={setPassword}
              />
            ) : null}

            {authMode === "reset" && resetRequested ? (
              <>
                <TextInput
                  style={[styles.input, { borderColor: theme.border, backgroundColor: theme.surfaceMuted, color: theme.textPrimary }]}
                  placeholder="6-digit Email OTP"
                  placeholderTextColor={theme.textMuted}
                  value={resetOtp}
                  onChangeText={setResetOtp}
                />
                <TextInput
                  style={[styles.input, { borderColor: theme.border, backgroundColor: theme.surfaceMuted, color: theme.textPrimary }]}
                  placeholder="New Password"
                  placeholderTextColor={theme.textMuted}
                  secureTextEntry
                  value={newPassword}
                  onChangeText={setNewPassword}
                />
              </>
            ) : null}

            {authMode === "login" && needsMfa ? (
              <TextInput
                style={[styles.input, { borderColor: theme.border, backgroundColor: theme.surfaceMuted, color: theme.textPrimary }]}
                placeholder="6-digit MFA code"
                placeholderTextColor={theme.textMuted}
                value={mfaCode}
                onChangeText={setMfaCode}
              />
            ) : null}

            {challengeState ? (
              <MobileOtpInput
                value={challengeOtp}
                onChange={setChallengeOtp}
                channel={challengeState.email_verified ? "mobile" : "email"}
                maskedDestination={
                  challengeState.email_verified
                    ? challengeState.masked_phone
                    : challengeState.masked_email
                }
                expiresInSeconds={challengeState.expires_in_seconds}
                cooldownSeconds={challengeState.cooldown_seconds}
                verifying={loading}
                theme={theme}
                testIDPrefix="scaffold-otp"
                onResend={() => {
                  const ch = challengeState.email_verified ? "mobile" : "email";
                  void sendMobileChallengeOtp(apiBaseUrl, challengeState.challenge_token, ch)
                    .then((next) => setChallengeState(next))
                    .catch((e) => setErrorMsg(e instanceof Error ? e.message : "Resend failed."));
                }}
                onComplete={(code) => {
                  const ch = challengeState.email_verified ? "mobile" : "email";
                  setLoading(true);
                  setErrorMsg(null);
                  void verifyMobileChallengeOtp(apiBaseUrl, challengeState.challenge_token, ch, code)
                    .then(async (res) => {
                      setChallengeOtp("");
                      if (isMobileAuthChallenge(res)) {
                        setChallengeState(res);
                        setInfoMsg("Step verified. Enter the next OTP code.");
                        return;
                      }
                      if (persona === "admin" && !res.user.is_platform_admin) {
                        setErrorMsg("This account is not authorized for Platform Administration.");
                        return;
                      }
                      setChallengeState(null);
                      setSession(res);
                      await saveStoredMobileSession(persona, res);
                      setNeedsMfa(false);
                      setShowAuth(false);
                    })
                    .catch((e) => setErrorMsg(e instanceof Error ? e.message : "Invalid OTP code."))
                    .finally(() => setLoading(false));
                }}
              />
            ) : (
              <MobileCaptcha
                apiBaseUrl={apiBaseUrl}
                theme={theme}
                onValidate={(_id, tok) => setVerifiedCaptchaToken(tok)}
              />
            )}

            <TouchableOpacity
              style={[styles.button, { backgroundColor: theme.primary }]}
              disabled={loading}
              accessibilityRole="button"
              accessibilityState={{ disabled: loading, busy: loading }}
              onPress={() => void handleSubmit()}
            >
              <View style={styles.buttonContent}>
                {loading ? (
                  <ActivityIndicator size="small" color={theme.white} />
                ) : (
                  <Text accessible={false} style={styles.buttonText}>
                    {authMode === "login" ? "↪" : authMode === "register" ? "+" : "↻"}
                  </Text>
                )}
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
              </View>
            </TouchableOpacity>

            <View style={[styles.publicFooter, { borderTopColor: theme.border }]}>
              <Text style={[styles.publicFooterLabel, { color: theme.textMuted }]}>Public, Legal &amp; Compliance Pages</Text>
              <View style={styles.publicLinksWrap}>
                {PUBLIC_PAGES.map((p) => (
                  <TouchableOpacity
                    key={p.key}
                    onPress={() => setActivePublicPage(activePublicPage === p.key ? null : p.key)}
                    style={[
                      styles.publicPill,
                      { borderColor: theme.border, backgroundColor: theme.surfaceMuted },
                      activePublicPage === p.key && { backgroundColor: theme.primary, borderColor: theme.primary },
                    ]}
                  >
                    <Text
                      style={[
                        styles.publicPillText,
                        { color: theme.textPrimary },
                        activePublicPage === p.key && styles.publicPillTextActive,
                      ]}
                    >
                      {p.label}
                    </Text>
                  </TouchableOpacity>
                ))}
              </View>
              {activePublicPage ? (
                <View style={[styles.publicPageCard, { borderColor: theme.border, backgroundColor: theme.surfaceMuted }]}>
                  <Text style={[styles.publicPageTitle, { color: theme.textPrimary }]}>
                    {getPublicPageContent(persona, activePublicPage).title}
                  </Text>
                  <Text style={[styles.publicPageBody, { color: theme.textSecondary }]}>
                    {getPublicPageContent(persona, activePublicPage).body}
                  </Text>
                </View>
              ) : null}
            </View>
            <MobileFooterSection
              apiBaseUrl={apiBaseUrl}
              persona={persona}
              footer={brand.footer}
              theme={theme}
              onRefreshConfig={brand.refresh}
              onSelectLegalKey={(rawKey) => {
                const normalized = normalizeMobilePageKey(rawKey);
                if (normalized) setActivePublicPage(normalized);
              }}
            />
          </View>
        </ScrollView>
      </SafeAreaView>
      </MobileThemeContext.Provider>
    );
  }

  const currentTab = tabs.find((t) => t.id === activeTab) ?? tabs[0];
  const userStatus = (
    (session.user as { account_status?: string | null }).account_status ?? ""
  ).toUpperCase();
  const isRestrictedSession =
    ["APPROVAL_PENDING", "NO_ROLE", "REJECTED", "SUSPENDED", "DEACTIVATED"].includes(userStatus) ||
    (persona === "admin" && !session.user.is_platform_admin) ||
    (persona !== "admin" && (!session.organizations || session.organizations.length === 0));

  if (isRestrictedSession) {
    return (
      <MobileThemeContext.Provider value={theme}>
        <SafeAreaView
          style={[
            styles.shell,
            getAndroidSafeAreaStyle(),
            { backgroundColor: theme.canvas },
          ]}
        >
          <View style={[styles.header, { backgroundColor: theme.surface, borderBottomColor: theme.border }]}>
            <View>
              <Text style={[styles.eyebrow, { color: theme.primary }]}>
                {persona.toUpperCase()} · {platform.toUpperCase()} · READ-ONLY
              </Text>
              <Text style={[styles.headerTitle, { color: theme.textPrimary }]}>{session.user.full_name}</Text>
            </View>
            <TouchableOpacity
              accessibilityRole="button"
              accessibilityLabel="Sign Out"
              style={[styles.signOutBtn, { borderColor: theme.border }]}
              onPress={() => {
                void (async () => {
                  await clearStoredMobileSession(persona);
                  setSession(null);
                })();
              }}
            >
              <Text style={[styles.signOutText, { color: theme.textPrimary }]}>Sign Out</Text>
            </TouchableOpacity>
          </View>
          <ScrollView contentContainerStyle={styles.content}>
            <View
              testID={`mobile-${persona}-readonly-status`}
              style={[styles.authCard, { backgroundColor: theme.surface, borderColor: theme.warning }]}
            >
              <Text style={[styles.title, { color: theme.textPrimary }]}>
                Account Status: {(userStatus || "NO_ROLE").replaceAll("_", " ")}
              </Text>
              <Text style={{ color: theme.textSecondary, fontSize: 13, lineHeight: 19 }}>
                Signed in as {session.user.email}. No active approved role is assigned to your
                account yet. Protected workspace actions, billing, and data remain locked in
                strict read-only status mode until administrator approval.
              </Text>
            </View>
            <MobileFooterSection
              apiBaseUrl={apiBaseUrl}
              persona={persona}
              footer={brand.footer}
              theme={theme}
              onRefreshConfig={brand.refresh}
              onSelectLegalKey={(rawKey) => {
                const normalized = normalizeMobilePageKey(rawKey);
                if (normalized) setAuthFooterModalPage(normalized);
              }}
            />
          </ScrollView>
          <MobilePublicPageModal
            visible={authFooterModalPage !== null}
            persona={persona}
            pageKey={authFooterModalPage}
            theme={theme}
            onClose={() => setAuthFooterModalPage(null)}
          />
        </SafeAreaView>
      </MobileThemeContext.Provider>
    );
  }

  return (
    <MobileThemeContext.Provider value={theme}>
    <SafeAreaView
      style={[
        styles.shell,
        getAndroidSafeAreaStyle(),
        { backgroundColor: theme.canvas },
      ]}
    >
      <View style={[styles.header, { backgroundColor: theme.surface, borderBottomColor: theme.border }]}>
        <View>
          <Text style={[styles.eyebrow, { color: theme.primary }]}>
            {persona.toUpperCase()} · {platform.toUpperCase()}
          </Text>
          <Text style={[styles.headerTitle, { color: theme.textPrimary }]}>{session.user.full_name}</Text>
        </View>
        <View style={{ flexDirection: "row", alignItems: "center", gap: 8 }}>
          <TouchableOpacity
            accessibilityRole="button"
            accessibilityLabel={colorScheme === "dark" ? "Switch to light mode" : "Switch to dark mode"}
            onPress={toggleTheme}
            style={[styles.signOutBtn, { borderColor: theme.border }]}
          >
            <Text accessible={false} style={[styles.signOutText, { color: theme.textPrimary }]}>
              {colorScheme === "dark" ? "☀" : "☾"}
            </Text>
            <Text style={[styles.signOutText, { color: theme.textPrimary }]}>
              {colorScheme === "dark" ? "Light" : "Dark"}
            </Text>
          </TouchableOpacity>
          <TouchableOpacity
            accessibilityRole="button"
            accessibilityLabel="Sign Out"
            accessibilityState={{ busy: signingOut, disabled: signingOut }}
            disabled={signingOut}
            style={[styles.signOutBtn, { borderColor: theme.border, opacity: signingOut ? 0.65 : 1 }]}
            onPress={() => {
              const activeToken = session.access_token;
              setSigningOut(true);
              void (async () => {
                try {
                  await mobileApiRequest(apiBaseUrl, "/api/v1/auth/logout", {
                    method: "POST",
                    accessToken: activeToken,
                  });
                } catch {
                  // Always clear local session even if server revoke fails
                } finally {
                  await clearStoredMobileSession(persona);
                  setSession(null);
                  setSigningOut(false);
                }
              })();
            }}
          >
            {signingOut ? (
              <ActivityIndicator size="small" color={theme.primary} />
            ) : (
              <Text accessible={false} style={[styles.signOutText, { color: theme.textPrimary }]}>⇥</Text>
            )}
            <Text style={[styles.signOutText, { color: theme.textPrimary }]}>
              {signingOut ? "Signing out…" : "Sign Out"}
            </Text>
          </TouchableOpacity>
        </View>
      </View>

      <ScrollView horizontal showsHorizontalScrollIndicator={false} style={[styles.tabBar, { backgroundColor: theme.surface }]}>
        {tabs.map((tab) => {
          const active = tab.id === currentTab?.id;
          return (
            <TouchableOpacity
              key={tab.id}
              onPress={() => setActiveTab(tab.id)}
              style={[
                styles.tabPill,
                { borderColor: theme.border },
                active ? { backgroundColor: theme.primary, borderColor: theme.primary } : undefined,
              ]}
              accessibilityRole="tab"
              accessibilityState={{ selected: active }}
              accessibilityLabel={`${tab.label} tab`}
            >
              <Text
                accessible={false}
                style={[styles.tabText, { color: active ? theme.white : theme.textMuted }]}
              >
                {mobileTabIcon(tab.id, tab.label)}
              </Text>
              <Text
                style={[
                  styles.tabText,
                  { color: theme.textPrimary },
                  active ? styles.tabTextActive : undefined,
                ]}
              >
                {tab.label}
              </Text>
            </TouchableOpacity>
          );
        })}
      </ScrollView>

      <ScrollView contentContainerStyle={styles.content} keyboardShouldPersistTaps="handled">
        {currentTab ? currentTab.render(session) : null}
        <MobileFooterSection
          apiBaseUrl={apiBaseUrl}
          persona={persona}
          footer={brand.footer}
          theme={theme}
          onRefreshConfig={brand.refresh}
          onSelectLegalKey={(rawKey) => {
            const normalized = normalizeMobilePageKey(rawKey);
            if (normalized) setAuthFooterModalPage(normalized);
          }}
        />
      </ScrollView>
      <MobilePublicPageModal
        visible={authFooterModalPage !== null}
        persona={persona}
        pageKey={authFooterModalPage}
        theme={theme}
        onClose={() => setAuthFooterModalPage(null)}
      />
    </SafeAreaView>
    </MobileThemeContext.Provider>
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
  buttonContent: { flexDirection: "row", alignItems: "center", justifyContent: "center", gap: 8 },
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
