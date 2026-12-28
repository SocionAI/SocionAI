import React from "react";
import { CustomerMobileApp } from "@socion/mobile-core";

const API_BASE_URL =
  (globalThis as { process?: { env?: Record<string, string | undefined> } }).process?.env
    ?.EXPO_PUBLIC_API_URL ?? "http://localhost:8000";

export default function AppEntryScreen(): React.ReactElement {
  return <CustomerMobileApp apiBaseUrl={API_BASE_URL} platform="android" customerWebOrigin={process.env.EXPO_PUBLIC_CUSTOMER_WEB_URL} />;
}
