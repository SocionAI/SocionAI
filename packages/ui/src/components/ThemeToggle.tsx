"use client";

import React, { useId, useSyncExternalStore } from "react";
import {
  getThemeSnapshot,
  setThemePreference,
  subscribeToTheme,
  type ThemePreference,
} from "../theme";

export interface ThemeToggleProps {
  theme?: ThemePreference;
  onToggle?: () => void;
  onThemeChange?: (theme: ThemePreference) => void;
  className?: string;
}

const serverSnapshot = (): string => "system:light";

export function ThemeToggle({
  theme: themeProp,
  onToggle,
  onThemeChange,
  className = "",
}: ThemeToggleProps) {
  const id = useId();
  const snapshot = useSyncExternalStore(
    subscribeToTheme,
    getThemeSnapshot,
    serverSnapshot,
  );
  const [savedPreference, resolved] = snapshot.split(":");
  const preference = themeProp ?? (savedPreference as ThemePreference);
  const isDark =
    preference === "dark" || (preference === "system" && resolved === "dark");
  const changeTheme = (next: ThemePreference): void => {
    if (onThemeChange) onThemeChange(next);
    else if (themeProp === undefined) setThemePreference(next);
  };
  return (
    <div className={`gbs-theme-control ${className}`}>
      <button
        type="button"
        onClick={onToggle ?? (() => changeTheme(isDark ? "light" : "dark"))}
        data-testid="theme-toggle"
        aria-label={
          isDark
            ? "Dark Mode. Switch to Light Mode"
            : "Light Mode. Switch to Dark Mode"
        }
        className="gbs-theme-toggle"
      >
        <span aria-hidden="true" className="gbs-theme-indicator" />
        <span>{isDark ? "Dark Mode" : "Light Mode"}</span>
      </button>
      {themeProp === undefined || onThemeChange ? (
        <>
          <label htmlFor={id} className="sr-only">
            Theme preference
          </label>
          <select
            id={id}
            value={preference}
            className="gbs-theme-select"
            onChange={(event) =>
              changeTheme(event.target.value as ThemePreference)
            }
          >
            <option value="light">Light</option>
            <option value="dark">Dark</option>
            <option value="system">System</option>
          </select>
        </>
      ) : null}
    </div>
  );
}
