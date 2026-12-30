/** Return only a known transport category; raw errors can contain credentials. */
export function transportFailureCategory(error: unknown): string {
  const message = error instanceof Error ? error.message : "";
  if (/timed?\s*out|timeout/i.test(message)) return "TIMEOUT";
  if (/ECONNRESET|socket hang up/i.test(message)) return "CONNECTION_RESET";
  if (/ECONNREFUSED/i.test(message)) return "CONNECTION_REFUSED";
  if (/ENOTFOUND|EAI_AGAIN/i.test(message)) return "NAME_RESOLUTION";
  if (/closed|disposed/i.test(message)) return "CONTEXT_CLOSED";
  return "UNCLASSIFIED";
}

/** React Query aborts these reads when the Creative Studio workspace unmounts. */
export function isCancelledCreativeRead(
  method: string,
  pathname: string,
  failure: string | undefined,
): boolean {
  if (method !== "GET" || failure !== "net::ERR_ABORTED") return false;
  return new Set([
    "/api/v1/creative-studio/formats",
    "/api/v1/creative-studio/capabilities/models",
    "/api/v1/creative-studio/brand-guidelines",
    "/api/v1/creative-studio/brand-collections",
    "/api/v1/creative-studio/brand-assets",
    "/api/v1/creative-studio/brand-assets/unused",
    "/api/v1/creative-studio/templates",
    "/api/v1/creative-studio/projects",
    "/api/v1/creative-studio/documents",
    "/api/v1/creative-studio/exports",
    "/api/v1/creative-studio/analytics",
    "/api/v1/creative-studio/usage",
    "/api/v1/campaigns",
  ]).has(pathname);
}
