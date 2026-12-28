import type { Metadata } from "next";
import React from "react";
import { OAuthReturnPanel } from "@/components/OAuthReturnPanel";

export const metadata: Metadata = {
  title: "Connect account | SocionAI", referrer: "no-referrer", robots: { index: false, follow: false },
};

export default function IntegrationCallbackPage(): React.ReactElement {
  return <OAuthReturnPanel />;
}
