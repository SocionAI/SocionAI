import React from "react";
import { PartnerMobileApp } from "@socion/mobile-core";

const API_BASE_URL =
  (globalThis as { process?: { env?: Record<string, string | undefined> } }).process?.env
    ?.EXPO_PUBLIC_API_URL ?? "http://localhost:8000";

export default function AppEntryScreen(): React.ReactElement {
  return <PartnerMobileApp apiBaseUrl={API_BASE_URL} platform="android" />;
}
