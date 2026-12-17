/**
 * Login screen — email/password → POST /api/v1/auth/login → stores session.
 */
import React, { useState } from "react";
import {
  View,
  Text,
  TextInput,
  TouchableOpacity,
  StyleSheet,
  Alert,
  ActivityIndicator,
  ScrollView,
} from "react-native";
import { apiPost, MobileApiError } from "../../src/services/apiClient";
import { useMobileSessionStore } from "../../src/store/session";
import type { AuthSessionData } from "@damco/ts-types";
import {
  NativeButton,
  NativeMessage,
} from "../../src/components/automation/NativeAutomationControls";
import {
  nativeTokens as tokens,
  useNativeTheme,
  type NativeThemeColors,
} from "../../src/theme/nativeTheme";

export default function LoginScreen() {
  const { colors } = useNativeTheme();
  const styles = loginStyles(colors);
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [loading, setLoading] = useState(false);
  const setSession = useMobileSessionStore((s) => s.setSession);
  const restoreError = useMobileSessionStore((s) => s.restoreError);
  const rehydrate = useMobileSessionStore((s) => s.rehydrate);

  async function handleLogin() {
    if (!email || !password) {
      Alert.alert("Validation", "Email and password are required.");
      return;
    }
    setLoading(true);
    try {
      const data = await apiPost<AuthSessionData>("/api/v1/auth/login", {
        email,
        password,
      });
      await setSession(
        data.access_token,
        data.refresh_token,
        data.user,
        data.organizations,
        data.default_organization_id,
      );
    } catch (err) {
      const message =
        err instanceof MobileApiError && err.statusCode === 401
          ? "We couldn't sign you in. Check your email and password, then try again."
          : "Sign-in is unavailable right now. Please try again.";
      Alert.alert("Login Error", message);
    } finally {
      setLoading(false);
    }
  }

  return (
    <ScrollView contentContainerStyle={styles.container}>
      <Text style={styles.title}>GBS AI</Text>
      <Text style={styles.subtitle}>Business Growth & Marketing Platform</Text>
      <View style={styles.form}>
        {restoreError && (
          <>
            <NativeMessage message={restoreError} error />
            <NativeButton
              label="Retry saved session"
              onPress={() => void rehydrate()}
            />
          </>
        )}
        <Text style={styles.label}>Email</Text>
        <TextInput
          accessibilityLabel="Email"
          style={styles.input}
          value={email}
          onChangeText={setEmail}
          autoCapitalize="none"
          keyboardType="email-address"
          autoComplete="email"
          placeholder="you@company.com"
          placeholderTextColor={colors.textSecondary}
        />
        <Text style={styles.label}>Password</Text>
        <TextInput
          accessibilityLabel="Password"
          style={styles.input}
          value={password}
          onChangeText={setPassword}
          secureTextEntry
          autoComplete="current-password"
          placeholder="••••••••"
          placeholderTextColor={colors.textSecondary}
        />
        <TouchableOpacity
          accessibilityRole="button"
          accessibilityLabel="Sign In"
          style={[styles.button, loading && styles.buttonDisabled]}
          onPress={handleLogin}
          disabled={loading}
          testID="login-button"
        >
          {loading ? (
            <ActivityIndicator color={colors.onPrimary} />
          ) : (
            <Text style={styles.buttonText}>Sign In</Text>
          )}
        </TouchableOpacity>
      </View>
    </ScrollView>
  );
}

function loginStyles(colors: NativeThemeColors) {
  return StyleSheet.create({
    container: {
      flexGrow: 1,
      justifyContent: "center",
      padding: tokens.space.xl,
      backgroundColor: colors.background,
    },
    title: {
      fontSize: tokens.font.title,
      fontWeight: tokens.weight.strong,
      color: colors.text,
      textAlign: "center",
      marginBottom: tokens.space.xs,
    },
    subtitle: {
      fontSize: tokens.font.body,
      color: colors.textSecondary,
      textAlign: "center",
      marginBottom: tokens.space.xxl,
    },
    form: { gap: tokens.space.md },
    label: {
      fontSize: tokens.font.body,
      fontWeight: tokens.weight.medium,
      color: colors.text,
    },
    input: {
      minHeight: tokens.controlHeight,
      backgroundColor: colors.surface,
      color: colors.text,
      borderWidth: tokens.borderWidth,
      borderColor: colors.border,
      borderRadius: tokens.radius.control,
      padding: tokens.space.md,
      fontSize: tokens.font.body,
    },
    button: {
      minHeight: tokens.controlHeight,
      backgroundColor: colors.primary,
      borderRadius: tokens.radius.control,
      padding: tokens.space.lg,
      alignItems: "center",
      marginTop: tokens.space.sm,
    },
    buttonDisabled: { opacity: tokens.opacityDisabled },
    buttonText: {
      color: colors.onPrimary,
      fontWeight: tokens.weight.strong,
      fontSize: tokens.font.body,
    },
  });
}
