"use client";

import {
  FOOTER_ICON_KEYS,
  SOCIAL_ICON_KEYS,
  SocialPlatformIcon,
  PublicNavigationIcon,
  type NewsletterPortalScope,
} from "@socion/ui";
import {
  ArrowDown,
  ArrowUp,
  Code2,
  Eye,
  EyeOff,
  Link2,
  Mail,
  Plus,
  Trash2,
} from "lucide-react";
import React, { useMemo, useState } from "react";

interface FooterLinkItem {
  label: string;
  href: string;
  icon?: string;
}

interface FooterGroupItem {
  title: string;
  icon?: string;
  links: FooterLinkItem[];
}

interface SocialLinkItem {
  label: string;
  href: string;
  icon: string;
  enabled: boolean;
  order: number;
}

interface PortalFooterShape {
  brand_title?: string | null;
  description?: string;
  groups?: FooterGroupItem[];
  legal_links?: FooterLinkItem[];
  social_links?: SocialLinkItem[];
  contact?: {
    email?: string;
    phone?: string;
    address?: string;
  };
  newsletter_enabled?: boolean;
  newsletter?: {
    enabled?: boolean;
    title?: string;
    description?: string;
    consent_label?: string;
  };
}

type FooterConfigMap = Partial<Record<NewsletterPortalScope, PortalFooterShape>>;

const PORTALS: ReadonlyArray<{ key: NewsletterPortalScope; label: string }> = [
  { key: "customer", label: "Customer Portal" },
  { key: "partner", label: "Partner Portal" },
  { key: "admin", label: "Admin Portal" },
];

function parseFooterMap(raw: string): { map: FooterConfigMap; error: string | null } {
  try {
    const parsed = JSON.parse(raw || "{}");
    if (!parsed || typeof parsed !== "object" || Array.isArray(parsed)) {
      return { map: {}, error: "Footer JSON must be an object keyed by portal." };
    }
    return { map: parsed as FooterConfigMap, error: null };
  } catch {
    return { map: {}, error: "Footer JSON is currently invalid. Switch to JSON view to fix it." };
  }
}

function moveItem<T>(list: T[], from: number, to: number): T[] {
  if (to < 0 || to >= list.length) return list;
  const next = [...list];
  const [item] = next.splice(from, 1);
  if (item === undefined) return list;
  next.splice(to, 0, item);
  return next;
}

export interface AdminFooterEditorProps {
  value: string;
  onChange: (nextJson: string) => void;
}

/**
 * Structured visual CRUD editor for portal-scoped footer sections, links, icons,
 * contact details, legal links, newsletter settings, and ordered social media links.
 */
export function AdminFooterEditor({
  value,
  onChange,
}: AdminFooterEditorProps): React.ReactElement {
  const [portal, setPortal] = useState<NewsletterPortalScope>("customer");
  const [showRawJson, setShowRawJson] = useState(false);

  const { map, error } = useMemo(() => parseFooterMap(value), [value]);
  const current: PortalFooterShape = map[portal] ?? {};

  const socialLinks: SocialLinkItem[] = (current.social_links ?? [])
    .map((item, idx) => ({
      label: item.label ?? "",
      href: item.href ?? "",
      icon: item.icon || "globe",
      enabled: item.enabled !== false,
      order: typeof item.order === "number" ? item.order : idx + 1,
    }))
    .sort((a, b) => a.order - b.order);

  const groups: FooterGroupItem[] = current.groups ?? [];
  const legalLinks: FooterLinkItem[] = current.legal_links ?? [];
  const contact = current.contact ?? {};
  const newsletter = current.newsletter ?? {};
  const newsletterEnabled =
    current.newsletter_enabled !== false && newsletter.enabled !== false;

  const updatePortal = (patch: Partial<PortalFooterShape>): void => {
    const nextMap: FooterConfigMap = {
      ...map,
      [portal]: {
        ...current,
        ...patch,
      },
    };
    onChange(JSON.stringify(nextMap, null, 2));
  };

  const setSocialLinks = (items: SocialLinkItem[]): void => {
    updatePortal({
      social_links: items.map((item, idx) => ({ ...item, order: idx + 1 })),
    });
  };

  return (
    <div className="space-y-4" data-testid="admin-footer-editor">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div
          className="flex flex-wrap gap-1.5"
          role="tablist"
          aria-label="Footer portal scope"
        >
          {PORTALS.map((p) => (
            <button
              key={p.key}
              type="button"
              role="tab"
              aria-selected={portal === p.key}
              data-testid={`footer-scope-tab-${p.key}`}
              onClick={() => setPortal(p.key)}
              className={`rounded-lg px-3 py-1.5 text-xs font-semibold transition-colors ${
                portal === p.key
                  ? "bg-teal-700 text-white"
                  : "border border-slate-300 bg-white text-slate-700 hover:bg-slate-50 dark:border-slate-700 dark:bg-slate-900 dark:text-slate-200"
              }`}
            >
              {p.label}
            </button>
          ))}
        </div>

        <button
          type="button"
          onClick={() => setShowRawJson((v) => !v)}
          data-testid="footer-toggle-raw-json"
          className="inline-flex items-center gap-1.5 rounded-lg border border-slate-300 px-3 py-1.5 text-xs font-semibold hover:bg-slate-50 dark:border-slate-700 dark:hover:bg-slate-800"
        >
          <Code2 className="h-3.5 w-3.5" />
          {showRawJson ? "Visual Editor" : "Advanced JSON"}
        </button>
      </div>

      {error && !showRawJson ? (
        <p role="alert" className="text-xs text-red-600 dark:text-red-400">
          {error}
        </p>
      ) : null}

      {showRawJson ? (
        <div className="space-y-2">
          <p className="text-xs text-slate-600 dark:text-slate-400">
            Advanced JSON schema for all portals (<code>customer</code>,{" "}
            <code>partner</code>, <code>admin</code>). Changes reflect immediately
            in Visual Editor mode.
          </p>
          <textarea
            rows={16}
            value={value}
            onChange={(e) => onChange(e.target.value)}
            aria-label="Footer configuration JSON"
            className="w-full rounded-lg border border-slate-300 px-3 py-2 font-mono text-xs dark:border-slate-700 dark:bg-slate-900"
          />
        </div>
      ) : (
        <div className="space-y-5">
          {/* Brand Title & Description */}
          <div className="grid gap-3 rounded-lg border border-slate-200 p-3 sm:grid-cols-2 dark:border-slate-800">
            <label className="text-xs font-semibold text-slate-700 dark:text-slate-300">
              Footer Brand Title
              <input
                value={current.brand_title ?? ""}
                onChange={(e) => updatePortal({ brand_title: e.target.value })}
                placeholder="SocionAI"
                className="mt-1 w-full rounded-lg border border-slate-300 px-2.5 py-1.5 text-xs dark:border-slate-700 dark:bg-slate-900"
              />
            </label>
            <label className="text-xs font-semibold text-slate-700 dark:text-slate-300">
              Footer Description
              <input
                value={current.description ?? ""}
                onChange={(e) => updatePortal({ description: e.target.value })}
                placeholder="Enterprise Business Growth Platform"
                className="mt-1 w-full rounded-lg border border-slate-300 px-2.5 py-1.5 text-xs dark:border-slate-700 dark:bg-slate-900"
              />
            </label>
          </div>

          {/* Social Media Links */}
          <section className="space-y-2.5 rounded-lg border border-slate-200 p-3 dark:border-slate-800">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div className="flex items-center gap-1.5">
                <Link2 className="h-4 w-4 text-teal-700 dark:text-teal-400" />
                <h3 className="text-xs font-bold uppercase tracking-wider text-slate-700 dark:text-slate-200">
                  Social Media Links ({portal})
                </h3>
              </div>
              <button
                type="button"
                data-testid="footer-add-social-btn"
                onClick={() =>
                  setSocialLinks([
                    ...socialLinks,
                    {
                      label: "LinkedIn",
                      href: "https://www.linkedin.com/company/socionai",
                      icon: "linkedin",
                      enabled: true,
                      order: socialLinks.length + 1,
                    },
                  ])
                }
                className="inline-flex items-center gap-1 rounded-md bg-teal-700 px-2.5 py-1 text-xs font-semibold text-white hover:bg-teal-600"
              >
                <Plus className="h-3.5 w-3.5" />
                Add Social Link
              </button>
            </div>

            {socialLinks.length === 0 ? (
              <p className="text-xs text-slate-500">
                Using default social profiles. Add entries to customize this portal.
              </p>
            ) : (
              <div className="space-y-2">
                {socialLinks.map((social, idx) => (
                  <div
                    key={`${portal}-social-${idx}`}
                    data-testid={`footer-social-row-${idx}`}
                    className="grid gap-2 rounded-lg border border-slate-200 bg-slate-50/60 p-2.5 sm:grid-cols-[auto_1fr_1.5fr_auto_auto] sm:items-center dark:border-slate-800 dark:bg-slate-900/60"
                  >
                    <span className="inline-flex h-8 w-8 items-center justify-center rounded-full border border-slate-300 bg-white text-teal-700 dark:border-slate-700 dark:bg-slate-800 dark:text-teal-400">
                      <SocialPlatformIcon iconKey={social.icon} label={social.label} />
                    </span>
                    <input
                      aria-label={`Social link ${idx + 1} label`}
                      value={social.label}
                      onChange={(e) => {
                        const next = [...socialLinks];
                        next[idx] = { ...social, label: e.target.value };
                        setSocialLinks(next);
                      }}
                      placeholder="Label"
                      className="rounded-md border border-slate-300 bg-white px-2 py-1.5 text-xs dark:border-slate-700 dark:bg-slate-950"
                    />
                    <input
                      aria-label={`Social link ${idx + 1} URL`}
                      type="url"
                      value={social.href}
                      onChange={(e) => {
                        const next = [...socialLinks];
                        next[idx] = { ...social, href: e.target.value };
                        setSocialLinks(next);
                      }}
                      placeholder="https://..."
                      className="rounded-md border border-slate-300 bg-white px-2 py-1.5 text-xs dark:border-slate-700 dark:bg-slate-950"
                    />
                    <select
                      aria-label={`Social link ${idx + 1} icon`}
                      value={social.icon}
                      onChange={(e) => {
                        const next = [...socialLinks];
                        next[idx] = { ...social, icon: e.target.value };
                        setSocialLinks(next);
                      }}
                      className="rounded-md border border-slate-300 bg-white px-2 py-1.5 text-xs dark:border-slate-700 dark:bg-slate-950"
                    >
                      {SOCIAL_ICON_KEYS.map((key) => (
                        <option key={key} value={key}>
                          {key}
                        </option>
                      ))}
                    </select>
                    <div className="flex items-center gap-1">
                      <button
                        type="button"
                        aria-label={`${social.enabled ? "Disable" : "Enable"} ${social.label || "social link"}`}
                        data-testid={`footer-social-toggle-${idx}`}
                        onClick={() => {
                          const next = [...socialLinks];
                          next[idx] = { ...social, enabled: !social.enabled };
                          setSocialLinks(next);
                        }}
                        className={`rounded-md border p-1.5 text-xs ${
                          social.enabled
                            ? "border-emerald-300 bg-emerald-50 text-emerald-700 dark:border-emerald-800 dark:bg-emerald-950/40 dark:text-emerald-300"
                            : "border-slate-300 text-slate-400 dark:border-slate-700"
                        }`}
                      >
                        {social.enabled ? (
                          <Eye className="h-3.5 w-3.5" />
                        ) : (
                          <EyeOff className="h-3.5 w-3.5" />
                        )}
                      </button>
                      <button
                        type="button"
                        aria-label={`Move ${social.label || "social link"} up`}
                        data-testid={`footer-social-up-${idx}`}
                        disabled={idx === 0}
                        onClick={() => setSocialLinks(moveItem(socialLinks, idx, idx - 1))}
                        className="rounded-md border border-slate-300 p-1.5 disabled:opacity-40 dark:border-slate-700"
                      >
                        <ArrowUp className="h-3.5 w-3.5" />
                      </button>
                      <button
                        type="button"
                        aria-label={`Move ${social.label || "social link"} down`}
                        data-testid={`footer-social-down-${idx}`}
                        disabled={idx === socialLinks.length - 1}
                        onClick={() => setSocialLinks(moveItem(socialLinks, idx, idx + 1))}
                        className="rounded-md border border-slate-300 p-1.5 disabled:opacity-40 dark:border-slate-700"
                      >
                        <ArrowDown className="h-3.5 w-3.5" />
                      </button>
                      <button
                        type="button"
                        aria-label={`Delete ${social.label || "social link"}`}
                        data-testid={`footer-social-delete-${idx}`}
                        onClick={() =>
                          setSocialLinks(socialLinks.filter((_, i) => i !== idx))
                        }
                        className="rounded-md border border-red-200 p-1.5 text-red-600 hover:bg-red-50 dark:border-red-900 dark:hover:bg-red-950/30"
                      >
                        <Trash2 className="h-3.5 w-3.5" />
                      </button>
                    </div>
                  </div>
                ))}
              </div>
            )}
          </section>

          {/* Footer Sections & Links */}
          <section className="space-y-2.5 rounded-lg border border-slate-200 p-3 dark:border-slate-800">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <h3 className="text-xs font-bold uppercase tracking-wider text-slate-700 dark:text-slate-200">
                Footer Sections & Links ({portal})
              </h3>
              <button
                type="button"
                data-testid="footer-add-group-btn"
                onClick={() =>
                  updatePortal({
                    groups: [
                      ...groups,
                      {
                        title: "Resources",
                        icon: "book",
                        links: [{ label: "Documentation", href: "/features", icon: "doc" }],
                      },
                    ],
                  })
                }
                className="inline-flex items-center gap-1 rounded-md border border-slate-300 px-2.5 py-1 text-xs font-semibold hover:bg-slate-50 dark:border-slate-700 dark:hover:bg-slate-800"
              >
                <Plus className="h-3.5 w-3.5" />
                Add Section
              </button>
            </div>

            {groups.length === 0 ? (
              <p className="text-xs text-slate-500">
                Using default portal navigation sections. Add a section to customize.
              </p>
            ) : (
              <div className="space-y-3">
                {groups.map((group, gIdx) => (
                  <div
                    key={`${portal}-group-${gIdx}`}
                    className="space-y-2 rounded-lg border border-slate-200 p-2.5 dark:border-slate-800"
                  >
                    <div className="flex flex-wrap items-center gap-2">
                      <PublicNavigationIcon iconKey={group.icon} label={group.title} />
                      <input
                        aria-label={`Section ${gIdx + 1} title`}
                        value={group.title}
                        onChange={(e) => {
                          const next = [...groups];
                          next[gIdx] = { ...group, title: e.target.value };
                          updatePortal({ groups: next });
                        }}
                        placeholder="Section title"
                        className="min-w-[10rem] flex-1 rounded-md border border-slate-300 px-2 py-1 text-xs font-semibold dark:border-slate-700 dark:bg-slate-950"
                      />
                      <select
                        aria-label={`Section ${gIdx + 1} icon`}
                        value={group.icon || "compass"}
                        onChange={(e) => {
                          const next = [...groups];
                          next[gIdx] = { ...group, icon: e.target.value };
                          updatePortal({ groups: next });
                        }}
                        className="rounded-md border border-slate-300 px-2 py-1 text-xs dark:border-slate-700 dark:bg-slate-950"
                      >
                        {FOOTER_ICON_KEYS.map((key) => (
                          <option key={key} value={key}>
                            {key}
                          </option>
                        ))}
                      </select>
                      <button
                        type="button"
                        aria-label={`Remove section ${group.title}`}
                        onClick={() =>
                          updatePortal({ groups: groups.filter((_, i) => i !== gIdx) })
                        }
                        className="rounded-md border border-red-200 p-1 text-red-600 dark:border-red-900"
                      >
                        <Trash2 className="h-3.5 w-3.5" />
                      </button>
                    </div>

                    <div className="space-y-1.5 pl-4">
                      {group.links.map((link, lIdx) => (
                        <div
                          key={`${portal}-group-${gIdx}-link-${lIdx}`}
                          className="grid gap-1.5 sm:grid-cols-[1fr_1.2fr_auto_auto]"
                        >
                          <input
                            aria-label={`Section ${gIdx + 1} link ${lIdx + 1} label`}
                            value={link.label}
                            onChange={(e) => {
                              const nextGroups = [...groups];
                              const nextLinks = [...group.links];
                              nextLinks[lIdx] = { ...link, label: e.target.value };
                              nextGroups[gIdx] = { ...group, links: nextLinks };
                              updatePortal({ groups: nextGroups });
                            }}
                            placeholder="Label"
                            className="rounded-md border border-slate-300 px-2 py-1 text-xs dark:border-slate-700 dark:bg-slate-950"
                          />
                          <input
                            aria-label={`Section ${gIdx + 1} link ${lIdx + 1} href`}
                            value={link.href}
                            onChange={(e) => {
                              const nextGroups = [...groups];
                              const nextLinks = [...group.links];
                              nextLinks[lIdx] = { ...link, href: e.target.value };
                              nextGroups[gIdx] = { ...group, links: nextLinks };
                              updatePortal({ groups: nextGroups });
                            }}
                            placeholder="/path"
                            className="rounded-md border border-slate-300 px-2 py-1 text-xs dark:border-slate-700 dark:bg-slate-950"
                          />
                          <select
                            aria-label={`Section ${gIdx + 1} link ${lIdx + 1} icon`}
                            value={link.icon || "globe"}
                            onChange={(e) => {
                              const nextGroups = [...groups];
                              const nextLinks = [...group.links];
                              nextLinks[lIdx] = { ...link, icon: e.target.value };
                              nextGroups[gIdx] = { ...group, links: nextLinks };
                              updatePortal({ groups: nextGroups });
                            }}
                            className="rounded-md border border-slate-300 px-2 py-1 text-xs dark:border-slate-700 dark:bg-slate-950"
                          >
                            {FOOTER_ICON_KEYS.map((key) => (
                              <option key={key} value={key}>
                                {key}
                              </option>
                            ))}
                          </select>
                          <button
                            type="button"
                            aria-label={`Delete link ${link.label}`}
                            onClick={() => {
                              const nextGroups = [...groups];
                              nextGroups[gIdx] = {
                                ...group,
                                links: group.links.filter((_, i) => i !== lIdx),
                              };
                              updatePortal({ groups: nextGroups });
                            }}
                            className="rounded-md border border-red-200 p-1 text-red-600 dark:border-red-900"
                          >
                            <Trash2 className="h-3.5 w-3.5" />
                          </button>
                        </div>
                      ))}
                      <button
                        type="button"
                        onClick={() => {
                          const nextGroups = [...groups];
                          nextGroups[gIdx] = {
                            ...group,
                            links: [...group.links, { label: "New Link", href: "/", icon: "globe" }],
                          };
                          updatePortal({ groups: nextGroups });
                        }}
                        className="inline-flex items-center gap-1 text-[11px] font-semibold text-teal-700 hover:underline dark:text-teal-400"
                      >
                        <Plus className="h-3 w-3" /> Add Link
                      </button>
                    </div>
                  </div>
                ))}
              </div>
            )}
          </section>

          {/* Legal Links */}
          <section className="space-y-2 rounded-lg border border-slate-200 p-3 dark:border-slate-800">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <h3 className="text-xs font-bold uppercase tracking-wider text-slate-700 dark:text-slate-200">
                Bottom Legal Links ({portal})
              </h3>
              <button
                type="button"
                data-testid="footer-add-legal-btn"
                onClick={() =>
                  updatePortal({
                    legal_links: [
                      ...legalLinks,
                      { label: "Privacy", href: "/privacy", icon: "shield" },
                    ],
                  })
                }
                className="inline-flex items-center gap-1 rounded-md border border-slate-300 px-2.5 py-1 text-xs font-semibold hover:bg-slate-50 dark:border-slate-700 dark:hover:bg-slate-800"
              >
                <Plus className="h-3.5 w-3.5" />
                Add Legal Link
              </button>
            </div>
            {legalLinks.map((item, idx) => (
              <div
                key={`${portal}-legal-${idx}`}
                className="grid gap-1.5 sm:grid-cols-[1fr_1.2fr_auto_auto]"
              >
                <input
                  aria-label={`Legal link ${idx + 1} label`}
                  value={item.label}
                  onChange={(e) => {
                    const next = [...legalLinks];
                    next[idx] = { ...item, label: e.target.value };
                    updatePortal({ legal_links: next });
                  }}
                  placeholder="Privacy Policy"
                  className="rounded-md border border-slate-300 px-2 py-1 text-xs dark:border-slate-700 dark:bg-slate-950"
                />
                <input
                  aria-label={`Legal link ${idx + 1} href`}
                  value={item.href}
                  onChange={(e) => {
                    const next = [...legalLinks];
                    next[idx] = { ...item, href: e.target.value };
                    updatePortal({ legal_links: next });
                  }}
                  placeholder="/privacy"
                  className="rounded-md border border-slate-300 px-2 py-1 text-xs dark:border-slate-700 dark:bg-slate-950"
                />
                <select
                  aria-label={`Legal link ${idx + 1} icon`}
                  value={item.icon || "shield"}
                  onChange={(e) => {
                    const next = [...legalLinks];
                    next[idx] = { ...item, icon: e.target.value };
                    updatePortal({ legal_links: next });
                  }}
                  className="rounded-md border border-slate-300 px-2 py-1 text-xs dark:border-slate-700 dark:bg-slate-950"
                >
                  {FOOTER_ICON_KEYS.map((key) => (
                    <option key={key} value={key}>
                      {key}
                    </option>
                  ))}
                </select>
                <button
                  type="button"
                  aria-label={`Delete legal link ${item.label}`}
                  onClick={() =>
                    updatePortal({ legal_links: legalLinks.filter((_, i) => i !== idx) })
                  }
                  className="rounded-md border border-red-200 p-1 text-red-600 dark:border-red-900"
                >
                  <Trash2 className="h-3.5 w-3.5" />
                </button>
              </div>
            ))}
          </section>

          {/* Contact Details */}
          <section className="grid gap-3 rounded-lg border border-slate-200 p-3 sm:grid-cols-3 dark:border-slate-800">
            <label className="text-xs font-semibold text-slate-700 dark:text-slate-300">
              Contact Email
              <input
                type="email"
                value={contact.email ?? ""}
                onChange={(e) =>
                  updatePortal({ contact: { ...contact, email: e.target.value } })
                }
                placeholder="support@socionai.example.com"
                className="mt-1 w-full rounded-md border border-slate-300 px-2.5 py-1.5 text-xs dark:border-slate-700 dark:bg-slate-950"
              />
            </label>
            <label className="text-xs font-semibold text-slate-700 dark:text-slate-300">
              Contact Phone
              <input
                value={contact.phone ?? ""}
                onChange={(e) =>
                  updatePortal({ contact: { ...contact, phone: e.target.value } })
                }
                placeholder="+1 555 0100"
                className="mt-1 w-full rounded-md border border-slate-300 px-2.5 py-1.5 text-xs dark:border-slate-700 dark:bg-slate-950"
              />
            </label>
            <label className="text-xs font-semibold text-slate-700 dark:text-slate-300">
              Public Address
              <input
                value={contact.address ?? ""}
                onChange={(e) =>
                  updatePortal({ contact: { ...contact, address: e.target.value } })
                }
                placeholder="San Francisco, CA"
                className="mt-1 w-full rounded-md border border-slate-300 px-2.5 py-1.5 text-xs dark:border-slate-700 dark:bg-slate-950"
              />
            </label>
          </section>

          {/* Newsletter Settings */}
          <section className="space-y-3 rounded-lg border border-slate-200 p-3 dark:border-slate-800">
            <div className="flex items-center justify-between">
              <div className="flex items-center gap-1.5">
                <Mail className="h-4 w-4 text-teal-700 dark:text-teal-400" />
                <h3 className="text-xs font-bold uppercase tracking-wider text-slate-700 dark:text-slate-200">
                  Newsletter Settings ({portal})
                </h3>
              </div>
              <label className="flex items-center gap-2 text-xs font-semibold">
                <input
                  type="checkbox"
                  checked={newsletterEnabled}
                  onChange={(e) =>
                    updatePortal({
                      newsletter_enabled: e.target.checked,
                      newsletter: { ...newsletter, enabled: e.target.checked },
                    })
                  }
                />
                Enabled
              </label>
            </div>
            <div className="grid gap-3 sm:grid-cols-2">
              <label className="text-xs font-semibold text-slate-700 dark:text-slate-300">
                Heading
                <input
                  value={newsletter.title ?? ""}
                  onChange={(e) =>
                    updatePortal({
                      newsletter: { ...newsletter, title: e.target.value },
                    })
                  }
                  placeholder="Subscribe to our newsletter"
                  className="mt-1 w-full rounded-md border border-slate-300 px-2.5 py-1.5 text-xs dark:border-slate-700 dark:bg-slate-950"
                />
              </label>
              <label className="text-xs font-semibold text-slate-700 dark:text-slate-300">
                Consent Label
                <input
                  value={newsletter.consent_label ?? ""}
                  onChange={(e) =>
                    updatePortal({
                      newsletter: {
                        ...newsletter,
                        consent_label: e.target.value,
                      },
                    })
                  }
                  placeholder="I agree to receive updates..."
                  className="mt-1 w-full rounded-md border border-slate-300 px-2.5 py-1.5 text-xs dark:border-slate-700 dark:bg-slate-950"
                />
              </label>
            </div>
            <label className="block text-xs font-semibold text-slate-700 dark:text-slate-300">
              Description
              <input
                value={newsletter.description ?? ""}
                onChange={(e) =>
                  updatePortal({
                    newsletter: { ...newsletter, description: e.target.value },
                  })
                }
                placeholder="Product updates and platform news."
                className="mt-1 w-full rounded-md border border-slate-300 px-2.5 py-1.5 text-xs dark:border-slate-700 dark:bg-slate-950"
              />
            </label>
          </section>
        </div>
      )}
    </div>
  );
}
