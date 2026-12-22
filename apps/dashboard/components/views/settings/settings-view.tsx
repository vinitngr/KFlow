"use client";

import { useRouter, useSearchParams } from "next/navigation";
import { useAuth } from "@/hooks/use-auth";
import { useSettings, type SettingsSection } from "@/hooks/use-settings";
import type { AdminSettingsDoc } from "@/lib/types";
import { useKFlow } from "@/hooks/use-kflow";
import { canManageTeam } from "@/lib/roles";
import { Icon } from "@/components/ui/icons";
import { Button } from "@/components/ui/primitives";
import { cn } from "@/lib/cn";
import { ini } from "@/lib/utils";
import { GeneralTab } from "./general-tab";
import { EmailTab } from "./email-tab";
import { SchemaPolicyTab } from "./schema-policy-tab";
import { PaymentsTab } from "./payments-tab";
import { IntegrationsTab } from "./integrations-tab";
import { AccountTab } from "./account-tab";
import { PersonalAlertsCard } from "./personal-alerts-card";

type TabId =
  | "general"
  | "email"
  | "kipps-voice"
  | "refund-policy"
  | "enrollment"
  | "payments"
  | "demo-classes"
  | "notifications"
  | "escalation"
  | "activity"
  | "integrations"
  | "account";

type TabDef = { id: TabId; label: string; icon: string; soon?: boolean };

const TABS: TabDef[] = [
  { id: "general", label: "General", icon: "settings" },
  { id: "email", label: "Email delivery", icon: "mail" },
  { id: "kipps-voice", label: "Kipps Voice", icon: "call", soon: true },
  { id: "refund-policy", label: "Refund policy", icon: "refund" },
  { id: "enrollment", label: "Enrollment", icon: "enroll" },
  { id: "payments", label: "Payments", icon: "refund" },
  { id: "demo-classes", label: "Demo classes", icon: "video" },
  { id: "notifications", label: "Notifications", icon: "mail" },
  { id: "escalation", label: "Escalations", icon: "routing" },
  { id: "activity", label: "Activity", icon: "settings" },
  { id: "integrations", label: "Integrations", icon: "plug" },
  { id: "account", label: "Account", icon: "user" },
];

/** Which settings sections a tab saves (tabs not listed have no dirty state). */
const SAVEABLE: Partial<Record<TabId, SettingsSection | SettingsSection[]>> = {
  general: "general",
  email: "email",
  "refund-policy": "refundPolicy",
  enrollment: "enrollmentPolicy",
  payments: ["paymentGateway", "paymentPolicy"],
  "demo-classes": "demoPolicy",
  notifications: "notifications",
  escalation: "escalation",
  activity: "activityLogging",
};

function sectionsFor(tab: TabId): SettingsSection[] {
  const saved = SAVEABLE[tab];
  if (!saved) return [];
  return Array.isArray(saved) ? saved : [saved];
}

/** Policy tabs rendered entirely from the API field schema. */
const SCHEMA_TABS: Partial<
  Record<TabId, { section: "refundPolicy" | "enrollmentPolicy" | "paymentPolicy" | "demoPolicy" | "notifications" | "escalation" | "activityLogging"; title: string; desc: string }>
> = {
  "refund-policy": {
    section: "refundPolicy",
    title: "Refund policy",
    desc: "Used by the automated check on the Refunds board.",
  },
  enrollment: {
    section: "enrollmentPolicy",
    title: "Enrollment policy",
    desc: "Who can enroll and how seats are held while payment is pending.",
  },
  "demo-classes": {
    section: "demoPolicy",
    title: "Demo requests",
    desc: "How demo requests are handled. Per-course demo setup (enabled, capacity, session, meeting link) lives on the course.",
  },
  notifications: {
    section: "notifications",
    title: "Notifications",
    desc: "Choose which WhatsApp updates learners receive. Messages need a configured sender and the matching approved template.",
  },
  escalation: {
    section: "escalation",
    title: "Escalations",
    desc: "How the assigned teammate is alerted when a learner needs a person.",
  },
  activity: {
    section: "activityLogging",
    title: "Activity logging",
    desc: "Choose which event groups to include when activity filtering is enabled. Security and settings events always remain recorded. These preferences are saved now; filtering will be connected later.",
  },
};

/** The signed-in user, pinned above the tab list. Opens the Account tab. */
function AccountHeader({ onOpen, active }: { onOpen: () => void; active: boolean }) {
  const { user } = useAuth();
  if (!user) return null;
  return (
    <button
      onClick={onOpen}
      className={cn(
        "hidden w-full items-center gap-2.5 rounded-xl border bg-card px-3 py-2.5 text-left transition-colors lg:flex",
        active ? "border-brand/50 ring-2 ring-brand-bg" : "border-line hover:border-line-2"
      )}
    >
      <span
        className="grid h-9 w-9 flex-none place-items-center rounded-full text-[11px] font-semibold text-white"
        style={{ background: user.hue ?? "var(--color-avatar-fallback)" }}
      >
        {ini(user.name)}
      </span>
      <span className="min-w-0">
        <b className="block truncate text-[12.5px] font-semibold text-ink">{user.name}</b>
        <small className="block truncate text-[11px] text-mute">{user.role} · Account</small>
      </span>
    </button>
  );
}

export function SettingsView() {
  const router = useRouter();
  const searchParams = useSearchParams();
  const { user } = useAuth();
  const settings = useSettings();
  const { toast } = useKFlow();

  const param = searchParams.get("tab");
  // "Soon" tabs have no page yet — they resolve to General.
  const active = (TABS.find((t) => t.id === param && !t.soon)?.id ?? "general") as TabId;
  // Owner and admin may edit; manager and member are read-only (same rule the API enforces).
  const canEdit = canManageTeam(user?.role ?? "");
  const sections = sectionsFor(active);

  const setTab = (id: TabId) => router.replace(`/admin/settings?tab=${id}`, { scroll: false });

  return (
    <>
      <header className="px-8 pt-[22px]">
        <div className="mx-auto max-w-[1120px]">
          <div className="text-xs text-mute">Admin / Settings</div>
          <h1 className="mt-0.5 mb-1 text-2xl font-semibold tracking-[-0.02em]">Settings</h1>
          <div className="text-[13px] text-mute">Workspace, email delivery, policies and integrations.</div>
        </div>
      </header>

      <div className="px-8 pt-6 pb-11">
        <div className="mx-auto flex max-w-[1120px] flex-col gap-6 lg:flex-row lg:gap-8">
          <aside className="lg:w-[220px] lg:flex-none">
            <div className="lg:sticky lg:top-6">
              <AccountHeader onOpen={() => setTab("account")} active={active === "account"} />

              <div className="scrollbar-none -mx-1 mt-3 flex gap-1 overflow-x-auto px-1 pb-1 lg:mx-0 lg:flex-col lg:gap-0.5 lg:overflow-visible lg:px-0 lg:pb-0">
                {TABS.map((item) => {
                  const on = active === item.id;
                  return (
                    <button
                      key={item.id}
                      disabled={item.soon}
                      onClick={() => !item.soon && setTab(item.id)}
                      className={cn(
                        "flex flex-none items-center gap-2.5 whitespace-nowrap rounded-lg px-2.5 py-2 text-left text-[13px] font-medium transition-colors",
                        item.soon && "cursor-not-allowed opacity-50",
                        on
                          ? "bg-brand-bg text-brand-dark"
                          : "text-ink-2 hover:bg-col hover:text-ink"
                      )}
                    >
                      <Icon
                        name={item.icon as Parameters<typeof Icon>[0]["name"]}
                        size={14}
                        className={cn("flex-none", on ? "text-brand" : "text-mute")}
                      />
                      {item.label}
                      {item.soon ? (
                        <span className="ml-auto rounded-full bg-col px-1.5 py-px text-[9px] font-semibold tracking-wide text-mute uppercase">
                          Soon
                        </span>
                      ) : null}
                    </button>
                  );
                })}
              </div>

              {(() => {
                const dirtySections = canEdit ? sections.filter((s) => settings.dirty(s)) : [];
                if (dirtySections.length === 0) return null;
                const busy = settings.savingSection !== null && dirtySections.includes(settings.savingSection);
                return (
                  <div className="mt-3 flex items-center gap-2 border-t border-line pt-3">
                    <Button
                      size="sm"
                      variant="pri"
                      disabled={busy}
                      onClick={async () => {
                        for (const s of dirtySections) {
                          const ok = await settings.save(s);
                          if (!ok) {
                            toast(settings.error ?? "Could not save settings", undefined);
                            return;
                          }
                        }
                        toast("Settings saved", undefined);
                      }}
                    >
                      {busy ? "Saving…" : "Save"}
                    </Button>
                    <Button
                      size="sm"
                      variant="ghost"
                      disabled={busy}
                      onClick={() => dirtySections.forEach((s) => settings.discard(s))}
                    >
                      Discard
                    </Button>
                  </div>
                );
              })()}
              {canEdit ? null : (
                <p className="mt-3 border-t border-line pt-3 text-[11.5px] text-mute">View only — admins can change these settings.</p>
              )}
            </div>
          </aside>

          <div className="min-w-0 flex-1 space-y-4">
            {settings.loading ? (
              <div className="rounded-xl border border-line bg-card px-5 py-10 text-center text-[13px] text-mute">Loading settings…</div>
            ) : settings.doc ? (
              <>
                {active === "general" ? (
                  <GeneralTab
                    doc={settings.doc}
                    canEdit={canEdit}
                    onNameChange={(value) => settings.update("workspaceName", value)}
                    onEmailChange={(value) => settings.update("supportEmail", value.trim() ? value.trim() : null)}
                    onTagsChange={(value) => settings.update("tags", value)}
                    onPhonePrivacyChange={(value) => settings.update("maskPhoneNumbers", value)}
                    onEmailPrivacyChange={(value) => settings.update("maskEmailAddresses", value)}
                  />
                ) : null}
                {active === "email" ? (
                  <EmailTab
                    doc={settings.doc}
                    server={settings.server}
                    canEdit={canEdit}
                    update={(value) => settings.update("email", value)}
                  />
                ) : null}
                {Object.entries(SCHEMA_TABS).map(([tabId, cfg]) => {
                  if (active !== tabId) return null;
                  const section = cfg.section;
                  const values = settings.doc![section] as unknown as Record<string, unknown>;
                  return (
                    <SchemaPolicyTab
                      key={tabId}
                      title={cfg.title}
                      desc={cfg.desc}
                      fields={settings.doc!.fieldSchema[section]}
                      values={values}
                      canEdit={canEdit}
                      onChange={(next) =>
                        settings.update(
                          section,
                          next as unknown as (typeof settings.doc)[typeof section]
                        )
                      }
                    />
                  );
                })}
                {active === "escalation" ? <PersonalAlertsCard /> : null}
                {active === "payments" ? (
                  <PaymentsTab
                    doc={settings.doc}
                    server={settings.server}
                    fields={settings.doc!.fieldSchema.paymentPolicy}
                    canEdit={canEdit}
                    onGatewayChange={(value) => settings.update("paymentGateway", value)}
                    onPolicyChange={(next) =>
                      settings.update("paymentPolicy", next as unknown as AdminSettingsDoc["paymentPolicy"])
                    }
                  />
                ) : null}
                {active === "integrations" ? <IntegrationsTab server={settings.server} canEdit={canEdit} /> : null}
                {active === "account" ? <AccountTab /> : null}
              </>
            ) : (
              <div className="rounded-xl border border-line bg-card px-5 py-10 text-center">
                <p className="text-[13px] text-mute">{settings.error ?? "Settings are unavailable."}</p>
                <Button size="sm" className="mt-3" onClick={() => void settings.reload()}>
                  Try again
                </Button>
              </div>
            )}
          </div>
        </div>
      </div>
    </>
  );
}
