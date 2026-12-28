import type { MobilePersona } from "./apiClient";
import type { MobileAuthSession } from "./authHelpers";

export interface MobileKeyValueStorage {
  getItemAsync(key: string): Promise<string | null>;
  setItemAsync(key: string, value: string): Promise<void>;
  deleteItemAsync(key: string): Promise<void>;
}

const memoryFallbackStore = new Map<string, string>();
let customStorage: MobileKeyValueStorage | null = null;

export function setMobileSecureStorageAdapter(
  adapter: MobileKeyValueStorage | null,
): void {
  customStorage = adapter;
}

function resolveStorage(): MobileKeyValueStorage {
  if (customStorage) {
    return customStorage;
  }
  try {
    // Dynamic require avoids bundling failure in Node/Vitest while using expo-secure-store in Expo runtime.
    // eslint-disable-next-line @typescript-eslint/no-require-imports
    const secureStore = require("expo-secure-store") as Partial<MobileKeyValueStorage>;
    if (
      typeof secureStore?.getItemAsync === "function" &&
      typeof secureStore?.setItemAsync === "function" &&
      typeof secureStore?.deleteItemAsync === "function"
    ) {
      return secureStore as MobileKeyValueStorage;
    }
  } catch {
    // Fallback to in-memory store when running outside Expo native runtime.
  }
  return {
    getItemAsync: async (key) => memoryFallbackStore.get(key) ?? null,
    setItemAsync: async (key, value) => {
      memoryFallbackStore.set(key, value);
    },
    deleteItemAsync: async (key) => {
      memoryFallbackStore.delete(key);
    },
  };
}

export function getMobileStorageAdapter(): MobileKeyValueStorage {
  return resolveStorage();
}

function sessionStorageKey(persona: MobilePersona, environment?: string): string {
  const scope = environment
    ? `.${Array.from(environment.replace(/\/$/, "")).map((char) => char.charCodeAt(0).toString(16).padStart(4, "0")).join("")}`
    : "";
  return `socionai.mobile.session.${persona}${scope}`;
}

export async function getStoredMobileSession(
  persona: MobilePersona,
  environment?: string,
): Promise<MobileAuthSession | null> {
  try {
    const raw = await resolveStorage().getItemAsync(sessionStorageKey(persona, environment));
    if (!raw) return null;
    const parsed = JSON.parse(raw) as Partial<MobileAuthSession>;
    if (!parsed.access_token || !parsed.refresh_token || !parsed.user?.id) {
      return null;
    }
    return parsed as MobileAuthSession;
  } catch {
    return null;
  }
}

export async function saveStoredMobileSession(
  persona: MobilePersona,
  session: MobileAuthSession,
  environment?: string,
): Promise<void> {
  await resolveStorage().setItemAsync(
    sessionStorageKey(persona, environment),
    JSON.stringify(session),
  );
}

export async function clearStoredMobileSession(
  persona: MobilePersona,
  environment?: string,
): Promise<void> {
  await resolveStorage().deleteItemAsync(sessionStorageKey(persona, environment));
}
