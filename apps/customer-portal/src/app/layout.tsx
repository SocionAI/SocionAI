import type { Metadata, Viewport } from "next";
import React from "react";
import { ThemeScript } from "@socion/ui/server";
import { QueryProvider } from "@/components/QueryProvider";
import "./globals.css";
import "@socion/ui/theme.css";

export const metadata: Metadata = {
  title: "SocionAI — Workspace",
  description:
    "SocionAI customer marketing, social publishing, CRM, analytics, and billing workspace",
  manifest: "/manifest.webmanifest",
  appleWebApp: {
    capable: true,
    statusBarStyle: "default",
    title: "SocionAI",
  },
};

export const viewport: Viewport = {
  width: "device-width",
  initialScale: 1,
  themeColor: "#0F766E",
};

export default function RootLayout({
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
