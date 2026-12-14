"use client";

import { useState } from "react";
import { useAuth } from "@/hooks/use-auth";
import { useKFlow } from "@/hooks/use-kflow";
import type { AdminSettingsDoc, ServerInfo } from "@/lib/types";
import { apiErrorMessage } from "@/lib/api-error";
import { Button, Pill } from "@/components/ui/primitives";
import { Field, Segmented, SettingRow, SettingsBody, SettingsCard, SettingsHead, settingsInput } from "@/components/ui/settings";

const PROVIDER_LABELS: Record<string, string> = {
  console: "Log only (dev)",
  brevo: "Brevo",
};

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
  const providers = server?.availableEmailProviders ?? ["console"];
  const brevoConfigured = server?.brevoConfigured ?? false;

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
          doc.email.provider === "brevo" ? (
            <Pill tone={brevoConfigured ? "success" : "warn"}>{brevoConfigured ? "Brevo connected" : "Key missing"}</Pill>
          ) : (
            <Pill tone="neutral">Log only</Pill>
          )
        }
      />
      <SettingsBody>
        <SettingRow
          title="Provider"
          desc={
            brevoConfigured
              ? "The Brevo key lives in server config (KFLOW_BREVO_API_KEY) and never reaches the browser."
              : "To enable Brevo, set KFLOW_BREVO_API_KEY on the server. The key never reaches the browser."
          }
        >
          <Segmented
            value={providers.includes(doc.email.provider) ? doc.email.provider : providers[0]}
            options={providers.map((p) => ({ value: p, label: PROVIDER_LABELS[p] ?? p }))}
            onChange={(provider) => update({ ...doc.email, provider })}
          />
        </SettingRow>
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
          {doc.email.provider === "brevo"
            ? "Sends a real email through Brevo — check the recipient's inbox."
            : "Log-only provider: emails print to the API server log instead of being sent."}
        </span>
        {user ? (
          <Button size="sm" className="ml-auto" disabled={testing} onClick={() => void sendTest()}>
            {testing ? "Sending…" : "Send test email"}
          </Button>
        ) : null}
      </div>
    </SettingsCard>
  );
}
