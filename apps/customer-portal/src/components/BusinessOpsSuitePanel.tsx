"use client";

import { Button, PulseCard, apiRequest } from "@socion/ui";
import { CalendarCheck, PackagePlus, Send } from "lucide-react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { CalendarDays, Phone, PhoneCall, ShoppingBag, Star, Video } from "lucide-react";
import React, { useState } from "react";
import { useCustomerSessionStore } from "@/store/session";

interface AppointmentDTO {
  id: string;
  title: string;
  customer_name: string;
  meeting_provider: string;
  meeting_url: string | null;
  scheduled_at: string;
  duration_minutes: number;
  status: string;
}

interface OrderDTO {
  id: string;
  order_number: string;
  customer_name: string;
  item_summary: string;
  amount_cents: number;
  currency: string;
  status: string;
  loyalty_points_earned: number;
}

interface ReviewRequestDTO {
  id: string;
  recipient_name: string;
  recipient_contact: string;
  channel: string;
  platform: string;
  status: string;
}

interface CallRecordDTO {
  id: string;
  direction: string;
  phone_number: string;
  contact_name: string | null;
  duration_seconds: number;
  status: string;
  transcript_summary: string;
}

export function BusinessOpsSuitePanel(): React.ReactElement {
  const { accessToken, activeOrgId, user } = useCustomerSessionStore();
  const queryClient = useQueryClient();
  const [subTab, setSubTab] = useState<"appointments" | "orders" | "reviews" | "calls">("appointments");

  const [apptTitle, setApptTitle] = useState("");
  const [apptCustomer, setApptCustomer] = useState("");
  const [apptProvider, setApptProvider] = useState("ZOOM");
  const [apptWhen, setApptWhen] = useState("2026-12-20T10:00");

  const [orderCustomer, setOrderCustomer] = useState("");
  const [orderItem, setOrderItem] = useState("");
  const [orderAmount, setOrderAmount] = useState("149");

  const [revName, setRevName] = useState("");
  const [revContact, setRevContact] = useState("");
  const [revChannel, setRevChannel] = useState("EMAIL");

  const [dialNumber, setDialNumber] = useState("+1 (555) 010-2026");

  const apptsQuery = useQuery({
    queryKey: ["biz-ops-appointments", activeOrgId, user?.id],
    enabled: Boolean(user && activeOrgId),
    queryFn: async () =>
      (await apiRequest<AppointmentDTO[]>("/api/v1/business-ops/appointments", { accessToken, organizationId: activeOrgId })).data,
    retry: false,
  });

  const ordersQuery = useQuery({
    queryKey: ["biz-ops-orders", activeOrgId, user?.id],
    enabled: Boolean(user && activeOrgId),
    queryFn: async () =>
      (
        await apiRequest<{ loyalty_points_total: number; orders: OrderDTO[] }>(
          "/api/v1/business-ops/orders",
          { accessToken, organizationId: activeOrgId },
        )
      ).data,
    retry: false,
  });

  const reviewsQuery = useQuery({
    queryKey: ["biz-ops-reviews", activeOrgId, user?.id],
    enabled: Boolean(user && activeOrgId),
    queryFn: async () =>
      (await apiRequest<ReviewRequestDTO[]>("/api/v1/business-ops/review-requests", { accessToken, organizationId: activeOrgId })).data,
    retry: false,
  });

  const callsQuery = useQuery({
    queryKey: ["biz-ops-calls", activeOrgId, user?.id],
    enabled: Boolean(user && activeOrgId),
    queryFn: async () =>
      (await apiRequest<CallRecordDTO[]>("/api/v1/business-ops/calls", { accessToken, organizationId: activeOrgId })).data,
    retry: false,
  });

  const createApptMutation = useMutation({
    mutationFn: async () =>
      apiRequest("/api/v1/business-ops/appointments", {
        method: "POST",
        accessToken,
        organizationId: activeOrgId,
        body: {
          title: apptTitle,
          customer_name: apptCustomer,
          meeting_provider: apptProvider,
          scheduled_at: new Date(apptWhen).toISOString(),
        },
      }),
    onSuccess: () => {
      setApptTitle("");
      setApptCustomer("");
      void queryClient.invalidateQueries({ queryKey: ["biz-ops-appointments"] });
    },
  });

  const createOrderMutation = useMutation({
    mutationFn: async () =>
      apiRequest("/api/v1/business-ops/orders", {
        method: "POST",
        accessToken,
        organizationId: activeOrgId,
        body: {
          customer_name: orderCustomer,
          item_summary: orderItem,
          amount_cents: Math.round(Number(orderAmount || 0) * 100),
        },
      }),
    onSuccess: () => {
      setOrderCustomer("");
      setOrderItem("");
      void queryClient.invalidateQueries({ queryKey: ["biz-ops-orders"] });
    },
  });

  const createReviewReqMutation = useMutation({
    mutationFn: async () =>
      apiRequest("/api/v1/business-ops/review-requests", {
        method: "POST",
        accessToken,
        organizationId: activeOrgId,
        body: { recipient_name: revName, recipient_contact: revContact, channel: revChannel, platform: "GOOGLE" },
      }),
    onSuccess: () => {
      setRevName("");
      setRevContact("");
      void queryClient.invalidateQueries({ queryKey: ["biz-ops-reviews"] });
    },
  });

  const logCallMutation = useMutation({
    mutationFn: async () =>
      apiRequest("/api/v1/business-ops/calls", {
        method: "POST",
        accessToken,
        organizationId: activeOrgId,
        body: { direction: "OUTGOING", phone_number: dialNumber, duration_seconds: 60 },
      }),
    onSuccess: () => void queryClient.invalidateQueries({ queryKey: ["biz-ops-calls"] }),
  });

  return (
    <div className="space-y-6" data-testid="business-ops-suite-panel">
      <PulseCard
        variant="hero"
        eyebrow="CUSTOMER OPERATIONS"
        title="Appointments, Orders, Review Requests & Softphone"
      >
        <div className="flex flex-wrap gap-2">
          {[
            { id: "appointments" as const, label: "Appointments & Video", icon: <CalendarDays className="h-3.5 w-3.5" /> },
            { id: "orders" as const, label: "Orders & Loyalty", icon: <ShoppingBag className="h-3.5 w-3.5" /> },
            { id: "reviews" as const, label: "Review Requests", icon: <Star className="h-3.5 w-3.5" /> },
            { id: "calls" as const, label: "Call Center & Softphone", icon: <Phone className="h-3.5 w-3.5" /> },
          ].map((t) => (
            <button
              key={t.id}
              type="button"
              onClick={() => setSubTab(t.id)}
              className={`inline-flex items-center gap-1.5 rounded-[6px] px-3 py-1.5 text-xs font-bold uppercase tracking-wider transition-colors ${
                subTab === t.id
                  ? "bg-[var(--brand-primary)] text-white"
                  : "bg-[#F0FDFA] text-[var(--brand-ink)] hover:bg-[var(--brand-ink)] hover:text-white dark:bg-[#1E293B] dark:text-white"
              }`}
            >
              {t.icon}
              {t.label}
            </button>
          ))}
        </div>
      </PulseCard>

      {subTab === "appointments" && (
        <div className="grid gap-6 lg:grid-cols-2">
          <PulseCard title="Schedule Video Consultation" eyebrow="ZOOM / TEAMS / MEET">
            <div className="space-y-3">
              <input
                type="text"
                value={apptTitle}
                onChange={(e) => setApptTitle(e.target.value)}
                placeholder="Consultation Title"
                className="w-full rounded-[6px] border border-[var(--brand-ink)]/20 px-3 py-2 text-xs dark:border-white/20 dark:bg-[#090D16]"
              />
              <input
                type="text"
                value={apptCustomer}
                onChange={(e) => setApptCustomer(e.target.value)}
                placeholder="Customer Name"
                className="w-full rounded-[6px] border border-[var(--brand-ink)]/20 px-3 py-2 text-xs dark:border-white/20 dark:bg-[#090D16]"
              />
              <div className="flex gap-2">
                <select
                  aria-label="Meeting Provider"
                  value={apptProvider}
                  onChange={(e) => setApptProvider(e.target.value)}
                  className="rounded-[6px] border border-[var(--brand-ink)]/20 px-3 py-2 text-xs dark:border-white/20 dark:bg-[#090D16]"
                >
                  <option value="ZOOM">Zoom</option>
                  <option value="MS_TEAMS">MS Teams</option>
                  <option value="GOOGLE_MEET">Google Meet</option>
                </select>
                <input
                  type="datetime-local"
                  value={apptWhen}
                  onChange={(e) => setApptWhen(e.target.value)}
                  className="flex-1 rounded-[6px] border border-[var(--brand-ink)]/20 px-3 py-2 text-xs dark:border-white/20 dark:bg-[#090D16]"
                />
              </div>
              <Button
                disabled={!apptTitle.trim() || !apptCustomer.trim()}
                loading={createApptMutation.isPending}
                loadingLabel="Booking"
                onClick={() => createApptMutation.mutate()}
                icon={<CalendarCheck />}
                size="sm"
              >
                Book Appointment
              </Button>
            </div>
          </PulseCard>
          <PulseCard title="Upcoming Bookings" eyebrow="SCHEDULE">
            <div className="space-y-2">
              {(apptsQuery.data ?? []).map((a) => (
                <div key={a.id} className="flex items-center justify-between rounded-[8px] border border-[var(--brand-ink)]/10 p-3 text-xs dark:border-white/10">
                  <div>
                    <p className="font-bold">{a.title}</p>
                    <p className="opacity-70">{a.customer_name} • {a.meeting_provider}</p>
                  </div>
                  {a.meeting_url ? (
                    <a href={a.meeting_url} target="_blank" rel="noreferrer" className="inline-flex items-center gap-1 rounded bg-[var(--brand-primary)] px-2.5 py-1 font-bold text-white">
                      <Video className="h-3 w-3" /> Join
                    </a>
                  ) : null}
                </div>
              ))}
              {(apptsQuery.data ?? []).length === 0 ? <p className="text-xs opacity-65">No appointments scheduled yet.</p> : null}
            </div>
          </PulseCard>
        </div>
      )}

      {subTab === "orders" && (
        <div className="grid gap-6 lg:grid-cols-2">
          <PulseCard title="Record Customer Order" eyebrow={`LOYALTY POINTS: ${ordersQuery.data?.loyalty_points_total ?? 0}`}>
            <div className="space-y-3">
              <input type="text" value={orderCustomer} onChange={(e) => setOrderCustomer(e.target.value)} placeholder="Customer Name" className="w-full rounded-[6px] border border-[var(--brand-ink)]/20 px-3 py-2 text-xs dark:border-white/20 dark:bg-[#090D16]" />
              <input type="text" value={orderItem} onChange={(e) => setOrderItem(e.target.value)} placeholder="Order Item Summary" className="w-full rounded-[6px] border border-[var(--brand-ink)]/20 px-3 py-2 text-xs dark:border-white/20 dark:bg-[#090D16]" />
              <input type="number" value={orderAmount} onChange={(e) => setOrderAmount(e.target.value)} placeholder="Amount (USD)" className="w-full rounded-[6px] border border-[var(--brand-ink)]/20 px-3 py-2 text-xs dark:border-white/20 dark:bg-[#090D16]" />
              <Button disabled={!orderCustomer.trim() || !orderItem.trim()} loading={createOrderMutation.isPending} loadingLabel="Creating order" onClick={() => createOrderMutation.mutate()} icon={<PackagePlus />} size="sm">
                Create Order
              </Button>
            </div>
          </PulseCard>
          <PulseCard title="Customer Orders" eyebrow="FULFILLMENT & POINTS">
            <div className="space-y-2">
              {(ordersQuery.data?.orders ?? []).map((o) => (
                <div key={o.id} className="flex items-center justify-between rounded-[8px] border border-[var(--brand-ink)]/10 p-3 text-xs dark:border-white/10">
                  <div>
                    <p className="font-bold">{o.order_number} — {o.customer_name}</p>
                    <p className="opacity-70">{o.item_summary}</p>
                  </div>
                  <span className="font-black text-[var(--brand-primary)]">+${(o.amount_cents / 100).toFixed(2)} (+{o.loyalty_points_earned} pts)</span>
                </div>
              ))}
              {(ordersQuery.data?.orders ?? []).length === 0 ? <p className="text-xs opacity-65">No orders recorded yet.</p> : null}
            </div>
          </PulseCard>
        </div>
      )}

      {subTab === "reviews" && (
        <div className="grid gap-6 lg:grid-cols-2">
          <PulseCard title="Send Review Request" eyebrow="REPUTATION GROWTH">
            <div className="space-y-3">
              <input type="text" value={revName} onChange={(e) => setRevName(e.target.value)} placeholder="Recipient Name" className="w-full rounded-[6px] border border-[var(--brand-ink)]/20 px-3 py-2 text-xs dark:border-white/20 dark:bg-[#090D16]" />
              <input type="text" value={revContact} onChange={(e) => setRevContact(e.target.value)} placeholder="Email or Phone" className="w-full rounded-[6px] border border-[var(--brand-ink)]/20 px-3 py-2 text-xs dark:border-white/20 dark:bg-[#090D16]" />
              <select aria-label="Channel" value={revChannel} onChange={(e) => setRevChannel(e.target.value)} className="w-full rounded-[6px] border border-[var(--brand-ink)]/20 px-3 py-2 text-xs dark:border-white/20 dark:bg-[#090D16]">
                <option value="EMAIL">Email</option>
                <option value="WHATSAPP">WhatsApp</option>
                <option value="SMS">SMS</option>
              </select>
              <Button disabled={!revName.trim() || !revContact.trim()} loading={createReviewReqMutation.isPending} loadingLabel="Sending" onClick={() => createReviewReqMutation.mutate()} icon={<Send />} size="sm">
                Send Review Request
              </Button>
            </div>
          </PulseCard>
          <PulseCard title="Sent Requests" eyebrow="CAMPAIGN LOG">
            <div className="space-y-2">
              {(reviewsQuery.data ?? []).map((r) => (
                <div key={r.id} className="flex items-center justify-between rounded-[8px] border border-[var(--brand-ink)]/10 p-3 text-xs dark:border-white/10">
                  <div>
                    <p className="font-bold">{r.recipient_name}</p>
                    <p className="opacity-70">{r.recipient_contact} • {r.channel}</p>
                  </div>
                  <span className="rounded bg-emerald-600/15 px-2 py-0.5 text-[10px] font-bold text-emerald-700 dark:text-emerald-400">{r.status}</span>
                </div>
              ))}
              {(reviewsQuery.data ?? []).length === 0 ? <p className="text-xs opacity-65">No review requests sent yet.</p> : null}
            </div>
          </PulseCard>
        </div>
      )}

      {subTab === "calls" && (
        <div className="grid gap-6 lg:grid-cols-2">
          <PulseCard title="Softphone Dialer" eyebrow="CALL CENTER">
            <div className="space-y-3">
              <input type="text" value={dialNumber} onChange={(e) => setDialNumber(e.target.value)} aria-label="Phone Number" className="w-full rounded-[6px] border border-[var(--brand-ink)]/20 bg-[#F8FAFC] px-3 py-2 text-center text-base font-black tracking-wider dark:border-white/20 dark:bg-[#1E293B]" />
              <div className="grid grid-cols-3 gap-2">
                {["1", "2", "3", "4", "5", "6", "7", "8", "9", "*", "0", "#"].map((d) => (
                  <button key={d} type="button" onClick={() => setDialNumber((prev) => `${prev}${d}`)} className="rounded-[6px] border border-[var(--brand-ink)]/15 py-2 text-sm font-bold hover:border-[var(--brand-primary)] dark:border-white/15">
                    {d}
                  </button>
                ))}
              </div>
              <button type="button" onClick={() => logCallMutation.mutate()} className="inline-flex w-full items-center justify-center gap-2 rounded-[6px] bg-[var(--brand-primary)] px-4 py-2.5 text-xs font-bold text-white hover:bg-[#134E4A]">
                <PhoneCall className="h-4 w-4" /> Start & Log Call
              </button>
            </div>
          </PulseCard>
          <PulseCard title="Recent Call Logs & AI Transcripts" eyebrow="HISTORY">
            <div className="space-y-2">
              {(callsQuery.data ?? []).map((c) => (
                <div key={c.id} className="rounded-[8px] border border-[var(--brand-ink)]/10 p-3 text-xs dark:border-white/10">
                  <div className="flex items-center justify-between font-bold">
                    <span>{c.direction}: {c.phone_number}</span>
                    <span>{c.duration_seconds}s</span>
                  </div>
                  <p className="mt-1 opacity-75">{c.transcript_summary}</p>
                </div>
              ))}
              {(callsQuery.data ?? []).length === 0 ? <p className="text-xs opacity-65">No call logs recorded yet.</p> : null}
            </div>
          </PulseCard>
        </div>
      )}
    </div>
  );
}
