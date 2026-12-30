// Only actual workspace pages and known legacy shell tabs can be resumed.
const CUSTOMER_TABS = [
  "dashboard", "agency", "integrations", "setup", "workspace", "businesses",
  "ai_studio", "ai_assistant", "calendar", "approvals", "inbox", "gbp", "meta",
  "linkedin", "x", "youtube", "pinterest", "whatsapp", "google_ads", "google_analytics",
  "seo", "marketing_score", "analytics", "billing", "campaigns", "crm", "business_ops",
  "telephony", "white_label", "automations", "support",
] as const;

export type CustomerTab = (typeof CUSTOMER_TABS)[number];

const tabs: ReadonlySet<string> = new Set(CUSTOMER_TABS);
const workspaceRoutes: ReadonlyMap<string, CustomerTab> = new Map([
  ["/dashboard", "dashboard"],
  ["/analytics", "analytics"],
  ["/approvals", "approvals"],
  ["/automations", "automations"],
  ["/billing", "billing"],
  ["/campaigns", "campaigns"],
  ["/creative-studio", "ai_studio"],
  ["/crm", "crm"],
  ["/inbox", "inbox"],
  ["/integrations", "integrations"],
  ["/publishing", "calendar"],
  ["/seo", "seo"],
  ["/settings/security", "setup"],
  ["/whatsapp", "whatsapp"],
]);

export function readCustomerTab(value: string | null): CustomerTab | null {
  return value && tabs.has(value) ? (value as CustomerTab) : null;
}

export function readPricingIntent(params: URLSearchParams): { plan: string; cycle: string | null } | null {
  const plan = params.get("plan");
  const cycle = params.get("cycle");
  if (!plan || !/^[A-Za-z0-9][A-Za-z0-9_-]{0,63}$/.test(plan)) return null;
  return {
    plan,
    cycle: cycle && /^(MONTHLY|YEARLY|QUARTERLY|LIFETIME)$/.test(cycle) ? cycle : null,
  };
}

const uuid = /^[a-f0-9]{8}-[a-f0-9]{4}-[a-f0-9]{4}-[a-f0-9]{4}-[a-f0-9]{12}$/i;

export function readCustomerDestination(value: string): { href: string; needsSignIn: boolean } | null {
  if (value.includes("#")) return null;
  const queryStart = value.indexOf("?");
  const pathname = queryStart === -1 ? value : value.slice(0, queryStart);
  const routeTab = workspaceRoutes.get(pathname);
  // Compare the raw path; do not normalize an absolute, encoded or traversal path into an allowlisted one.
  if (pathname !== "/" && !routeTab) return null;

  const input = new URLSearchParams(queryStart === -1 ? "" : value.slice(queryStart + 1));
  const output = new URLSearchParams();
  const tab = readCustomerTab(input.get("tab"));
  if (tab) output.set("tab", tab);

  if ((tab ?? routeTab) === "billing") {
    const intent = readPricingIntent(input);
    if (intent) {
      output.set("plan", intent.plan);
      if (intent.cycle) output.set("cycle", intent.cycle);
    }
    const checkout = input.get("checkout");
    if (checkout === "success" || checkout === "cancelled") output.set("checkout", checkout);
  }
  if ((tab ?? routeTab) === "automations") {
    const workflow = input.get("workflow");
    const run = input.get("run");
    if (workflow && (workflow === "new" || uuid.test(workflow))) output.set("workflow", workflow);
    if (run && uuid.test(run)) output.set("run", run);
  }

  return { href: output.size ? `${pathname}?${output}` : pathname, needsSignIn: Boolean(routeTab || tab) };
}

export function readCustomerLocation(location: Pick<Location, "pathname" | "search">, initialTab: CustomerTab) {
  const { pathname, search } = location;
  const params = new URLSearchParams(search);
  const requiresAuth = pathname === "/" && params.get("auth") === "required";
  const destination = readCustomerDestination(`${pathname}${search}`);
  const next = params.get("next");
  // Older middleware put the query on the login URL and only the pathname in `next`.
  // The same destination parser still drops auth flags and unrelated fields.
  const resumeHref = requiresAuth
    ? (next
        ? readCustomerDestination(next.includes("?") ? next : `${next}${search}`)?.href
        : destination?.href) ?? "/"
    : null;

  return {
    activeTab: readCustomerTab(params.get("tab")) ?? initialTab,
    needsSignIn: requiresAuth || Boolean(destination?.needsSignIn),
    resumeHref,
  };
}

// Request the destination afresh instead of reusing a Next prefetch made before login.
export function replaceCustomerPage(href: string): void {
  window.location.replace(href);
}
