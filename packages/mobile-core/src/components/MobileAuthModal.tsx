import React, { useEffect, useRef, useState } from "react";
import {
  ActivityIndicator,
  KeyboardAvoidingView,
  Modal,
  Platform,
  ScrollView,
  StyleSheet,
  Text,
  TextInput,
  TouchableOpacity,
  View,
  useWindowDimensions,
} from "react-native";
import { MobileApiError, mobileApiRequest, type MobilePersona } from "../apiClient";
import {
  type MobileAuthChallenge,
  type MobileAuthSession,
  confirmMobilePasswordReset,
  isMobileAuthChallenge,
  loginMobileUser,
  requestMobilePasswordReset,
  sendMobileChallengeOtp,
  verifyMobileChallengeOtp,
} from "../authHelpers";
import { MobileCaptcha } from "./MobileCaptcha";
import { MobileOtpInput } from "./MobileOtpInput";
import type { SocionThemePalette } from "../theme/socionTheme";

const RESTRICTED_ACCOUNT_STATUSES = new Set([
  "APPROVAL_PENDING",
  "NO_ROLE",
  "REJECTED",
  "SUSPENDED",
  "DEACTIVATED",
]);

function isRestrictedAccountStatus(status?: string | null): boolean {
  return RESTRICTED_ACCOUNT_STATUSES.has((status ?? "").toUpperCase());
}

export type MobileAuthModalMode =
  | "login"
  | "register"
  | "reset"
  | "verify-email"
  | "verify-mobile"
  | "pending-approval";

export interface MobileAuthModalProps {
  visible: boolean;
  onClose: () => void;
  apiBaseUrl: string;
  persona: MobilePersona;
  platform: "android" | "ios";
  theme: SocionThemePalette;
  initialMode?: MobileAuthModalMode;
  onAuthenticated: (session: MobileAuthSession) => void | Promise<void>;
}

/**
 * Shared responsive popup/modal authentication experience for all 6 mobile apps
 * (Customer, Partner, Admin × Android & iOS).
 * Preserves entered draft fields across Login/Register/Reset switches and supports
 * Email OTP + Mobile OTP + Pending Approval read-only flow inside the modal.
 */
export function MobileAuthModal({
  visible,
  onClose,
  apiBaseUrl,
  persona,
  platform,
  theme,
  initialMode = "login",
  onAuthenticated,
}: MobileAuthModalProps): React.ReactElement {
  const { width } = useWindowDimensions();
  const isTablet = width >= 700;
  const inFlightRef = useRef(false);

  const [mode, setMode] = useState<MobileAuthModalMode>(initialMode);
  const [identifier, setIdentifier] = useState("");
  const [email, setEmail] = useState("");
  const [phoneE164, setPhoneE164] = useState("");
  const [password, setPassword] = useState("");
  const [fullName, setFullName] = useState("");
  const [orgName, setOrgName] = useState("");
  const [mfaCode, setMfaCode] = useState("");
  const [needsMfa, setNeedsMfa] = useState(false);
  const [termsAccepted, setTermsAccepted] = useState(false);
  const [privacyAccepted, setPrivacyAccepted] = useState(false);
  const [resetRequested, setResetRequested] = useState(false);
  const [resetOtp, setResetOtp] = useState("");
  const [newPassword, setNewPassword] = useState("");
  const [emailOtp, setEmailOtp] = useState("");
  const [mobileOtp, setMobileOtp] = useState("");
  const [pendingSession, setPendingSession] = useState<MobileAuthSession | null>(null);
  const [challengeState, setChallengeState] = useState<MobileAuthChallenge | null>(null);
  const [verifiedCaptchaToken, setVerifiedCaptchaToken] = useState("");
  const [busy, setBusy] = useState(false);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);
  const [infoMsg, setInfoMsg] = useState<string | null>(null);

  const allowedModes: ReadonlyArray<MobileAuthModalMode> =
    persona === "admin" ? ["login", "reset"] : ["login", "register", "reset"];

  useEffect(() => {
    if (visible) {
      setMode(initialMode);
      setErrorMsg(null);
      setInfoMsg(null);
      setVerifiedCaptchaToken("");
    }
  }, [visible, initialMode]);

  const switchMode = (next: MobileAuthModalMode): void => {
    setErrorMsg(null);
    setInfoMsg(null);
    if (next === "register" && !email && identifier.includes("@")) setEmail(identifier);
    if (next === "login" && !identifier && email) setIdentifier(email);
    setMode(next);
  };

  const handleSubmit = async (): Promise<void> => {
    if (inFlightRef.current || busy) return;
    inFlightRef.current = true;
    setBusy(true);
    setErrorMsg(null);
    setInfoMsg(null);
    try {
      if (mode === "login") {
        const result = await loginMobileUser(apiBaseUrl, {
          email: identifier.trim(),
          password,
          mfa_code: needsMfa && mfaCode.trim() ? mfaCode.trim() : undefined,
          captcha_token: verifiedCaptchaToken || undefined,
        });
        if (isMobileAuthChallenge(result)) {
          setChallengeState(result);
          setMode(result.email_verified ? "verify-mobile" : "verify-email");
          setInfoMsg(`Enter the 6-digit OTP sent to ${result.masked_email}.`);
          return;
        }
        const status = (result.user as { account_status?: string | null }).account_status;
        if (isRestrictedAccountStatus(status)) {
          setPendingSession(result);
          setMode("pending-approval");
          return;
        }
        await onAuthenticated(result);
        onClose();
        return;
      }

      if (mode === "register") {
        if (!termsAccepted || !privacyAccepted) {
          setErrorMsg("Please accept Terms of Service and Privacy Policy.");
          return;
        }
        const regData = await mobileApiRequest<MobileAuthSession | MobileAuthChallenge>(
          apiBaseUrl,
          "/api/v1/auth/register",
          {
            method: "POST",
            body: {
              email: email.trim(),
              password,
              full_name: fullName.trim(),
              phone_e164: phoneE164.trim() || undefined,
              organization_name: orgName.trim() || `${fullName.trim()} Workspace`,
              org_type: persona === "partner" ? "AGENCY" : "STANDARD",
              requested_persona: persona === "partner" ? "PARTNER" : "CUSTOMER",
              terms_accepted: termsAccepted,
              privacy_accepted: privacyAccepted,
              consent_version: "2026-12-01",
              source_app: `${persona}_${platform}`,
              captcha_token: verifiedCaptchaToken || undefined,
            },
          },
        );
        if (isMobileAuthChallenge(regData)) {
          setChallengeState(regData);
          setMode("verify-email");
          setInfoMsg(`Email OTP dispatched to ${regData.masked_email}. Enter the 6-digit code below.`);
          return;
        }
        setPendingSession(regData);
        setMode("verify-email");
        await mobileApiRequest(apiBaseUrl, "/api/v1/auth/verify-email/send", {
          method: "POST",
          accessToken: regData.access_token,
        });
        setInfoMsg("Email OTP dispatched. Enter the 6-digit code below.");
        return;
      }

      if (mode === "reset") {
        if (!resetRequested) {
          await requestMobilePasswordReset(
            apiBaseUrl,
            (email || identifier).trim(),
            verifiedCaptchaToken || undefined,
          );
          setResetRequested(true);
          setInfoMsg("Password reset OTP sent if the account exists.");
          return;
        }
        await confirmMobilePasswordReset(
          apiBaseUrl,
          (email || identifier).trim(),
          resetOtp.trim(),
          newPassword,
        );
        setInfoMsg("Password reset successfully. Sign in with your new password.");
        setResetRequested(false);
        setResetOtp("");
        setNewPassword("");
        setMode("login");
        return;
      }

      if (mode === "verify-email" && (challengeState || pendingSession)) {
        if (challengeState) {
          const res = await verifyMobileChallengeOtp(
            apiBaseUrl,
            challengeState.challenge_token,
            "email",
            emailOtp.trim(),
          );
          setEmailOtp("");
          if (isMobileAuthChallenge(res)) {
            setChallengeState(res);
            setMode("verify-mobile");
            setInfoMsg("Email verified. Enter your SMS OTP to continue.");
            return;
          }
          setChallengeState(null);
          await onAuthenticated(res);
          onClose();
          return;
        }
        if (pendingSession) {
          await mobileApiRequest(apiBaseUrl, "/api/v1/auth/verify-email/confirm", {
            method: "POST",
            accessToken: pendingSession.access_token,
            body: { otp_code: emailOtp.trim() },
          });
          setEmailOtp("");
          setInfoMsg("Email verified.");
          setMode("verify-mobile");
          if (phoneE164.trim()) {
            await mobileApiRequest(apiBaseUrl, "/api/v1/auth/verify-mobile/send", {
              method: "POST",
              accessToken: pendingSession.access_token,
              body: { phone_e164: phoneE164.trim() },
            });
            setInfoMsg("SMS OTP sent to your mobile number.");
          }
          return;
        }
      }

      if (mode === "verify-mobile" && (challengeState || pendingSession)) {
        if (challengeState) {
          const res = await verifyMobileChallengeOtp(
            apiBaseUrl,
            challengeState.challenge_token,
            "mobile",
            mobileOtp.trim(),
          );
          setMobileOtp("");
          if (isMobileAuthChallenge(res)) {
            setChallengeState(res);
            setMode("verify-email");
            return;
          }
          setChallengeState(null);
          const status = (res.user as { account_status?: string | null }).account_status;
          if (persona === "partner" || isRestrictedAccountStatus(status)) {
            setPendingSession(res);
            setMode("pending-approval");
            return;
          }
          await onAuthenticated(res);
          onClose();
          return;
        }
        if (pendingSession) {
          await mobileApiRequest(apiBaseUrl, "/api/v1/auth/verify-mobile/confirm", {
            method: "POST",
            accessToken: pendingSession.access_token,
            body: { otp_code: mobileOtp.trim() },
          });
          setMobileOtp("");
          const status = (pendingSession.user as { account_status?: string | null }).account_status;
          if (persona === "partner" || isRestrictedAccountStatus(status)) {
            setMode("pending-approval");
            return;
          }
          await onAuthenticated(pendingSession);
          onClose();
        }
      }
    } catch (err) {
      if (err instanceof MobileApiError && err.code === "MFA_REQUIRED") {
        setNeedsMfa(true);
        setInfoMsg("Enter your 6-digit authenticator code.");
      } else {
        setErrorMsg(err instanceof Error ? err.message : "Authentication request failed.");
      }
    } finally {
      setBusy(false);
      inFlightRef.current = false;
    }
  };

  return (
    <Modal
      visible={visible}
      animationType="slide"
      transparent={isTablet}
      presentationStyle={isTablet ? "overFullScreen" : "pageSheet"}
      onRequestClose={busy ? undefined : onClose}
      accessibilityViewIsModal
    >
      <KeyboardAvoidingView
        behavior={Platform.OS === "ios" ? "padding" : "height"}
        style={[
          styles.backdrop,
          { backgroundColor: isTablet ? "rgba(15,23,42,0.65)" : theme.surface },
        ]}
      >
        <View
          style={[
            styles.card,
            {
              backgroundColor: theme.surface,
              borderColor: theme.border,
              maxWidth: isTablet ? 480 : "100%",
            },
          ]}
        >
          <ScrollView contentContainerStyle={styles.scrollContent} keyboardShouldPersistTaps="handled">
            <View style={styles.header}>
              <Text style={[styles.title, { color: theme.textPrimary }]}>
                {mode === "login"
                  ? "Sign In"
                  : mode === "register"
                    ? "Create Account"
                    : mode === "reset"
                      ? "Forgot Password"
                      : mode === "verify-email"
                        ? "Verify Email OTP"
                        : mode === "verify-mobile"
                          ? "Verify Mobile OTP"
                          : "Approval Pending"}
              </Text>
              <TouchableOpacity
                onPress={onClose}
                disabled={busy}
                accessibilityRole="button"
                accessibilityLabel="Close authentication modal"
              >
                <Text style={{ color: theme.textMuted, fontWeight: "700", fontSize: 16 }}>✕</Text>
              </TouchableOpacity>
            </View>

            {["login", "register", "reset"].includes(mode) && (
              <View style={[styles.tabs, { borderColor: theme.border }]}>
                {allowedModes.map((m) => (
                  <TouchableOpacity
                    key={m}
                    onPress={() => switchMode(m)}
                    style={[
                      styles.tab,
                      mode === m && { backgroundColor: theme.primary },
                    ]}
                  >
                    <Text
                      style={{
                        color: mode === m ? "#FFFFFF" : theme.textPrimary,
                        fontWeight: "600",
                        fontSize: 12,
                      }}
                    >
                      {m === "login" ? "Sign In" : m === "register" ? "Sign Up" : "Reset"}
                    </Text>
                  </TouchableOpacity>
                ))}
              </View>
            )}

            {errorMsg && <Text style={styles.errorText}>{errorMsg}</Text>}
            {infoMsg && <Text style={styles.infoText}>{infoMsg}</Text>}

            {mode === "login" && (
              <>
                <TextInput
                  style={[styles.input, { color: theme.textPrimary, borderColor: theme.border }]}
                  placeholder="Email or verified mobile (+91...)"
                  placeholderTextColor={theme.textMuted}
                  value={identifier}
                  onChangeText={setIdentifier}
                  autoCapitalize="none"
                />
                <TextInput
                  style={[styles.input, { color: theme.textPrimary, borderColor: theme.border }]}
                  placeholder="Password"
                  placeholderTextColor={theme.textMuted}
                  secureTextEntry
                  value={password}
                  onChangeText={setPassword}
                />
                {needsMfa && (
                  <TextInput
                    style={[styles.input, { color: theme.textPrimary, borderColor: theme.border }]}
                    placeholder="6-digit MFA code"
                    placeholderTextColor={theme.textMuted}
                    keyboardType="number-pad"
                    value={mfaCode}
                    onChangeText={setMfaCode}
                  />
                )}
              </>
            )}

            {mode === "register" && (
              <>
                <TextInput
                  style={[styles.input, { color: theme.textPrimary, borderColor: theme.border }]}
                  placeholder="Full name"
                  placeholderTextColor={theme.textMuted}
                  value={fullName}
                  onChangeText={setFullName}
                />
                <TextInput
                  style={[styles.input, { color: theme.textPrimary, borderColor: theme.border }]}
                  placeholder={persona === "partner" ? "Agency name" : "Organization name"}
                  placeholderTextColor={theme.textMuted}
                  value={orgName}
                  onChangeText={setOrgName}
                />
                <TextInput
                  style={[styles.input, { color: theme.textPrimary, borderColor: theme.border }]}
                  placeholder="Work email"
                  placeholderTextColor={theme.textMuted}
                  autoCapitalize="none"
                  keyboardType="email-address"
                  value={email}
                  onChangeText={setEmail}
                />
                <TextInput
                  style={[styles.input, { color: theme.textPrimary, borderColor: theme.border }]}
                  placeholder="Mobile (+919876543210)"
                  placeholderTextColor={theme.textMuted}
                  keyboardType="phone-pad"
                  value={phoneE164}
                  onChangeText={setPhoneE164}
                />
                <TextInput
                  style={[styles.input, { color: theme.textPrimary, borderColor: theme.border }]}
                  placeholder="Password (min 8 characters)"
                  placeholderTextColor={theme.textMuted}
                  secureTextEntry
                  value={password}
                  onChangeText={setPassword}
                />
                <TouchableOpacity
                  onPress={() => setTermsAccepted((v) => !v)}
                  style={styles.consentRow}
                >
                  <Text style={{ color: theme.textPrimary, fontSize: 12 }}>
                    {termsAccepted ? "☑" : "☐"} I accept Terms of Service (trial starts only after verified checkout).
                  </Text>
                </TouchableOpacity>
                <TouchableOpacity
                  onPress={() => setPrivacyAccepted((v) => !v)}
                  style={styles.consentRow}
                >
                  <Text style={{ color: theme.textPrimary, fontSize: 12 }}>
                    {privacyAccepted ? "☑" : "☐"} I accept Privacy Policy & OTP verification messages.
                  </Text>
                </TouchableOpacity>
              </>
            )}

            {mode === "reset" && (
              <>
                <TextInput
                  style={[styles.input, { color: theme.textPrimary, borderColor: theme.border }]}
                  placeholder="Registered email"
                  placeholderTextColor={theme.textMuted}
                  autoCapitalize="none"
                  value={email || identifier}
                  onChangeText={setEmail}
                />
                {resetRequested && (
                  <>
                    <TextInput
                      style={[styles.input, { color: theme.textPrimary, borderColor: theme.border }]}
                      placeholder="6-digit OTP"
                      keyboardType="number-pad"
                      value={resetOtp}
                      onChangeText={setResetOtp}
                    />
                    <TextInput
                      style={[styles.input, { color: theme.textPrimary, borderColor: theme.border }]}
                      placeholder="New password"
                      secureTextEntry
                      value={newPassword}
                      onChangeText={setNewPassword}
                    />
                  </>
                )}
              </>
            )}

            {mode === "verify-email" && (
              <MobileOtpInput
                value={emailOtp}
                onChange={setEmailOtp}
                channel="email"
                maskedDestination={challengeState?.masked_email ?? email}
                expiresInSeconds={challengeState?.expires_in_seconds}
                cooldownSeconds={challengeState?.cooldown_seconds ?? 0}
                verifying={busy}
                theme={theme}
                testIDPrefix="mobile-email-otp"
                onResend={() => {
                  if (challengeState) {
                    void sendMobileChallengeOtp(apiBaseUrl, challengeState.challenge_token, "email")
                      .then((next) => {
                        setChallengeState(next);
                        setInfoMsg(`Code resent to ${next.masked_email}.`);
                      })
                      .catch((err) =>
                        setErrorMsg(err instanceof Error ? err.message : "Resend failed."),
                      );
                  }
                }}
              />
            )}

            {mode === "verify-mobile" && (
              <>
                <TextInput
                  style={[styles.input, { color: theme.textPrimary, borderColor: theme.border }]}
                  placeholder="Mobile (+919876543210)"
                  keyboardType="phone-pad"
                  value={phoneE164}
                  onChangeText={setPhoneE164}
                />
                <MobileOtpInput
                  value={mobileOtp}
                  onChange={setMobileOtp}
                  channel="mobile"
                  maskedDestination={challengeState?.masked_phone ?? (phoneE164 || undefined)}
                  expiresInSeconds={challengeState?.expires_in_seconds}
                  cooldownSeconds={challengeState?.cooldown_seconds ?? 0}
                  verifying={busy}
                  theme={theme}
                  testIDPrefix="mobile-sms-otp"
                  onResend={() => {
                    if (challengeState) {
                      void sendMobileChallengeOtp(
                        apiBaseUrl,
                        challengeState.challenge_token,
                        "mobile",
                        phoneE164.trim() || undefined,
                      )
                        .then((next) => {
                          setChallengeState(next);
                          setInfoMsg(`SMS sent to ${next.masked_phone ?? phoneE164}.`);
                        })
                        .catch((err) =>
                          setErrorMsg(err instanceof Error ? err.message : "SMS resend failed."),
                        );
                    }
                  }}
                />
              </>
            )}

            {mode === "pending-approval" && pendingSession ? (
              <View style={styles.pendingBox}>
                <Text style={{ fontWeight: "700", fontSize: 13 }}>
                  Read-Only Access Until Approved
                </Text>
                <Text style={{ fontSize: 12, marginTop: 4 }}>
                  Your partner account is verified and awaiting administrator approval before roles are assigned.
                </Text>
                <TouchableOpacity
                  style={[styles.submitBtn, { backgroundColor: theme.primary, marginTop: 12 }]}
                  onPress={() => {
                    void onAuthenticated(pendingSession);
                    onClose();
                  }}
                >
                  <Text style={styles.submitText}>Continue (Read-Only)</Text>
                </TouchableOpacity>
              </View>
            ) : (
              <>
                {["login", "register", "reset"].includes(mode) && (
                  <MobileCaptcha
                    apiBaseUrl={apiBaseUrl}
                    theme={theme}
                    onValidate={(_id, tok) => setVerifiedCaptchaToken(tok)}
                  />
                )}
                <TouchableOpacity
                  style={[styles.submitBtn, { backgroundColor: theme.primary, opacity: busy ? 0.65 : 1 }]}
                  onPress={() => void handleSubmit()}
                  disabled={busy}
                  accessibilityRole="button"
                >
                  {busy ? (
                    <ActivityIndicator color="#FFFFFF" />
                  ) : (
                    <Text style={styles.submitText}>
                      {mode === "login"
                        ? "Sign In"
                        : mode === "register"
                          ? "Create Account & Verify"
                          : mode === "reset"
                            ? resetRequested
                              ? "Reset Password"
                              : "Send Reset OTP"
                            : "Verify OTP"}
                    </Text>
                  )}
                </TouchableOpacity>
              </>
            )}
          </ScrollView>
        </View>
      </KeyboardAvoidingView>
    </Modal>
  );
}

const styles = StyleSheet.create({
  backdrop: { flex: 1, justifyContent: "center", alignItems: "center", padding: 12 },
  card: { width: "100%", borderRadius: 16, borderWidth: 1, maxHeight: "92%" },
  scrollContent: { padding: 20, gap: 10 },
  header: { flexDirection: "row", justifyContent: "space-between", alignItems: "center" },
  title: { fontSize: 20, fontWeight: "700" },
  tabs: { flexDirection: "row", borderWidth: 1, borderRadius: 10, padding: 3, gap: 4 },
  tab: { flex: 1, paddingVertical: 8, borderRadius: 8, alignItems: "center" },
  input: { borderWidth: 1, borderRadius: 10, paddingHorizontal: 12, paddingVertical: 10, fontSize: 14 },
  consentRow: { paddingVertical: 4 },
  submitBtn: { borderRadius: 10, paddingVertical: 13, alignItems: "center", marginTop: 6 },
  submitText: { color: "#FFFFFF", fontWeight: "700", fontSize: 14 },
  errorText: { color: "#DC2626", fontSize: 12, fontWeight: "600" },
  infoText: { color: "#0F766E", fontSize: 12, fontWeight: "600" },
  pendingBox: { padding: 12, borderRadius: 10, borderWidth: 1, borderColor: "#F59E0B" },
});
