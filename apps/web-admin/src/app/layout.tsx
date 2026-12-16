import type { Metadata, Viewport } from "next";
import React from "react";
import { ThemeScript } from "@damco/ui/server";
import { QueryProvider } from "@/components/QueryProvider";
import "./globals.css";
import "@damco/ui/theme.css";

export const metadata: Metadata = {
  title: "GBS AI Administration",
  description:
    "GBS AI enterprise growth, marketing automation and platform governance",
  manifest: "/manifest.webmanifest",
  appleWebApp: {
    capable: true,
    statusBarStyle: "default",
    title: "GBS Admin",
  },
};

export const viewport: Viewport = {
  themeColor: "#E32200",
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
