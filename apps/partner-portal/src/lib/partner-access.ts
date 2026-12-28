import type { AuthSessionData } from "@socion/ts-types";

/**
 * Partner (three-experience separation) access rules for the Partner Portal.
 *
 * The Partner Portal exclusively serves registered partners, vendors, service
 * providers and agency partners. Authentication alone is never sufficient: the
 * signed-in identity must hold an active membership in a partner organization
 * (`OrgType.AGENCY`). Customer tenants, platform administrators and agency
 * delegates acting on a client tenant are refused, and the Partner workspace is
 * never rendered for them.
 */

/** Organization type that identifies a partner (agency) tenant. */
export const PARTNER_ORG_TYPE = "AGENCY";

/** Cookie names carrying the portal session; mirrored from `src/middleware.ts`. */
export const SESSION_COOKIE_NAMES = ["access_token", "refresh_token"] as const;

export const PARTNER_ACCESS_DENIED_MESSAGE =
  "This account is not a partner account. The Partner Portal requires an active partner (agency) organization membership. Sign in with a partner account, or continue in the SocionAI Workspace.";

/** Session slice the Partner Portal needs; the rest of the payload is ignored. */
export type PartnerSession = Pick<
  AuthSessionData,
  "access_token" | "user" | "organizations" | "default_organization_id"
>;

/**
 * Organization row as returned by the auth endpoints. Login answers with
 * `organization_id`/`organization_name` while some cached profiles answer with
 * `id`/`name`, so both spellings are accepted.
 */
export interface SessionOrganization {
  organization_id?: string | null;
  id?: string | null;
  organization_name?: string | null;
  name?: string | null;
  org_type?: string | null;
  status?: string | null;
  role?: string | null;
}

export function organizationId(org: SessionOrganization): string | null {
  return org.organization_id ?? org.id ?? null;
}

/** True only for active organizations that operate as partners. */
export function isPartnerOrganization(org: SessionOrganization): boolean {
  return org.org_type === PARTNER_ORG_TYPE && (org.status ?? "ACTIVE") === "ACTIVE";
}

export function partnerOrganizations(
  organizations: readonly SessionOrganization[] | undefined,
): SessionOrganization[] {
  return (organizations ?? []).filter(isPartnerOrganization);
}

export type PartnerAccessReason = "granted" | "not-partner" | "no-session";

export interface PartnerAccessDecision {
  /** Whether the Partner workspace may be rendered for this identity. */
  allowed: boolean;
  reason: PartnerAccessReason;
  /** Partner organization the workspace is bound to, when access is granted. */
  agencyOrgId: string | null;
  /** User-facing explanation, when access is refused. */
  message: string | null;
}

const DENIED: PartnerAccessDecision = {
  allowed: false,
  reason: "not-partner",
  agencyOrgId: null,
  message: PARTNER_ACCESS_DENIED_MESSAGE,
};

/**
 * Decides Partner Portal access from a resolved identity and narrows the session
 * to the partner organization, so no other tenant is ever offered in the workspace.
 */
export function resolvePartnerAccess(
  session: { organizations?: readonly SessionOrganization[]; default_organization_id?: string | null } | null,
): PartnerAccessDecision {
  if (!session) {
    return { allowed: false, reason: "no-session", agencyOrgId: null, message: null };
  }

  const agencies = partnerOrganizations(session.organizations);
  if (agencies.length === 0) {
    return DENIED;
  }

  const preferred = agencies.find(
    (org) => organizationId(org) === session.default_organization_id,
  );

  const selected = preferred ?? agencies[0];

  return {
    allowed: true,
    reason: "granted",
    agencyOrgId: selected ? organizationId(selected) : null,
    message: null,
  };
}

/** Restricts a session to its partner organization for the workspace shell. */
export function scopeSessionToPartnerOrganization<T extends PartnerSession>(
  session: T,
  agencyOrgId: string | null,
): T {
  return {
    ...session,
    organizations: partnerOrganizations(
      session.organizations as readonly SessionOrganization[],
    ) as unknown as T["organizations"],
    default_organization_id: agencyOrgId,
  };
}
