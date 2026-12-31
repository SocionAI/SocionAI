import React, { useRef } from "react";
import {
  ActivityIndicator,
  StyleSheet,
  Text,
  TextInput,
  TouchableOpacity,
  View,
} from "react-native";
import type { SocionThemePalette } from "../theme/socionTheme";

export interface MobileOtpInputProps {
  value: string;
  onChange: (value: string) => void;
  length?: number;
  channel: "email" | "mobile";
  maskedDestination?: string | null;
  expiresInSeconds?: number;
  cooldownSeconds?: number;
  remainingAttempts?: number | null;
  disabled?: boolean;
  verifying?: boolean;
  resending?: boolean;
  error?: string | null;
  statusMessage?: string | null;
  onResend?: () => void;
  onComplete?: (code: string) => void;
  theme: SocionThemePalette;
  testIDPrefix?: string;
}

function formatSeconds(sec: number): string {
  const s = Math.max(0, Math.floor(sec));
  return `${Math.floor(s / 60)}:${String(s % 60).padStart(2, "0")}`;
}

/**
 * Reusable 6-digit OTP input shared across all 6 Android & iOS apps.
 * Supports auto-advance, backspace nav, paste, expiry countdown, resend cooldown,
 * remaining attempt feedback, and accessible labels.
 */
export function MobileOtpInput({
  value,
  onChange,
  length = 6,
  channel,
  maskedDestination,
  expiresInSeconds,
  cooldownSeconds = 0,
  remainingAttempts = null,
  disabled = false,
  verifying = false,
  resending = false,
  error = null,
  statusMessage = null,
  onResend,
  onComplete,
  theme,
  testIDPrefix = "mobile-otp",
}: MobileOtpInputProps): React.ReactElement {
  const refs = useRef<Array<{ focus: () => void } | null>>([]);
  const digits = Array.from({ length }, (_, i) => value[i] ?? "");
  const expired = typeof expiresInSeconds === "number" && expiresInSeconds <= 0;

  const updateDigit = (idx: number, raw: string): void => {
    const clean = raw.replace(/\D/g, "");
    if (!clean) {
      const next = digits.slice();
      next[idx] = "";
      onChange(next.join(""));
      return;
    }
    if (clean.length > 1) {
      const merged = (value.slice(0, idx) + clean).slice(0, length);
      onChange(merged);
      const target = Math.min(length - 1, merged.length - 1);
      refs.current[target]?.focus();
      if (merged.length === length) onComplete?.(merged);
      return;
    }
    const next = digits.slice();
    next[idx] = clean[0] ?? "";
    const joined = next.join("");
    onChange(joined);
    if (idx < length - 1) refs.current[idx + 1]?.focus();
    if (joined.length === length && !next.includes("")) onComplete?.(joined);
  };

  return (
    <View
      testID={`${testIDPrefix}-container`}
      style={[
        styles.box,
        { borderColor: theme.border, backgroundColor: theme.surfaceMuted },
      ]}
    >
      <View style={styles.header}>
        <Text style={[styles.label, { color: theme.textPrimary }]}>
          {channel === "email" ? "Email OTP" : "Mobile SMS OTP"}
          {maskedDestination ? ` · ${maskedDestination}` : ""}
        </Text>
        {typeof expiresInSeconds === "number" ? (
          <Text
            testID={`${testIDPrefix}-expiry`}
            style={[styles.timer, { color: expired ? "#B91C1C" : theme.primary }]}
          >
            {expired ? "Expired" : formatSeconds(expiresInSeconds)}
          </Text>
        ) : null}
      </View>

      <View style={styles.row}>
        {digits.map((digit, idx) => (
          <TextInput
            key={idx}
            ref={(el) => {
              refs.current[idx] = el as unknown as { focus: () => void } | null;
            }}
            testID={`${testIDPrefix}-digit-${idx}`}
            accessibilityLabel={`Digit ${idx + 1} of ${length}`}
            editable={!disabled && !verifying}
            keyboardType="number-pad"
            maxLength={length}
            textContentType={idx === 0 ? "oneTimeCode" : "none"}
            value={digit}
            onChangeText={(txt) => updateDigit(idx, txt)}
            onKeyPress={({ nativeEvent }) => {
              if (nativeEvent.key === "Backspace" && !digits[idx] && idx > 0) {
                refs.current[idx - 1]?.focus();
              }
            }}
            style={[
              styles.cell,
              {
                borderColor: theme.border,
                backgroundColor: theme.surface,
                color: theme.textPrimary,
              },
            ]}
          />
        ))}
      </View>

      <View style={styles.footer}>
        <View>
          {verifying ? (
            <ActivityIndicator size="small" color={theme.primary} />
          ) : remainingAttempts !== null ? (
            <Text style={[styles.meta, { color: theme.textSecondary }]}>
              {remainingAttempts} attempt(s) left
            </Text>
          ) : null}
        </View>
        {onResend ? (
          <TouchableOpacity
            testID={`${testIDPrefix}-resend`}
            accessibilityRole="button"
            accessibilityLabel={
              cooldownSeconds > 0
                ? `Resend ${channel} OTP in ${cooldownSeconds} seconds`
                : `Resend ${channel} OTP`
            }
            disabled={disabled || resending || cooldownSeconds > 0}
            onPress={onResend}
          >
            {resending ? (
              <ActivityIndicator size="small" color={theme.primary} />
            ) : (
              <Text
                style={[
                  styles.resend,
                  { color: theme.primary, opacity: cooldownSeconds > 0 ? 0.5 : 1 },
                ]}
              >
                {cooldownSeconds > 0 ? `Resend in ${cooldownSeconds}s` : "Resend code"}
              </Text>
            )}
          </TouchableOpacity>
        ) : null}
      </View>

      {error ? <Text style={styles.error}>{error}</Text> : null}
      {statusMessage ? <Text style={styles.status}>{statusMessage}</Text> : null}
    </View>
  );
}

const styles = StyleSheet.create({
  box: {
    borderWidth: 1,
    borderRadius: 10,
    padding: 12,
    gap: 10,
  },
  header: {
    flexDirection: "row",
    alignItems: "center",
    justifyContent: "space-between",
    gap: 8,
  },
  label: {
    fontSize: 12,
    fontWeight: "700",
  },
  timer: {
    fontSize: 11,
    fontWeight: "700",
  },
  row: {
    flexDirection: "row",
    justifyContent: "space-between",
    gap: 6,
  },
  cell: {
    flex: 1,
    height: 46,
    borderWidth: 1,
    borderRadius: 8,
    textAlign: "center",
    fontSize: 18,
    fontWeight: "700",
  },
  footer: {
    flexDirection: "row",
    alignItems: "center",
    justifyContent: "space-between",
  },
  meta: {
    fontSize: 11,
  },
  resend: {
    fontSize: 12,
    fontWeight: "700",
  },
  error: {
    color: "#B91C1C",
    fontSize: 11,
    fontWeight: "600",
  },
  status: {
    color: "#047857",
    fontSize: 11,
    fontWeight: "700",
  },
});
