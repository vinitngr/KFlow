"use client";

import { useState } from "react";
import { useAuth } from "@/hooks/use-auth";
import { useKFlow } from "@/hooks/use-kflow";
import type { AdminSettingsDoc, ServerInfo } from "@/lib/types";
import { apiErrorMessage } from "@/lib/api-error";
import { Button, Pill } from "@/components/ui/primitives";
import { Select } from "@/components/ui/select";
import { Field, SettingRow, SettingsBody, SettingsCard, SettingsHead, settingsInput } from "@/components/ui/settings";

export function EmailTab({
  doc,
  server,
  canEdit,
  update,
}: {
  doc: AdminSettingsDoc;
  server: ServerInfo | null;
  canEdit: boolean;
  update: (value: AdminSettingsDoc["email"]) => void;
}) {
  const { user } = useAuth();
  const { toast } = useKFlow();
  const [testing, setTesting] = useState(false);
  const [testTo, setTestTo] = useState("");
  const providers = server?.emailProviderOptions ?? [];
  const selected = providers.find((provider) => provider.value === doc.email.provider);
  const configured = server?.emailConfigured ?? false;

  async function sendTest() {
    setTesting(true);
    try {
      const response = await fetch("/api/admin/settings/test-email", {
        method: "POST",
        headers: { "content-type": "application/json" },
        body: JSON.stringify(testTo.trim() ? { to: testTo.trim() } : {}),
      });
      if (!response.ok) {
        toast(await apiErrorMessage(response, "Test email failed"), undefined);
        return;
      }
      const body = (await response.json()) as { delivered: boolean; provider: string; detail: string };
      if (body.delivered) {
        toast("Test email sent", `Via ${body.provider} — check the inbox`);
      } else {
        toast("Logged only, nothing sent", body.detail || "No delivery provider is configured");
      }
    } catch {
      toast("Could not reach the KFlow API", undefined);
    } finally {
      setTesting(false);
    }
  }

  return (
    <SettingsCard>
      <SettingsHead
        title="Email delivery"
        desc="Escalation and invite emails are sent through the selected provider."
        aside={
          selected?.fields.length ? (
            <Pill tone={configured ? "success" : "warn"}>{configured ? "Configured" : "Not configured"}</Pill>
          ) : (
            <Pill tone="neutral">Log only</Pill>
          )
        }
      />
      <SettingsBody>
        <SettingRow
          title="Provider"
          desc="Choose a delivery provider, then enter its credentials below. Secrets are saved on the server."
        >
          <Select
            className={`${settingsInput} w-56`}
            value={doc.email.provider}
            disabled={!canEdit}
            aria-label="Email provider"
            options={providers.map((provider) => ({ value: provider.value, label: provider.label }))}
            onChange={(value) => update({ ...doc.email, provider: value })}
          />
        </SettingRow>
        {selected?.fields.map((field) => (
          <SettingRow key={field.key} title={field.label} desc={field.configured ? "Saved — leave blank to keep it." : "Required to use this provider."}>
            <input
              className={`${settingsInput} w-64 font-mono`}
              type={field.secret ? "password" : "text"}
              value={String((doc.email as unknown as Record<string, unknown>)[field.key] ?? "")}
              disabled={!canEdit}
              autoComplete="new-password"
              placeholder={field.configured ? "••••••••" : ""}
              onChange={(event) => update({ ...doc.email, [field.key]: event.target.value })}
            />
          </SettingRow>
        ))}
      </SettingsBody>
      <div className="grid gap-4 px-5 py-5 sm:grid-cols-2">
        <Field label="From name" hint="Sender name on every email">
          <input
            className={settingsInput}
            value={doc.email.fromName ?? ""}
            disabled={!canEdit}
            onChange={(e) => update({ ...doc.email, fromName: e.target.value })}
          />
        </Field>
        <Field label="From address" hint="Sender email on every email">
          <input
            className={settingsInput}
            value={doc.email.fromAddress ?? ""}
            placeholder="you@yourdomain.com"
            disabled={!canEdit}
            onChange={(e) => update({ ...doc.email, fromAddress: e.target.value })}
          />
        </Field>
      </div>
      <div className="flex flex-wrap items-center gap-3 border-t border-line bg-col/40 px-5 py-3.5">
        <input
          type="email"
          className={`${settingsInput} h-[34px] w-60`}
          value={testTo}
          placeholder="Send to (empty = support email)"
          onChange={(e) => setTestTo(e.target.value)}
        />
        <span className="min-w-0 flex-1 text-[12px] text-mute">
          {selected?.fields.length
            ? "Sends a real email — save your provider settings before testing."
            : "Log-only provider: emails print to the API server log instead of being sent."}
        </span>
        {user ? (
          <Button size="sm" className="ml-auto" disabled={!canEdit || testing || Boolean(selected?.fields.length && !configured)} onClick={() => void sendTest()}>
            {testing ? "Sending…" : "Send test email"}
          </Button>
        ) : null}
      </div>
    </SettingsCard>
  );
}
