"use client";

import React from "react";
import { BrandProvider } from "./BrandContext";
import { PwaRegistrar } from "./PwaRegistrar";
import { ToastProvider } from "./ToastProvider";
import { LocaleProvider } from "../i18n/LocaleProvider";

/**
 * Shared portal runtime providers (`PwaRegistrar`, `LocaleProvider`, `BrandProvider`,
 * `ToastProvider`). Portals wrap this inside their TanStack Query provider so `@socion/ui`
 * stays free of a `@tanstack/react-query` dependency.
 */
export function SocionCoreProviders({
  children,
}: {
  children: React.ReactNode;
}): React.ReactElement {
  return (
    <>
      <PwaRegistrar />
      <LocaleProvider>
        <BrandProvider>
          <ToastProvider>{children}</ToastProvider>
        </BrandProvider>
      </LocaleProvider>
    </>
  );
}
