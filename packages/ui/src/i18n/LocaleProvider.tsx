"use client";

import React, { createContext, useContext, useEffect, useMemo, useState } from "react";

export type SupportedLocale =
  | "en"
  | "es"
  | "fr"
  | "de"
  | "pt"
  | "ru"
  | "ar"
  | "hi"
  | "zh-CN";
export type TextDirection = "ltr" | "rtl";

const LOCALE_META: Record<SupportedLocale, { label: string; dir: TextDirection }> = {
  en: { label: "English", dir: "ltr" },
  es: { label: "Español", dir: "ltr" },
  fr: { label: "Français", dir: "ltr" },
  de: { label: "Deutsch", dir: "ltr" },
  pt: { label: "Português", dir: "ltr" },
  ru: { label: "Русский", dir: "ltr" },
  ar: { label: "العربية", dir: "rtl" },
  hi: { label: "हिन्दी", dir: "ltr" },
  "zh-CN": { label: "简体中文", dir: "ltr" },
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
    "textScale.label": "Text size",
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
    "textScale.label": "Tamaño de texto",
  },
  fr: {
    "common.loading": "Chargement...",
    "common.retry": "Réessayer",
    "common.save": "Enregistrer",
    "common.cancel": "Annuler",
    "common.search": "Rechercher",
    "common.signOut": "Se déconnecter",
    "common.backHome": "Retour à l'accueil",
    "status.connected": "Connecté",
    "status.reconnecting": "Reconnexion...",
    "error.generic": "Une erreur est survenue. Veuillez réessayer.",
    "textScale.label": "Taille du texte",
  },
  de: {
    "common.loading": "Wird geladen...",
    "common.retry": "Erneut versuchen",
    "common.save": "Speichern",
    "common.cancel": "Abbrechen",
    "common.search": "Suchen",
    "common.signOut": "Abmelden",
    "common.backHome": "Zurück zur Startseite",
    "status.connected": "Verbunden",
    "status.reconnecting": "Verbindung wird wiederhergestellt...",
    "error.generic": "Etwas ist schiefgelaufen. Bitte versuche es erneut.",
    "textScale.label": "Textgröße",
  },
  pt: {
    "common.loading": "Carregando...",
    "common.retry": "Tentar novamente",
    "common.save": "Salvar",
    "common.cancel": "Cancelar",
    "common.search": "Buscar",
    "common.signOut": "Sair",
    "common.backHome": "Voltar ao início",
    "status.connected": "Conectado",
    "status.reconnecting": "Reconectando...",
    "error.generic": "Algo deu errado. Tente novamente.",
    "textScale.label": "Tamanho do texto",
  },
  ru: {
    "common.loading": "Загрузка...",
    "common.retry": "Повторить",
    "common.save": "Сохранить",
    "common.cancel": "Отмена",
    "common.search": "Поиск",
    "common.signOut": "Выйти",
    "common.backHome": "На главную",
    "status.connected": "Подключено",
    "status.reconnecting": "Переподключение...",
    "error.generic": "Что-то пошло не так. Пожалуйста, попробуйте снова.",
    "textScale.label": "Размер текста",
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
    "textScale.label": "حجم النص",
  },
  hi: {
    "common.loading": "लोड हो रहा है...",
    "common.retry": "पुनः प्रयास करें",
    "common.save": "सहेजें",
    "common.cancel": "रद्द करें",
    "common.search": "खोजें",
    "common.signOut": "साइन आउट",
    "common.backHome": "होम पर वापस जाएं",
    "status.connected": "कनेक्टेड",
    "status.reconnecting": "पुनः कनेक्ट हो रहा है...",
    "error.generic": "कुछ गलत हो गया। कृपया पुनः प्रयास करें।",
    "textScale.label": "टेक्स्ट आकार",
  },
  "zh-CN": {
    "common.loading": "加载中...",
    "common.retry": "重试",
    "common.save": "保存",
    "common.cancel": "取消",
    "common.search": "搜索",
    "common.signOut": "退出登录",
    "common.backHome": "返回首页",
    "status.connected": "已连接",
    "status.reconnecting": "正在重新连接...",
    "error.generic": "出现错误，请重试。",
    "textScale.label": "字体大小",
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
