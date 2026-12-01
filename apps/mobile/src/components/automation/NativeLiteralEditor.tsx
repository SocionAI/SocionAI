import React, { useState } from "react";
import { Text, View } from "react-native";
import {
  nativeTokens as tokens,
  useNativeTheme,
} from "../../theme/nativeTheme";
import { isRecord } from "./automationModel";
import {
  NativeButton,
  NativeChoice,
  NativeField,
  NativeMessage,
} from "./NativeAutomationControls";

function valueKind(value: unknown): string {
  return value === null
    ? "empty"
    : Array.isArray(value)
      ? "list"
      : isRecord(value)
        ? "group"
        : typeof value === "number"
          ? "number"
          : typeof value === "boolean"
            ? "boolean"
            : "text";
}
function blankValue(kind: string): unknown {
  return kind === "empty"
    ? null
    : kind === "list"
      ? []
      : kind === "group"
        ? {}
        : kind === "number"
          ? 0
          : kind === "boolean"
            ? false
            : "";
}
export function NativeLiteralEditor({
  label,
  value,
  onChange,
  disabled = false,
  rootObject = false,
  allowedFields,
  depth = 0,
}: {
  label: string;
  value: unknown;
  onChange: (value: unknown) => void;
  disabled?: boolean;
  rootObject?: boolean;
  allowedFields?: string[];
  depth?: number;
}) {
  const { colors } = useNativeTheme();
  const [newField, setNewField] = useState("");
  const [error, setError] = useState("");
  const kind = valueKind(value);
  return (
    <View
      style={{
        gap: tokens.space.md,
        padding: tokens.space.md,
        borderWidth: tokens.borderWidth,
        borderColor: colors.border,
        borderRadius: tokens.radius.control,
      }}
    >
      <Text
        style={{
          color: colors.text,
          fontWeight: tokens.weight.medium,
          fontSize: tokens.font.body,
        }}
      >
        {label}
      </Text>
      {!rootObject && (
        <NativeChoice
          label={`${label} value type`}
          value={kind}
          disabled={disabled}
          options={[
            { value: "text", label: "Text" },
            { value: "number", label: "Number" },
            { value: "boolean", label: "Yes / No" },
            { value: "empty", label: "Empty" },
            { value: "list", label: "List" },
            { value: "group", label: "Field group" },
          ]}
          onChange={(next) => onChange(blankValue(next))}
        />
      )}
      {depth >= 6 && (isRecord(value) || Array.isArray(value)) ? (
        <NativeMessage message="This value is too deeply nested. Remove it and use a simpler field group." />
      ) : isRecord(value) ? (
        <>
          {Object.entries(value).map(([key, item]) => (
            <View key={key} style={{ gap: tokens.space.sm }}>
              <NativeLiteralEditor
                label={`${label}: ${key}`}
                value={item}
                disabled={disabled}
                onChange={(next) => onChange({ ...value, [key]: next })}
                depth={depth + 1}
              />
              <NativeButton
                label={`Remove ${key}`}
                disabled={disabled}
                onPress={() =>
                  onChange(
                    Object.fromEntries(
                      Object.entries(value).filter(([name]) => name !== key),
                    ),
                  )
                }
              />
            </View>
          ))}
          {allowedFields ? (
            <NativeChoice
              label={`${label} new field`}
              value={newField}
              disabled={disabled}
              options={allowedFields
                .filter((field) => !Object.hasOwn(value, field))
                .map((field) => ({
                  value: field,
                  label: field.replaceAll("_", " "),
                }))}
              onChange={(next) => {
                setNewField(next);
                setError("");
              }}
            />
          ) : (
            <NativeField
              label={`${label} new field name`}
              value={newField}
              disabled={disabled}
              onChange={(next) => {
                setNewField(next);
                setError("");
              }}
            />
          )}
          <NativeButton
            label={`Add ${label} field`}
            disabled={disabled}
            onPress={() => {
              const key = newField.trim();
              if (
                !key ||
                Object.hasOwn(value, key) ||
                ["__proto__", "constructor", "prototype"].includes(key) ||
                (allowedFields && !allowedFields.includes(key))
              ) {
                setError("Choose a unique, supported field name.");
                return;
              }
              onChange({ ...value, [key]: "" });
              setNewField("");
            }}
          />
        </>
      ) : Array.isArray(value) ? (
        <>
          {value.map((item: unknown, index) => (
            <View key={index} style={{ gap: tokens.space.sm }}>
              <NativeLiteralEditor
                label={`${label} item ${index + 1}`}
                value={item}
                disabled={disabled}
                depth={depth + 1}
                onChange={(next) =>
                  onChange(
                    value.map((entry: unknown, itemIndex) =>
                      index === itemIndex ? next : entry,
                    ),
                  )
                }
              />
              <NativeButton
                label={`Remove item ${index + 1}`}
                disabled={disabled}
                onPress={() =>
                  onChange(
                    value.filter(
                      (_: unknown, itemIndex) => index !== itemIndex,
                    ),
                  )
                }
              />
            </View>
          ))}
          <NativeButton
            label={`Add ${label} item`}
            disabled={disabled}
            onPress={() => onChange([...value, ""])}
          />
        </>
      ) : kind === "boolean" ? (
        <NativeChoice
          label={`${label} value`}
          value={String(value)}
          options={[
            { value: "true", label: "Yes" },
            { value: "false", label: "No" },
          ]}
          disabled={disabled}
          onChange={(next) => onChange(next === "true")}
        />
      ) : kind === "empty" ? (
        <NativeMessage message="No value will be supplied." />
      ) : (
        <NativeField
          label={`${label} value`}
          value={
            typeof value === "number"
              ? Number.isFinite(value)
                ? String(value)
                : ""
              : typeof value === "string"
                ? value
                : ""
          }
          keyboardType={
            kind === "number" ? "numbers-and-punctuation" : "default"
          }
          disabled={disabled}
          onChange={(next) =>
            onChange(
              kind === "number"
                ? next.trim()
                  ? Number(next)
                  : Number.NaN
                : next,
            )
          }
        />
      )}
      {error && <NativeMessage message={error} error />}
    </View>
  );
}
