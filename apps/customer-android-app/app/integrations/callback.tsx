import { CustomerMobileShell } from "@socion/mobile-core";
import React from "react";

const API_BASE_URL =
  (globalThis as { process?: { env?: Record<string, string | undefined> } }).process?.env
    ?.EXPO_PUBLIC_API_URL ?? "http://localhost:8000";

export default function OAuthCallbackDeepLinkScreen(): React.ReactElement {
  return <CustomerMobileShell apiBaseUrl={API_BASE_URL} platform="android" initialTab="growth" />;
}
