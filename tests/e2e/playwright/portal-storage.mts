/** Permit only this test invocation's storage origin, bucket and media methods. */
export function ownedStorageRequest(source: URL, method: string, origin: string, bucket: string): boolean {
  let storage: URL;
  try { storage = new URL(origin); } catch { return false; }
  if (storage.protocol !== "http:" || !["localhost", "127.0.0.1", "[::1]"].includes(storage.hostname) ||
      !storage.port || Number(storage.port) < 1024 || storage.username || storage.password ||
      storage.pathname !== "/" || storage.search || storage.hash || !/^audit-[0-9a-f]{12}$/.test(bucket)) return false;
  return source.origin === storage.origin && !source.username && !source.password &&
    source.pathname.startsWith(`/${bucket}/`) && ["GET", "HEAD", "PUT", "OPTIONS"].includes(method);
}
