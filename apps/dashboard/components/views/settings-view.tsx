"use client";

import { useState } from "react";
import { useKFlow } from "@/hooks/use-kflow";
import { Button, Pill, Toggle } from "@/components/ui/primitives";
import { Field, NumberBox, Segmented, SettingRow, SettingsBody, SettingsCard, SettingsHead, settingsInput } from "@/components/ui/settings";
import { Icon } from "@/components/ui/icons";
import { cn } from "@/lib/cn";
import { EscalationPanel } from "./escalation-panel";

const TABS = [
  { id: "General", label: "General", icon: "settings" },
  { id: "Email (SMTP)", label: "Email delivery", icon: "mail" },
  { id: "Kipps Voice", label: "Kipps Voice", icon: "call" },
  { id: "Escalation", label: "Escalation", icon: "routing" },
  { id: "Refund policy", label: "Refund policy", icon: "refund" },
  { id: "Integrations", label: "Integrations", icon: "broadcast" },
] as const;

type Tab = (typeof TABS)[number]["id"];

function MonitorIcon() {
  return (
    <svg width="13" height="13" viewBox="0 0 16 16" fill="none" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
      <rect x="1.8" y="2.6" width="12.4" height="8.4" rx="1.4" />
      <path d="M5.5 13.4h5M8 11v2.4" />
    </svg>
  );
}

function SunIcon() {
  return (
    <svg width="13" height="13" viewBox="0 0 16 16" fill="none" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" aria-hidden="true">
      <circle cx="8" cy="8" r="2.8" />
      <path d="M8 1.4v1.6M8 13v1.6M1.4 8h1.6M13 8h1.6M3.3 3.3l1.1 1.1M11.6 11.6l1.1 1.1M3.3 12.7l1.1-1.1M11.6 4.4l1.1-1.1" />
    </svg>
  );
}

function MoonIcon() {
  return (
    <svg width="13" height="13" viewBox="0 0 16 16" fill="none" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
      <path d="M13.4 9.6A5.6 5.6 0 0 1 6.4 2.6a5.6 5.6 0 1 0 7 7z" />
    </svg>
  );
}

const THEME_OPTIONS = [
  { value: "system" as const, label: "System", icon: <MonitorIcon /> },
  { value: "light" as const, label: "Light", icon: <SunIcon /> },
  { value: "dark" as const, label: "Dark", icon: <MoonIcon /> },
];

export function SettingsView() {
  const { data, setSetting, toast } = useKFlow();
  const s = data.settings;
  const [tab, setTab] = useState<Tab>("General");

  return (
    <>
      <header className="px-8 pt-[22px]">
        <div className="mx-auto max-w-[1120px]">
          <div className="text-xs text-mute">Admin / Settings</div>
          <h1 className="mt-0.5 mb-1 text-2xl font-semibold tracking-[-0.02em]">Settings</h1>
          <div className="text-[13px] text-mute">Workspace, email delivery, Kipps Voice, escalation, refund policy and integrations.</div>
        </div>
      </header>

      <div className="px-8 pt-6 pb-11">
        <div className="mx-auto flex max-w-[1120px] flex-col gap-6 lg:flex-row lg:gap-8">
          <aside className="lg:w-[220px] lg:flex-none">
            <div className="lg:sticky lg:top-6">
              <div className="scrollbar-none -mx-1 flex gap-1 overflow-x-auto px-1 pb-1 lg:mx-0 lg:flex-col lg:gap-0.5 lg:overflow-visible lg:px-0 lg:pb-0">
                {TABS.map((item) => {
                  const active = tab === item.id;
                  return (
                    <button
                      key={item.id}
                      onClick={() => setTab(item.id)}
                      className={cn(
                        "flex flex-none items-center gap-2.5 whitespace-nowrap rounded-lg px-2.5 py-2 text-left text-[13px] font-medium transition-colors",
                        active ? "bg-brand-bg text-brand-dark" : "text-ink-2 hover:bg-col hover:text-ink"
                      )}
                    >
                      <Icon name={item.icon} size={14} className={cn("flex-none", active ? "text-brand" : "text-mute")} />
                      {item.label}
                    </button>
                  );
                })}
              </div>

              <div className="mt-5 hidden rounded-xl border border-line bg-card px-3.5 py-3 lg:block">
                <div className="flex items-center gap-1.5 text-[10.5px] font-semibold tracking-[0.07em] text-mute uppercase">
                  <span className="h-1.5 w-1.5 rounded-full bg-success" />
                  Auto-saved
                </div>
                <p className="mt-1 text-[11.5px] leading-relaxed text-mute">Changes save when you leave a field — there is no submit button.</p>
              </div>
            </div>
          </aside>

          <div className="min-w-0 flex-1 space-y-4">
            {tab === "General" ? (
              <>
                <SettingsCard>
                  <SettingsHead title="Workspace details" desc="Basics your teammates and customers will see." />
                  <div className="grid gap-4 px-5 py-5 sm:grid-cols-2">
                    <Field label="Workspace name" hint="Shown in emails and WhatsApp templates">
                      <input className={settingsInput} defaultValue={s.workspace} onBlur={(e) => setSetting("workspace", e.target.value.trim() || "Kipps.ai")} />
                    </Field>
                    <Field label="Support email" hint="Replies go here when a teammate is unavailable">
                      <input className={settingsInput} defaultValue={s.supportEmail} onBlur={(e) => setSetting("supportEmail", e.target.value.trim() || "support@kipps.ai")} />
                    </Field>
                  </div>
                </SettingsCard>

                <SettingsCard>
                  <SettingsHead title="Preferences" desc="Appearance and the weekly summary email." />
                  <SettingsBody>
                    <SettingRow title="Appearance" desc="Follow your OS, or pin KFlow to light or dark.">
                      <Segmented
                        value={s.theme}
                        options={THEME_OPTIONS}
                        onChange={(theme) => {
                          setSetting("theme", theme);
                          toast(theme === "system" ? "Theme set to System" : theme === "dark" ? "Dark theme on" : "Light theme on", theme === "system" ? "Follows your OS appearance" : undefined);
                        }}
                      />
                    </SettingRow>
                    <SettingRow title="Weekly email digest" desc="Every Monday: SLA misses, refund value and new demand signals.">
                      <Toggle on={false} onClick={() => toast("Digest scheduling is backend work", "We'll wire this when the API lands")} />
                    </SettingRow>
                  </SettingsBody>
                </SettingsCard>
              </>
            ) : null}

            {tab === "Email (SMTP)" ? (
              <SettingsCard>
                <SettingsHead
                  title="Email delivery"
                  desc="Escalation emails to the team are sent through this SMTP server."
                  aside={<Pill tone="warn">Not connected</Pill>}
                />
                <div className="grid gap-4 px-5 py-5 sm:grid-cols-2">
                  <Field label="SMTP host">
                    <input className={settingsInput} defaultValue={s.smtp.host} onBlur={(e) => setSetting("smtp", { ...s.smtp, host: e.target.value.trim() || s.smtp.host })} />
                  </Field>
                  <Field label="Port">
                    <input type="number" className={settingsInput} defaultValue={s.smtp.port} onBlur={(e) => setSetting("smtp", { ...s.smtp, port: Number(e.target.value) || 587 })} />
                  </Field>
                  <Field label="Username">
                    <input className={settingsInput} defaultValue={s.smtp.user} onBlur={(e) => setSetting("smtp", { ...s.smtp, user: e.target.value.trim() || s.smtp.user })} />
                  </Field>
                  <Field label="Password">
                    <input type="password" className={settingsInput} defaultValue={s.smtp.pass} onBlur={(e) => setSetting("smtp", { ...s.smtp, pass: e.target.value || s.smtp.pass })} />
                  </Field>
                  <Field label="From address" hint="Escalation emails are sent from here">
                    <input className={settingsInput} defaultValue={s.smtp.from} onBlur={(e) => setSetting("smtp", { ...s.smtp, from: e.target.value.trim() || s.smtp.from })} />
                  </Field>
                  <Field label="Security">
                    <select className={settingsInput} value={s.smtp.secure ? "tls" : "none"} onChange={(e) => setSetting("smtp", { ...s.smtp, secure: e.target.value === "tls" })}>
                      <option value="tls">STARTTLS / SSL</option>
                      <option value="none">None (not recommended)</option>
                    </select>
                  </Field>
                </div>
                <div className="flex flex-wrap items-center gap-3 border-t border-line bg-col/40 px-5 py-3.5">
                  <span className="text-[12px] text-mute">Credentials are stored encrypted. Nothing is sent until the backend is connected.</span>
                  <Button size="sm" className="ml-auto" onClick={() => toast("Test email queued", `Would be sent to ${s.supportEmail} from ${s.smtp.from}`)}>
                    Send test email
                  </Button>
                </div>
              </SettingsCard>
            ) : null}

            {tab === "Kipps Voice" ? (
              <SettingsCard>
                <SettingsHead
                  title="Kipps Voice"
                  desc="Let agents call customers over Kipps Voice routing — for people who'd rather talk than chat."
                  aside={
                    <>
                      <Pill tone={s.voice.enabled ? "success" : "neutral"}>{s.voice.enabled ? "On" : "Off"}</Pill>
                      <Toggle on={s.voice.enabled} onClick={() => setSetting("voice", { ...s.voice, enabled: !s.voice.enabled })} />
                    </>
                  }
                />
                <div className={cn("grid gap-4 px-5 py-5 sm:grid-cols-2", s.voice.enabled ? "" : "pointer-events-none opacity-50")}>
                  <Field label="Agent voice">
                    <select className={settingsInput} value={s.voice.agentVoice} onChange={(e) => setSetting("voice", { ...s.voice, agentVoice: e.target.value })}>
                      {["Aarav · EN-IN (Indian English)", "Meera · EN-IN (Indian English)", "Rohit · HI-IN (Hindi)", "Neutral · EN-US"].map((v) => (
                        <option key={v} value={v}>{v}</option>
                      ))}
                    </select>
                  </Field>
                  <Field label="Outbound caller ID" hint="Shown to customers on incoming calls">
                    <input className={settingsInput} defaultValue={s.voice.callerId} onBlur={(e) => setSetting("voice", { ...s.voice, callerId: e.target.value.trim() || s.voice.callerId })} />
                  </Field>
                  <Field label="Ring timeout" hint="Move on if nobody picks up within this time">
                    <NumberBox
                      className="w-28"
                      min={5}
                      max={120}
                      suffix="sec"
                      defaultValue={s.voice.ringTimeout}
                      onBlur={(e) => setSetting("voice", { ...s.voice, ringTimeout: Math.min(120, Math.max(5, Number(e.target.value) || 25)) })}
                    />
                  </Field>
                  <Field label="If the call is missed">
                    <select className={settingsInput} value={s.voice.fallback ? "wa" : "none"} onChange={(e) => setSetting("voice", { ...s.voice, fallback: e.target.value === "wa" })}>
                      <option value="wa">Fall back to WhatsApp message</option>
                      <option value="none">Do nothing, agent retries later</option>
                    </select>
                  </Field>
                </div>
                <div className="flex flex-wrap items-center gap-3 border-t border-line bg-col/40 px-5 py-3.5">
                  <span className="text-[12px] text-mute">Kipps Voice places the call, streams the transcript back, and KFlow files the summary on the chat.</span>
                  <Button size="sm" className="ml-auto" onClick={() => toast("Test call placed via Kipps Voice", `Ringing ${s.voice.callerId} with ${s.voice.agentVoice.split(" · ")[0]}`)}>
                    Place a test call
                  </Button>
                </div>
              </SettingsCard>
            ) : null}

            {tab === "Escalation" ? <EscalationPanel /> : null}

            {tab === "Refund policy" ? (
              <SettingsCard>
                <SettingsHead title="Refund policy" desc="Used by the automated check on the Refunds board." />
                <SettingsBody>
                  <SettingRow title="Auto-check threshold" desc="Claims at or above this score are pre-verified and wait for one-click approval.">
                    <NumberBox
                      className="w-24"
                      min={50}
                      max={100}
                      suffix="%"
                      defaultValue={s.auto}
                      onBlur={(e) => setSetting("auto", Math.min(100, Math.max(50, Number(e.target.value) || 85)))}
                    />
                  </SettingRow>
                  <SettingRow title="High-value gate" desc="Refunds above this amount, or with no proof, go to Needs review.">
                    <NumberBox
                      className="w-32"
                      min={0}
                      suffix="₹"
                      defaultValue={s.high}
                      onBlur={(e) => setSetting("high", Number(e.target.value) || 0)}
                    />
                  </SettingRow>
                  <SettingRow title="Refund window" desc="Days from purchase inside which a refund can be raised.">
                    <NumberBox
                      className="w-28"
                      min={1}
                      max={90}
                      suffix="days"
                      defaultValue={s.windowDays}
                      onBlur={(e) => setSetting("windowDays", Math.max(1, Number(e.target.value) || 7))}
                    />
                  </SettingRow>
                  <SettingRow title="Progress limit" desc="Learners past this course progress are not auto-approved.">
                    <NumberBox
                      className="w-24"
                      min={0}
                      max={100}
                      suffix="%"
                      defaultValue={s.progressLimit}
                      onBlur={(e) => setSetting("progressLimit", Math.min(100, Math.max(0, Number(e.target.value) || 20)))}
                    />
                  </SettingRow>
                </SettingsBody>
              </SettingsCard>
            ) : null}

            {tab === "Integrations" ? (
              <SettingsCard>
                <SettingsHead
                  title="Integrations"
                  desc="Kipps.ai owns the WhatsApp side. KFlow adds the ops layer on top."
                  aside={<Pill tone="success">Connected</Pill>}
                />
                <div className="px-5 py-5">
                  <Field label="Kipps.ai inbox base URL" hint="Chat links are built as base URL + /chat/ID">
                    <input
                      className={settingsInput}
                      defaultValue={s.kipps}
                      onBlur={(e) => {
                        setSetting("kipps", e.target.value.trim() || "https://app.kipps.ai/inbox");
                        toast("Inbox URL saved");
                      }}
                    />
                  </Field>
                </div>
                <SettingsBody className="border-t border-line">
                  <SettingRow title="Webhook for new chats" desc="Kipps.ai posts every message here so KFlow can summarise and tag it.">
                    <span className="max-w-full truncate rounded-md bg-col px-2.5 py-1.5 font-mono text-[11px] font-medium text-mute">{s.webhook}</span>
                  </SettingRow>
                  <SettingRow title="API key" desc="Used by the Kipps.ai workflow to call KFlow.">
                    <span className="max-w-full truncate rounded-md bg-col px-2.5 py-1.5 font-mono text-[11px] font-medium text-mute">{s.apiKey}</span>
                    <Button size="sm" onClick={() => toast("New key copied", "Keep it secret, it is shown once")}>Rotate</Button>
                  </SettingRow>
                  <SettingRow title="WhatsApp via Kipps.ai" desc="Customer replies and ratings flow back into KFlow.">
                    <Pill tone="success">Connected</Pill>
                  </SettingRow>
                </SettingsBody>
              </SettingsCard>
            ) : null}
          </div>
        </div>
      </div>
    </>
  );
}
