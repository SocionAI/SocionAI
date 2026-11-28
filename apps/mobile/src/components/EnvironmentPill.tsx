/**
 * EnvironmentPill — React Native component (no @damco/ui dependency).
 * Fetches /api/v1/platform/environment and renders DEV/QA/PROD badge.
 */
import React, { useEffect, useState } from "react";
import { View, Text, StyleSheet } from "react-native";
import { apiGet } from "../services/apiClient";
import { formatEnvTier } from "../services/apiClient";

interface EnvResponse {
  environment: string;
  version: string;
}

type EnvTier = "DEV" | "QA" | "PROD";

const TIER_COLORS: Record<EnvTier, { bg: string; text: string }> = {
  DEV: { bg: "#1a1a1a", text: "#ffffff" },
  QA: { bg: "#b45309", text: "#fef3c7" },
  PROD: { bg: "#991b1b", text: "#fee2e2" },
};

export function EnvironmentPill() {
  const [tier, setTier] = useState<EnvTier | null>(null);

  useEffect(() => {
    apiGet<EnvResponse>("/api/v1/platform/environment")
      .then((data) => setTier(formatEnvTier(data.environment)))
      .catch(() => {
        const envVar = process.env["EXPO_PUBLIC_APP_ENV"];
        setTier(formatEnvTier(envVar));
      });
  }, []);

  if (!tier || tier === "PROD") return null;

  const colors = TIER_COLORS[tier];

  return (
    <View style={[styles.pill, { backgroundColor: colors.bg }]}>
      <Text style={[styles.label, { color: colors.text }]}>{tier}</Text>
    </View>
  );
}

const styles = StyleSheet.create({
  pill: {
    paddingHorizontal: 8,
    paddingVertical: 2,
    borderRadius: 4,
    alignSelf: "flex-start",
  },
  label: {
    fontSize: 11,
    fontWeight: "700",
    letterSpacing: 0.5,
  },
});
