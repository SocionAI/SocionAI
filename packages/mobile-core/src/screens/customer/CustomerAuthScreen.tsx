import React, { useEffect, useState } from "react";
import {
  KeyboardAvoidingView,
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
  type MobileCaptchaChallenge,
  confirmMobilePasswordReset,
  fetchMobileCaptchaChallenge,
  loginMobileUser,
  registerMobileUser,
  requestMobilePasswordReset,
  verifyMobileCaptchaChallenge,
} from "../../authHelpers";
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
    key: "support",
    label: "Support",
    title: "Customer Support",
    body: "Reach support anytime at support@socionai.com or via the in-app Help Desk once signed in.",
  },
] as const;

export function CustomerAuthScreen({ customerWebOrigin }: { customerWebOrigin?: string }): React.ReactElement {
  const { apiBaseUrl, platform, theme, setSession, colorScheme, setColorScheme } =
    useCustomerMobile();

  const [mode, setMode] = useState<"login" | "register" | "reset">("login");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [fullName, setFullName] = useState("");
  const [orgName, setOrgName] = useState("");
  const [orgType, setOrgType] = useState<"STANDARD" | "AGENCY">("STANDARD");
  const [mfaCode, setMfaCode] = useState("");
  const [needsMfa, setNeedsMfa] = useState(false);

  const [captcha, setCaptcha] = useState<MobileCaptchaChallenge | null>(null);
  const [captchaAnswer, setCaptchaAnswer] = useState("");
  const [captchaToken, setCaptchaToken] = useState<string | null>(null);

  const [resetStep, setResetStep] = useState<"request" | "confirm">("request");
  const [resetOtp, setResetOtp] = useState("");
  const [newPassword, setNewPassword] = useState("");

  const [legalKey, setLegalKey] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [info, setInfo] = useState<string | null>(null);

  const loadCaptcha = async () => {
    try {
      const challenge = await fetchMobileCaptchaChallenge(apiBaseUrl);
      setCaptcha(challenge);
      setCaptchaAnswer("");
      setCaptchaToken(null);
    } catch {
      // CAPTCHA optional when backend is unreachable during offline test
    }
  };

  useEffect(() => {
    if (mode === "register") {
      void loadCaptcha();
    }
  }, [mode]);

  const ensureCaptchaToken = async (): Promise<string | undefined> => {
    if (!captcha || !captchaAnswer.trim()) return undefined;
    if (captchaToken) return captchaToken;
    const verified = await verifyMobileCaptchaChallenge(
      apiBaseUrl,
      captcha.token,
      captchaAnswer.trim(),
    );
    setCaptchaToken(verified.verified_token);
    return verified.verified_token;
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
      const session = await loginMobileUser(apiBaseUrl, {
        email: email.trim(),
        password,
        mfa_code: needsMfa && mfaCode.trim() ? mfaCode.trim() : undefined,
      });
      await setSession(session);
    } catch (err: unknown) {
      if (err instanceof MobileApiError && err.code === "MFA_REQUIRED") {
        setNeedsMfa(true);
        setInfo("Enter your 6-digit authenticator code to complete sign-in.");
      } else {
        const msg = err instanceof Error ? err.message : "Sign-in failed.";
        setError(msg);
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
        org_type: orgType,
        captcha_token: verifiedCaptcha,
      });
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
        await requestMobilePasswordReset(apiBaseUrl, email.trim());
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
    <SafeAreaView style={[styles.safe, { backgroundColor: theme.canvas }]}>
      <KeyboardAvoidingView
        style={{ flex: 1 }}
        behavior={Platform.OS === "ios" ? "padding" : undefined}
      >
        <ScrollView contentContainerStyle={styles.scroll} keyboardShouldPersistTaps="handled">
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
                <SocionChipGroup
                  theme={theme}
                  value={orgType}
                  onChange={setOrgType}
                  options={[
                    { value: "STANDARD", label: "Business Workspace" },
                    { value: "AGENCY", label: "Agency Portfolio" },
                  ]}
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
              <SocionInput
                theme={theme}
                label="Password"
                value={password}
                onChangeText={setPassword}
                placeholder="••••••••••••"
                secureTextEntry
              />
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

            {mode === "register" && captcha ? (
              <View style={styles.captchaBox}>
                <Text style={[styles.captchaPrompt, { color: theme.textSecondary }]}>
                  Security Check: {captcha.prompt || "Enter verification characters"}
                </Text>
                <SocionInput
                  theme={theme}
                  value={captchaAnswer}
                  onChangeText={setCaptchaAnswer}
                  placeholder="Enter CAPTCHA answer"
                />
              </View>
            ) : null}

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
                <SocionInput
                  theme={theme}
                  label="New Password"
                  value={newPassword}
                  onChangeText={setNewPassword}
                  placeholder="New strong password"
                  secureTextEntry
                />
              </>
            ) : null}

            <SocionButton
              theme={theme}
              loading={busy}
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
  captchaBox: { gap: 6 },
  captchaPrompt: { fontSize: 12, fontWeight: "600" },
  legalRow: { flexDirection: "row", flexWrap: "wrap", justifyContent: "center", gap: 16, paddingVertical: 8 },
  legalLink: { fontSize: 12, fontWeight: "600", textDecorationLine: "underline" },
  legalTitle: { fontSize: 14, fontWeight: "700" },
  legalBody: { fontSize: 12, lineHeight: 18 },
});
