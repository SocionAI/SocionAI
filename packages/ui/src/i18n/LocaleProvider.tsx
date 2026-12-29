"use client";

import React, { createContext, useContext, useEffect, useMemo, useState } from "react";

export type SupportedLocale = "en" | "es" | "ar";
export type TextDirection = "ltr" | "rtl";

const LOCALE_META: Record<SupportedLocale, { label: string; dir: TextDirection }> = {
  en: { label: "English", dir: "ltr" },
  es: { label: "Español", dir: "ltr" },
  ar: { label: "العربية", dir: "rtl" },
};

const BASE_MESSAGES: Record<SupportedLocale, Record<string, string>> = {
  en: {
    "common.loading": "Loading...",
    "common.retry": "Retry",
    "common.save": "Save",
    "common.cancel": "Cancel",
    "common.search": "Search",
    "common.signOut": "Sign out",
    "common.backHome": "Back to Home",
    "status.connected": "Connected",
    "status.reconnecting": "Reconnecting...",
    "error.generic": "Something went wrong. Please try again.",
  },
  es: {
    "common.loading": "Cargando...",
    "common.retry": "Reintentar",
    "common.save": "Guardar",
    "common.cancel": "Cancelar",
    "common.search": "Buscar",
    "common.signOut": "Cerrar sesión",
    "common.backHome": "Volver al inicio",
    "status.connected": "Conectado",
    "status.reconnecting": "Reconectando...",
    "error.generic": "Algo salió mal. Por favor, inténtalo de nuevo.",
  },
  ar: {
    "common.loading": "جارٍ التحميل...",
    "common.retry": "إعادة المحاولة",
    "common.save": "حفظ",
    "common.cancel": "إلغاء",
    "common.search": "بحث",
    "common.signOut": "تسجيل الخروج",
    "common.backHome": "العودة إلى الرئيسية",
    "status.connected": "متصل",
    "status.reconnecting": "جارٍ إعادة الاتصال...",
    "error.generic": "حدث خطأ ما. يرجى المحاولة مرة أخرى.",
  },
};

export interface LocaleContextValue {
  locale: SupportedLocale;
  dir: TextDirection;
  setLocale: (next: SupportedLocale) => void;
  t: (key: string, fallback?: string) => string;
  availableLocales: Array<{ code: SupportedLocale; label: string; dir: TextDirection }>;
}

const DEFAULT_VALUE: LocaleContextValue = {
  locale: "en",
  dir: "ltr",
  setLocale: () => undefined,
  t: (key, fallback) => BASE_MESSAGES.en[key] ?? fallback ?? key,
  availableLocales: (Object.keys(LOCALE_META) as SupportedLocale[]).map((code) => ({
    code,
    ...LOCALE_META[code],
  })),
};

const LocaleContext = createContext<LocaleContextValue>(DEFAULT_VALUE);
const STORAGE_KEY = "socionai_locale";

export function LocaleProvider({
  children,
  defaultLocale = "en",
  syncDocument = true,
}: {
  children: React.ReactNode;
  defaultLocale?: SupportedLocale;
  syncDocument?: boolean;
}): React.ReactElement {
  const [locale, setLocaleState] = useState<SupportedLocale>(defaultLocale);

  useEffect(() => {
    try {
      const stored = window.localStorage.getItem(STORAGE_KEY) as SupportedLocale | null;
      if (stored && stored in LOCALE_META) {
        setLocaleState(stored);
      }
    } catch {
      // Ignore storage access errors in restricted browsing modes.
    }
  }, []);

  const dir = LOCALE_META[locale].dir;

  useEffect(() => {
    if (!syncDocument || typeof document === "undefined") return;
    document.documentElement.lang = locale;
    document.documentElement.dir = dir;
  }, [locale, dir, syncDocument]);

  const value = useMemo<LocaleContextValue>(() => {
    const availableLocales = (Object.keys(LOCALE_META) as SupportedLocale[]).map((code) => ({
      code,
      ...LOCALE_META[code],
    }));
    return {
      locale,
      dir,
      availableLocales,
      setLocale: (next) => {
        if (!(next in LOCALE_META)) return;
        setLocaleState(next);
        try {
          window.localStorage.setItem(STORAGE_KEY, next);
        } catch {
          // Ignore storage write errors.
        }
      },
      t: (key, fallback) =>
        BASE_MESSAGES[locale][key] ?? BASE_MESSAGES.en[key] ?? fallback ?? key,
    };
  }, [locale, dir]);

  return <LocaleContext.Provider value={value}>{children}</LocaleContext.Provider>;
}

export function useI18n(): LocaleContextValue {
  return useContext(LocaleContext);
}
