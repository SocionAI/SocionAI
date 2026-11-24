import type { Metadata } from "next";
import React from "react";
import { QueryProvider } from "@/components/QueryProvider";
import "./globals.css";

export const metadata: Metadata = {
  title: "DAMCO Business Growth & Agency Portal",
  description:
    "Enterprise AI Business Growth & Marketing Automation — Multi-Tenant Business, Agency & Billing Portal",
};

export default function RootLayout({
  children,
}: Readonly<{ children: React.ReactNode }>): React.ReactElement {
  return (
    <html lang="en" suppressHydrationWarning>
      <body className="min-h-screen antialiased">
        <QueryProvider>{children}</QueryProvider>
      </body>
    </html>
  );
}
