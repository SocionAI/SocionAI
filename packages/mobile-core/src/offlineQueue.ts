import {
  MobileApiError,
  type MobilePersona,
  createMobileIdempotencyKey,
  mobileApiRequest,
} from "./apiClient";
import { type MobileKeyValueStorage, getMobileStorageAdapter } from "./secureSession";

/** Outbox lifecycle state surfaced to the mobile UI. */
export type QueuedMutationState = "pending" | "failed";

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
  state: QueuedMutationState;
}

/**
 * Identity an outbox entry belongs to.
 *
 * The outbox is scoped per app persona and per signed-in identity and workspace, so
 * records saved by one account (or one API environment) are never listed, replayed or
 * cleared for another.
 */
export interface MobileMutationScope {
  persona: MobilePersona;
  environment: string;
  userId: string;
  organizationId: string;
}

export function mobileMutationScopeKey(scope: MobileMutationScope): string {
  return [scope.persona, scope.environment, scope.userId, scope.organizationId]
    .map((part) => part.trim().toLowerCase())
    .join("|");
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

function queueStorageKey(scope: MobileMutationScope): string {
  const persona = scope.persona;
  return `socionai.mobile.offline_queue.${persona}.${mobileMutationScopeKey(scope)}`;
}

/** Normalizes persisted records so entries written by earlier builds stay usable. */
function normalizeEntry(entry: QueuedMobileMutation): QueuedMobileMutation {
  return {
    ...entry,
    attempts: typeof entry.attempts === "number" ? entry.attempts : 0,
    state: entry.state === "failed" ? "failed" : "pending",
  };
}

export async function loadOfflineQueue(
  scope: MobileMutationScope,
): Promise<QueuedMobileMutation[]> {
  try {
    const raw = await resolveQueueStorage().getItemAsync(queueStorageKey(scope));
    if (!raw) return [];
    const parsed: unknown = JSON.parse(raw);
    return Array.isArray(parsed)
      ? (parsed as QueuedMobileMutation[]).map(normalizeEntry)
      : [];
  } catch {
    return [];
  }
}

async function saveOfflineQueue(
  items: QueuedMobileMutation[],
  scope: MobileMutationScope,
): Promise<void> {
  await resolveQueueStorage().setItemAsync(queueStorageKey(scope), JSON.stringify(items));
}

export async function enqueueOfflineMutation(input: {
  path: string;
  method: "POST" | "PUT" | "PATCH" | "DELETE";
  body?: unknown;
  label: string;
  scope: MobileMutationScope;
  idempotencyKey?: string;
}): Promise<QueuedMobileMutation[]> {
  const existing = await loadOfflineQueue(input.scope);
  const nextItem: QueuedMobileMutation = {
    id: createMobileIdempotencyKey(),
    path: input.path,
    method: input.method,
    body: input.body,
    organizationId: input.scope.organizationId,
    idempotencyKey: input.idempotencyKey ?? createMobileIdempotencyKey(),
    label: input.label,
    createdAt: new Date().toISOString(),
    attempts: 0,
    state: "pending",
  };
  const updated = [...existing, nextItem];
  await saveOfflineQueue(updated, input.scope);
  return updated;
}

export async function clearOfflineQueue(scope: MobileMutationScope): Promise<void> {
  await resolveQueueStorage().deleteItemAsync(queueStorageKey(scope));
}

/**
 * Moves every failed outbox record back to `pending` so the next flush retries it.
 */
export async function retryFailedOfflineMutations(
  scope: MobileMutationScope,
): Promise<QueuedMobileMutation[]> {
  const queue = await loadOfflineQueue(scope);
  const retried = queue.map((item) =>
    item.state === "failed" ? { ...item, state: "pending" as const } : item,
  );
  await saveOfflineQueue(retried, scope);
  return retried;
}

export async function flushOfflineQueue(
  scope: MobileMutationScope,
  accessToken: string,
  isCurrent: () => boolean = () => true,
): Promise<{
  synced: number;
  failed: number;
  remaining: QueuedMobileMutation[];
}> {
  const queue = await loadOfflineQueue(scope);
  if (queue.length === 0) {
    return { synced: 0, failed: 0, remaining: [] };
  }

  let synced = 0;
  let failed = 0;
  const remaining: QueuedMobileMutation[] = [];

  for (const item of queue) {
    if (!isCurrent()) {
      // The signed-in identity changed mid-flush: keep the untouched tail queued.
      remaining.push(item);
      continue;
    }
    try {
      await mobileApiRequest(scope.environment, item.path, {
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
      failed += 1;
      if (apiErr && (apiErr.status === 0 || apiErr.status === 408 || apiErr.status >= 500)) {
        remaining.push({ ...item, attempts: item.attempts + 1, state: "failed" });
      }
      // Non-retryable 4xx error — drop from queue so it doesn't block subsequent mutations.
    }
  }

  await saveOfflineQueue(remaining, scope);
  return { synced, failed, remaining };
}
