import React, { useState } from "react";
import {
  ActivityIndicator,
  Pressable,
  Text,
  TextInput,
  View,
  type KeyboardTypeOptions,
} from "react-native";
import type { PaginationMeta } from "@damco/ts-types";
import {
  nativeTokens as tokens,
  useNativeTheme,
} from "../../theme/nativeTheme";

export function NativeButton({
  label,
  onPress,
  disabled = false,
  selected = false,
  busy = false,
  testID,
}: {
  label: string;
  onPress: () => void;
  disabled?: boolean;
  selected?: boolean;
  busy?: boolean;
  testID?: string;
}) {
  const { colors } = useNativeTheme();
  return (
    <Pressable
      accessibilityRole="button"
      accessibilityState={{ disabled: disabled || busy, selected, busy }}
      disabled={disabled || busy}
      onPress={onPress}
      testID={testID}
      style={({ pressed }) => ({
        minHeight: tokens.controlHeight,
        paddingHorizontal: tokens.space.lg,
        paddingVertical: tokens.space.md,
        borderRadius: tokens.radius.control,
        borderWidth: tokens.borderWidth,
        borderColor: colors.border,
        backgroundColor: selected
          ? colors.primary
          : pressed
            ? colors.surfaceSecondary
            : colors.surface,
        opacity: disabled || busy ? tokens.opacityDisabled : 1,
        alignItems: "center",
        justifyContent: "center",
        flexShrink: 1,
      })}
    >
      {busy ? (
        <ActivityIndicator
          color={colors.primary}
          accessibilityLabel="Working"
        />
      ) : (
        <Text
          style={{
            fontSize: tokens.font.body,
            fontWeight: tokens.weight.medium,
            color: selected ? colors.onPrimary : colors.text,
          }}
        >
          {label}
        </Text>
      )}
    </Pressable>
  );
}
export function NativeField({
  label,
  value,
  onChange,
  disabled = false,
  multiline = false,
  keyboardType,
  error,
  maxLength,
}: {
  label: string;
  value: string;
  onChange: (value: string) => void;
  disabled?: boolean;
  multiline?: boolean;
  keyboardType?: KeyboardTypeOptions;
  error?: string;
  maxLength?: number;
}) {
  const { colors } = useNativeTheme();
  return (
    <View style={{ gap: tokens.space.xs, minWidth: 0 }}>
      <Text
        style={{
          color: colors.text,
          fontSize: tokens.font.body,
          fontWeight: tokens.weight.medium,
        }}
      >
        {label}
      </Text>
      <TextInput
        accessibilityLabel={label}
        value={value}
        editable={!disabled}
        onChangeText={onChange}
        multiline={multiline}
        keyboardType={keyboardType}
        maxLength={maxLength}
        autoCapitalize="none"
        style={{
          minHeight: tokens.controlHeight,
          borderWidth: tokens.borderWidth,
          borderColor: error ? colors.error : colors.border,
          borderRadius: tokens.radius.control,
          backgroundColor: colors.surface,
          color: colors.text,
          fontSize: tokens.font.body,
          padding: tokens.space.md,
          textAlignVertical: multiline ? "top" : "center",
        }}
      />
      {error && (
        <Text accessibilityRole="alert" style={{ color: colors.error }}>
          {error}
        </Text>
      )}
    </View>
  );
}
export function NativeChoice({
  label,
  value,
  options,
  onChange,
  disabled = false,
}: {
  label: string;
  value: string;
  options: { value: string; label: string; disabled?: boolean }[];
  onChange: (value: string) => void;
  disabled?: boolean;
}) {
  const [expanded, setExpanded] = useState(false);
  const { colors } = useNativeTheme();
  return (
    <View style={{ gap: tokens.space.sm }}>
      <Pressable
        accessibilityRole="button"
        accessibilityState={{ expanded, disabled }}
        disabled={disabled}
        onPress={() => setExpanded((current) => !current)}
        style={{
          minHeight: tokens.controlHeight,
          padding: tokens.space.md,
          borderColor: colors.border,
          borderWidth: tokens.borderWidth,
          borderRadius: tokens.radius.control,
          backgroundColor: colors.surface,
        }}
      >
        <Text style={{ color: colors.text, fontSize: tokens.font.body }}>
          {label}:{" "}
          {options.find((option) => option.value === value)?.label ??
            "Choose an option"}
        </Text>
      </Pressable>
      {expanded && (
        <View style={{ gap: tokens.space.sm }}>
          {options.map((option) => (
            <NativeButton
              key={option.value}
              label={option.label}
              selected={option.value === value}
              disabled={option.disabled || disabled}
              onPress={() => {
                onChange(option.value);
                setExpanded(false);
              }}
            />
          ))}
        </View>
      )}
    </View>
  );
}
export function NativeMessage({
  message,
  error = false,
}: {
  message: string;
  error?: boolean;
}) {
  const { colors } = useNativeTheme();
  return (
    <Text
      accessibilityRole={error ? "alert" : undefined}
      accessibilityLiveRegion="polite"
      style={{
        color: error ? colors.error : colors.textSecondary,
        fontSize: tokens.font.body,
      }}
    >
      {message}
    </Text>
  );
}
export function NativePager({
  meta,
  onPage,
  onSize,
  busy,
}: {
  meta: PaginationMeta;
  onPage: (page: number) => void;
  onSize: (size: number) => void;
  busy: boolean;
}) {
  const { colors } = useNativeTheme();
  return (
    <View style={{ gap: tokens.space.md }}>
      <Text style={{ color: colors.textSecondary, fontSize: tokens.font.body }}>
        {meta.total_items} results · Page {meta.page} of{" "}
        {Math.max(1, meta.total_pages)}
      </Text>
      <View
        style={{ flexDirection: "row", flexWrap: "wrap", gap: tokens.space.sm }}
      >
        <NativeButton
          label="Previous page"
          disabled={busy || !meta.has_previous}
          onPress={() => onPage(meta.page - 1)}
        />
        <NativeButton
          label="Next page"
          disabled={busy || !meta.has_next}
          onPress={() => onPage(meta.page + 1)}
        />
      </View>
      <NativeChoice
        label="Results per page"
        value={String(meta.page_size)}
        options={[10, 20, 50, 100].map((size) => ({
          value: String(size),
          label: String(size),
        }))}
        onChange={(value) => onSize(Number(value))}
        disabled={busy}
      />
    </View>
  );
}
