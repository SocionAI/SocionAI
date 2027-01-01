import React, { useCallback, useEffect, useRef, useState } from "react";
import {
  ActivityIndicator,
  Image,
  Linking,
  StyleSheet,
  Text,
  TextInput,
  TouchableOpacity,
  View,
} from "react-native";
import {
  type MobileCaptchaChallenge,
  fetchMobileCaptchaChallenge,
  verifyMobileCaptchaChallenge,
} from "../authHelpers";
import type { SocionThemePalette } from "../theme/socionTheme";

export interface MobileCaptchaProps {
  apiBaseUrl: string;
  theme: SocionThemePalette;
  onValidate: (challengeId: string, verifiedToken: string, isVerified: boolean) => void;
  testIDPrefix?: string;
}

function formatCountdown(sec: number): string {
  const s = Math.max(0, Math.floor(sec));
  return `${Math.floor(s / 60)}:${String(s % 60).padStart(2, "0")}`;
}

/**
 * Reusable accessible CAPTCHA component shared across all 6 Android & iOS apps.
 * Uses icon-only Listen/Stop and Refresh controls with accessibilityLabel & tooltips,
 * live expiry countdown, server-side previous_token invalidation on refresh, and
 * exact case-preserving audio playback.
 */
export function MobileCaptcha({
  apiBaseUrl,
  theme,
  onValidate,
  testIDPrefix = "mobile-captcha",
}: MobileCaptchaProps): React.ReactElement {
  const [challenge, setChallenge] = useState<MobileCaptchaChallenge | null>(null);
  const [answer, setAnswer] = useState("");
  const [loading, setLoading] = useState(true);
  const [verifying, setVerifying] = useState(false);
  const [verified, setVerified] = useState(false);
  const [playingAudio, setPlayingAudio] = useState(false);
  const [remainingSeconds, setRemainingSeconds] = useState(0);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  const tokenRef = useRef("");
  const audioRef = useRef<{ pause: () => void } | null>(null);

  const stopAudio = useCallback((): void => {
    try {
      audioRef.current?.pause();
    } catch {
      // Ignore cleanup errors
    }
    audioRef.current = null;
    setPlayingAudio(false);
  }, []);

  const loadChallenge = useCallback(async (): Promise<void> => {
    stopAudio();
    const previousToken = tokenRef.current || undefined;
    setLoading(true);
    setVerified(false);
    setErrorMsg(null);
    setAnswer("");
    try {
      const next = await fetchMobileCaptchaChallenge(apiBaseUrl, previousToken);
      tokenRef.current = next.token;
      setChallenge(next);
      setRemainingSeconds(next.expires_in_seconds || 300);
      onValidate(next.challenge_id, "", false);
    } catch {
      tokenRef.current = "";
      setChallenge(null);
      setRemainingSeconds(0);
      setErrorMsg("Unable to load security CAPTCHA. Tap refresh to retry.");
      onValidate("", "", false);
    } finally {
      setLoading(false);
    }
  }, [apiBaseUrl, onValidate, stopAudio]);

  useEffect(() => {
    void loadChallenge();
    return () => stopAudio();
  }, [loadChallenge, stopAudio]);

  useEffect(() => {
    if (verified || loading || !challenge || remainingSeconds <= 0) return;
    const timer = setInterval(() => {
      setRemainingSeconds((prev) => {
        if (prev <= 1) {
          stopAudio();
          setErrorMsg("CAPTCHA expired. Tap refresh for a new challenge.");
          onValidate(challenge.challenge_id, "", false);
          return 0;
        }
        return prev - 1;
      });
    }, 1000);
    return () => clearInterval(timer);
  }, [challenge, loading, onValidate, remainingSeconds, stopAudio, verified]);

  const expired = !loading && !verified && Boolean(challenge) && remainingSeconds <= 0;

  const handlePlayAudio = (): void => {
    if (!challenge?.token || verified || expired) return;
    if (playingAudio) {
      stopAudio();
      return;
    }
    setErrorMsg(null);
    const audioUrl = `${apiBaseUrl.replace(/\/$/, "")}/api/v1/auth/captcha/audio/${encodeURIComponent(challenge.token)}`;
    try {
      if (typeof globalThis.Audio === "function") {
        const player = new globalThis.Audio(audioUrl);
        audioRef.current = player;
        setPlayingAudio(true);
        player.onended = () => setPlayingAudio(false);
        player.onerror = () => {
          stopAudio();
          setErrorMsg("Audio playback unavailable.");
        };
        void player.play();
      } else {
        void Linking.openURL(audioUrl);
      }
    } catch {
      stopAudio();
      setErrorMsg("Audio playback unavailable.");
    }
  };

  const handleVerify = async (): Promise<void> => {
    if (!challenge?.token || expired || !answer.trim()) {
      setErrorMsg(expired ? "CAPTCHA expired. Tap refresh." : "Enter exact characters.");
      return;
    }
    stopAudio();
    setVerifying(true);
    setErrorMsg(null);
    try {
      const res = await verifyMobileCaptchaChallenge(
        apiBaseUrl,
        challenge.token,
        answer.trim(),
      );
      if (res.valid) {
        setVerified(true);
        onValidate(challenge.challenge_id, res.verified_token, true);
      }
    } catch {
      setVerified(false);
      setErrorMsg("Incorrect code (case-sensitive). Loading new challenge.");
      onValidate(challenge.challenge_id, "", false);
      void loadChallenge();
    } finally {
      setVerifying(false);
    }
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
        <View style={styles.titleRow}>
          <Text style={[styles.title, { color: theme.textPrimary }]}>
            SECURITY VERIFICATION
          </Text>
          {!loading && !verified && challenge ? (
            <Text
              testID={`${testIDPrefix}-timer`}
              style={[
                styles.timer,
                { color: expired ? "#B91C1C" : theme.primary },
              ]}
            >
              {expired ? "Expired" : formatCountdown(remainingSeconds)}
            </Text>
          ) : null}
        </View>
        <View style={styles.actions}>
          <TouchableOpacity
            testID={`${testIDPrefix}-audio-btn`}
            accessibilityRole="button"
            accessibilityLabel={playingAudio ? "Stop audio CAPTCHA" : "Listen to audio CAPTCHA"}
            disabled={loading || verified || expired || !challenge}
            onPress={handlePlayAudio}
            style={[
              styles.iconBtn,
              {
                borderColor: theme.border,
                backgroundColor: theme.surface,
                opacity: loading || verified || expired || !challenge ? 0.45 : 1,
              },
            ]}
          >
            <Text style={[styles.iconGlyph, { color: theme.textPrimary }]}>
              {playingAudio ? "■" : "🔊"}
            </Text>
          </TouchableOpacity>
          <TouchableOpacity
            testID={`${testIDPrefix}-refresh-btn`}
            accessibilityRole="button"
            accessibilityLabel="Refresh CAPTCHA"
            disabled={loading}
            onPress={() => void loadChallenge()}
            style={[
              styles.iconBtn,
              {
                borderColor: theme.border,
                backgroundColor: theme.surface,
                opacity: loading ? 0.45 : 1,
              },
            ]}
          >
            {loading ? (
              <ActivityIndicator size="small" color={theme.primary} />
            ) : (
              <Text style={[styles.iconGlyph, { color: theme.textPrimary }]}>↻</Text>
            )}
          </TouchableOpacity>
        </View>
      </View>

      <View
        style={[
          styles.imageFrame,
          { borderColor: theme.border, backgroundColor: "#F0FDFA" },
        ]}
      >
        {loading ? (
          <ActivityIndicator size="small" color={theme.primary} />
        ) : challenge?.token ? (
          <Image
            testID={`${testIDPrefix}-image`}
            accessibilityLabel="Security verification code image"
            source={{
              uri: `${apiBaseUrl.replace(/\/$/, "")}/api/v1/auth/captcha/image/${encodeURIComponent(challenge.token)}`,
            }}
            resizeMode="contain"
            style={styles.captchaImage}
          />
        ) : (
          <Text style={[styles.hint, { color: theme.textMuted }]}>
            Image unavailable
          </Text>
        )}
      </View>

      <Text style={[styles.hint, { color: theme.textSecondary }]}>
        {challenge?.prompt ?? "Enter the exact characters (case-sensitive)"}
      </Text>

      <View style={styles.row}>
        <TextInput
          testID={`${testIDPrefix}-input`}
          accessibilityLabel="CAPTCHA verification code (case-sensitive)"
          editable={!verified && !loading && !expired}
          autoCapitalize="none"
          autoCorrect={false}
          value={answer}
          onChangeText={setAnswer}
          placeholder="Exact characters"
          placeholderTextColor={theme.textMuted}
          style={[
            styles.input,
            {
              flex: 1,
              borderColor: theme.border,
              backgroundColor: theme.surface,
              color: theme.textPrimary,
            },
          ]}
        />
        <TouchableOpacity
          testID={`${testIDPrefix}-verify-btn`}
          accessibilityRole="button"
          accessibilityLabel={verified ? "CAPTCHA verified" : "Verify CAPTCHA"}
          disabled={verifying || verified || loading || expired || !answer.trim()}
          onPress={() => void handleVerify()}
          style={[
            styles.verifyBtn,
            {
              backgroundColor: verified ? "#059669" : theme.primary,
              opacity: verifying || verified || loading || expired || !answer.trim() ? 0.55 : 1,
            },
          ]}
        >
          {verifying ? (
            <ActivityIndicator size="small" color="#FFFFFF" />
          ) : (
            <Text style={styles.verifyText}>{verified ? "✓" : "Verify"}</Text>
          )}
        </TouchableOpacity>
      </View>

      {errorMsg ? <Text style={styles.error}>{errorMsg}</Text> : null}
      {verified ? <Text style={styles.verified}>Verified</Text> : null}
    </View>
  );
}

const styles = StyleSheet.create({
  box: {
    borderWidth: 1,
    borderRadius: 10,
    padding: 10,
    gap: 8,
  },
  header: {
    flexDirection: "row",
    alignItems: "center",
    justifyContent: "space-between",
    gap: 8,
  },
  titleRow: {
    flexDirection: "row",
    alignItems: "center",
    gap: 6,
    flexShrink: 1,
  },
  title: {
    fontSize: 11,
    fontWeight: "700",
    letterSpacing: 0.4,
  },
  timer: {
    fontSize: 11,
    fontWeight: "700",
  },
  actions: {
    flexDirection: "row",
    alignItems: "center",
    gap: 6,
  },
  iconBtn: {
    width: 36,
    height: 36,
    borderWidth: 1,
    borderRadius: 8,
    alignItems: "center",
    justifyContent: "center",
  },
  iconGlyph: {
    fontSize: 15,
    fontWeight: "700",
  },
  imageFrame: {
    height: 68,
    borderWidth: 1,
    borderRadius: 8,
    alignItems: "center",
    justifyContent: "center",
    overflow: "hidden",
  },
  captchaImage: {
    width: "100%",
    height: 64,
  },
  hint: {
    fontSize: 11,
  },
  row: {
    flexDirection: "row",
    alignItems: "center",
    gap: 8,
  },
  input: {
    borderWidth: 1,
    borderRadius: 8,
    paddingHorizontal: 10,
    paddingVertical: 8,
    fontSize: 14,
  },
  verifyBtn: {
    minHeight: 38,
    minWidth: 68,
    borderRadius: 8,
    paddingHorizontal: 12,
    alignItems: "center",
    justifyContent: "center",
  },
  verifyText: {
    color: "#FFFFFF",
    fontSize: 12,
    fontWeight: "700",
  },
  error: {
    color: "#B91C1C",
    fontSize: 11,
    fontWeight: "600",
  },
  verified: {
    color: "#047857",
    fontSize: 11,
    fontWeight: "700",
  },
});
