"use client";

import { BrandProvider, LocaleProvider, PwaRegistrar, ToastProvider } from "@socion/ui";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import React, { useState } from "react";

export function QueryProvider({ children }: { children: React.ReactNode }): React.ReactElement {
  const [queryClient] = useState(
    () =>
      new QueryClient({
        defaultOptions: {
          queries: {
            retry: 1,
            refetchOnWindowFocus: false,
            staleTime: 30_000,
            gcTime: 300_000,
          },
        },
      })
  );

  return (
    <QueryClientProvider client={queryClient}>
      <PwaRegistrar />
      <LocaleProvider>
        <BrandProvider>
          <ToastProvider>{children}</ToastProvider>
        </BrandProvider>
      </LocaleProvider>
    </QueryClientProvider>
  );
}
