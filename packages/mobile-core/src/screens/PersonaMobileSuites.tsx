import React, { useCallback, useEffect, useState } from "react";
import { Alert, StyleSheet, Text, TextInput, TouchableOpacity, View } from "react-native";
import { MobileApiError, type MobilePlatformTarget, mobileApiRequest } from "../apiClient";
import { MobileAuthScaffold, useMobileTheme, type MobileTabDef } from "../components/MobileAuthScaffold";
import { SocionBadge, SocionCard, SocionChipGroup } from "../components/MobileUiPrimitives";
import { CustomerMobileShell } from "./customer/CustomerMobileShell";
import { MobileSecurityPanel } from "../components/MobileSecurityPanel";

function MobileEndpointCard({
  title,
  subtitle,
  apiBaseUrl,
  path,
  accessToken,
  organizationId,
}: {
  title: string;
  subtitle: string;
  apiBaseUrl: string;
  path: string;
  accessToken: string;
  organizationId?: string | null;
}): React.ReactElement {
  const theme = useMobileTheme();
  const [summary, setSummary] = useState<string>("Loading...");
  const [err, setErr] = useState<string | null>(null);

  const load = useCallback(async () => {
    setErr(null);
    try {
      const res = await mobileApiRequest<unknown>(apiBaseUrl, path, {
        accessToken,
        organizationId,
      });
      if (Array.isArray(res)) {
        setSummary(`${res.length} record(s) loaded`);
      } else if (res && typeof res === "object") {
        setSummary(`${Object.keys(res).length} field(s) synced`);
      } else {
        setSummary("Synced");
      }
    } catch (e) {
      setErr(e instanceof MobileApiError ? e.message : "Failed to load data.");
      setSummary("Unavailable");
    }
  }, [apiBaseUrl, path, accessToken, organizationId]);

  useEffect(() => {
    void load();
  }, [load]);

  return (
    <SocionCard theme={theme}>
      <View style={styles.rowBetween}>
        <Text style={[styles.heading, { color: theme.textPrimary }]}>{title}</Text>
        <TouchableOpacity onPress={() => void load()}>
          <Text style={[styles.link, { color: theme.primary }]}>Refresh</Text>
        </TouchableOpacity>
      </View>
      <Text style={[styles.meta, { color: theme.textSecondary }]}>{subtitle}</Text>
      {err ? (
        <Text style={[styles.err, { color: theme.danger }]}>{err}</Text>
      ) : (
        <Text style={[styles.stat, { color: theme.success }]}>{summary}</Text>
      )}
    </SocionCard>
  );
}

interface MobileVerificationDoc {
  id: string;
  doc_type: string;
  document_url: string;
  verification_status: string;
  reviewer_notes?: string | null;
}

interface MobilePartnerPayout {
  id: string;
  amount_usd: number;
  currency: string;
  payout_status: string;
  period_label: string;
}

const WEEKDAYS = [
  { value: "0", label: "Sun" },
  { value: "1", label: "Mon" },
  { value: "2", label: "Tue" },
  { value: "3", label: "Wed" },
  { value: "4", label: "Thu" },
  { value: "5", label: "Fri" },
  { value: "6", label: "Sat" },
] as const;

const WEEKDAY_NAMES = ["Sun", "Mon", "Tue", "Wed", "Thu", "Fri", "Sat"] as const;

function PartnerVerificationPanel({
  apiBaseUrl,
  accessToken,
  organizationId,
}: {
  apiBaseUrl: string;
  accessToken: string;
  organizationId?: string | null;
}): React.ReactElement {
  const theme = useMobileTheme();
  const [docs, setDocs] = useState<MobileVerificationDoc[]>([]);
  const [docType, setDocType] = useState("business_license");
  const [docUrl, setDocUrl] = useState("");
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState<string | null>(null);

  const load = useCallback(async () => {
    setErr(null);
    try {
      const data = await mobileApiRequest<MobileVerificationDoc[]>(
        apiBaseUrl,
        "/api/v1/engagement/partner/verification-docs",
        { accessToken, organizationId },
      );
      setDocs(Array.isArray(data) ? data : []);
    } catch (e) {
      setErr(e instanceof MobileApiError ? e.message : "Failed to load verification docs.");
    }
  }, [apiBaseUrl, accessToken, organizationId]);

  useEffect(() => {
    void load();
  }, [load]);

  const handleSubmit = async () => {
    if (!docUrl.trim()) return;
    setBusy(true);
    setErr(null);
    try {
      await mobileApiRequest<MobileVerificationDoc>(
        apiBaseUrl,
        "/api/v1/engagement/partner/verification-docs",
        {
          method: "POST",
          accessToken,
          organizationId,
          body: { doc_type: docType, document_url: docUrl.trim() },
        },
      );
      setDocUrl("");
      await load();
    } catch (e) {
      setErr(e instanceof MobileApiError ? e.message : "Failed to submit verification doc.");
    } finally {
      setBusy(false);
    }
  };

  return (
    <SocionCard theme={theme}>
      <View style={styles.rowBetween}>
        <Text style={[styles.heading, { color: theme.textPrimary }]}>Partner KYC Docs ({docs.length})</Text>
        <TouchableOpacity onPress={() => void load()}>
          <Text style={[styles.link, { color: theme.primary }]}>Refresh</Text>
        </TouchableOpacity>
      </View>
      <TextInput
        style={[styles.input, { borderColor: theme.border, backgroundColor: theme.surfaceMuted, color: theme.textPrimary }]}
        value={docType}
        onChangeText={setDocType}
        placeholder="Document type (e.g. business_license)"
        placeholderTextColor={theme.textMuted}
      />
      <TextInput
        style={[styles.input, { borderColor: theme.border, backgroundColor: theme.surfaceMuted, color: theme.textPrimary }]}
        value={docUrl}
        onChangeText={setDocUrl}
        placeholder="https://storage.example.com/kyc.pdf"
        placeholderTextColor={theme.textMuted}
      />
      <TouchableOpacity
        style={[styles.primaryBtn, { backgroundColor: theme.primary }, (!docUrl.trim() || busy) && styles.btnDisabled]}
        disabled={!docUrl.trim() || busy}
        onPress={() => void handleSubmit()}
      >
        <Text style={styles.primaryBtnText}>{busy ? "Submitting..." : "Submit KYC Doc"}</Text>
      </TouchableOpacity>
      {err ? <Text style={[styles.err, { color: theme.danger }]}>{err}</Text> : null}
      {docs.slice(0, 5).map((d) => (
        <View key={d.id} style={[styles.listItem, { borderTopColor: theme.border }]}>
          <View style={styles.rowBetween}>
            <Text style={[styles.itemTitle, { color: theme.textPrimary }]}>{d.doc_type}</Text>
            <SocionBadge
              theme={theme}
              label={d.verification_status || "PENDING"}
              tone={
                d.verification_status === "APPROVED" || d.verification_status === "VERIFIED"
                  ? "success"
                  : d.verification_status === "REJECTED"
                    ? "danger"
                    : "warning"
              }
            />
          </View>
          {d.reviewer_notes ? (
            <Text style={[styles.itemSub, { color: theme.textMuted }]}>{d.reviewer_notes}</Text>
          ) : null}
        </View>
      ))}
    </SocionCard>
  );
}

function PartnerPayoutsPanel({
  apiBaseUrl,
  accessToken,
  organizationId,
}: {
  apiBaseUrl: string;
  accessToken: string;
  organizationId?: string | null;
}): React.ReactElement {
  const theme = useMobileTheme();
  const [payouts, setPayouts] = useState<MobilePartnerPayout[]>([]);
  const [err, setErr] = useState<string | null>(null);

  const load = useCallback(async () => {
    setErr(null);
    try {
      const data = await mobileApiRequest<MobilePartnerPayout[]>(
        apiBaseUrl,
        "/api/v1/engagement/partner/payouts",
        { accessToken, organizationId },
      );
      setPayouts(Array.isArray(data) ? data : []);
    } catch (e) {
      setErr(e instanceof MobileApiError ? e.message : "Failed to load payouts.");
    }
  }, [apiBaseUrl, accessToken, organizationId]);

  useEffect(() => {
    void load();
  }, [load]);

  return (
    <SocionCard theme={theme}>
      <View style={styles.rowBetween}>
        <Text style={[styles.heading, { color: theme.textPrimary }]}>
          Partner Payouts ({payouts.length})
        </Text>
        <TouchableOpacity onPress={() => void load()}>
          <Text style={[styles.link, { color: theme.primary }]}>Refresh</Text>
        </TouchableOpacity>
      </View>
      {err ? <Text style={[styles.err, { color: theme.danger }]}>{err}</Text> : null}
      {payouts.length === 0 ? (
        <Text style={[styles.itemSub, { color: theme.textMuted }]}>
          No scheduled or settled payouts yet.
        </Text>
      ) : (
        payouts.slice(0, 6).map((p) => (
          <View key={p.id} style={[styles.listItem, { borderTopColor: theme.border }]}>
            <View style={styles.rowBetween}>
              <Text style={[styles.itemTitle, { color: theme.textPrimary }]}>
                {p.period_label}
              </Text>
              <SocionBadge
                theme={theme}
                label={p.payout_status || "PENDING"}
                tone={p.payout_status === "PAID" || p.payout_status === "SETTLED" ? "success" : "neutral"}
              />
            </View>
            <Text style={[styles.itemSub, { color: theme.textSecondary }]}>
              {p.currency || "USD"} {Number(p.amount_usd ?? 0).toFixed(2)}
            </Text>
          </View>
        ))
      )}
    </SocionCard>
  );
}

interface MobileAvailabilityItem {
  id: string;
  staff_name: string;
  day_of_week: number;
  start_time_hhmm: string;
  end_time_hhmm: string;
}

function PartnerAvailabilityPanel({
  apiBaseUrl,
  accessToken,
  organizationId,
}: {
  apiBaseUrl: string;
  accessToken: string;
  organizationId?: string | null;
}): React.ReactElement {
  const theme = useMobileTheme();
  const [rules, setRules] = useState<MobileAvailabilityItem[]>([]);
  const [staffName, setStaffName] = useState("");
  const [dayOfWeek, setDayOfWeek] = useState<string>("1");
  const [startTime, setStartTime] = useState("09:00");
  const [endTime, setEndTime] = useState("17:00");
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState<string | null>(null);

  const load = useCallback(async () => {
    setErr(null);
    try {
      const data = await mobileApiRequest<MobileAvailabilityItem[]>(
        apiBaseUrl,
        "/api/v1/engagement/availability",
        { accessToken, organizationId },
      );
      setRules(Array.isArray(data) ? data : []);
    } catch (e) {
      setErr(e instanceof MobileApiError ? e.message : "Failed to load availability.");
    }
  }, [apiBaseUrl, accessToken, organizationId]);

  useEffect(() => {
    void load();
  }, [load]);

  const handleAdd = async () => {
    if (!staffName.trim()) return;
    setBusy(true);
    setErr(null);
    try {
      await mobileApiRequest<MobileAvailabilityItem>(
        apiBaseUrl,
        "/api/v1/engagement/availability",
        {
          method: "POST",
          accessToken,
          organizationId,
          body: {
            staff_name: staffName.trim(),
            day_of_week: Number(dayOfWeek),
            start_time_hhmm: startTime,
            end_time_hhmm: endTime,
          },
        },
      );
      setStaffName("");
      await load();
    } catch (e) {
      setErr(e instanceof MobileApiError ? e.message : "Failed to add availability.");
    } finally {
      setBusy(false);
    }
  };

  return (
    <SocionCard theme={theme}>
      <View style={styles.rowBetween}>
        <Text style={[styles.heading, { color: theme.textPrimary }]}>Staff Availability ({rules.length})</Text>
        <TouchableOpacity onPress={() => void load()}>
          <Text style={[styles.link, { color: theme.primary }]}>Refresh</Text>
        </TouchableOpacity>
      </View>
      <TextInput
        style={[styles.input, { borderColor: theme.border, backgroundColor: theme.surfaceMuted, color: theme.textPrimary }]}
        value={staffName}
        onChangeText={setStaffName}
        placeholder="Staff member name..."
        placeholderTextColor={theme.textMuted}
      />
      <SocionChipGroup
        theme={theme}
        value={dayOfWeek}
        onChange={setDayOfWeek}
        options={[...WEEKDAYS]}
      />
      <View style={styles.rowGap}>
        <TextInput
          style={[styles.input, { flex: 1, borderColor: theme.border, backgroundColor: theme.surfaceMuted, color: theme.textPrimary }]}
          value={startTime}
          onChangeText={setStartTime}
          placeholder="09:00"
          placeholderTextColor={theme.textMuted}
        />
        <TextInput
          style={[styles.input, { flex: 1, borderColor: theme.border, backgroundColor: theme.surfaceMuted, color: theme.textPrimary }]}
          value={endTime}
          onChangeText={setEndTime}
          placeholder="17:00"
          placeholderTextColor={theme.textMuted}
        />
        <TouchableOpacity
          style={[styles.primaryBtn, { backgroundColor: theme.primary }, (!staffName.trim() || busy) && styles.btnDisabled]}
          disabled={!staffName.trim() || busy}
          onPress={() => void handleAdd()}
        >
          <Text style={styles.primaryBtnText}>{busy ? "Adding..." : "Add"}</Text>
        </TouchableOpacity>
      </View>
      {err ? <Text style={[styles.err, { color: theme.danger }]}>{err}</Text> : null}
      {rules.slice(0, 5).map((r) => (
        <View key={r.id} style={[styles.listItem, { borderTopColor: theme.border }]}>
          <Text style={[styles.itemTitle, { color: theme.textPrimary }]}>{r.staff_name}</Text>
          <Text style={[styles.itemSub, { color: theme.textMuted }]}>
            {WEEKDAY_NAMES[r.day_of_week] ?? `Day ${r.day_of_week}`} · {r.start_time_hhmm}–{r.end_time_hhmm}
          </Text>
        </View>
      ))}
    </SocionCard>
  );
}

interface MobileDirectoryItem {
  id: string;
  directory_key: string;
  business_name: string;
  phone?: string | null;
  sync_status: string;
}

function PartnerDirectoryPanel({
  apiBaseUrl,
  accessToken,
  organizationId,
}: {
  apiBaseUrl: string;
  accessToken: string;
  organizationId?: string | null;
}): React.ReactElement {
  const theme = useMobileTheme();
  const [listings, setListings] = useState<MobileDirectoryItem[]>([]);
  const [directoryKey, setDirectoryKey] = useState("google_business");
  const [businessName, setBusinessName] = useState("");
  const [phone, setPhone] = useState("");
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState<string | null>(null);

  const load = useCallback(async () => {
    setErr(null);
    try {
      const data = await mobileApiRequest<MobileDirectoryItem[]>(
        apiBaseUrl,
        "/api/v1/engagement/directories",
        { accessToken, organizationId },
      );
      setListings(Array.isArray(data) ? data : []);
    } catch (e) {
      setErr(e instanceof MobileApiError ? e.message : "Failed to load directory listings.");
    }
  }, [apiBaseUrl, accessToken, organizationId]);

  useEffect(() => {
    void load();
  }, [load]);

  const handleSync = async () => {
    if (!businessName.trim()) return;
    setBusy(true);
    setErr(null);
    try {
      await mobileApiRequest<MobileDirectoryItem>(
        apiBaseUrl,
        "/api/v1/engagement/directories",
        {
          method: "PUT",
          accessToken,
          organizationId,
          body: {
            directory_key: directoryKey,
            business_name: businessName.trim(),
            phone: phone.trim() || undefined,
          },
        },
      );
      setBusinessName("");
      setPhone("");
      await load();
    } catch (e) {
      setErr(e instanceof MobileApiError ? e.message : "Failed to sync directory.");
    } finally {
      setBusy(false);
    }
  };

  return (
    <SocionCard theme={theme}>
      <View style={styles.rowBetween}>
        <Text style={[styles.heading, { color: theme.textPrimary }]}>Directory NAP Sync ({listings.length})</Text>
        <TouchableOpacity onPress={() => void load()}>
          <Text style={[styles.link, { color: theme.primary }]}>Refresh</Text>
        </TouchableOpacity>
      </View>
      <TextInput
        style={[styles.input, { borderColor: theme.border, backgroundColor: theme.surfaceMuted, color: theme.textPrimary }]}
        value={directoryKey}
        onChangeText={setDirectoryKey}
        placeholder="Directory key (google_business, yelp, apple_maps)"
        placeholderTextColor={theme.textMuted}
      />
      <TextInput
        style={[styles.input, { borderColor: theme.border, backgroundColor: theme.surfaceMuted, color: theme.textPrimary }]}
        value={businessName}
        onChangeText={setBusinessName}
        placeholder="Business Name"
        placeholderTextColor={theme.textMuted}
      />
      <TextInput
        style={[styles.input, { borderColor: theme.border, backgroundColor: theme.surfaceMuted, color: theme.textPrimary }]}
        value={phone}
        onChangeText={setPhone}
        placeholder="Phone (+1-555-0100)"
        placeholderTextColor={theme.textMuted}
      />
      <TouchableOpacity
        style={[styles.primaryBtn, { backgroundColor: theme.primary }, (!businessName.trim() || busy) && styles.btnDisabled]}
        disabled={!businessName.trim() || busy}
        onPress={() => void handleSync()}
      >
        <Text style={styles.primaryBtnText}>{busy ? "Syncing..." : "Sync Listing"}</Text>
      </TouchableOpacity>
      {err ? <Text style={[styles.err, { color: theme.danger }]}>{err}</Text> : null}
      {listings.slice(0, 5).map((l) => (
        <View key={l.id} style={[styles.listItem, { borderTopColor: theme.border }]}>
          <Text style={[styles.itemTitle, { color: theme.textPrimary }]}>
            {l.directory_key}: {l.business_name}
          </Text>
          <Text style={[styles.itemSub, { color: theme.textMuted }]}>{l.sync_status}</Text>
        </View>
      ))}
    </SocionCard>
  );
}

interface RoleSimulatorResponse {
  scope: string;
  role: string;
  granted_count: number;
  total_evaluated: number;
  results: Array<{ permission: string; allowed: boolean }>;
}

function AdminRoleSimulatorPanel({
  apiBaseUrl,
  accessToken,
}: {
  apiBaseUrl: string;
  accessToken: string;
}): React.ReactElement {
  const theme = useMobileTheme();
  const [scope, setScope] = useState<"tenant" | "platform" | "business">("tenant");
  const [role, setRole] = useState("org_admin");
  const [result, setResult] = useState<RoleSimulatorResponse | null>(null);
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState<string | null>(null);

  const runSimulation = async () => {
    if (!role.trim()) return;
    setBusy(true);
    setErr(null);
    try {
      const res = await mobileApiRequest<RoleSimulatorResponse>(
        apiBaseUrl,
        "/api/v1/auth/role-simulator",
        {
          method: "POST",
          accessToken,
          body: { scope, role: role.trim() },
        },
      );
      setResult(res);
    } catch (e) {
      setErr(e instanceof MobileApiError ? e.message : "Role simulation failed.");
    } finally {
      setBusy(false);
    }
  };

  return (
    <SocionCard theme={theme}>
      <Text style={[styles.heading, { color: theme.textPrimary }]}>RBAC Role Simulator</Text>
      <Text style={[styles.meta, { color: theme.textSecondary }]}>Evaluate effective permissions across scopes</Text>
      <View style={styles.rowGap}>
        {(["tenant", "platform", "business"] as const).map((s) => (
          <TouchableOpacity
            key={s}
            onPress={() => setScope(s)}
            style={[
              styles.chip,
              { borderColor: theme.border },
              scope === s && { borderColor: theme.primary, backgroundColor: theme.primary },
            ]}
          >
            <Text style={[styles.chipText, { color: theme.textSecondary }, scope === s && styles.chipTextActive]}>{s}</Text>
          </TouchableOpacity>
        ))}
      </View>
      <View style={styles.rowGap}>
        <TextInput
          style={[styles.input, { flex: 1, borderColor: theme.border, backgroundColor: theme.surfaceMuted, color: theme.textPrimary }]}
          value={role}
          onChangeText={setRole}
          placeholder="Role (e.g. org_admin)"
          placeholderTextColor={theme.textMuted}
        />
        <TouchableOpacity
          style={[styles.primaryBtn, { backgroundColor: theme.primary }, (!role.trim() || busy) && styles.btnDisabled]}
          disabled={!role.trim() || busy}
          onPress={() => void runSimulation()}
        >
          <Text style={styles.primaryBtnText}>{busy ? "Running..." : "Simulate"}</Text>
        </TouchableOpacity>
      </View>
      {err ? <Text style={[styles.err, { color: theme.danger }]}>{err}</Text> : null}
      {result ? (
        <View style={[styles.listItem, { borderTopColor: theme.border }]}>
          <Text style={[styles.stat, { color: theme.success }]}>
            {result.role} ({result.scope}): {result.granted_count}/{result.total_evaluated} granted
          </Text>
          {result.results.slice(0, 6).map((r) => (
            <Text key={r.permission} style={[styles.itemSub, { color: theme.textMuted }]}>
              {r.allowed ? "ALLOW" : "DENY"} · {r.permission}
            </Text>
          ))}
        </View>
      ) : null}
    </SocionCard>
  );
}

export function CustomerMobileApp({
  apiBaseUrl,
  platform,
  customerWebOrigin,
}: {
  apiBaseUrl: string;
  platform: MobilePlatformTarget;
  customerWebOrigin?: string;
}): React.ReactElement {
  return <CustomerMobileShell apiBaseUrl={apiBaseUrl} platform={platform} customerWebOrigin={customerWebOrigin} />;
}

export function PartnerMobileApp({
  apiBaseUrl,
  platform,
}: {
  apiBaseUrl: string;
  platform: MobilePlatformTarget;
}): React.ReactElement {
  const tabs: MobileTabDef[] = [
    {
      id: "overview",
      label: "Overview",
      render: (s) => (
        <View style={styles.stack}>
          <PartnerVerificationPanel
            apiBaseUrl={apiBaseUrl}
            accessToken={s.access_token}
            organizationId={s.default_organization_id}
          />
          <PartnerPayoutsPanel
            apiBaseUrl={apiBaseUrl}
            accessToken={s.access_token}
            organizationId={s.default_organization_id}
          />
        </View>
      ),
    },
    {
      id: "bookings",
      label: "Bookings",
      render: (s) => (
        <PartnerAvailabilityPanel
          apiBaseUrl={apiBaseUrl}
          accessToken={s.access_token}
          organizationId={s.default_organization_id}
        />
      ),
    },
    {
      id: "directories",
      label: "Directories",
      render: (s) => (
        <View style={styles.stack}>
          <PartnerDirectoryPanel
            apiBaseUrl={apiBaseUrl}
            accessToken={s.access_token}
            organizationId={s.default_organization_id}
          />
          <PartnerSuccessPanel
            apiBaseUrl={apiBaseUrl}
            accessToken={s.access_token}
            organizationId={s.default_organization_id}
          />
        </View>
      ),
    },
    {
      id: "security",
      label: "Security",
      render: (s) => (
        <MobileSecurityPanel
          apiBaseUrl={apiBaseUrl}
          accessToken={s.access_token}
          organizationId={s.default_organization_id}
        />
      ),
    },
  ];

  return (
    <MobileAuthScaffold
      title="SocionAI Partner"
      persona="partner"
      platform={platform}
      apiBaseUrl={apiBaseUrl}
      tabs={tabs}
    />
  );
}

function PartnerSuccessPanel({
  apiBaseUrl,
  accessToken,
  organizationId,
}: {
  apiBaseUrl: string;
  accessToken: string;
  organizationId?: string | null;
}): React.ReactElement {
  const theme = useMobileTheme();
  const [plans, setPlans] = useState<Array<{ id: string; customer_email: string; plan_title: string; status: string }>>([]);
  const [email, setEmail] = useState("");
  const [title, setTitle] = useState("");
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState<string | null>(null);

  const load = useCallback(async () => {
    setErr(null);
    try {
      const data = await mobileApiRequest<Array<{ id: string; customer_email: string; plan_title: string; status: string }>>(
        apiBaseUrl,
        "/api/v1/ecosystem/crm/success-plans",
        { accessToken, organizationId },
      );
      setPlans(Array.isArray(data) ? data : []);
    } catch (e) {
      setErr(e instanceof MobileApiError ? e.message : "Failed to load partner success plans.");
    }
  }, [apiBaseUrl, accessToken, organizationId]);

  useEffect(() => {
    void load();
  }, [load]);

  const handleAdd = async () => {
    if (!email.trim() || !title.trim()) return;
    setBusy(true);
    setErr(null);
    try {
      await mobileApiRequest(apiBaseUrl, "/api/v1/ecosystem/crm/success-plans", {
        method: "POST",
        accessToken,
        organizationId,
        body: { customer_email: email.trim(), plan_title: title.trim(), milestones_json: ["Kickoff"] },
      });
      setEmail("");
      setTitle("");
      await load();
    } catch (e) {
      setErr(e instanceof MobileApiError ? e.message : "Failed to save success plan.");
    } finally {
      setBusy(false);
    }
  };

  return (
    <SocionCard theme={theme}>
      <View style={styles.rowBetween}>
        <Text style={[styles.heading, { color: theme.textPrimary }]}>Partner Success Plans ({plans.length})</Text>
        <TouchableOpacity onPress={() => void load()}>
          <Text style={[styles.link, { color: theme.primary }]}>Refresh</Text>
        </TouchableOpacity>
      </View>
      <TextInput
        style={[styles.input, { borderColor: theme.border, backgroundColor: theme.surfaceMuted, color: theme.textPrimary }]}
        value={email}
        onChangeText={setEmail}
        placeholder="client@company.com"
        placeholderTextColor={theme.textMuted}
      />
      <TextInput
        style={[styles.input, { borderColor: theme.border, backgroundColor: theme.surfaceMuted, color: theme.textPrimary }]}
        value={title}
        onChangeText={setTitle}
        placeholder="Onboarding / renewal plan..."
        placeholderTextColor={theme.textMuted}
      />
      <TouchableOpacity
        style={[styles.primaryBtn, { backgroundColor: theme.primary }, (!email.trim() || !title.trim() || busy) && styles.btnDisabled]}
        disabled={!email.trim() || !title.trim() || busy}
        onPress={() => void handleAdd()}
      >
        <Text style={styles.primaryBtnText}>{busy ? "Saving..." : "Save Plan"}</Text>
      </TouchableOpacity>
      {err ? <Text style={[styles.err, { color: theme.danger }]}>{err}</Text> : null}
      {plans.slice(0, 4).map((p) => (
        <View key={p.id} style={[styles.listItem, { borderTopColor: theme.border }]}>
          <Text style={[styles.itemTitle, { color: theme.textPrimary }]}>{p.plan_title}</Text>
          <Text style={[styles.itemSub, { color: theme.textMuted }]}>
            {p.customer_email} · {p.status}
          </Text>
        </View>
      ))}
    </SocionCard>
  );
}

function AdminLicensePanel({
  apiBaseUrl,
  accessToken,
}: {
  apiBaseUrl: string;
  accessToken: string;
}): React.ReactElement {
  const theme = useMobileTheme();
  const [licenses, setLicenses] = useState<Array<{ id: string; seat_limit: number; status: string }>>([]);
  const [seats, setSeats] = useState("25");
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState<string | null>(null);

  const load = useCallback(async () => {
    setErr(null);
    try {
      const data = await mobileApiRequest<Array<{ id: string; seat_limit: number; status: string }>>(
        apiBaseUrl,
        "/api/v1/ecosystem/billing/licenses",
        { accessToken },
      );
      setLicenses(Array.isArray(data) ? data : []);
    } catch (e) {
      setErr(e instanceof MobileApiError ? e.message : "Failed to load licenses.");
    }
  }, [apiBaseUrl, accessToken]);

  useEffect(() => {
    void load();
  }, [load]);

  const handleIssue = async () => {
    setBusy(true);
    setErr(null);
    try {
      await mobileApiRequest(apiBaseUrl, "/api/v1/ecosystem/billing/licenses", {
        method: "POST",
        accessToken,
        body: { seat_limit: Number(seats) || 25 },
      });
      await load();
    } catch (e) {
      setErr(e instanceof MobileApiError ? e.message : "Failed to issue license.");
    } finally {
      setBusy(false);
    }
  };

  return (
    <SocionCard theme={theme}>
      <View style={styles.rowBetween}>
        <Text style={[styles.heading, { color: theme.textPrimary }]}>Enterprise Licenses ({licenses.length})</Text>
        <TouchableOpacity onPress={() => void load()}>
          <Text style={[styles.link, { color: theme.primary }]}>Refresh</Text>
        </TouchableOpacity>
      </View>
      <View style={styles.rowGap}>
        <TextInput
          style={[styles.input, { flex: 1, borderColor: theme.border, backgroundColor: theme.surfaceMuted, color: theme.textPrimary }]}
          value={seats}
          onChangeText={setSeats}
          placeholder="Seat limit (25)"
          placeholderTextColor={theme.textMuted}
        />
        <TouchableOpacity
          style={[styles.primaryBtn, { backgroundColor: theme.primary }, busy && styles.btnDisabled]}
          disabled={busy}
          onPress={() => void handleIssue()}
        >
          <Text style={styles.primaryBtnText}>{busy ? "Issuing..." : "Issue"}</Text>
        </TouchableOpacity>
      </View>
      {err ? <Text style={[styles.err, { color: theme.danger }]}>{err}</Text> : null}
      {licenses.slice(0, 4).map((l) => (
        <View key={l.id} style={[styles.listItem, { borderTopColor: theme.border }]}>
          <Text style={[styles.itemTitle, { color: theme.textPrimary }]}>{l.seat_limit} seats</Text>
          <Text style={[styles.itemSub, { color: theme.textMuted }]}>{l.status}</Text>
        </View>
      ))}
    </SocionCard>
  );
}

interface MobileAdminOrg {
  id: string;
  name: string;
  org_type?: string;
  status: string;
}

function AdminTenantsPanel({
  apiBaseUrl,
  accessToken,
}: {
  apiBaseUrl: string;
  accessToken: string;
}): React.ReactElement {
  const theme = useMobileTheme();
  const [orgs, setOrgs] = useState<MobileAdminOrg[]>([]);
  const [busyId, setBusyId] = useState<string | null>(null);
  const [err, setErr] = useState<string | null>(null);
  const [info, setInfo] = useState<string | null>(null);

  const load = useCallback(async () => {
    setErr(null);
    try {
      const data = await mobileApiRequest<MobileAdminOrg[]>(
        apiBaseUrl,
        "/api/v1/admin/organizations",
        { accessToken },
      );
      setOrgs(Array.isArray(data) ? data : []);
    } catch (e) {
      setErr(e instanceof MobileApiError ? e.message : "Failed to load organizations.");
    }
  }, [apiBaseUrl, accessToken]);

  useEffect(() => {
    void load();
  }, [load]);

  const handleToggleStatus = (org: MobileAdminOrg) => {
    const isSuspended = org.status === "SUSPENDED";
    const actionLabel = isSuspended ? "Reinstate" : "Suspend";
    Alert.alert(
      `${actionLabel} "${org.name}"?`,
      isSuspended
        ? "This will restore workspace access for members of this organization."
        : "This will temporarily suspend workspace access for this organization.",
      [
        { text: "Cancel", style: "cancel" },
        {
          text: actionLabel,
          style: isSuspended ? "default" : "destructive",
          onPress: () =>
            void (async () => {
              setBusyId(org.id);
              setErr(null);
              setInfo(null);
              try {
                await mobileApiRequest(
                  apiBaseUrl,
                  `/api/v1/organizations/${org.id}/${isSuspended ? "reinstate" : "suspend"}`,
                  {
                    method: "POST",
                    accessToken,
                    organizationId: org.id,
                    includeIdempotencyKey: true,
                  },
                );
                setInfo(`"${org.name}" ${isSuspended ? "reinstated" : "suspended"}.`);
                await load();
              } catch (e) {
                setErr(e instanceof MobileApiError ? e.message : "Action failed.");
              } finally {
                setBusyId(null);
              }
            })(),
        },
      ],
    );
  };

  return (
    <SocionCard theme={theme}>
      <View style={styles.rowBetween}>
        <Text style={[styles.heading, { color: theme.textPrimary }]}>
          Organizations &amp; Partners ({orgs.length})
        </Text>
        <TouchableOpacity onPress={() => void load()}>
          <Text style={[styles.link, { color: theme.primary }]}>Refresh</Text>
        </TouchableOpacity>
      </View>
      {err ? <Text style={[styles.err, { color: theme.danger }]}>{err}</Text> : null}
      {info ? <Text style={[styles.stat, { color: theme.success }]}>{info}</Text> : null}
      {orgs.length === 0 ? (
        <Text style={[styles.itemSub, { color: theme.textMuted }]}>No organizations loaded.</Text>
      ) : (
        orgs.slice(0, 10).map((org) => {
          const isSuspended = org.status === "SUSPENDED";
          return (
            <View key={org.id} style={[styles.listItem, { borderTopColor: theme.border }]}>
              <View style={styles.rowBetween}>
                <Text style={[styles.itemTitle, { color: theme.textPrimary, flex: 1 }]}>
                  {org.name}
                </Text>
                <SocionBadge
                  theme={theme}
                  label={org.status}
                  tone={isSuspended ? "danger" : org.status === "ACTIVE" ? "success" : "neutral"}
                />
              </View>
              <View style={styles.rowBetween}>
                <Text style={[styles.itemSub, { color: theme.textMuted }]}>
                  {org.org_type || "STANDARD"}
                </Text>
                <TouchableOpacity
                  disabled={busyId === org.id}
                  onPress={() => handleToggleStatus(org)}
                >
                  <Text
                    style={[
                      styles.link,
                      { color: isSuspended ? theme.success : theme.danger },
                    ]}
                  >
                    {busyId === org.id ? "Working..." : isSuspended ? "Reinstate" : "Suspend"}
                  </Text>
                </TouchableOpacity>
              </View>
            </View>
          );
        })
      )}
    </SocionCard>
  );
}

function AdminComplianceExportPanel({
  apiBaseUrl,
  accessToken,
}: {
  apiBaseUrl: string;
  accessToken: string;
}): React.ReactElement {
  const theme = useMobileTheme();
  const [exportsList, setExportsList] = useState<Array<{ id: string; export_type: string; status: string }>>([]);
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState<string | null>(null);

  const load = useCallback(async () => {
    setErr(null);
    try {
      const data = await mobileApiRequest<Array<{ id: string; export_type: string; status: string }>>(
        apiBaseUrl,
        "/api/v1/platform/compliance/exports",
        { accessToken },
      );
      setExportsList(Array.isArray(data) ? data : []);
    } catch (e) {
      setErr(e instanceof MobileApiError ? e.message : "Failed to load compliance exports.");
    }
  }, [apiBaseUrl, accessToken]);

  useEffect(() => {
    void load();
  }, [load]);

  const triggerExport = async () => {
    setBusy(true);
    setErr(null);
    try {
      await mobileApiRequest(apiBaseUrl, "/api/v1/platform/compliance/exports", {
        method: "POST",
        accessToken,
        body: { export_type: "GDPR_AUDIT" },
      });
      await load();
    } catch (e) {
      setErr(e instanceof MobileApiError ? e.message : "Failed to trigger GDPR export.");
    } finally {
      setBusy(false);
    }
  };

  return (
    <SocionCard theme={theme}>
      <View style={styles.rowBetween}>
        <Text style={[styles.heading, { color: theme.textPrimary }]}>GDPR Compliance Exports ({exportsList.length})</Text>
        <TouchableOpacity onPress={() => void load()}>
          <Text style={[styles.link, { color: theme.primary }]}>Refresh</Text>
        </TouchableOpacity>
      </View>
      <TouchableOpacity
        style={[styles.primaryBtn, { backgroundColor: theme.primary }, busy && styles.btnDisabled]}
        disabled={busy}
        onPress={() => void triggerExport()}
      >
        <Text style={styles.primaryBtnText}>{busy ? "Generating..." : "Trigger GDPR Export"}</Text>
      </TouchableOpacity>
      {err ? <Text style={[styles.err, { color: theme.danger }]}>{err}</Text> : null}
      {exportsList.slice(0, 4).map((ex) => (
        <View key={ex.id} style={[styles.listItem, { borderTopColor: theme.border }]}>
          <Text style={[styles.itemTitle, { color: theme.textPrimary }]}>{ex.export_type}</Text>
          <Text style={[styles.itemSub, { color: theme.textMuted }]}>{ex.status}</Text>
        </View>
      ))}
    </SocionCard>
  );
}

interface MobileServiceConnection {
  service_key: string;
  display_name: string;
  category: string;
  mode: string;
  is_enabled: boolean;
  effective_source?: string;
  last_test_status?: string | null;
}

function AdminServiceConnectionsPanel({
  apiBaseUrl,
  accessToken,
}: {
  apiBaseUrl: string;
  accessToken: string;
}): React.ReactElement {
  const theme = useMobileTheme();
  const [services, setServices] = useState<MobileServiceConnection[]>([]);
  const [busyKey, setBusyKey] = useState<string | null>(null);
  const [editingSvc, setEditingSvc] = useState<MobileServiceConnection | null>(null);
  const [modeDraft, setModeDraft] = useState<"SANDBOX" | "LIVE">("SANDBOX");
  const [enabledDraft, setEnabledDraft] = useState(true);
  const [cfgDraft, setCfgDraft] = useState<Record<string, string>>({});
  const [primarySecret, setPrimarySecret] = useState("");
  const [secondarySecret, setSecondarySecret] = useState("");
  const [feedback, setFeedback] = useState<string | null>(null);
  const [err, setErr] = useState<string | null>(null);

  const openEditor = (svc: MobileServiceConnection) => {
    setEditingSvc(svc);
    setModeDraft(svc.mode === "LIVE" ? "LIVE" : "SANDBOX");
    setEnabledDraft(Boolean(svc.is_enabled));
    const initial: Record<string, string> = {};
    const srcCfg = (svc as unknown as { config_json?: Record<string, unknown> }).config_json ?? {};
    const fields = (svc as unknown as { fields?: Array<{ key: string }> }).fields ?? [];
    for (const f of fields) {
      initial[f.key] = srcCfg[f.key] != null ? String(srcCfg[f.key]) : "";
    }
    setCfgDraft(initial);
    setPrimarySecret("");
    setSecondarySecret("");
    setErr(null);
    setFeedback(null);
  };

  const handleSave = async () => {
    if (!editingSvc) return;
    setBusyKey(editingSvc.service_key);
    setErr(null);
    setFeedback(null);
    try {
      await mobileApiRequest(
        apiBaseUrl,
        `/api/v1/integrations/admin/service-connections/${encodeURIComponent(editingSvc.service_key)}`,
        {
          method: "PUT",
          accessToken,
          body: {
            mode: modeDraft,
            is_enabled: enabledDraft,
            config_json: cfgDraft,
            primary_secret: primarySecret.trim() || null,
            secondary_secret: secondarySecret.trim() || null,
          },
        },
      );
      setFeedback(`Saved AES-256-GCM config for ${editingSvc.display_name}.`);
      setEditingSvc(null);
      setPrimarySecret("");
      setSecondarySecret("");
      await load();
    } catch (e) {
      setErr(e instanceof MobileApiError ? e.message : `Failed to save ${editingSvc.service_key}.`);
    } finally {
      setBusyKey(null);
    }
  };

  const load = useCallback(async () => {
    setErr(null);
    try {
      const data = await mobileApiRequest<MobileServiceConnection[]>(
        apiBaseUrl,
        "/api/v1/integrations/admin/service-connections",
        { accessToken },
      );
      setServices(Array.isArray(data) ? data : []);
    } catch (e) {
      setErr(e instanceof MobileApiError ? e.message : "Failed to load service connections.");
    }
  }, [apiBaseUrl, accessToken]);

  useEffect(() => {
    void load();
  }, [load]);

  const handleTest = async (serviceKey: string) => {
    setBusyKey(serviceKey);
    setErr(null);
    setFeedback(null);
    try {
      const res = await mobileApiRequest<{ last_test_status?: string; last_test_message?: string }>(
        apiBaseUrl,
        `/api/v1/integrations/admin/service-connections/${encodeURIComponent(serviceKey)}/test`,
        { method: "POST", accessToken },
      );
      setFeedback(`${serviceKey}: ${res?.last_test_status ?? "TESTED"} — ${res?.last_test_message ?? "OK"}`);
      await load();
    } catch (e) {
      setErr(e instanceof MobileApiError ? e.message : `Failed to test ${serviceKey}.`);
    } finally {
      setBusyKey(null);
    }
  };

  return (
    <SocionCard theme={theme}>
      <View style={styles.rowBetween}>
        <Text style={[styles.heading, { color: theme.textPrimary }]}>
          Service Connections ({services.length})
        </Text>
        <TouchableOpacity
          accessibilityRole="button"
          accessibilityLabel="Refresh service connections"
          onPress={() => void load()}
          style={{
            width: 34,
            height: 34,
            borderRadius: 8,
            borderWidth: 1,
            borderColor: theme.border,
            alignItems: "center",
            justifyContent: "center",
          }}
        >
          <Text style={[styles.link, { color: theme.primary, fontSize: 15 }]}>↻</Text>
        </TouchableOpacity>
      </View>
      <Text style={[styles.meta, { color: theme.textSecondary }]}>
        Manage OAuth, SMTP, Twilio/MSG91 SMS OTP, AI API keys, Apple SSO, S3 Storage, Telephony, Stripe/Razorpay, Security, CI/CD, and Expo EAS in the AES-256-GCM vault (write-only secrets).
      </Text>
      {err ? <Text style={styles.err}>{err}</Text> : null}
      {feedback ? <Text style={[styles.stat, { color: theme.primary }]}>{feedback}</Text> : null}
      {editingSvc ? (
        <View style={[styles.listItem, { borderTopColor: theme.border, gap: 8 }]}>
          <View style={styles.rowBetween}>
            <Text style={[styles.itemTitle, { color: theme.textPrimary }]}>
              Configure {editingSvc.display_name}
            </Text>
            <TouchableOpacity onPress={() => setEditingSvc(null)}>
              <Text style={[styles.link, { color: theme.textMuted }]}>Cancel</Text>
            </TouchableOpacity>
          </View>
          <View style={{ flexDirection: "row", gap: 8 }}>
            <TouchableOpacity onPress={() => setModeDraft(modeDraft === "LIVE" ? "SANDBOX" : "LIVE")}>
              <Text style={[styles.link, { color: theme.primary }]}>
                Mode: {modeDraft} (tap to toggle)
              </Text>
            </TouchableOpacity>
            <TouchableOpacity onPress={() => setEnabledDraft((v) => !v)}>
              <Text style={[styles.link, { color: theme.primary }]}>
                {enabledDraft ? "Enabled" : "Disabled"} (tap to toggle)
              </Text>
            </TouchableOpacity>
          </View>
          {((editingSvc as unknown as { fields?: Array<{ key: string; label: string; placeholder?: string }> }).fields ?? []).map((f) => (
            <TextInput
              key={f.key}
              value={cfgDraft[f.key] ?? ""}
              onChangeText={(val) => setCfgDraft((prev) => ({ ...prev, [f.key]: val }))}
              placeholder={f.placeholder || f.label}
              placeholderTextColor={theme.textMuted}
              autoCapitalize="none"
              style={[styles.input, { color: theme.textPrimary, borderColor: theme.border }]}
            />
          ))}
          {(editingSvc as unknown as { primary_secret_label?: string | null }).primary_secret_label ? (
            <TextInput
              value={primarySecret}
              onChangeText={setPrimarySecret}
              placeholder={`${(editingSvc as unknown as { primary_secret_label?: string }).primary_secret_label} (write-only)`}
              placeholderTextColor={theme.textMuted}
              secureTextEntry
              autoCapitalize="none"
              style={[styles.input, { color: theme.textPrimary, borderColor: theme.border }]}
            />
          ) : null}
          {(editingSvc as unknown as { secondary_secret_label?: string | null }).secondary_secret_label ? (
            <TextInput
              value={secondarySecret}
              onChangeText={setSecondarySecret}
              placeholder={`${(editingSvc as unknown as { secondary_secret_label?: string }).secondary_secret_label} (write-only)`}
              placeholderTextColor={theme.textMuted}
              secureTextEntry
              autoCapitalize="none"
              style={[styles.input, { color: theme.textPrimary, borderColor: theme.border }]}
            />
          ) : null}
          <TouchableOpacity
            disabled={busyKey === editingSvc.service_key}
            onPress={() => void handleSave()}
            style={{
              backgroundColor: theme.primary,
              borderRadius: 10,
              paddingVertical: 11,
              alignItems: "center",
              opacity: busyKey === editingSvc.service_key ? 0.6 : 1,
            }}
          >
            <Text style={{ color: "#FFFFFF", fontWeight: "700", fontSize: 13 }}>
              {busyKey === editingSvc.service_key ? "Saving..." : "Save to Encrypted Vault"}
            </Text>
          </TouchableOpacity>
        </View>
      ) : null}
      {services.map((svc) => (
        <View
          key={svc.service_key}
          style={[styles.listItem, { borderTopColor: theme.border }]}
        >
          <View style={styles.rowBetween}>
            <Text style={[styles.itemTitle, { color: theme.textPrimary }]}>
              {svc.display_name}
            </Text>
            <View style={{ flexDirection: "row", gap: 12 }}>
              <TouchableOpacity onPress={() => openEditor(svc)}>
                <Text style={[styles.link, { color: theme.primary }]}>Configure</Text>
              </TouchableOpacity>
              <TouchableOpacity
                disabled={busyKey === svc.service_key}
                onPress={() => void handleTest(svc.service_key)}
              >
                <Text style={[styles.link, { color: theme.primary }]}>
                  {busyKey === svc.service_key ? "Testing..." : "Test"}
                </Text>
              </TouchableOpacity>
            </View>
          </View>
          <Text style={[styles.itemSub, { color: theme.textSecondary }]}>
            {svc.category} · {svc.mode} · {svc.is_enabled ? "Enabled" : "Disabled"}
            {svc.last_test_status ? ` · ${svc.last_test_status}` : ""}
          </Text>
        </View>
      ))}
    </SocionCard>
  );
}

export function AdminMobileApp({
  apiBaseUrl,
  platform,
}: {
  apiBaseUrl: string;
  platform: MobilePlatformTarget;
}): React.ReactElement {
  const tabs: MobileTabDef[] = [
    {
      id: "health",
      label: "Platform Health",
      render: (s) => (
        <View style={styles.stack}>
          <MobileEndpointCard
            title="Platform Health"
            subtitle="API, DB, Redis & Celery status"
            apiBaseUrl={apiBaseUrl}
            path="/api/v1/health"
            accessToken={s.access_token}
          />
          <MobileEndpointCard
            title="Security Events"
            subtitle="SOC alerts & audit trail"
            apiBaseUrl={apiBaseUrl}
            path="/api/v1/platform/security/events"
            accessToken={s.access_token}
          />
          <AdminRoleSimulatorPanel apiBaseUrl={apiBaseUrl} accessToken={s.access_token} />
        </View>
      ),
    },
    {
      id: "tenants",
      label: "Tenants",
      render: (s) => (
        <View style={styles.stack}>
          <AdminTenantsPanel apiBaseUrl={apiBaseUrl} accessToken={s.access_token} />
          <AdminLicensePanel apiBaseUrl={apiBaseUrl} accessToken={s.access_token} />
        </View>
      ),
    },
    {
      id: "services",
      label: "Services",
      render: (s) => (
        <AdminServiceConnectionsPanel apiBaseUrl={apiBaseUrl} accessToken={s.access_token} />
      ),
    },
    {
      id: "audit",
      label: "Audit Center",
      render: (s) => (
        <View style={styles.stack}>
          <MobileEndpointCard
            title="Consolidated Audit Log"
            subtitle="Governance & compliance events"
            apiBaseUrl={apiBaseUrl}
            path="/api/v1/platform/audit-center"
            accessToken={s.access_token}
          />
          <AdminComplianceExportPanel apiBaseUrl={apiBaseUrl} accessToken={s.access_token} />
        </View>
      ),
    },
    {
      id: "security",
      label: "Security",
      render: (s) => (
        <MobileSecurityPanel apiBaseUrl={apiBaseUrl} accessToken={s.access_token} />
      ),
    },
  ];

  return (
    <MobileAuthScaffold
      title="SocionAI Admin"
      persona="admin"
      platform={platform}
      apiBaseUrl={apiBaseUrl}
      tabs={tabs}
    />
  );
}

const styles = StyleSheet.create({
  stack: { gap: 12 },
  card: {
    backgroundColor: "#FFFFFF",
    borderRadius: 10,
    padding: 14,
    borderWidth: 1,
    borderColor: "#CBD5E1",
    gap: 8,
  },
  rowBetween: { flexDirection: "row", justifyContent: "space-between", alignItems: "center" },
  rowGap: { flexDirection: "row", flexWrap: "wrap", alignItems: "center", gap: 8 },
  heading: { fontSize: 15, fontWeight: "700", color: "#0F172A" },
  meta: { fontSize: 12, color: "#475569" },
  stat: { fontSize: 13, fontWeight: "700", color: "#166534", marginTop: 2 },
  err: { fontSize: 12, color: "#94122C", fontWeight: "600", marginTop: 2 },
  link: { fontSize: 12, color: "#0F766E", fontWeight: "700" },
  input: {
    borderWidth: 1,
    borderColor: "#CBD5E1",
    borderRadius: 6,
    paddingHorizontal: 10,
    paddingVertical: 8,
    fontSize: 13,
    color: "#0F172A",
    backgroundColor: "#F8FAFC",
  },
  chipRow: { flexDirection: "row", flexWrap: "wrap", gap: 6 },
  chip: {
    borderWidth: 1,
    borderColor: "#CBD5E1",
    borderRadius: 6,
    paddingHorizontal: 10,
    paddingVertical: 6,
  },
  chipActive: {
    borderColor: "#0F766E",
    backgroundColor: "#0F766E",
  },
  chipText: { fontSize: 12, fontWeight: "600", color: "#475569" },
  chipTextActive: { color: "#FFFFFF" },
  primaryBtn: {
    backgroundColor: "#0F766E",
    borderRadius: 6,
    paddingHorizontal: 14,
    paddingVertical: 8,
    alignItems: "center",
  },
  dangerBtn: {
    backgroundColor: "#DC2626",
    borderRadius: 6,
    paddingHorizontal: 14,
    paddingVertical: 8,
    alignItems: "center",
  },
  btnDisabled: { opacity: 0.45 },
  primaryBtnText: { color: "#FFFFFF", fontSize: 12, fontWeight: "700" },
  listItem: {
    borderTopWidth: 1,
    borderTopColor: "#E2E8F0",
    paddingTop: 6,
    gap: 2,
  },
  itemTitle: { fontSize: 13, fontWeight: "600", color: "#0F172A" },
  itemSub: { fontSize: 11, color: "#64748B" },
});
