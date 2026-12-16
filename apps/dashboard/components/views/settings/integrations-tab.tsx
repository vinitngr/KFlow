"use client";

import { useEffect, useState } from "react";
import { useAuth } from "@/hooks/use-auth";
import { useKFlow } from "@/hooks/use-kflow";
import { useConfirm } from "@/hooks/use-confirm";
import type { ServerInfo } from "@/lib/types";
import type { ApiKeyInfo } from "@/lib/types";
import { apiErrorMessage } from "@/lib/api-error";
import { Button, Pill } from "@/components/ui/primitives";
import { SettingRow, SettingsBody, SettingsCard, SettingsHead, settingsInput } from "@/components/ui/settings";

function CodeChip({ value }: { value: string }) {
  return (
    <span className="max-w-full truncate rounded-md bg-col px-2.5 py-1.5 font-mono text-[11px] font-medium text-mute" title={value}>
      {value}
    </span>
  );
}

export function IntegrationsTab({ server, canEdit }: { server: ServerInfo | null; canEdit: boolean }) {
  const { toast } = useKFlow();
  const { confirm, dialog } = useConfirm();
  const [keys, setKeys] = useState<ApiKeyInfo[]>([]);
  const [newName, setNewName] = useState("Kipps tools");
  const [creating, setCreating] = useState(false);
  const [freshToken, setFreshToken] = useState<string | null>(null);

  useEffect(() => {
    if (!canEdit) return;
    let cancelled = false;
    async function loadKeys() {
      try {
        const response = await fetch("/api/admin/api-keys", { cache: "no-store" });
        if (!response.ok) return;
        const body = (await response.json()) as { keys: ApiKeyInfo[] };
        if (!cancelled) setKeys(body.keys ?? []);
      } catch {
        /* the section just stays empty */
      }
    }
    void loadKeys();
    return () => {
      cancelled = true;
    };
  }, [canEdit]);

  async function createKey() {
    setCreating(true);
    try {
      const response = await fetch("/api/admin/api-keys", {
        method: "POST",
        headers: { "content-type": "application/json" },
        body: JSON.stringify({ name: newName.trim() || "API key" }),
      });
      if (!response.ok) {
        toast(await apiErrorMessage(response, "Could not create the key"), undefined);
        return;
      }
      const body = (await response.json()) as { key: ApiKeyInfo; token: string };
      setFreshToken(body.token);
      setKeys((prev) => [body.key, ...prev]);
      toast("API key created", "Copy it now — it is shown only once");
    } catch {
      toast("Could not reach the KFlow API", undefined);
    } finally {
      setCreating(false);
    }
  }

  async function revokeKey(id: string, name: string) {
    const ok = await confirm({
      title: `Revoke "${name}"?`,
      message: "External systems using this key stop working immediately. This can't be undone.",
      confirmLabel: "Revoke key",
      danger: true,
    });
    if (!ok) return;
    try {
      const response = await fetch(`/api/admin/api-keys/${id}`, { method: "DELETE" });
      if (!response.ok) {
        toast(await apiErrorMessage(response, "Could not revoke the key"), undefined);
        return;
      }
      setKeys((prev) => prev.filter((k) => k.id !== id));
      toast("API key revoked", "Calls using it stop working immediately");
    } catch {
      toast("Could not reach the KFlow API", undefined);
    }
  }

  return (
    <>
      <SettingsCard>
        <SettingsHead
          title="Kipps.ai connection"
          desc="Kipps.ai owns the WhatsApp side. KFlow adds the ops layer on top."
          aside={<Pill tone="success">Connected</Pill>}
        />
        <SettingsBody>
          <SettingRow title="Kipps.ai inbox base URL" desc="Chat links are built as base URL + /chat/ID. Managed in server config (KFLOW_KIPPS_INBOX_URL).">
            <CodeChip value={server?.kippsInboxUrl ?? "—"} />
          </SettingRow>
          <SettingRow title="Webhook for new chats" desc="Kipps.ai posts every message here so KFlow can summarise and tag it. Managed in server config.">
            <CodeChip value={server?.webhookUrl ?? "—"} />
          </SettingRow>
          <SettingRow title="WhatsApp via Kipps.ai" desc="Customer replies and ratings flow back into KFlow.">
            <Pill tone="success">Connected</Pill>
          </SettingRow>
          <SettingRow title="API &amp; Tools Docs" desc="Interactive Swagger UI (including the tools section) and OpenAPI schema for Kipps.">
            <div className="flex items-center gap-2">
              <a href="/api/docs" target="_blank" rel="noreferrer" className="text-[12px] font-medium text-brand hover:underline">
                Open /api/docs
              </a>
              <CodeChip value="/api/openapi.json" />
            </div>
          </SettingRow>
        </SettingsBody>
      </SettingsCard>

      {canEdit ? (
        <SettingsCard>
          <SettingsHead title="API keys" desc="Keys that let external systems call KFlow. Rotate anytime; revoke old ones when replaced." />
          <SettingsBody>
            <SettingRow title="Create a key" desc="Give it a label so it is recognisable later.">
              <div className="flex items-center gap-2">
                <input
                  className={`${settingsInput} w-44`}
                  value={newName}
                  onChange={(e) => setNewName(e.target.value)}
                  placeholder="e.g. Kipps tools"
                />
                <Button size="sm" variant="pri" disabled={creating} onClick={() => void createKey()}>
                  {creating ? "Creating…" : "Generate key"}
                </Button>
              </div>
            </SettingRow>
          </SettingsBody>

          {freshToken ? (
            <div className="mx-5 mb-4 rounded-lg border border-warn/40 bg-warn-bg px-4 py-3">
              <div className="text-[12px] font-semibold text-warn">Copy this now — it will not be shown again</div>
              <div className="mt-2 flex items-center gap-2">
                <code className="min-w-0 flex-1 truncate rounded-md bg-card px-2.5 py-1.5 font-mono text-[12px] text-ink">{freshToken}</code>
                <Button
                  size="sm"
                  variant="ghost"
                  onClick={() => {
                    void navigator.clipboard?.writeText(freshToken);
                    toast("Copied to clipboard", undefined);
                  }}
                >
                  Copy
                </Button>
                <Button size="sm" variant="ghost" onClick={() => setFreshToken(null)}>
                  Done
                </Button>
              </div>
            </div>
          ) : null}

          <div className="border-t border-line">
            {keys.length ? (
              <ul className="divide-y divide-line/70">
                {keys.map((key) => (
                  <li key={key.id} className="flex flex-wrap items-center gap-3 px-5 py-3">
                    <span className="min-w-0">
                      <b className="block truncate text-[13px] font-semibold text-ink">{key.name}</b>
                      <small className="block truncate font-mono text-[11px] text-mute">{key.prefix}••••••••</small>
                    </span>
                    <span className="ml-auto flex items-center gap-3 text-[11.5px] text-mute">
                      {key.lastUsedAt ? <span>Last used {new Date(key.lastUsedAt).toLocaleString()}</span> : <span>Never used</span>}
                      <Button size="sm" variant="ghost" onClick={() => void revokeKey(key.id, key.name)}>
                        Revoke
                      </Button>
                    </span>
                  </li>
                ))}
              </ul>
            ) : (
              <div className="px-5 py-4 text-[12.5px] text-mute">No active keys. Generate one when Kipps needs to call KFlow.</div>
            )}
          </div>
        </SettingsCard>
      ) : (
        <SettingsCard>
          <SettingsHead title="API keys" desc="Admins manage API keys here." />
          <div className="px-5 py-4 text-[12.5px] text-mute">Only admins can create or revoke API keys.</div>
        </SettingsCard>
      )}
      {dialog}
    </>
  );
}
