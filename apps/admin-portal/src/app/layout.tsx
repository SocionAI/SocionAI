import type { Metadata, Viewport } from "next";
import React from "react";
import { ThemeScript } from "@socion/ui/server";
import { QueryProvider } from "@/components/QueryProvider";
import "./globals.css";
import "@socion/ui/theme.css";

export const metadata: Metadata = {
  title: "SocionAI Administration",
  description:
    "SocionAI enterprise growth, marketing automation and platform governance",
  manifest: "/manifest.webmanifest",
  appleWebApp: {
    capable: true,
    statusBarStyle: "default",
    title: "SocionAI Admin",
  },
};

export const viewport: Viewport = {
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
