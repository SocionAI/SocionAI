import type { Metadata, Viewport } from "next";
import React from "react";
import { ThemeScript } from "@socion/ui/server";
import { QueryProvider } from "@/components/QueryProvider";
import "./globals.css";
import "@socion/ui/theme.css";

export const metadata: Metadata = {
  title: "SocionAI for Partners",
  description:
    "Partner, agency, restaurant, and service-provider portal for multi-client operations, white-label branding, bookings, and payouts.",
};

export const viewport: Viewport = {
  themeColor: "#0F766E",
};

export default function PartnerRootLayout({
  children,
}: Readonly<{ children: React.ReactNode }>): React.ReactElement {
  return (
    <html lang="en" suppressHydrationWarning>
      <head>
        <ThemeScript />
      </head>
      <body className="min-h-screen antialiased">
        <QueryProvider>{children}</QueryProvider>
      </body>
    </html>
  );
}
