"use client";

import { useEffect } from "react";

export function useUnsavedChangesWarning(
  isDirty: boolean,
  message = "You have unsaved changes. Leave without saving?"
): void {
  useEffect(() => {
    if (!isDirty || typeof window === "undefined") return;
    const handler = (event: BeforeUnloadEvent): string => {
      event.preventDefault();
      event.returnValue = message;
      return message;
    };
    window.addEventListener("beforeunload", handler);
    return () => window.removeEventListener("beforeunload", handler);
  }, [isDirty, message]);
}
