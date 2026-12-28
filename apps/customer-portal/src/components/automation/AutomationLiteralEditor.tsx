"use client";

import React, { useId, useState } from "react";
import { isRecord } from "./automationGraph";
import { automationStyles as styles } from "./automationStyles";

interface Props {
  label: string;
  value: unknown;
  onChange: (value: unknown) => void;
  disabled?: boolean;
  depth?: number;
}
function kindOf(value: unknown): string {
  if (value === null) return "empty";
  if (Array.isArray(value)) return "list";
  if (isRecord(value)) return "group";
  return typeof value === "number"
    ? "number"
    : typeof value === "boolean"
      ? "boolean"
      : "text";
}
function initialValue(kind: string): unknown {
  return kind === "group"
    ? {}
    : kind === "list"
      ? []
      : kind === "number"
        ? 0
        : kind === "boolean"
          ? false
          : kind === "empty"
            ? null
            : "";
}

/** A literal data form: nested records and lists stay editable without a code editor. */
export function AutomationLiteralEditor({
  label,
  value,
  onChange,
  disabled = false,
  depth = 0,
}: Props): React.ReactElement {
  const id = useId();
  const [fieldName, setFieldName] = useState("");
  const [fieldError, setFieldError] = useState("");
  const kind = kindOf(value);
  const complex = kind === "group" || kind === "list";
  return (
    <fieldset
      className="min-w-0 space-y-3 rounded-[var(--socion-radius-control)] border border-[var(--socion-border)] p-3"
      disabled={disabled}
    >
      <legend className="px-1 text-sm font-semibold">{label}</legend>
      <label className="block space-y-1 text-sm" htmlFor={id}>
        <span>Value type</span>
        <select
          id={id}
          aria-label={`${label} value type`}
          className={styles.input}
          value={kind}
          onChange={(event) => onChange(initialValue(event.target.value))}
        >
          <option value="text">Text</option>
          <option value="number">Number</option>
          <option value="boolean">Yes / No</option>
          <option value="empty">Empty value</option>
          <option value="group">Field group</option>
          <option value="list">List</option>
        </select>
      </label>
      {complex && depth >= 6 ? (
        <p className={styles.muted}>
          This value is too deeply nested. Remove it and use a simpler field
          group.
        </p>
      ) : isRecord(value) ? (
        <>
          {Object.entries(value).map(([key, item]) => (
            <div className="min-w-0 space-y-2" key={key}>
              <div className="flex min-w-0 flex-wrap items-center justify-between gap-2">
                <span className="break-all text-sm font-medium">{key}</span>
                <button
                  type="button"
                  className={styles.button}
                  aria-label={`Remove ${label} field ${key}`}
                  onClick={() =>
                    onChange(
                      Object.fromEntries(
                        Object.entries(value).filter(([name]) => name !== key),
                      ),
                    )
                  }
                >
                  Remove field
                </button>
              </div>
              <AutomationLiteralEditor
                label={`${label}: ${key}`}
                value={item}
                onChange={(next) => onChange({ ...value, [key]: next })}
                disabled={disabled}
                depth={depth + 1}
              />
            </div>
          ))}
          <div className="flex flex-wrap items-end gap-2">
            <label className="min-w-0 flex-1 text-sm">
              <span>New field name</span>
              <input
                aria-label={`${label} new field name`}
                className={styles.input}
                value={fieldName}
                onChange={(event) => {
                  setFieldName(event.target.value);
                  setFieldError("");
                }}
              />
            </label>
            <button
              type="button"
              className={styles.button}
              onClick={() => {
                const name = fieldName.trim();
                if (
                  !name ||
                  Object.hasOwn(value, name) ||
                  ["__proto__", "constructor", "prototype"].includes(name)
                ) {
                  setFieldError("Use a unique field name.");
                  return;
                }
                onChange({ ...value, [name]: "" });
                setFieldName("");
              }}
            >
              Add field
            </button>
          </div>
          {fieldError && (
            <p role="alert" className={styles.muted}>
              {fieldError}
            </p>
          )}
        </>
      ) : Array.isArray(value) ? (
        <>
          {value.map((item: unknown, index) => (
            <div key={index} className="min-w-0 space-y-2">
              <AutomationLiteralEditor
                label={`${label} item ${index + 1}`}
                value={item}
                onChange={(next) =>
                  onChange(
                    value.map((entry: unknown, itemIndex) =>
                      itemIndex === index ? next : entry,
                    ),
                  )
                }
                disabled={disabled}
                depth={depth + 1}
              />
              <button
                type="button"
                className={styles.button}
                aria-label={`Remove ${label} item ${index + 1}`}
                onClick={() =>
                  onChange(
                    value.filter(
                      (_: unknown, itemIndex) => itemIndex !== index,
                    ),
                  )
                }
              >
                Remove item
              </button>
            </div>
          ))}
          <button
            type="button"
            className={styles.button}
            onClick={() => onChange([...value, ""])}
          >
            Add list item
          </button>
        </>
      ) : kind === "boolean" ? (
        <label className="block text-sm">
          <span>{label} value</span>
          <select
            aria-label={`${label} value`}
            className={styles.input}
            value={String(value)}
            onChange={(event) => onChange(event.target.value === "true")}
          >
            <option value="true">Yes</option>
            <option value="false">No</option>
          </select>
        </label>
      ) : kind !== "empty" ? (
        <label className="block text-sm">
          <span>{label} value</span>
          <input
            aria-label={`${label} value`}
            className={styles.input}
            type={kind === "number" ? "number" : "text"}
            value={
              typeof value === "number"
                ? Number.isFinite(value)
                  ? value
                  : ""
                : typeof value === "string"
                  ? value
                  : ""
            }
            onChange={(event) =>
              onChange(
                kind === "number"
                  ? event.target.valueAsNumber
                  : event.target.value,
              )
            }
          />
        </label>
      ) : (
        <p className={styles.muted}>No value will be provided.</p>
      )}
    </fieldset>
  );
}
