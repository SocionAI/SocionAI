import React, { useCallback, useEffect, useState } from "react";
import { StyleSheet, Text, TextInput, TouchableOpacity, View } from "react-native";
import { MobileApiError, type MobilePlatformTarget, mobileApiRequest } from "../apiClient";
import { type MobileAuthSession } from "../authHelpers";
import { MobileAuthScaffold, type MobileTabDef } from "../components/MobileAuthScaffold";
import { CustomerMobileShell } from "./customer/CustomerMobileShell";
import { MobileSecurityPanel } from "../components/MobileSecurityPanel";
import { SocionMobileTelephonyCard } from "../components/SocionMobileTelephonyCard";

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
    <View style={styles.card}>
      <View style={styles.rowBetween}>
        <Text style={styles.heading}>{title}</Text>
        <TouchableOpacity onPress={() => void load()}>
          <Text style={styles.link}>Refresh</Text>
        </TouchableOpacity>
      </View>
      <Text style={styles.meta}>{subtitle}</Text>
      {err ? <Text style={styles.err}>{err}</Text> : <Text style={styles.stat}>{summary}</Text>}
    </View>
  );
}

interface MobileTicketItem {
  id: string;
  subject: string;
  category: string;
  priority: string;
  status: string;
}

function CustomerTicketPanel({
  apiBaseUrl,
  accessToken,
  organizationId,
}: {
  apiBaseUrl: string;
  accessToken: string;
  organizationId?: string | null;
}): React.ReactElement {
  const [tickets, setTickets] = useState<MobileTicketItem[]>([]);
  const [subject, setSubject] = useState("");
  const [priority, setPriority] = useState("normal");
  const [busy, setBusy] = useState(false);
  const [msg, setMsg] = useState<string | null>(null);
  const [err, setErr] = useState<string | null>(null);

  const load = useCallback(async () => {
    setErr(null);
    try {
      const data = await mobileApiRequest<MobileTicketItem[]>(
        apiBaseUrl,
        "/api/v1/engagement/tickets",
        { accessToken, organizationId },
      );
      setTickets(Array.isArray(data) ? data : []);
    } catch (e) {
      setErr(e instanceof MobileApiError ? e.message : "Failed to load tickets.");
    }
  }, [apiBaseUrl, accessToken, organizationId]);

  useEffect(() => {
    void load();
  }, [load]);

  const handleCreate = async () => {
    if (!subject.trim()) return;
    setBusy(true);
    setErr(null);
    setMsg(null);
    try {
      await mobileApiRequest<MobileTicketItem>(apiBaseUrl, "/api/v1/engagement/tickets", {
        method: "POST",
        accessToken,
        organizationId,
        body: { subject: subject.trim(), category: "general", priority },
      });
      setSubject("");
      setMsg("Support ticket created.");
      await load();
    } catch (e) {
      setErr(e instanceof MobileApiError ? e.message : "Failed to create ticket.");
    } finally {
      setBusy(false);
    }
  };

  return (
    <View style={styles.card}>
      <View style={styles.rowBetween}>
        <Text style={styles.heading}>Support Tickets ({tickets.length})</Text>
        <TouchableOpacity onPress={() => void load()}>
          <Text style={styles.link}>Refresh</Text>
        </TouchableOpacity>
      </View>
      <Text style={styles.meta}>Create and track workspace help desk tickets</Text>
      <TextInput
        style={styles.input}
        value={subject}
        onChangeText={setSubject}
        placeholder="New ticket subject..."
        placeholderTextColor="#8B8379"
      />
      <View style={styles.rowGap}>
        {(["low", "normal", "high"] as const).map((p) => (
          <TouchableOpacity
            key={p}
            onPress={() => setPriority(p)}
            style={[styles.chip, priority === p && styles.chipActive]}
          >
            <Text style={[styles.chipText, priority === p && styles.chipTextActive]}>{p}</Text>
          </TouchableOpacity>
        ))}
        <TouchableOpacity
          style={[styles.primaryBtn, (!subject.trim() || busy) && styles.btnDisabled]}
          disabled={!subject.trim() || busy}
          onPress={() => void handleCreate()}
        >
          <Text style={styles.primaryBtnText}>{busy ? "Saving..." : "Submit"}</Text>
        </TouchableOpacity>
      </View>
      {msg ? <Text style={styles.stat}>{msg}</Text> : null}
      {err ? <Text style={styles.err}>{err}</Text> : null}
      {tickets.slice(0, 5).map((t) => (
        <View key={t.id} style={styles.listItem}>
          <Text style={styles.itemTitle}>{t.subject}</Text>
          <Text style={styles.itemSub}>
            {t.priority} · {t.status}
          </Text>
        </View>
      ))}
    </View>
  );
}

interface MobileVerificationDoc {
  id: string;
  doc_type: string;
  document_url: string;
  status: string;
}

function PartnerVerificationPanel({
  apiBaseUrl,
  accessToken,
  organizationId,
}: {
  apiBaseUrl: string;
  accessToken: string;
  organizationId?: string | null;
}): React.ReactElement {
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
    <View style={styles.card}>
      <View style={styles.rowBetween}>
        <Text style={styles.heading}>Partner KYC Docs ({docs.length})</Text>
        <TouchableOpacity onPress={() => void load()}>
          <Text style={styles.link}>Refresh</Text>
        </TouchableOpacity>
      </View>
      <TextInput
        style={styles.input}
        value={docType}
        onChangeText={setDocType}
        placeholder="Document type (e.g. business_license)"
        placeholderTextColor="#8B8379"
      />
      <TextInput
        style={styles.input}
        value={docUrl}
        onChangeText={setDocUrl}
        placeholder="https://storage.example.com/kyc.pdf"
        placeholderTextColor="#8B8379"
      />
      <TouchableOpacity
        style={[styles.primaryBtn, (!docUrl.trim() || busy) && styles.btnDisabled]}
        disabled={!docUrl.trim() || busy}
        onPress={() => void handleSubmit()}
      >
        <Text style={styles.primaryBtnText}>{busy ? "Submitting..." : "Submit KYC Doc"}</Text>
      </TouchableOpacity>
      {err ? <Text style={styles.err}>{err}</Text> : null}
      {docs.slice(0, 5).map((d) => (
        <View key={d.id} style={styles.listItem}>
          <Text style={styles.itemTitle}>{d.doc_type}</Text>
          <Text style={styles.itemSub}>{d.status}</Text>
        </View>
      ))}
    </View>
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
  const [rules, setRules] = useState<MobileAvailabilityItem[]>([]);
  const [staffName, setStaffName] = useState("");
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
            day_of_week: 1,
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
    <View style={styles.card}>
      <View style={styles.rowBetween}>
        <Text style={styles.heading}>Staff Availability ({rules.length})</Text>
        <TouchableOpacity onPress={() => void load()}>
          <Text style={styles.link}>Refresh</Text>
        </TouchableOpacity>
      </View>
      <TextInput
        style={styles.input}
        value={staffName}
        onChangeText={setStaffName}
        placeholder="Staff member name..."
        placeholderTextColor="#8B8379"
      />
      <View style={styles.rowGap}>
        <TextInput
          style={[styles.input, { flex: 1 }]}
          value={startTime}
          onChangeText={setStartTime}
          placeholder="09:00"
          placeholderTextColor="#8B8379"
        />
        <TextInput
          style={[styles.input, { flex: 1 }]}
          value={endTime}
          onChangeText={setEndTime}
          placeholder="17:00"
          placeholderTextColor="#8B8379"
        />
        <TouchableOpacity
          style={[styles.primaryBtn, (!staffName.trim() || busy) && styles.btnDisabled]}
          disabled={!staffName.trim() || busy}
          onPress={() => void handleAdd()}
        >
          <Text style={styles.primaryBtnText}>{busy ? "Adding..." : "Add"}</Text>
        </TouchableOpacity>
      </View>
      {err ? <Text style={styles.err}>{err}</Text> : null}
      {rules.slice(0, 5).map((r) => (
        <View key={r.id} style={styles.listItem}>
          <Text style={styles.itemTitle}>{r.staff_name}</Text>
          <Text style={styles.itemSub}>
            Day {r.day_of_week} · {r.start_time_hhmm}–{r.end_time_hhmm}
          </Text>
        </View>
      ))}
    </View>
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
    <View style={styles.card}>
      <View style={styles.rowBetween}>
        <Text style={styles.heading}>Directory NAP Sync ({listings.length})</Text>
        <TouchableOpacity onPress={() => void load()}>
          <Text style={styles.link}>Refresh</Text>
        </TouchableOpacity>
      </View>
      <TextInput
        style={styles.input}
        value={directoryKey}
        onChangeText={setDirectoryKey}
        placeholder="Directory key (google_business, yelp, apple_maps)"
        placeholderTextColor="#8B8379"
      />
      <TextInput
        style={styles.input}
        value={businessName}
        onChangeText={setBusinessName}
        placeholder="Business Name"
        placeholderTextColor="#8B8379"
      />
      <TextInput
        style={styles.input}
        value={phone}
        onChangeText={setPhone}
        placeholder="Phone (+1-555-0100)"
        placeholderTextColor="#8B8379"
      />
      <TouchableOpacity
        style={[styles.primaryBtn, (!businessName.trim() || busy) && styles.btnDisabled]}
        disabled={!businessName.trim() || busy}
        onPress={() => void handleSync()}
      >
        <Text style={styles.primaryBtnText}>{busy ? "Syncing..." : "Sync Listing"}</Text>
      </TouchableOpacity>
      {err ? <Text style={styles.err}>{err}</Text> : null}
      {listings.slice(0, 5).map((l) => (
        <View key={l.id} style={styles.listItem}>
          <Text style={styles.itemTitle}>
            {l.directory_key}: {l.business_name}
          </Text>
          <Text style={styles.itemSub}>{l.sync_status}</Text>
        </View>
      ))}
    </View>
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
    <View style={styles.card}>
      <Text style={styles.heading}>RBAC Role Simulator</Text>
      <Text style={styles.meta}>Evaluate effective permissions across scopes</Text>
      <View style={styles.rowGap}>
        {(["tenant", "platform", "business"] as const).map((s) => (
          <TouchableOpacity
            key={s}
            onPress={() => setScope(s)}
            style={[styles.chip, scope === s && styles.chipActive]}
          >
            <Text style={[styles.chipText, scope === s && styles.chipTextActive]}>{s}</Text>
          </TouchableOpacity>
        ))}
      </View>
      <View style={styles.rowGap}>
        <TextInput
          style={[styles.input, { flex: 1 }]}
          value={role}
          onChangeText={setRole}
          placeholder="Role (e.g. org_admin)"
          placeholderTextColor="#8B8379"
        />
        <TouchableOpacity
          style={[styles.primaryBtn, (!role.trim() || busy) && styles.btnDisabled]}
          disabled={!role.trim() || busy}
          onPress={() => void runSimulation()}
        >
          <Text style={styles.primaryBtnText}>{busy ? "Running..." : "Simulate"}</Text>
        </TouchableOpacity>
      </View>
      {err ? <Text style={styles.err}>{err}</Text> : null}
      {result ? (
        <View style={styles.listItem}>
          <Text style={styles.stat}>
            {result.role} ({result.scope}): {result.granted_count}/{result.total_evaluated} granted
          </Text>
          {result.results.slice(0, 6).map((r) => (
            <Text key={r.permission} style={styles.itemSub}>
              {r.allowed ? "ALLOW" : "DENY"} · {r.permission}
            </Text>
          ))}
        </View>
      ) : null}
    </View>
  );
}

interface MobileWorkflowItem {
  id: string;
  name: string;
  trigger_type: string;
  is_active: boolean;
}

function CustomerEcosystemPanel({
  apiBaseUrl,
  accessToken,
  organizationId,
}: {
  apiBaseUrl: string;
  accessToken: string;
  organizationId?: string | null;
}): React.ReactElement {
  const [workflows, setWorkflows] = useState<MobileWorkflowItem[]>([]);
  const [wfName, setWfName] = useState("");
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState<string | null>(null);

  const load = useCallback(async () => {
    setErr(null);
    try {
      const data = await mobileApiRequest<MobileWorkflowItem[]>(
        apiBaseUrl,
        "/api/v1/ecosystem/workflows",
        { accessToken, organizationId },
      );
      setWorkflows(Array.isArray(data) ? data : []);
    } catch (e) {
      setErr(e instanceof MobileApiError ? e.message : "Failed to load workflows.");
    }
  }, [apiBaseUrl, accessToken, organizationId]);

  useEffect(() => {
    void load();
  }, [load]);

  const handleCreate = async () => {
    if (!wfName.trim()) return;
    setBusy(true);
    setErr(null);
    try {
      await mobileApiRequest<MobileWorkflowItem>(apiBaseUrl, "/api/v1/ecosystem/workflows", {
        method: "POST",
        accessToken,
        organizationId,
        body: { name: wfName.trim(), trigger_type: "WEBHOOK", nodes_json: [], edges_json: [] },
      });
      setWfName("");
      await load();
    } catch (e) {
      setErr(e instanceof MobileApiError ? e.message : "Failed to create workflow.");
    } finally {
      setBusy(false);
    }
  };

  return (
    <View style={styles.card}>
      <View style={styles.rowBetween}>
        <Text style={styles.heading}>Visual Workflows ({workflows.length})</Text>
        <TouchableOpacity onPress={() => void load()}>
          <Text style={styles.link}>Refresh</Text>
        </TouchableOpacity>
      </View>
      <View style={styles.rowGap}>
        <TextInput
          style={[styles.input, { flex: 1 }]}
          value={wfName}
          onChangeText={setWfName}
          placeholder="New workflow name..."
          placeholderTextColor="#8B8379"
        />
        <TouchableOpacity
          style={[styles.primaryBtn, (!wfName.trim() || busy) && styles.btnDisabled]}
          disabled={!wfName.trim() || busy}
          onPress={() => void handleCreate()}
        >
          <Text style={styles.primaryBtnText}>{busy ? "Saving..." : "Add"}</Text>
        </TouchableOpacity>
      </View>
      {err ? <Text style={styles.err}>{err}</Text> : null}
      {workflows.slice(0, 4).map((w) => (
        <View key={w.id} style={styles.listItem}>
          <Text style={styles.itemTitle}>{w.name}</Text>
          <Text style={styles.itemSub}>
            {w.trigger_type} · {w.is_active ? "ACTIVE" : "PAUSED"}
          </Text>
        </View>
      ))}
    </View>
  );
}

const PUBLISHING_PLATFORMS = [
  { key: "linkedin", label: "LinkedIn" },
  { key: "meta", label: "Meta" },
  { key: "x", label: "X" },
  { key: "google_business", label: "GBP" },
  { key: "youtube", label: "YouTube" },
  { key: "pinterest", label: "Pinterest" },
] as const;

function CustomerPublishingPanel({
  apiBaseUrl,
  accessToken,
  organizationId,
}: {
  apiBaseUrl: string;
  accessToken: string;
  organizationId?: string | null;
}): React.ReactElement {
  const [posts, setPosts] = useState<
    Array<{ id: string; content?: string; status?: string; platform?: string }>
  >([]);
  const [content, setContent] = useState("");
  const [platform, setPlatform] = useState<string>("linkedin");
  const [scheduleMode, setScheduleMode] = useState<"DRAFT" | "SCHEDULED">("DRAFT");
  const [scheduledAt, setScheduledAt] = useState("");
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState<string | null>(null);

  const load = useCallback(async () => {
    setErr(null);
    try {
      const data = await mobileApiRequest<
        Array<{ id: string; content?: string; status?: string; platform?: string }>
      >(apiBaseUrl, "/api/v1/publishing/posts", { accessToken, organizationId });
      setPosts(Array.isArray(data) ? data : []);
    } catch (e) {
      setErr(e instanceof MobileApiError ? e.message : "Failed to load posts.");
    }
  }, [apiBaseUrl, accessToken, organizationId]);

  useEffect(() => {
    void load();
  }, [load]);

  const handlePublish = async () => {
    if (!content.trim()) return;
    if (scheduleMode === "SCHEDULED" && !scheduledAt.trim()) {
      setErr("Enter an ISO schedule timestamp (e.g. 2026-12-28T10:00:00Z) or save as Draft.");
      return;
    }
    setBusy(true);
    setErr(null);
    try {
      await mobileApiRequest(apiBaseUrl, "/api/v1/publishing/posts", {
        method: "POST",
        accessToken,
        organizationId,
        body: {
          content: content.trim(),
          platform,
          status: scheduleMode,
          ...(scheduleMode === "SCHEDULED" && scheduledAt.trim()
            ? { scheduled_at: scheduledAt.trim() }
            : {}),
        },
      });
      setContent("");
      setScheduledAt("");
      await load();
    } catch (e) {
      setErr(e instanceof MobileApiError ? e.message : "Failed to create post.");
    } finally {
      setBusy(false);
    }
  };

  return (
    <View style={styles.card}>
      <View style={styles.rowBetween}>
        <Text style={styles.heading}>Post Composer &amp; Queue ({posts.length})</Text>
        <TouchableOpacity onPress={() => void load()}>
          <Text style={styles.link}>Refresh</Text>
        </TouchableOpacity>
      </View>
      <View style={styles.chipRow}>
        {PUBLISHING_PLATFORMS.map((p) => (
          <TouchableOpacity
            key={p.key}
            style={[styles.chip, platform === p.key && styles.chipActive]}
            onPress={() => setPlatform(p.key)}
          >
            <Text style={[styles.chipText, platform === p.key && styles.chipTextActive]}>
              {p.label}
            </Text>
          </TouchableOpacity>
        ))}
      </View>
      <TextInput
        style={styles.input}
        value={content}
        onChangeText={setContent}
        placeholder="Compose social post..."
        placeholderTextColor="#8B8379"
      />
      <View style={styles.chipRow}>
        {(["DRAFT", "SCHEDULED"] as const).map((m) => (
          <TouchableOpacity
            key={m}
            style={[styles.chip, scheduleMode === m && styles.chipActive]}
            onPress={() => setScheduleMode(m)}
          >
            <Text style={[styles.chipText, scheduleMode === m && styles.chipTextActive]}>{m}</Text>
          </TouchableOpacity>
        ))}
      </View>
      {scheduleMode === "SCHEDULED" ? (
        <TextInput
          style={styles.input}
          value={scheduledAt}
          onChangeText={setScheduledAt}
          placeholder="Schedule ISO (e.g. 2026-12-28T10:00:00Z)"
          placeholderTextColor="#8B8379"
        />
      ) : null}
      <TouchableOpacity
        style={[styles.primaryBtn, (!content.trim() || busy) && styles.btnDisabled]}
        disabled={!content.trim() || busy}
        onPress={() => void handlePublish()}
      >
        <Text style={styles.primaryBtnText}>
          {busy ? "Saving..." : scheduleMode === "SCHEDULED" ? "Schedule Post" : "Save Post Draft"}
        </Text>
      </TouchableOpacity>
      {err ? <Text style={styles.err}>{err}</Text> : null}
      {posts.slice(0, 4).map((p) => (
        <View key={p.id} style={styles.listItem}>
          <Text style={styles.itemTitle}>{p.content || "Scheduled Post"}</Text>
          <Text style={styles.itemSub}>
            {(p.platform || platform).toUpperCase()} · {p.status || "DRAFT"}
          </Text>
        </View>
      ))}
    </View>
  );
}

function CustomerCrmLeadPanel({
  apiBaseUrl,
  accessToken,
  organizationId,
}: {
  apiBaseUrl: string;
  accessToken: string;
  organizationId?: string | null;
}): React.ReactElement {
  const [leads, setLeads] = useState<Array<{ id: string; full_name?: string; email?: string; status?: string }>>([]);
  const [leadName, setLeadName] = useState("");
  const [leadEmail, setLeadEmail] = useState("");
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState<string | null>(null);

  const load = useCallback(async () => {
    setErr(null);
    try {
      const data = await mobileApiRequest<Array<{ id: string; full_name?: string; email?: string; status?: string }>>(
        apiBaseUrl,
        "/api/v1/crm/leads",
        { accessToken, organizationId },
      );
      setLeads(Array.isArray(data) ? data : []);
    } catch (e) {
      setErr(e instanceof MobileApiError ? e.message : "Failed to load leads.");
    }
  }, [apiBaseUrl, accessToken, organizationId]);

  useEffect(() => {
    void load();
  }, [load]);

  const handleCreate = async () => {
    if (!leadName.trim() || !leadEmail.trim()) return;
    setBusy(true);
    setErr(null);
    try {
      await mobileApiRequest(apiBaseUrl, "/api/v1/crm/leads", {
        method: "POST",
        accessToken,
        organizationId,
        body: { full_name: leadName.trim(), email: leadEmail.trim(), source: "MOBILE" },
      });
      setLeadName("");
      setLeadEmail("");
      await load();
    } catch (e) {
      setErr(e instanceof MobileApiError ? e.message : "Failed to create lead.");
    } finally {
      setBusy(false);
    }
  };

  return (
    <View style={styles.card}>
      <View style={styles.rowBetween}>
        <Text style={styles.heading}>CRM Leads ({leads.length})</Text>
        <TouchableOpacity onPress={() => void load()}>
          <Text style={styles.link}>Refresh</Text>
        </TouchableOpacity>
      </View>
      <TextInput
        style={styles.input}
        value={leadName}
        onChangeText={setLeadName}
        placeholder="Lead full name..."
        placeholderTextColor="#8B8379"
      />
      <TextInput
        style={styles.input}
        value={leadEmail}
        onChangeText={setLeadEmail}
        placeholder="lead@company.com"
        placeholderTextColor="#8B8379"
      />
      <TouchableOpacity
        style={[styles.primaryBtn, (!leadName.trim() || !leadEmail.trim() || busy) && styles.btnDisabled]}
        disabled={!leadName.trim() || !leadEmail.trim() || busy}
        onPress={() => void handleCreate()}
      >
        <Text style={styles.primaryBtnText}>{busy ? "Adding..." : "Add Lead"}</Text>
      </TouchableOpacity>
      {err ? <Text style={styles.err}>{err}</Text> : null}
      {leads.slice(0, 4).map((l) => (
        <View key={l.id} style={styles.listItem}>
          <Text style={styles.itemTitle}>{l.full_name || l.email || "Lead"}</Text>
          <Text style={styles.itemSub}>{l.status || "NEW"}</Text>
        </View>
      ))}
    </View>
  );
}

function CustomerInboxPanel({
  apiBaseUrl,
  accessToken,
  organizationId,
}: {
  apiBaseUrl: string;
  accessToken: string;
  organizationId?: string | null;
}): React.ReactElement {
  const [threads, setThreads] = useState<
    Array<{ id: string; subject?: string; platform?: string; channel?: string; status?: string }>
  >([]);
  const [selectedThreadId, setSelectedThreadId] = useState<string | null>(null);
  const [replyText, setReplyText] = useState("");
  const [channelAddr, setChannelAddr] = useState("");
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState<string | null>(null);

  const load = useCallback(async () => {
    setErr(null);
    try {
      const data = await mobileApiRequest<
        | Array<{ id: string; subject?: string; platform?: string; channel?: string; status?: string }>
        | { items?: Array<{ id: string; subject?: string; platform?: string; channel?: string; status?: string }> }
      >(apiBaseUrl, "/api/v1/inbox/conversations", { accessToken, organizationId });
      const items = Array.isArray(data) ? data : Array.isArray(data?.items) ? data.items : [];
      setThreads(items);
    } catch (e) {
      setErr(e instanceof MobileApiError ? e.message : "Failed to load inbox threads.");
    }
  }, [apiBaseUrl, accessToken, organizationId]);

  useEffect(() => {
    void load();
  }, [load]);

  const handleConnectProvider = async () => {
    if (!channelAddr.trim()) return;
    setBusy(true);
    setErr(null);
    try {
      await mobileApiRequest(apiBaseUrl, "/api/v1/ecosystem/inbox/providers", {
        method: "POST",
        accessToken,
        organizationId,
        body: { provider: "IMAP_SMTP", channel_address: channelAddr.trim() },
      });
      setChannelAddr("");
      await load();
    } catch (e) {
      setErr(e instanceof MobileApiError ? e.message : "Failed to connect inbox channel.");
    } finally {
      setBusy(false);
    }
  };

  const handleSendReply = async () => {
    if (!selectedThreadId || !replyText.trim()) return;
    setBusy(true);
    setErr(null);
    try {
      await mobileApiRequest(
        apiBaseUrl,
        `/api/v1/inbox/conversations/${selectedThreadId}/reply`,
        {
          method: "POST",
          accessToken,
          organizationId,
          body: { body_text: replyText.trim() },
        },
      );
      setReplyText("");
      setSelectedThreadId(null);
      await load();
    } catch (e) {
      setErr(e instanceof MobileApiError ? e.message : "Failed to send reply.");
    } finally {
      setBusy(false);
    }
  };

  return (
    <View style={styles.card}>
      <View style={styles.rowBetween}>
        <Text style={styles.heading}>Unified Inbox ({threads.length})</Text>
        <TouchableOpacity onPress={() => void load()}>
          <Text style={styles.link}>Refresh</Text>
        </TouchableOpacity>
      </View>
      <View style={styles.rowGap}>
        <TextInput
          style={[styles.input, { flex: 1 }]}
          value={channelAddr}
          onChangeText={setChannelAddr}
          placeholder="support@socionai.com"
          placeholderTextColor="#8B8379"
        />
        <TouchableOpacity
          style={[styles.primaryBtn, (!channelAddr.trim() || busy) && styles.btnDisabled]}
          disabled={!channelAddr.trim() || busy}
          onPress={() => void handleConnectProvider()}
        >
          <Text style={styles.primaryBtnText}>{busy ? "Linking..." : "Link"}</Text>
        </TouchableOpacity>
      </View>
      {err ? <Text style={styles.err}>{err}</Text> : null}
      {threads.slice(0, 5).map((t) => {
        const isSelected = selectedThreadId === t.id;
        return (
          <View key={t.id} style={styles.listItem}>
            <View style={styles.rowBetween}>
              <View style={{ flex: 1 }}>
                <Text style={styles.itemTitle}>
                  {t.subject || t.platform || t.channel || "Inbox Thread"}
                </Text>
                <Text style={styles.itemSub}>{t.status || "OPEN"}</Text>
              </View>
              <TouchableOpacity onPress={() => setSelectedThreadId(isSelected ? null : t.id)}>
                <Text style={styles.link}>{isSelected ? "Cancel" : "Reply"}</Text>
              </TouchableOpacity>
            </View>
            {isSelected ? (
              <View style={[styles.rowGap, { marginTop: 8 }]}>
                <TextInput
                  style={[styles.input, { flex: 1, marginBottom: 0 }]}
                  value={replyText}
                  onChangeText={setReplyText}
                  placeholder="Write reply..."
                  placeholderTextColor="#8B8379"
                />
                <TouchableOpacity
                  style={[styles.primaryBtn, (!replyText.trim() || busy) && styles.btnDisabled]}
                  disabled={!replyText.trim() || busy}
                  onPress={() => void handleSendReply()}
                >
                  <Text style={styles.primaryBtnText}>{busy ? "..." : "Send"}</Text>
                </TouchableOpacity>
              </View>
            ) : null}
          </View>
        );
      })}
    </View>
  );
}

function CustomerApprovalsPanel({
  apiBaseUrl,
  accessToken,
  organizationId,
}: {
  apiBaseUrl: string;
  accessToken: string;
  organizationId?: string | null;
}): React.ReactElement {
  const [tasks, setTasks] = useState<
    Array<{
      id: string;
      instance_id: string;
      content_title?: string;
      platform?: string;
      status?: string;
    }>
  >([]);
  const [comment, setComment] = useState("");
  const [busyId, setBusyId] = useState<string | null>(null);
  const [err, setErr] = useState<string | null>(null);

  const load = useCallback(async () => {
    setErr(null);
    try {
      const data = await mobileApiRequest<
        Array<{
          id: string;
          instance_id: string;
          content_title?: string;
          platform?: string;
          status?: string;
        }>
      >(apiBaseUrl, "/api/v1/approvals/tasks?category=pending_my_approval", {
        accessToken,
        organizationId,
      });
      setTasks(Array.isArray(data) ? data : []);
    } catch (e) {
      setErr(e instanceof MobileApiError ? e.message : "Failed to load pending approvals.");
    }
  }, [apiBaseUrl, accessToken, organizationId]);

  useEffect(() => {
    void load();
  }, [load]);

  const handleDecision = async (
    task: { id: string; instance_id: string },
    action: "APPROVE" | "REJECT",
  ) => {
    setBusyId(task.id);
    setErr(null);
    try {
      await mobileApiRequest(apiBaseUrl, `/api/v1/approvals/instances/${task.instance_id}/act`, {
        method: "POST",
        accessToken,
        organizationId,
        body: {
          action,
          task_id: task.id,
          ...(comment.trim() ? { comment: comment.trim() } : {}),
        },
      });
      setComment("");
      await load();
    } catch (e) {
      setErr(e instanceof MobileApiError ? e.message : `Failed to ${action.toLowerCase()} item.`);
    } finally {
      setBusyId(null);
    }
  };

  return (
    <View style={styles.card}>
      <View style={styles.rowBetween}>
        <Text style={styles.heading}>Pending Approvals ({tasks.length})</Text>
        <TouchableOpacity onPress={() => void load()}>
          <Text style={styles.link}>Refresh</Text>
        </TouchableOpacity>
      </View>
      <TextInput
        style={styles.input}
        value={comment}
        onChangeText={setComment}
        placeholder="Optional reviewer note..."
        placeholderTextColor="#8B8379"
      />
      {err ? <Text style={styles.err}>{err}</Text> : null}
      {tasks.length === 0 ? (
        <Text style={styles.itemSub}>No approvals waiting for your decision.</Text>
      ) : (
        tasks.slice(0, 5).map((t) => (
          <View key={t.id} style={styles.listItem}>
            <Text style={styles.itemTitle}>{t.content_title || "Approval Request"}</Text>
            <Text style={styles.itemSub}>
              {(t.platform || "CHANNEL").toUpperCase()} · {t.status || "PENDING"}
            </Text>
            <View style={[styles.rowGap, { marginTop: 8 }]}>
              <TouchableOpacity
                style={[styles.primaryBtn, { flex: 1 }, busyId === t.id && styles.btnDisabled]}
                disabled={busyId === t.id}
                onPress={() => void handleDecision(t, "APPROVE")}
              >
                <Text style={styles.primaryBtnText}>Approve</Text>
              </TouchableOpacity>
              <TouchableOpacity
                style={[styles.dangerBtn, { flex: 1 }, busyId === t.id && styles.btnDisabled]}
                disabled={busyId === t.id}
                onPress={() => void handleDecision(t, "REJECT")}
              >
                <Text style={styles.primaryBtnText}>Reject</Text>
              </TouchableOpacity>
            </View>
          </View>
        ))
      )}
    </View>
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
          <MobileEndpointCard
            title="Partner Payouts"
            subtitle="Scheduled & settled partner payouts"
            apiBaseUrl={apiBaseUrl}
            path="/api/v1/engagement/partner/payouts"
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
    <View style={styles.card}>
      <View style={styles.rowBetween}>
        <Text style={styles.heading}>Partner Success Plans ({plans.length})</Text>
        <TouchableOpacity onPress={() => void load()}>
          <Text style={styles.link}>Refresh</Text>
        </TouchableOpacity>
      </View>
      <TextInput
        style={styles.input}
        value={email}
        onChangeText={setEmail}
        placeholder="client@company.com"
        placeholderTextColor="#8B8379"
      />
      <TextInput
        style={styles.input}
        value={title}
        onChangeText={setTitle}
        placeholder="Onboarding / renewal plan..."
        placeholderTextColor="#8B8379"
      />
      <TouchableOpacity
        style={[styles.primaryBtn, (!email.trim() || !title.trim() || busy) && styles.btnDisabled]}
        disabled={!email.trim() || !title.trim() || busy}
        onPress={() => void handleAdd()}
      >
        <Text style={styles.primaryBtnText}>{busy ? "Saving..." : "Save Plan"}</Text>
      </TouchableOpacity>
      {err ? <Text style={styles.err}>{err}</Text> : null}
      {plans.slice(0, 4).map((p) => (
        <View key={p.id} style={styles.listItem}>
          <Text style={styles.itemTitle}>{p.plan_title}</Text>
          <Text style={styles.itemSub}>
            {p.customer_email} · {p.status}
          </Text>
        </View>
      ))}
    </View>
  );
}

function AdminLicensePanel({
  apiBaseUrl,
  accessToken,
}: {
  apiBaseUrl: string;
  accessToken: string;
}): React.ReactElement {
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
    <View style={styles.card}>
      <View style={styles.rowBetween}>
        <Text style={styles.heading}>Enterprise Licenses ({licenses.length})</Text>
        <TouchableOpacity onPress={() => void load()}>
          <Text style={styles.link}>Refresh</Text>
        </TouchableOpacity>
      </View>
      <View style={styles.rowGap}>
        <TextInput
          style={[styles.input, { flex: 1 }]}
          value={seats}
          onChangeText={setSeats}
          placeholder="Seat limit (25)"
          placeholderTextColor="#8B8379"
        />
        <TouchableOpacity
          style={[styles.primaryBtn, busy && styles.btnDisabled]}
          disabled={busy}
          onPress={() => void handleIssue()}
        >
          <Text style={styles.primaryBtnText}>{busy ? "Issuing..." : "Issue"}</Text>
        </TouchableOpacity>
      </View>
      {err ? <Text style={styles.err}>{err}</Text> : null}
      {licenses.slice(0, 4).map((l) => (
        <View key={l.id} style={styles.listItem}>
          <Text style={styles.itemTitle}>{l.seat_limit} seats</Text>
          <Text style={styles.itemSub}>{l.status}</Text>
        </View>
      ))}
    </View>
  );
}

function AdminComplianceExportPanel({
  apiBaseUrl,
  accessToken,
}: {
  apiBaseUrl: string;
  accessToken: string;
}): React.ReactElement {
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
    <View style={styles.card}>
      <View style={styles.rowBetween}>
        <Text style={styles.heading}>GDPR Compliance Exports ({exportsList.length})</Text>
        <TouchableOpacity onPress={() => void load()}>
          <Text style={styles.link}>Refresh</Text>
        </TouchableOpacity>
      </View>
      <TouchableOpacity
        style={[styles.primaryBtn, busy && styles.btnDisabled]}
        disabled={busy}
        onPress={() => void triggerExport()}
      >
        <Text style={styles.primaryBtnText}>{busy ? "Generating..." : "Trigger GDPR Export"}</Text>
      </TouchableOpacity>
      {err ? <Text style={styles.err}>{err}</Text> : null}
      {exportsList.slice(0, 4).map((ex) => (
        <View key={ex.id} style={styles.listItem}>
          <Text style={styles.itemTitle}>{ex.export_type}</Text>
          <Text style={styles.itemSub}>{ex.status}</Text>
        </View>
      ))}
    </View>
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
          <MobileEndpointCard
            title="Organizations & Partners"
            subtitle="Active tenants & approval queue"
            apiBaseUrl={apiBaseUrl}
            path="/api/v1/platform/organizations"
            accessToken={s.access_token}
          />
          <AdminLicensePanel apiBaseUrl={apiBaseUrl} accessToken={s.access_token} />
        </View>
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
