import React from "react";
import {
  ActivityIndicator,
  Platform,
  StatusBar,
  StyleSheet,
  Text,
  TextInput,
  TouchableOpacity,
  View,
  type KeyboardTypeOptions,
} from "react-native";
import {
  SOCION_RADII,
  SOCION_SPACING,
  type SocionThemePalette,
} from "../theme/socionTheme";

/**
 * React Native's built-in SafeAreaView is a no-op on Android, so Android 15/16
 * (API 35+) edge-to-edge mode draws headers beneath the status bar and bottom
 * bars beneath gesture/3-button navigation. Apply conservative insets on Android
 * without requiring an extra native dependency.
 */
export function getAndroidSafeAreaStyle(): {
  paddingTop: number;
  paddingBottom: number;
} {
  if (Platform.OS !== "android") {
    return { paddingTop: 0, paddingBottom: 0 };
  }
  return {
    paddingTop: Math.max(StatusBar.currentHeight ?? 28, 24),
    paddingBottom: 16,
  };
}

export interface SocionCardProps {
  theme: SocionThemePalette;
  children: React.ReactNode;
  testID?: string;
  eyebrow?: string;
  title?: string;
  icon?: React.ReactNode;
  actions?: React.ReactNode;
  variant?: "default" | "cream";
  compact?: boolean;
  showPulseMark?: boolean;
  style?: object;
}

/**
 * Canonical cross-platform mobile card mirroring web `PulseCard`:
 * rounded bordered surface with outer top-right teal Pulse square,
 * optional header row (icon, uppercase teal eyebrow, bold title, actions)
 * separated by a crisp horizontal divider, and padded content body.
 */
export function SocionCard({
  theme,
  children,
  testID,
  eyebrow,
  title,
  icon,
  actions,
  variant = "default",
  compact = false,
  showPulseMark = true,
  style,
}: SocionCardProps): React.ReactElement {
  const hasHeader = Boolean(eyebrow || title || icon || actions);
  const bg = variant === "cream" ? theme.primarySoft : theme.surface;

  return (
    <View
      testID={testID}
      style={[
        styles.card,
        {
          backgroundColor: bg,
          borderColor: theme.border,
          padding: hasHeader ? 0 : compact ? 12 : SOCION_SPACING.lg,
        },
        style,
      ]}
    >
      {showPulseMark ? (
        <View
          accessible={false}
          importantForAccessibility="no-hide-descendants"
          style={[
            styles.pulseMark,
            {
              backgroundColor: theme.primary,
              borderColor: theme.canvas,
            },
          ]}
        />
      ) : null}
      {hasHeader ? (
        <View
          style={[
            styles.cardHeader,
            {
              borderBottomColor: theme.border,
              paddingHorizontal: compact ? 12 : SOCION_SPACING.lg,
              paddingVertical: compact ? 10 : 12,
            },
          ]}
        >
          <View style={styles.cardHeaderLeft}>
            {icon ? <View style={styles.cardIconSlot}>{icon}</View> : null}
            <View style={{ flex: 1, minWidth: 0 }}>
              {eyebrow ? (
                <Text
                  numberOfLines={1}
                  style={[styles.cardEyebrow, { color: theme.primary }]}
                >
                  {eyebrow.toUpperCase()}
                </Text>
              ) : null}
              {title ? (
                <Text
                  accessibilityRole="header"
                  style={[
                    styles.cardTitle,
                    {
                      color: theme.textPrimary,
                      fontSize: compact ? 15 : 16,
                    },
                  ]}
                >
                  {title}
                </Text>
              ) : null}
            </View>
          </View>
          {actions ? <View style={styles.cardActions}>{actions}</View> : null}
        </View>
      ) : null}
      {hasHeader ? (
        <View
          style={[
            styles.cardBody,
            { padding: compact ? 12 : SOCION_SPACING.lg },
          ]}
        >
          {children}
        </View>
      ) : (
        children
      )}
    </View>
  );
}

export const MobilePulseCard = SocionCard;

export function SocionSectionHeader({
  theme,
  title,
  subtitle,
  actionLabel,
  onAction,
}: {
  theme: SocionThemePalette;
  title: string;
  subtitle?: string;
  actionLabel?: string;
  onAction?: () => void;
}): React.ReactElement {
  return (
    <View style={styles.rowBetween}>
      <View style={{ flex: 1, paddingRight: 8 }}>
        <Text
          style={[styles.heading, { color: theme.textPrimary }]}
          accessibilityRole="header"
        >
          {title}
        </Text>
        {subtitle ? (
          <Text style={[styles.subtitle, { color: theme.textMuted }]}>
            {subtitle}
          </Text>
        ) : null}
      </View>
      {actionLabel && onAction ? (
        <TouchableOpacity
          onPress={onAction}
          accessibilityRole="button"
          accessibilityLabel={actionLabel}
          style={styles.touchTarget}
        >
          <Text style={[styles.link, { color: theme.primary }]}>
            {actionLabel}
          </Text>
        </TouchableOpacity>
      ) : null}
    </View>
  );
}

export function SocionBadge({
  theme,
  label,
  tone = "neutral",
}: {
  theme: SocionThemePalette;
  label: string;
  tone?: "primary" | "success" | "warning" | "danger" | "neutral";
}): React.ReactElement {
  const bg =
    tone === "primary"
      ? theme.primarySoft
      : tone === "success"
        ? theme.successSoft
        : tone === "warning"
          ? theme.warningSoft
          : tone === "danger"
            ? theme.dangerSoft
            : theme.surfaceMuted;
  const fg =
    tone === "primary"
      ? theme.primary
      : tone === "success"
        ? theme.success
        : tone === "warning"
          ? theme.warning
          : tone === "danger"
            ? theme.danger
            : theme.textSecondary;

  return (
    <View style={[styles.badge, { backgroundColor: bg }]}>
      <Text style={[styles.badgeText, { color: fg }]}>{label}</Text>
    </View>
  );
}

export function SocionButton({
  theme,
  label,
  onPress,
  variant = "primary",
  disabled = false,
  loading = false,
  icon,
  accessibilityLabel,
  testID,
}: {
  theme: SocionThemePalette;
  label: string;
  onPress: () => void;
  variant?: "primary" | "secondary" | "danger" | "outline";
  disabled?: boolean;
  loading?: boolean;
  icon?: React.ReactNode;
  accessibilityLabel?: string;
  testID?: string;
}): React.ReactElement {
  const isOutline = variant === "outline";
  const bg =
    variant === "primary"
      ? theme.primary
      : variant === "secondary"
        ? theme.secondary
        : variant === "danger"
          ? theme.danger
          : "transparent";

  return (
    <TouchableOpacity
      testID={testID}
      accessibilityRole="button"
      accessibilityLabel={accessibilityLabel ?? label}
      accessibilityState={{ disabled: disabled || loading }}
      disabled={disabled || loading}
      onPress={onPress}
      style={[
        styles.button,
        {
          backgroundColor: bg,
          borderColor: isOutline ? theme.border : "transparent",
          borderWidth: isOutline ? 1 : 0,
          opacity: disabled || loading ? 0.55 : 1,
        },
      ]}
    >
      {loading ? (
        <ActivityIndicator
          size="small"
          color={isOutline ? theme.primary : theme.white}
        />
      ) : (
        <>
          {icon}
          <Text
            style={[
              styles.buttonText,
              {
                color: isOutline ? theme.textPrimary : theme.white,
                marginLeft: icon ? 6 : 0,
              },
            ]}
          >
            {label}
          </Text>
        </>
      )}
    </TouchableOpacity>
  );
}

export function SocionInput({
  theme,
  label,
  value,
  onChangeText,
  placeholder,
  secureTextEntry,
  multiline,
  keyboardType,
  accessibilityLabel,
  testID,
}: {
  theme: SocionThemePalette;
  label?: string;
  value: string;
  onChangeText: (text: string) => void;
  placeholder?: string;
  secureTextEntry?: boolean;
  multiline?: boolean;
  keyboardType?: KeyboardTypeOptions;
  accessibilityLabel?: string;
  testID?: string;
}): React.ReactElement {
  return (
    <View style={styles.inputGroup}>
      {label ? (
        <Text style={[styles.inputLabel, { color: theme.textSecondary }]}>
          {label}
        </Text>
      ) : null}
      <TextInput
        testID={testID}
        accessibilityLabel={accessibilityLabel ?? label ?? placeholder}
        style={[
          styles.input,
          multiline && styles.inputMultiline,
          {
            backgroundColor: theme.surfaceMuted,
            borderColor: theme.border,
            color: theme.textPrimary,
          },
        ]}
        value={value}
        onChangeText={onChangeText}
        placeholder={placeholder}
        placeholderTextColor={theme.textMuted}
        secureTextEntry={secureTextEntry}
        multiline={multiline}
        keyboardType={keyboardType}
        autoCapitalize={keyboardType === "email-address" ? "none" : "sentences"}
      />
    </View>
  );
}

export function SocionChipGroup<T extends string>({
  theme,
  options,
  value,
  onChange,
}: {
  theme: SocionThemePalette;
  options: Array<{ value: T; label: string }>;
  value: T;
  onChange: (next: T) => void;
}): React.ReactElement {
  return (
    <View style={styles.chipRow}>
      {options.map((opt) => {
        const active = opt.value === value;
        return (
          <TouchableOpacity
            key={opt.value}
            accessibilityRole="button"
            accessibilityState={{ selected: active }}
            onPress={() => onChange(opt.value)}
            style={[
              styles.chip,
              {
                backgroundColor: active ? theme.primary : theme.surfaceMuted,
                borderColor: active ? theme.primary : theme.border,
              },
            ]}
          >
            <Text
              style={[
                styles.chipText,
                { color: active ? theme.white : theme.textSecondary },
              ]}
            >
              {opt.label}
            </Text>
          </TouchableOpacity>
        );
      })}
    </View>
  );
}

export function SocionStatusBanner({
  theme,
  message,
  tone = "error",
  actionLabel,
  onAction,
}: {
  theme: SocionThemePalette;
  message: string | null | undefined;
  tone?: "error" | "warning" | "success" | "info";
  actionLabel?: string;
  onAction?: () => void;
}): React.ReactElement | null {
  if (!message) return null;
  const bg =
    tone === "error"
      ? theme.dangerSoft
      : tone === "warning"
        ? theme.warningSoft
        : tone === "success"
          ? theme.successSoft
          : theme.primarySoft;
  const fg =
    tone === "error"
      ? theme.danger
      : tone === "warning"
        ? theme.warning
        : tone === "success"
          ? theme.success
          : theme.primary;

  return (
    <View
      accessibilityRole="alert"
      style={[styles.banner, { backgroundColor: bg, borderColor: fg }]}
    >
      <Text style={[styles.bannerText, { color: fg }]}>{message}</Text>
      {actionLabel && onAction ? (
        <TouchableOpacity onPress={onAction} style={{ marginTop: 6 }}>
          <Text style={[styles.link, { color: fg }]}>{actionLabel}</Text>
        </TouchableOpacity>
      ) : null}
    </View>
  );
}

export function SocionEmptyState({
  theme,
  title,
  description,
  actionLabel,
  onAction,
}: {
  theme: SocionThemePalette;
  title: string;
  description: string;
  actionLabel?: string;
  onAction?: () => void;
}): React.ReactElement {
  return (
    <View
      style={[
        styles.emptyState,
        { backgroundColor: theme.surfaceMuted, borderColor: theme.border },
      ]}
    >
      <Text style={[styles.emptyTitle, { color: theme.textPrimary }]}>
        {title}
      </Text>
      <Text style={[styles.emptyDesc, { color: theme.textMuted }]}>
        {description}
      </Text>
      {actionLabel && onAction ? (
        <View style={{ marginTop: 12 }}>
          <SocionButton theme={theme} label={actionLabel} onPress={onAction} />
        </View>
      ) : null}
    </View>
  );
}

export function SocionStatCard({
  theme,
  label,
  value,
  hint,
}: {
  theme: SocionThemePalette;
  label: string;
  value: string;
  hint?: string;
}): React.ReactElement {
  return (
    <View
      style={[
        styles.statCard,
        { backgroundColor: theme.surfaceMuted, borderColor: theme.border },
      ]}
    >
      <Text style={[styles.statLabel, { color: theme.textMuted }]}>
        {label}
      </Text>
      <Text style={[styles.statValue, { color: theme.textPrimary }]}>
        {value}
      </Text>
      {hint ? (
        <Text style={[styles.statHint, { color: theme.textSecondary }]}>
          {hint}
        </Text>
      ) : null}
    </View>
  );
}

const styles = StyleSheet.create({
  card: {
    position: "relative",
    borderWidth: 1,
    borderRadius: SOCION_RADII.lg,
    gap: SOCION_SPACING.sm,
    overflow: "visible",
    shadowColor: "#0F172A",
    shadowOpacity: 0.05,
    shadowRadius: 6,
    shadowOffset: { width: 0, height: 2 },
    elevation: 1,
  },
  pulseMark: {
    position: "absolute",
    top: -4,
    right: -4,
    width: 10,
    height: 10,
    borderRadius: 3,
    borderWidth: 2,
    zIndex: 2,
  },
  cardHeader: {
    flexDirection: "row",
    alignItems: "center",
    justifyContent: "space-between",
    gap: 10,
    borderBottomWidth: 1,
  },
  cardHeaderLeft: {
    flex: 1,
    minWidth: 0,
    flexDirection: "row",
    alignItems: "center",
    gap: 10,
  },
  cardIconSlot: {
    width: 34,
    height: 34,
    alignItems: "center",
    justifyContent: "center",
    flexShrink: 0,
  },
  cardEyebrow: {
    fontSize: 10,
    fontWeight: "800",
    letterSpacing: 0.8,
  },
  cardTitle: {
    fontWeight: "800",
    marginTop: 1,
  },
  cardActions: {
    flexDirection: "row",
    alignItems: "center",
    gap: 6,
  },
  cardBody: {
    gap: SOCION_SPACING.sm,
  },
  rowBetween: {
    flexDirection: "row",
    alignItems: "center",
    justifyContent: "space-between",
  },
  touchTarget: {
    minHeight: 44,
    justifyContent: "center",
    paddingHorizontal: 4,
  },
  heading: {
    fontSize: 16,
    fontWeight: "700",
  },
  subtitle: {
    fontSize: 12,
    marginTop: 2,
  },
  link: {
    fontSize: 12,
    fontWeight: "700",
  },
  badge: {
    alignSelf: "flex-start",
    paddingHorizontal: 8,
    paddingVertical: 4,
    borderRadius: SOCION_RADII.pill,
  },
  badgeText: {
    fontSize: 11,
    fontWeight: "700",
  },
  button: {
    minHeight: 44,
    borderRadius: SOCION_RADII.md,
    paddingHorizontal: 14,
    alignItems: "center",
    justifyContent: "center",
  },
  buttonText: {
    fontSize: 13,
    fontWeight: "700",
  },
  inputGroup: {
    gap: 4,
  },
  inputLabel: {
    fontSize: 12,
    fontWeight: "600",
  },
  input: {
    minHeight: 44,
    borderWidth: 1,
    borderRadius: SOCION_RADII.md,
    paddingHorizontal: 12,
    paddingVertical: 10,
    fontSize: 14,
  },
  inputMultiline: {
    minHeight: 88,
    textAlignVertical: "top",
  },
  chipRow: {
    flexDirection: "row",
    flexWrap: "wrap",
    gap: 8,
  },
  chip: {
    minHeight: 36,
    borderWidth: 1,
    borderRadius: SOCION_RADII.pill,
    paddingHorizontal: 12,
    justifyContent: "center",
  },
  chipText: {
    fontSize: 12,
    fontWeight: "600",
  },
  banner: {
    borderWidth: 1,
    borderRadius: SOCION_RADII.md,
    padding: 12,
  },
  bannerText: {
    fontSize: 12,
    fontWeight: "600",
  },
  emptyState: {
    borderWidth: 1,
    borderRadius: SOCION_RADII.lg,
    padding: 20,
    alignItems: "center",
  },
  emptyTitle: {
    fontSize: 14,
    fontWeight: "700",
  },
  emptyDesc: {
    fontSize: 12,
    textAlign: "center",
    marginTop: 4,
  },
  statCard: {
    flex: 1,
    minWidth: 130,
    borderWidth: 1,
    borderRadius: SOCION_RADII.md,
    padding: 12,
    gap: 2,
  },
  statLabel: {
    fontSize: 11,
    fontWeight: "600",
  },
  statValue: {
    fontSize: 20,
    fontWeight: "800",
  },
  statHint: {
    fontSize: 11,
  },
});
