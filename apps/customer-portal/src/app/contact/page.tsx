"use client";

import { apiRequest, ApiClientError, FormErrorBanner, useBrand } from "@socion/ui";
import { CheckCircle2, LifeBuoy, Send, ShieldCheck } from "lucide-react";
import { useSearchParams } from "next/navigation";
import React, { Suspense, useEffect, useId, useState } from "react";
import { PublicComplianceLayout } from "@/components/PublicComplianceLayout";

type ContactTopic = "support" | "enterprise" | "billing" | "security";

const VALID_TOPICS: ReadonlySet<ContactTopic> = new Set([
  "support",
  "enterprise",
  "billing",
  "security",
]);

function normalizeTopic(raw: string | null): ContactTopic {
  if (raw && VALID_TOPICS.has(raw as ContactTopic)) {
    return raw as ContactTopic;
  }
  return "support";
}

interface PublicContactResponse {
  inquiry_id: string;
  status: string;
  message: string;
}

function ContactPageContent(): React.ReactElement {
  const { brand } = useBrand();
  const supportEmail = brand.support_email;
  const searchParams = useSearchParams();
  const initialTopic = normalizeTopic(searchParams.get("topic"));

  const nameId = useId();
  const emailId = useId();
  const topicId = useId();
  const messageId = useId();

  const [name, setName] = useState("");
  const [email, setEmail] = useState("");
  const [topic, setTopic] = useState<ContactTopic>(initialTopic);
  const [message, setMessage] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);
  const [submittedRef, setSubmittedRef] = useState<PublicContactResponse | null>(null);

  useEffect(() => {
    const paramTopic = searchParams.get("topic");
    if (paramTopic !== null) {
      setTopic(normalizeTopic(paramTopic));
    }
  }, [searchParams]);

  const handleSubmit = async (e: React.FormEvent<HTMLFormElement>): Promise<void> => {
    e.preventDefault();
    if (submitting) {
      return;
    }
    const trimmedName = name.trim();
    const trimmedEmail = email.trim();
    const trimmedMessage = message.trim();

    if (trimmedName.length < 2 || !trimmedEmail || !trimmedEmail.includes("@") || trimmedMessage.length < 10) {
      setError("Please enter your name, a valid work email, and a message (at least 10 characters).");
      return;
    }
    setError(null);
    setSubmitting(true);
    try {
      const res = await apiRequest<PublicContactResponse>("/api/v1/platform/public/contact", {
        method: "POST",
        includeIdempotencyKey: true,
        body: {
          full_name: trimmedName,
          email: trimmedEmail,
          topic,
          message: trimmedMessage,
        },
      });
      setSubmittedRef(res.data);
    } catch (err) {
      setError(
        err instanceof ApiClientError
          ? err.message
          : `Unable to submit your inquiry right now. Please email ${supportEmail} directly.`,
      );
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="socion-hero-enter space-y-6">
      <section className="grid gap-4 md:grid-cols-2">
        <div className="rounded-xl border border-[#CBD5E1] bg-white p-5 dark:border-[#334155] dark:bg-[#111827]">
          <h2 className="flex items-center gap-2 text-base font-bold text-[var(--brand-ink)] dark:text-[#F8FAFC]">
            <LifeBuoy className="h-4 w-4 text-[var(--brand-primary)] dark:text-[#2DD4BF]" aria-hidden="true" />
            Customer &amp; Enterprise Support
          </h2>
          <p className="mt-2 text-xs text-[#475569] dark:text-[#94A3B8]">
            Email:{" "}
            <strong className="text-[var(--brand-ink)] dark:text-[#F8FAFC]">{supportEmail}</strong>
          </p>
          <p className="mt-1 text-xs text-[#475569] dark:text-[#94A3B8]">
            Response SLA: Within 1 business day for standard plans; 4 hours for Enterprise plans.
          </p>
        </div>

        <div className="rounded-xl border border-[#CBD5E1] bg-white p-5 dark:border-[#334155] dark:bg-[#111827]">
          <h2 className="flex items-center gap-2 text-base font-bold text-[var(--brand-ink)] dark:text-[#F8FAFC]">
            <ShieldCheck
              className="h-4 w-4 text-[var(--brand-primary)] dark:text-[#2DD4BF]"
              aria-hidden="true"
            />
            Privacy, Security &amp; Billing Compliance
          </h2>
          <p className="mt-2 text-xs text-[#475569] dark:text-[#94A3B8]">
            Privacy &amp; Data Deletion:{" "}
            <strong className="text-[var(--brand-ink)] dark:text-[#F8FAFC]">privacy@socionai.com</strong>
          </p>
          <p className="mt-1 text-xs text-[#475569] dark:text-[#94A3B8]">
            Billing &amp; Refunds:{" "}
            <strong className="text-[var(--brand-ink)] dark:text-[#F8FAFC]">billing@socionai.com</strong>
          </p>
        </div>
      </section>

      <section className="rounded-xl border border-[#CBD5E1] bg-white p-6 dark:border-[#334155] dark:bg-[#111827]">
        <h2 className="text-base font-bold text-[var(--brand-ink)] dark:text-[#F8FAFC]">Send an Inquiry</h2>
        <p className="mt-1 text-xs text-[#475569] dark:text-[#94A3B8]">
          Need onboarding assistance, enterprise SLA details, or compliance documentation? Send us a
          message directly.
        </p>

        {submittedRef ? (
          <div
            role="status"
            aria-live="polite"
            data-testid="contact-inquiry-success"
            className="mt-4 flex items-start gap-3 rounded-lg border border-emerald-500/30 bg-emerald-500/10 p-4 text-xs text-emerald-800 dark:text-emerald-200"
          >
            <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0" aria-hidden="true" />
            <div>
              <p className="font-bold">
                Inquiry {submittedRef.inquiry_id} recorded for {email}
              </p>
              <p className="mt-1 opacity-85">{submittedRef.message}</p>
              <button
                type="button"
                onClick={() => {
                  setSubmittedRef(null);
                  setMessage("");
                }}
                className="mt-3 inline-flex min-h-11 items-center rounded-lg px-3 py-2 text-xs font-bold underline underline-offset-4 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[var(--brand-primary)] dark:focus-visible:outline-[#2DD4BF]"
              >
                Send another message
              </button>
            </div>
          </div>
        ) : (
          <form onSubmit={(e) => void handleSubmit(e)} noValidate className="mt-4 space-y-4 text-xs">
            <FormErrorBanner message={error} />
            <div className="grid gap-4 sm:grid-cols-2">
              <div>
                <label
                  htmlFor={nameId}
                  className="mb-1.5 block font-bold text-[var(--brand-ink)] dark:text-[#F8FAFC]"
                >
                  Full Name <span className="text-red-600 dark:text-red-400">*</span>
                </label>
                <input
                  id={nameId}
                  name="full_name"
                  type="text"
                  required
                  minLength={2}
                  autoComplete="name"
                  value={name}
                  onChange={(e) => setName(e.target.value)}
                  placeholder="Alex Rivera"
                  className="min-h-11 w-full rounded-[6px] border border-[#CBD5E1] bg-transparent px-3 py-2.5 text-sm text-[var(--brand-ink)] focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[var(--brand-primary)] dark:border-[#334155] dark:text-[#F8FAFC] dark:focus-visible:outline-[#2DD4BF]"
                />
              </div>
              <div>
                <label
                  htmlFor={emailId}
                  className="mb-1.5 block font-bold text-[var(--brand-ink)] dark:text-[#F8FAFC]"
                >
                  Work Email <span className="text-red-600 dark:text-red-400">*</span>
                </label>
                <input
                  id={emailId}
                  name="email"
                  type="email"
                  required
                  autoComplete="email"
                  value={email}
                  onChange={(e) => setEmail(e.target.value)}
                  placeholder="alex@company.com"
                  className="min-h-11 w-full rounded-[6px] border border-[#CBD5E1] bg-transparent px-3 py-2.5 text-sm text-[var(--brand-ink)] focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[var(--brand-primary)] dark:border-[#334155] dark:text-[#F8FAFC] dark:focus-visible:outline-[#2DD4BF]"
                />
              </div>
            </div>
            <div>
              <label
                htmlFor={topicId}
                className="mb-1.5 block font-bold text-[var(--brand-ink)] dark:text-[#F8FAFC]"
              >
                Topic
              </label>
              <select
                id={topicId}
                name="topic"
                value={topic}
                onChange={(e) => setTopic(normalizeTopic(e.target.value))}
                className="min-h-11 w-full rounded-[6px] border border-[#CBD5E1] bg-white px-3 py-2.5 text-sm text-[var(--brand-ink)] focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[var(--brand-primary)] dark:border-[#334155] dark:bg-[var(--brand-ink)] dark:text-[#F8FAFC] dark:focus-visible:outline-[#2DD4BF]"
              >
                <option value="support">Customer &amp; Technical Support</option>
                <option value="enterprise">Enterprise Sales &amp; Onboarding</option>
                <option value="billing">Billing &amp; Subscription Inquiry</option>
                <option value="security">Security, Privacy &amp; Compliance</option>
              </select>
            </div>
            <div>
              <label
                htmlFor={messageId}
                className="mb-1.5 block font-bold text-[var(--brand-ink)] dark:text-[#F8FAFC]"
              >
                Message <span className="text-red-600 dark:text-red-400">*</span>
              </label>
              <textarea
                id={messageId}
                name="message"
                required
                minLength={10}
                rows={4}
                value={message}
                onChange={(e) => setMessage(e.target.value)}
                placeholder="Tell us how we can help..."
                className="min-h-[112px] w-full rounded-[6px] border border-[#CBD5E1] bg-transparent px-3 py-2.5 text-sm text-[var(--brand-ink)] focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[var(--brand-primary)] dark:border-[#334155] dark:text-[#F8FAFC] dark:focus-visible:outline-[#2DD4BF]"
              />
            </div>
            <button
              type="submit"
              disabled={submitting}
              aria-busy={submitting}
              data-testid="contact-inquiry-submit"
              className="inline-flex min-h-11 items-center gap-2 rounded-[6px] bg-[var(--brand-primary)] px-5 py-2.5 font-bold text-white transition-colors hover:bg-[#115E59] focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[var(--brand-primary)] disabled:cursor-not-allowed disabled:opacity-50 dark:focus-visible:outline-[#2DD4BF]"
            >
              <Send className="h-4 w-4" aria-hidden="true" />
              {submitting ? "Sending..." : "Submit Inquiry"}
            </button>
          </form>
        )}
      </section>
    </div>
  );
}

export default function ContactPage(): React.ReactElement {
  return (
    <PublicComplianceLayout title="Contact &amp; Support" eyebrow="Help &amp; Compliance Desk">
      <Suspense fallback={<div className="h-64" aria-hidden="true" />}>
        <ContactPageContent />
      </Suspense>
    </PublicComplianceLayout>
  );
}
