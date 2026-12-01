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
