export type ThemePreference = "light" | "dark" | "system";
export type ResolvedTheme = Exclude<ThemePreference, "system">;

const THEME_STORAGE_KEY = "socion-ai-theme-v1";
const THEME_COOKIE = "socion-ai-theme";
const THEME_EVENT = "socion-ai-theme-change";

function isThemePreference(
  value: string | null | undefined,
): value is ThemePreference {
  return value === "light" || value === "dark" || value === "system";
}

export function getThemePreference(): ThemePreference {
  if (typeof document === "undefined") return "system";
  const sessionPreference =
    document.documentElement.dataset.themeSessionPreference;
  if (isThemePreference(sessionPreference)) return sessionPreference;
  try {
    const cookie = document.cookie
      .split("; ")
      .find((item) => item.startsWith(`${THEME_COOKIE}=`));
    const preference = cookie?.split("=")[1];
    if (isThemePreference(preference)) return preference;
    const stored = window.localStorage.getItem(THEME_STORAGE_KEY);
    if (isThemePreference(stored)) return stored;
  } catch {
    // A blocked browser storage policy must not prevent theme selection.
  }
  const current = document.documentElement.dataset.themePreference;
  return isThemePreference(current) ? current : "system";
}

export function resolveTheme(preference: ThemePreference): ResolvedTheme {
  return preference === "system"
    ? typeof window !== "undefined" &&
      window.matchMedia?.("(prefers-color-scheme: dark)").matches
      ? "dark"
      : "light"
    : preference;
}

export function applyTheme(preference: ThemePreference): void {
  const theme = resolveTheme(preference);
  const root = document.documentElement;
  root.classList.toggle("dark", theme === "dark");
  root.dataset.theme = theme;
  root.dataset.themePreference = preference;
  root.style.colorScheme = theme;
}

export function setThemePreference(preference: ThemePreference): void {
  applyTheme(preference);
  let sharedPreferenceSaved = false;
  try {
    window.localStorage.setItem(THEME_STORAGE_KEY, preference);
  } catch {
    // The selected theme still applies when persistent storage is unavailable.
  }
  try {
    const secure = window.location.protocol === "https:" ? "; Secure" : "";
    document.cookie = `${THEME_COOKIE}=${preference}; Path=/; Max-Age=31536000; SameSite=Lax${secure}`;
    sharedPreferenceSaved = document.cookie
      .split("; ")
      .some((item) => item === `${THEME_COOKIE}=${preference}`);
  } catch {
    // Cookies may also be blocked by browser privacy settings.
  }
  // Browsers may silently reject cookies while exposing an older saved value.
  // Preserve the explicit selection for this document until sharing works again.
  if (sharedPreferenceSaved)
    delete document.documentElement.dataset.themeSessionPreference;
  else document.documentElement.dataset.themeSessionPreference = preference;
  window.dispatchEvent(new Event(THEME_EVENT));
}

export function getThemeSnapshot(): string {
  const preference = getThemePreference();
  return `${preference}:${resolveTheme(preference)}`;
}

export function subscribeToTheme(onChange: () => void): () => void {
  const sync = (): void => {
    applyTheme(getThemePreference());
    onChange();
  };
  const media = window.matchMedia?.("(prefers-color-scheme: dark)");
  const cookieStore = (window as Window & { cookieStore?: EventTarget }).cookieStore;
  const observer = new MutationObserver(onChange);
  observer.observe(document.documentElement, {
    attributes: true,
    attributeFilter: ["data-theme", "data-theme-preference"],
  });
  window.addEventListener(THEME_EVENT, sync);
  window.addEventListener("storage", sync);
  window.addEventListener("focus", sync);
  document.addEventListener("visibilitychange", sync);
  cookieStore?.addEventListener("change", sync);
  media?.addEventListener("change", sync);
  sync();
  return () => {
    observer.disconnect();
    window.removeEventListener(THEME_EVENT, sync);
    window.removeEventListener("storage", sync);
    window.removeEventListener("focus", sync);
    document.removeEventListener("visibilitychange", sync);
    cookieStore?.removeEventListener("change", sync);
    media?.removeEventListener("change", sync);
  };
}

// Runs in the document head before application content can paint.
// Keep this self-contained: no credentials or user-provided script content.
export const THEME_INITIALIZATION_SCRIPT = `(() => {
  const root = document.documentElement;
  let preference = 'system';
  try {
    const cookie = document.cookie.split('; ').find(value => value.startsWith('socion-ai-theme='));
    const cookieValue = cookie ? cookie.split('=')[1] : null;
    const validCookie = cookieValue === 'light' || cookieValue === 'dark' || cookieValue === 'system';
    const value = validCookie ? cookieValue : localStorage.getItem('socion-ai-theme-v1');
    if (value === 'light' || value === 'dark' || value === 'system') preference = value;
  } catch {}
  const dark = preference === 'dark' || (preference === 'system' && window.matchMedia && window.matchMedia('(prefers-color-scheme: dark)').matches);
  root.classList.toggle('dark', !!dark);
  root.dataset.theme = dark ? 'dark' : 'light';
  root.dataset.themePreference = preference;
  root.style.colorScheme = dark ? 'dark' : 'light';
})();`;
