import React, { useCallback, useEffect, useState } from "react";
import {
  KeyboardAvoidingView,
  Linking,
  Platform,
  SafeAreaView,
  ScrollView,
  StyleSheet,
  Text,
  TouchableOpacity,
  View,
} from "react-native";
import { MobileApiError } from "../../apiClient";
import {
  type MobileAuthChallenge,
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
} from "../../authHelpers";
import { getAndroidSafeAreaStyle } from "../../components/MobileUiPrimitives";
import { MobileCaptcha } from "../../components/MobileCaptcha";
import { MobileOtpInput } from "../../components/MobileOtpInput";
import {
  SocionBadge,
  SocionButton,
  SocionCard,
  SocionChipGroup,
  SocionInput,
  SocionStatusBanner,
} from "../../components/MobileUiPrimitives";
import { useCustomerMobile } from "../../customerSession";
import { CustomerBlogLink } from "./CustomerBlogLink";

const LEGAL_TOPICS = [
  {
    key: "privacy",
    label: "Privacy",
    title: "SocionAI Privacy Policy",
    body: "SocionAI adheres to the Google API Services User Data Policy (including Limited Use). OAuth tokens are encrypted with AES-256-GCM and tenant records are isolated via PostgreSQL FORCE ROW LEVEL SECURITY.",
  },
  {
    key: "terms",
    label: "Terms",
    title: "SocionAI Terms of Service",
    body: "Use of SocionAI requires compliance with Google Business Profile, Meta, LinkedIn, X, YouTube, and WhatsApp policies, including manual approval for <3-star review replies.",
  },
  {
    key: "security",
    label: "Security",
    title: "Security Architecture",
    body: "Protected by Argon2id password hashing, TOTP MFA with recovery codes, Expo SecureStore encrypted token storage, SSRF DNS validation, and PostgreSQL RLS.",
  },
  {
    key: "data-deletion",
    label: "Data Deletion",
    title: "Data Deletion & Offboarding",
    body: "You may revoke connected channels anytime or request account/data deletion via the compliance export and deletion workflow.",
  },
  {
    key: "status",
    label: "Status",
    title: "Service Status",
    body: "API Control Plane (/api/v1/health), PostgreSQL 16 RLS, Redis, and Celery workers are monitored continuously.",
  },
  {
    key: "support",
    label: "Support",
    title: "Customer Support",
    body: "Use the in-app Help Desk once signed in for tracked support tickets and diagnostics.",
  },
] as const;

export function CustomerAuthScreen({
  customerWebOrigin,
  partnerPortalUrl = "https://partner.socionai.com",
  initialMode = "login",
  onBackToLanding,
}: {
  customerWebOrigin?: string;
  partnerPortalUrl?: string;
  initialMode?: "login" | "register" | "reset";
  onBackToLanding?: () => void;
}): React.ReactElement {
  const { apiBaseUrl, platform, theme, setSession, colorScheme, setColorScheme } =
    useCustomerMobile();

  const [mode, setMode] = useState<"login" | "register" | "reset">(initialMode);
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [showPassword, setShowPassword] = useState(false);
  const [fullName, setFullName] = useState("");
  const [orgName, setOrgName] = useState("");
  const [mfaCode, setMfaCode] = useState("");
  const [needsMfa, setNeedsMfa] = useState(false);

  const [captcha, setCaptcha] = useState<MobileCaptchaChallenge | null>(null);
  const [captchaAnswer, setCaptchaAnswer] = useState("");
  const [captchaToken, setCaptchaToken] = useState<string | null>(null);
  const [captchaVerifying, setCaptchaVerifying] = useState(false);

  const [resetStep, setResetStep] = useState<"request" | "confirm">("request");
  const [resetOtp, setResetOtp] = useState("");
  const [newPassword, setNewPassword] = useState("");
  const [showNewPassword, setShowNewPassword] = useState(false);

  const [legalKey, setLegalKey] = useState<string | null>(null);
  const [challengeState, setChallengeState] = useState<MobileAuthChallenge | null>(null);
  const [challengeOtp, setChallengeOtp] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [info, setInfo] = useState<string | null>(null);

  const loadCaptcha = useCallback(async () => {
    try {
      const challenge = await fetchMobileCaptchaChallenge(apiBaseUrl);
      setCaptcha(challenge);
      setCaptchaAnswer("");
      setCaptchaToken(null);
    } catch {
      setCaptcha(null);
    }
  }, [apiBaseUrl]);

  useEffect(() => {
    void loadCaptcha();
  }, [loadCaptcha, mode]);

  const handleVerifyCaptcha = async (): Promise<string | undefined> => {
    if (!captcha || !captchaAnswer.trim()) return undefined;
    if (captchaToken) return captchaToken;
    setCaptchaVerifying(true);
    setError(null);
    try {
      const verified = await verifyMobileCaptchaChallenge(
        apiBaseUrl,
        captcha.token,
        captchaAnswer.trim(),
      );
      setCaptchaToken(verified.verified_token);
      return verified.verified_token;
    } catch (err) {
      setError(err instanceof Error ? err.message : "Invalid CAPTCHA answer.");
      setCaptchaToken(null);
      return undefined;
    } finally {
      setCaptchaVerifying(false);
    }
  };

  const ensureCaptchaToken = async (): Promise<string | undefined> => {
    if (!captcha) return undefined;
    if (captchaToken) return captchaToken;
    if (!captchaAnswer.trim()) return undefined;
    return handleVerifyCaptcha();
  };

  const handleLogin = async () => {
    if (!email.trim() || !password) {
      setError("Enter your work email and password.");
      return;
    }
    setBusy(true);
    setError(null);
    setInfo(null);
    try {
      const verifiedCaptcha = await ensureCaptchaToken();
      const session = await loginMobileUser(apiBaseUrl, {
        email: email.trim(),
        password,
        mfa_code: needsMfa && mfaCode.trim() ? mfaCode.trim() : undefined,
        captcha_token: verifiedCaptcha,
      });
      if (isMobileAuthChallenge(session)) {
        setChallengeState(session);
        setChallengeOtp("");
        setInfo(`Enter the 6-digit OTP sent to ${session.masked_email}.`);
        return;
      }
      await setSession(session);
    } catch (err: unknown) {
      if (err instanceof MobileApiError && err.code === "MFA_REQUIRED") {
        setNeedsMfa(true);
        setInfo("Enter your 6-digit authenticator code to complete sign-in.");
      } else {
        const msg = err instanceof Error ? err.message : "Sign-in failed.";
        setError(msg);
        void loadCaptcha();
      }
    } finally {
      setBusy(false);
    }
  };

  const handleRegister = async () => {
    if (!email.trim() || !password || !fullName.trim() || !orgName.trim()) {
      setError("Complete full name, organization name, email, and password.");
      return;
    }
    setBusy(true);
    setError(null);
    setInfo(null);
    try {
      const verifiedCaptcha = await ensureCaptchaToken();
      const session = await registerMobileUser(apiBaseUrl, {
        email: email.trim(),
        password,
        full_name: fullName.trim(),
        organization_name: orgName.trim(),
        org_type: "STANDARD",
        captcha_token: verifiedCaptcha,
      });
      if (isMobileAuthChallenge(session)) {
        setChallengeState(session);
        setChallengeOtp("");
        setInfo(`Enter the 6-digit OTP sent to ${session.masked_email}.`);
        return;
      }
      await setSession(session);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Registration failed.");
      void loadCaptcha();
    } finally {
      setBusy(false);
    }
  };

  const handleReset = async () => {
    if (!email.trim()) {
      setError("Enter your account email address.");
      return;
    }
    setBusy(true);
    setError(null);
    setInfo(null);
    try {
      if (resetStep === "request") {
        const verifiedCaptcha = await ensureCaptchaToken();
        await requestMobilePasswordReset(apiBaseUrl, email.trim(), verifiedCaptcha);
        setResetStep("confirm");
        setInfo("Verification code sent if the account exists. Enter the 6-digit OTP below.");
      } else {
        await confirmMobilePasswordReset(
          apiBaseUrl,
          email.trim(),
          resetOtp.trim(),
          newPassword,
        );
        setMode("login");
        setResetStep("request");
        setResetOtp("");
        setNewPassword("");
        setInfo("Password updated. Sign in with your new password.");
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : "Password reset failed.");
    } finally {
      setBusy(false);
    }
  };

  const activeLegal = LEGAL_TOPICS.find((t) => t.key === legalKey);

  return (
    <SafeAreaView
      style={[
        styles.safe,
        getAndroidSafeAreaStyle(),
        { backgroundColor: theme.canvas },
      ]}
    >
      <KeyboardAvoidingView
        style={{ flex: 1 }}
        behavior={Platform.OS === "ios" ? "padding" : undefined}
      >
        <ScrollView contentContainerStyle={styles.scroll} keyboardShouldPersistTaps="handled">
          {onBackToLanding ? (
            <TouchableOpacity
              accessibilityRole="button"
              accessibilityLabel="Back to landing"
              onPress={onBackToLanding}
              style={{ alignSelf: "flex-start", paddingVertical: 6, marginBottom: 6 }}
            >
              <Text style={{ color: theme.primary, fontSize: 13, fontWeight: "700" }}>
                ← Back to Landing
              </Text>
            </TouchableOpacity>
          ) : null}
          <View style={styles.headerRow}>
            <View>
              <Text style={[styles.eyebrow, { color: theme.primary }]}>
                SOCIONAI CUSTOMER · {platform.toUpperCase()}
              </Text>
              <Text style={[styles.title, { color: theme.textPrimary }]}>
                Growth Command Center
              </Text>
            </View>
            <TouchableOpacity
              accessibilityRole="button"
              accessibilityLabel="Toggle color theme"
              onPress={() => setColorScheme(colorScheme === "dark" ? "light" : "dark")}
            >
              <SocionBadge
                theme={theme}
                label={colorScheme === "dark" ? "Dark" : "Light"}
                tone="primary"
              />
            </TouchableOpacity>
          </View>

          <SocionChipGroup<"login" | "register" | "reset">
            theme={theme}
            value={mode}
            onChange={(next: "login" | "register" | "reset") => {
              setMode(next);
              setError(null);
              setInfo(null);
            }}
            options={[
              { value: "login", label: "Sign In" },
              { value: "register", label: "Create Account" },
              { value: "reset", label: "Reset Password" },
            ]}
          />

          <SocionStatusBanner theme={theme} message={error} tone="error" />
          <SocionStatusBanner theme={theme} message={info} tone="info" />

          <SocionCard theme={theme}>
            {mode === "register" ? (
              <>
                <SocionInput
                  theme={theme}
                  label="Full Name"
                  value={fullName}
                  onChangeText={setFullName}
                  placeholder="Alex Rivera"
                />
                <SocionInput
                  theme={theme}
                  label="Organization / Brand Name"
                  value={orgName}
                  onChangeText={setOrgName}
                  placeholder="Acme Growth Studio"
                />
              </>
            ) : null}

            <SocionInput
              theme={theme}
              label="Work Email"
              value={email}
              onChangeText={setEmail}
              placeholder="you@company.com"
              keyboardType="email-address"
            />

            {mode !== "reset" ? (
              <View style={styles.fieldGroup}>
                <SocionInput
                  theme={theme}
                  label={mode === "register" ? "Password (min 8 characters)" : "Password"}
                  value={password}
                  onChangeText={setPassword}
                  placeholder="••••••••••••"
                  secureTextEntry={!showPassword}
                />
                <TouchableOpacity
                  accessibilityRole="button"
                  accessibilityLabel={showPassword ? "Hide password" : "Show password"}
                  onPress={() => setShowPassword((prev) => !prev)}
                  style={styles.toggleRow}
                >
                  <Text style={[styles.toggleText, { color: theme.primary }]}>
                    {showPassword ? "Hide password" : "Show password"}
                  </Text>
                </TouchableOpacity>
              </View>
            ) : null}

            {mode === "login" && needsMfa ? (
              <SocionInput
                theme={theme}
                label="Authenticator Code (TOTP)"
                value={mfaCode}
                onChangeText={setMfaCode}
                placeholder="123456"
                keyboardType="numeric"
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
                verifying={busy}
                theme={theme}
                testIDPrefix="customer-mobile-otp"
                onResend={() => {
                  const ch = challengeState.email_verified ? "mobile" : "email";
                  void sendMobileChallengeOtp(apiBaseUrl, challengeState.challenge_token, ch)
                    .then((next) => setChallengeState(next))
                    .catch((e) => setError(e instanceof Error ? e.message : "Resend failed."));
                }}
                onComplete={(code) => {
                  const ch = challengeState.email_verified ? "mobile" : "email";
                  setBusy(true);
                  setError(null);
                  void verifyMobileChallengeOtp(apiBaseUrl, challengeState.challenge_token, ch, code)
                    .then(async (res) => {
                      setChallengeOtp("");
                      if (isMobileAuthChallenge(res)) {
                        setChallengeState(res);
                        setInfo("Step verified. Enter the next OTP code.");
                        return;
                      }
                      setChallengeState(null);
                      await setSession(res);
                    })
                    .catch((e) => setError(e instanceof Error ? e.message : "Invalid OTP code."))
                    .finally(() => setBusy(false));
                }}
              />
            ) : (
              <MobileCaptcha
                apiBaseUrl={apiBaseUrl}
                theme={theme}
                onValidate={(_id, tok) => setCaptchaToken(tok || null)}
              />
            )}

            {mode === "reset" && resetStep === "confirm" ? (
              <>
                <SocionInput
                  theme={theme}
                  label="6-Digit Email OTP"
                  value={resetOtp}
                  onChangeText={setResetOtp}
                  placeholder="123456"
                  keyboardType="numeric"
                />
                <View style={styles.fieldGroup}>
                  <SocionInput
                    theme={theme}
                    label="New Password (min 8 characters)"
                    value={newPassword}
                    onChangeText={setNewPassword}
                    placeholder="New strong password"
                    secureTextEntry={!showNewPassword}
                  />
                  <TouchableOpacity
                    accessibilityRole="button"
                    accessibilityLabel={showNewPassword ? "Hide new password" : "Show new password"}
                    onPress={() => setShowNewPassword((prev) => !prev)}
                    style={styles.toggleRow}
                  >
                    <Text style={[styles.toggleText, { color: theme.primary }]}>
                      {showNewPassword ? "Hide password" : "Show password"}
                    </Text>
                  </TouchableOpacity>
                </View>
              </>
            ) : null}

            <SocionButton
              theme={theme}
              loading={busy}
              icon={
                <Text accessible={false} style={{ color: theme.white, fontSize: 16, fontWeight: "700" }}>
                  {mode === "login" ? "↪" : mode === "register" ? "+" : "↻"}
                </Text>
              }
              label={
                mode === "login"
                  ? needsMfa
                    ? "Verify MFA & Sign In"
                    : "Sign In"
                  : mode === "register"
                    ? "Create Workspace"
                    : resetStep === "request"
                      ? "Send Reset Code"
                      : "Confirm Password Reset"
              }
              onPress={() => {
                if (mode === "login") void handleLogin();
                else if (mode === "register") void handleRegister();
                else void handleReset();
              }}
            />
          </SocionCard>

          <View style={styles.legalRow}>
            <TouchableOpacity
              accessibilityRole="link"
              onPress={() => void Linking.openURL(partnerPortalUrl)}
            >
              <Text style={[styles.legalLink, { color: theme.primary }]}>Partner with us</Text>
            </TouchableOpacity>
          </View>

          <View style={styles.legalRow}>
            {LEGAL_TOPICS.map((t) => (
              <TouchableOpacity
                key={t.key}
                onPress={() => setLegalKey((cur) => (cur === t.key ? null : t.key))}
              >
                <Text style={[styles.legalLink, { color: theme.textMuted }]}>{t.label}</Text>
              </TouchableOpacity>
            ))}
          </View>

          {customerWebOrigin && (
            <View style={styles.legalRow}><CustomerBlogLink origin={customerWebOrigin} /></View>
          )}

          {activeLegal ? (
            <SocionCard theme={theme}>
              <Text style={[styles.legalTitle, { color: theme.textPrimary }]}>
                {activeLegal.title}
              </Text>
              <Text style={[styles.legalBody, { color: theme.textSecondary }]}>
                {activeLegal.body}
              </Text>
            </SocionCard>
          ) : null}
        </ScrollView>
      </KeyboardAvoidingView>
    </SafeAreaView>
  );
}

const styles = StyleSheet.create({
  safe: { flex: 1 },
  scroll: { padding: 16, gap: 14 },
  headerRow: { flexDirection: "row", justifyContent: "space-between", alignItems: "center" },
  eyebrow: { fontSize: 11, fontWeight: "800", letterSpacing: 0.8 },
  title: { fontSize: 22, fontWeight: "800", marginTop: 2 },
  captchaBox: { gap: 8, borderWidth: 1, borderRadius: 10, padding: 10 },
  captchaHeader: { flexDirection: "row", justifyContent: "space-between", alignItems: "center" },
  captchaActions: { flexDirection: "row", gap: 12 },
  captchaInputRow: { flexDirection: "row", alignItems: "center", gap: 8 },
  captchaPrompt: { fontSize: 12, fontWeight: "700" },
  captchaMeta: { fontSize: 11 },
  fieldGroup: { gap: 4 },
  toggleRow: { alignSelf: "flex-end", paddingVertical: 2 },
  toggleText: { fontSize: 12, fontWeight: "700" },
  legalRow: { flexDirection: "row", flexWrap: "wrap", justifyContent: "center", gap: 16, paddingVertical: 8 },
  legalLink: { fontSize: 12, fontWeight: "600", textDecorationLine: "underline" },
  legalTitle: { fontSize: 14, fontWeight: "700" },
  legalBody: { fontSize: 12, lineHeight: 18 },
});
