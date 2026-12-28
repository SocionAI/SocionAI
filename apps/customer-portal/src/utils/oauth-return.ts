const PENDING_PREFIX = "socion-ai:oauth-pending:";
export const OAUTH_COMPLETION_KEY = "socion-ai:oauth-completed";
const MAX_AGE_MS = 10 * 60 * 1000;
const CALLBACK_PATH = "/integrations/callback";

interface PendingContext {
  providerKey: string;
  organizationId: string;
  userId: string;
  redirectUri: string;
  expiresAt: number;
}

interface PendingRecord extends PendingContext {
  version: 1;
  stateHash: string;
  createdAt: number;
}

export interface OAuthReturnSession {
  userId: string | null;
  activeOrgId: string | null;
  organizationIds: string[];
}

export interface OAuthReturnRequest {
  providerKey: string;
  organizationId: string;
  state: string;
  redirectUri: string;
  code?: string;
  error?: string;
}

export type OAuthReturnOutcome = "connected" | "cancelled" | "expired" | "invalid" | "session" | "failed";

interface ReturnDependencies {
  storage: Storage;
  restoreSession: () => Promise<OAuthReturnSession>;
  finish: (request: OAuthReturnRequest) => Promise<void>;
  now?: () => number;
}

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === "object" && value !== null && !Array.isArray(value);
}

function isIdentifier(value: unknown): value is string {
  return typeof value === "string" && /^[a-zA-Z0-9_-]{1,100}$/.test(value);
}

async function hashState(state: string): Promise<string> {
  const digest = await crypto.subtle.digest("SHA-256", new TextEncoder().encode(state));
  return Array.from(new Uint8Array(digest), (byte) => byte.toString(16).padStart(2, "0")).join("");
}

function readPending(raw: string | null): PendingRecord | null {
  try {
    const value: unknown = JSON.parse(raw ?? "null");
    if (!isRecord(value) || value.version !== 1 || !isIdentifier(value.providerKey) ||
        !isIdentifier(value.organizationId) || !isIdentifier(value.userId) ||
        typeof value.redirectUri !== "string" || typeof value.stateHash !== "string" ||
        typeof value.createdAt !== "number" || typeof value.expiresAt !== "number" ||
        !Number.isFinite(value.expiresAt) || !Number.isFinite(value.createdAt)) return null;
    return value as unknown as PendingRecord;
  } catch { return null; }
}

/** Persist only short-lived correlation metadata; the raw state and credentials stay out. */
export async function rememberPendingOAuth(
  state: string,
  context: PendingContext,
  storage: Storage = window.localStorage,
  now = Date.now(),
): Promise<void> {
  if (state.length < 10 || state.length > 2048 || !isIdentifier(context.providerKey) || !isIdentifier(context.organizationId) || !isIdentifier(context.userId) || !Number.isFinite(context.expiresAt) || context.expiresAt <= now) {
    throw new Error("The connection request expired. Start again from Connections.");
  }
  const redirect = new URL(context.redirectUri);
  if (!["https:", "http:"].includes(redirect.protocol) || redirect.pathname !== CALLBACK_PATH || redirect.search || redirect.hash) throw new Error("Invalid connection return address.");
  for (const key of Object.keys(storage)) {
    if (!key.startsWith(PENDING_PREFIX)) continue;
    const pending = readPending(storage.getItem(key));
    if (!pending || pending.expiresAt <= now) storage.removeItem(key);
  }
  const stateHash = await hashState(state);
  const record: PendingRecord = {
    version: 1, stateHash, createdAt: now,
    providerKey: context.providerKey, organizationId: context.organizationId, userId: context.userId,
    redirectUri: context.redirectUri, expiresAt: Math.min(context.expiresAt, now + MAX_AGE_MS),
  };
  storage.setItem(PENDING_PREFIX + stateHash, JSON.stringify(record));
}

/** Best-effort removal when authorization never leaves its reserved blank window. */
export async function discardPendingOAuth(
  state: string,
  storage?: Storage,
): Promise<void> {
  try {
    const target = storage ?? window.localStorage;
    target.removeItem(PENDING_PREFIX + await hashState(state));
  } catch { /* Storage restrictions must not replace the safe recovery message. */ }
}

export function readOAuthCompletion(storage: Storage, now = Date.now()): { userId: string; organizationId: string } | null {
  try {
    const value: unknown = JSON.parse(storage.getItem(OAUTH_COMPLETION_KEY) ?? "null");
    if (!isRecord(value) || !isIdentifier(value.userId) || !isIdentifier(value.organizationId) ||
        typeof value.expiresAt !== "number" || value.expiresAt <= now || value.expiresAt > now + 60_000) {
      storage.removeItem(OAUTH_COMPLETION_KEY);
      return null;
    }
    return { userId: value.userId, organizationId: value.organizationId };
  } catch { return null; }
}

/** One in-flight operation per nonce, including React StrictMode effect replays. */
export function createOAuthReturnHandler(): (url: string, dependencies: ReturnDependencies) => Promise<OAuthReturnOutcome> {
  const operations = new Map<string, { createdAt: number; promise: Promise<OAuthReturnOutcome> }>();
  return async (url, dependencies) => {
    try {
      const callback = new URL(url);
      const states = callback.searchParams.getAll("state");
      const state = states[0];
      if (states.length !== 1 || !state || state.length < 10 || state.length > 2048) return "invalid";
      const stateHash = await hashState(state);
      const now = dependencies.now?.() ?? Date.now();
      for (const [key, operation] of operations) {
        if (operation.createdAt + MAX_AGE_MS <= now) operations.delete(key);
      }
      const existing = operations.get(stateHash);
      if (existing) return existing.promise;
      const operation = async (): Promise<OAuthReturnOutcome> => {
        const key = PENDING_PREFIX + stateHash;
        const pending = readPending(dependencies.storage.getItem(key));
        dependencies.storage.removeItem(key);
        if (!pending || pending.stateHash !== stateHash || pending.createdAt > now ||
            pending.expiresAt - pending.createdAt > MAX_AGE_MS ||
            pending.redirectUri !== callback.origin + callback.pathname) return "invalid";
        if (pending.expiresAt <= now) return "expired";
        const codes = callback.searchParams.getAll("code");
        const errors = callback.searchParams.getAll("error");
        if (codes.length + errors.length !== 1 || (!codes[0] && !errors[0]) || (codes[0]?.length ?? 0) > 8192 || (errors[0]?.length ?? 0) > 256 ||
            (callback.searchParams.has("provider") && callback.searchParams.get("provider") !== pending.providerKey)) return "invalid";
        let session: OAuthReturnSession;
        try { session = await dependencies.restoreSession(); } catch { return "session"; }
        // These checks give useful recovery feedback. The protected API remains authoritative.
        if (session.userId !== pending.userId || session.activeOrgId !== pending.organizationId ||
            !session.organizationIds.includes(pending.organizationId)) return "session";
        const error = errors[0];
        const denied = error && ["access_denied", "user_cancelled", "cancelled"].includes(error.toLowerCase());
        try {
          await dependencies.finish({
            providerKey: pending.providerKey, organizationId: pending.organizationId, state,
            redirectUri: pending.redirectUri, ...(error ? { error } : { code: codes[0] }),
          });
        } catch { return denied ? "cancelled" : "failed"; }
        if (error) return denied ? "cancelled" : "failed";
        try {
          dependencies.storage.setItem(OAUTH_COMPLETION_KEY, JSON.stringify({
            userId: pending.userId, organizationId: pending.organizationId,
            eventId: crypto.randomUUID(), expiresAt: (dependencies.now?.() ?? Date.now()) + 60_000,
          }));
        } catch { /* A storage notification must not undo an established connection. */ }
        return "connected";
      };
      const promise = operation().catch(() => "invalid" as const);
      operations.set(stateHash, { createdAt: now, promise });
      return promise;
    } catch { return "invalid"; }
  };
}
