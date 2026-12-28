"use client";

import {
  apiRequest,
  createIdempotencyKey,
  type StandardEnvelope,
} from "@socion/ui";
import { useCallback, useRef } from "react";
import { useCustomerSessionStore } from "@/store/session";

/** Retain the same intent key until a response confirms an ambiguous command. */
export function useAutomationCommand() {
  const { accessToken, activeOrgId } = useCustomerSessionStore();
  const pending = useRef(new Map<string, { body: string; key: string }>());
  return useCallback(
    async <T>(
      path: string,
      body: unknown,
      method: "POST" | "PUT" = "POST",
    ): Promise<StandardEnvelope<T>> => {
      const operation = `${activeOrgId}:${method}:${path}`;
      const fingerprint = JSON.stringify(body);
      const previous = pending.current.get(operation);
      const key =
        previous?.body === fingerprint ? previous.key : createIdempotencyKey();
      pending.current.set(operation, { body: fingerprint, key });
      const response = await apiRequest<T>(path, {
        method,
        body,
        accessToken,
        organizationId: activeOrgId,
        includeIdempotencyKey: true,
        headers: { "Idempotency-Key": key },
      });
      if (pending.current.get(operation)?.key === key)
        pending.current.delete(operation);
      return response;
    },
    [accessToken, activeOrgId],
  );
}
