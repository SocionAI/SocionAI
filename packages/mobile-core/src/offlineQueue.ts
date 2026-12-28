import {
  MobileApiError,
  type MobilePersona,
  createMobileIdempotencyKey,
  mobileApiRequest,
} from "./apiClient";
import { type MobileKeyValueStorage, getMobileStorageAdapter } from "./secureSession";

export interface QueuedMobileMutation {
  id: string;
  path: string;
  method: "POST" | "PUT" | "PATCH" | "DELETE";
  body?: unknown;
  organizationId?: string | null;
  idempotencyKey: string;
  label: string;
  createdAt: string;
  attempts: number;
}

const memoryQueueStore = new Map<string, string>();
let customQueueStorage: MobileKeyValueStorage | null = null;

export function setMobileQueueStorageAdapter(
  adapter: MobileKeyValueStorage | null,
): void {
  customQueueStorage = adapter;
}

function resolveQueueStorage(): MobileKeyValueStorage {
  if (customQueueStorage) {
    return customQueueStorage;
  }
  try {
    // Prefer AsyncStorage for bulk offline mutation queues instead of SecureStore (2KB Keystore limit).
    // eslint-disable-next-line @typescript-eslint/no-require-imports
    const asyncStorage = require("@react-native-async-storage/async-storage") as {
      default?: {
        getItem(key: string): Promise<string | null>;
        setItem(key: string, value: string): Promise<void>;
        removeItem(key: string): Promise<void>;
      };
    };
    const store = asyncStorage?.default;
    if (
      store &&
      typeof store.getItem === "function" &&
      typeof store.setItem === "function" &&
      typeof store.removeItem === "function"
    ) {
      return {
        getItemAsync: (key) => store.getItem(key),
        setItemAsync: (key, value) => store.setItem(key, value),
        deleteItemAsync: (key) => store.removeItem(key),
      };
    }
  } catch {
    // Fall back when AsyncStorage is not installed (e.g. Node/Vitest or minimal Expo shell).
  }
  const fallback = getMobileStorageAdapter();
  return {
    getItemAsync: async (key) => memoryQueueStore.get(key) ?? fallback.getItemAsync(key),
    setItemAsync: async (key, value) => {
      memoryQueueStore.set(key, value);
      await fallback.setItemAsync(key, value);
    },
    deleteItemAsync: async (key) => {
      memoryQueueStore.delete(key);
      await fallback.deleteItemAsync(key);
    },
  };
}

function queueStorageKey(persona: MobilePersona = "customer"): string {
  return `socionai.mobile.offline_queue.${persona}`;
}

export async function loadOfflineQueue(
  persona: MobilePersona = "customer",
): Promise<QueuedMobileMutation[]> {
  try {
    const raw = await resolveQueueStorage().getItemAsync(queueStorageKey(persona));
    if (!raw) return [];
    const parsed = JSON.parse(raw);
    return Array.isArray(parsed) ? (parsed as QueuedMobileMutation[]) : [];
  } catch {
    return [];
  }
}

async function saveOfflineQueue(
  items: QueuedMobileMutation[],
  persona: MobilePersona = "customer",
): Promise<void> {
  await resolveQueueStorage().setItemAsync(queueStorageKey(persona), JSON.stringify(items));
}

export async function enqueueOfflineMutation(input: {
  path: string;
  method: "POST" | "PUT" | "PATCH" | "DELETE";
  body?: unknown;
  organizationId?: string | null;
  label: string;
  persona?: MobilePersona;
}): Promise<QueuedMobileMutation[]> {
  const persona = input.persona ?? "customer";
  const existing = await loadOfflineQueue(persona);
  const nextItem: QueuedMobileMutation = {
    id: createMobileIdempotencyKey(),
    path: input.path,
    method: input.method,
    body: input.body,
    organizationId: input.organizationId,
    idempotencyKey: createMobileIdempotencyKey(),
    label: input.label,
    createdAt: new Date().toISOString(),
    attempts: 0,
  };
  const updated = [...existing, nextItem];
  await saveOfflineQueue(updated, persona);
  return updated;
}

export async function clearOfflineQueue(
  persona: MobilePersona = "customer",
): Promise<void> {
  await resolveQueueStorage().deleteItemAsync(queueStorageKey(persona));
}

export async function flushOfflineQueue(
  apiBaseUrl: string,
  accessToken: string,
  persona: MobilePersona = "customer",
): Promise<{
  synced: number;
  failed: number;
  remaining: QueuedMobileMutation[];
}> {
  const queue = await loadOfflineQueue(persona);
  if (queue.length === 0) {
    return { synced: 0, failed: 0, remaining: [] };
  }

  let synced = 0;
  let failed = 0;
  const remaining: QueuedMobileMutation[] = [];

  for (const item of queue) {
    try {
      await mobileApiRequest(apiBaseUrl, item.path, {
        method: item.method,
        accessToken,
        organizationId: item.organizationId,
        body: item.body,
        idempotencyKey: item.idempotencyKey,
        includeIdempotencyKey: true,
      });
      synced += 1;
    } catch (err) {
      const apiErr = err instanceof MobileApiError ? err : null;
      if (apiErr && (apiErr.status === 0 || apiErr.status === 408 || apiErr.status >= 500)) {
        failed += 1;
        remaining.push({ ...item, attempts: item.attempts + 1 });
      } else {
        // Non-retryable 4xx error — drop from queue so it doesn't block subsequent mutations.
        failed += 1;
      }
    }
  }

  await saveOfflineQueue(remaining, persona);
  return { synced, failed, remaining };
}
