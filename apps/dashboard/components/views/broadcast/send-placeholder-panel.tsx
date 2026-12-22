"use client";

import { useEffect, useMemo, useRef, useState } from "react";
import { Button, Lozenge, Panel, PanelTitle } from "@/components/ui/primitives";
import { Select } from "@/components/ui/select";
import { cn } from "@/lib/cn";
import type { BroadcastPayload } from "@/lib/broadcast-payload";
import {
  getWhatsAppTemplates,
  sendBroadcast,
  syncWhatsAppTemplates,
  type BroadcastSendResponse,
  type WhatsAppTemplate,
} from "@/lib/broadcast-api";

type VarDef = { key: string; label: string; example: string };

const CONTACT_VARS: VarDef[] = [
  { key: "name", label: "Full name", example: "Asha Sharma" },
  { key: "first_name", label: "First name", example: "Asha" },
  { key: "last_name", label: "Last name", example: "Sharma" },
  { key: "phone", label: "Phone number", example: "+9198..." },
  { key: "email", label: "Email", example: "asha@example.com" },
];

function sampleMap() {
  const out: Record<string, string> = {};
  for (const v of CONTACT_VARS) out[v.key] = v.example;
  return out;
}

function renderVars(text: string, sample: Record<string, string>) {
  return text.replace(/{{\s*([a-zA-Z0-9_]+)\s*}}/g, (_, key: string) => sample[key] ?? `{{${key}}}`);
}

function comps(t: WhatsAppTemplate | null | undefined) {
  return Array.isArray(t?.components) ? t!.components : [];
}
function getBodyComponent(t: WhatsAppTemplate) {
  return comps(t).find((c) => String((c as any).type || "").toUpperCase() === "BODY");
}
function getHeaderComponent(t: WhatsAppTemplate) {
  return comps(t).find((c) => String((c as any).type || "").toUpperCase() === "HEADER");
}
function getFooterComponent(t: WhatsAppTemplate) {
  return comps(t).find((c) => String((c as any).type || "").toUpperCase() === "FOOTER");
}
function getButtonsComponent(t: WhatsAppTemplate) {
  return comps(t).find((c) => String((c as any).type || "").toUpperCase() === "BUTTONS");
}

function bodyExamples(t: WhatsAppTemplate): string[] {
  const body = getBodyComponent(t);
  const ex = (body?.example as { body_text?: string[][] } | undefined)?.body_text;
  if (Array.isArray(ex) && Array.isArray(ex[0])) return ex[0].map(String);
  return [];
}

function bodyVarCount(t: WhatsAppTemplate): number {
  const body = getBodyComponent(t);
  const text = String(body?.text || "");
  const matches = text.match(/{{\d+}}/g) || [];
  const nums = matches.map((m) => Number(m.replace(/[{}]/g, "")));
  const max = nums.length ? Math.max(...nums) : 0;
  const examples = bodyExamples(t).length;
  return Math.max(max, examples);
}

function headerKind(t: WhatsAppTemplate): "TEXT" | "IMAGE" | "VIDEO" | "DOCUMENT" | "NONE" {
  const h = getHeaderComponent(t);
  const format = String(h?.format || h?.type || "").toUpperCase();
  if (format === "IMAGE" || format === "VIDEO" || format === "DOCUMENT" || format === "TEXT") return format as any;
  if (h) return "TEXT";
  return "NONE";
}

function insertAt(input: HTMLInputElement | HTMLTextAreaElement, token: string) {
  const start = input.selectionStart ?? input.value.length;
  const end = input.selectionEnd ?? start;
  const before = input.value.slice(0, start);
  const after = input.value.slice(end);
  const cleanedBefore = before.replace(/\/$|{{$/, "");
  const next = cleanedBefore + token + after;
  const pos = (cleanedBefore + token).length;
  return { next, pos };
}

function VarInput({
  label,
  value,
  onChange,
  placeholder,
}: {
  label: string;
  value: string;
  onChange: (v: string) => void;
  placeholder?: string;
}) {
  const [open, setOpen] = useState(false);
  const [query, setQuery] = useState("");
  const ref = useRef<HTMLInputElement | null>(null);

  const filtered = CONTACT_VARS.filter((v) => {
    const q = query.toLowerCase();
    return !q || v.key.includes(q) || v.label.toLowerCase().includes(q);
  });

  function maybeOpen(next: string, caret: number) {
    const before = next.slice(0, caret);
    const m = before.match(/(?:{{\s*([a-zA-Z0-9_]*)|\/([a-zA-Z0-9_]*))$/);
    if (m) {
      setQuery(m[1] ?? m[2] ?? "");
      setOpen(true);
    } else {
      setOpen(false);
      setQuery("");
    }
  }

  function pick(variable: VarDef) {
    const el = ref.current;
    if (!el) return;
    const { next, pos } = insertAt(el, `{{${variable.key}}}`);
    onChange(next);
    setOpen(false);
    setQuery("");
    requestAnimationFrame(() => {
      el.focus();
      el.setSelectionRange(pos, pos);
    });
  }

  return (
    <label className="block">
      <div className="mb-1.5"><span className="text-[12px] font-semibold text-ink-2">{label}</span></div>
      <div className="relative">
        <input
          ref={ref}
          value={value}
          placeholder={placeholder}
          onChange={(e) => { onChange(e.target.value); maybeOpen(e.target.value, e.target.selectionStart ?? e.target.value.length); }}
          onBlur={() => window.setTimeout(() => setOpen(false), 120)}
          onKeyDown={(e) => { if (open && e.key === "Escape") setOpen(false); }}
          className="h-9 w-full rounded-lg border border-line-2 bg-card px-3 text-[13px] text-ink outline-none transition-[border-color,box-shadow] placeholder:text-mute hover:border-mute/50 focus:border-brand focus:ring-2 focus:ring-brand/20"
        />
        {open && filtered.length > 0 ? (
          <div className="absolute z-20 mt-1 w-full overflow-hidden rounded-lg border border-line bg-card p-1 shadow-[0_10px_30px_-8px_rgba(9,30,66,0.3)]">
            {filtered.map((v) => (
              <button key={v.key} type="button" onMouseDown={(e) => { e.preventDefault(); pick(v); }}
                className="flex w-full items-center justify-between gap-3 rounded-md px-2.5 py-1.5 text-left text-[12.5px] hover:bg-col">
                <span className="font-medium text-ink">{v.label}</span>
                <span className="font-mono text-[11px] text-mute">{`{{${v.key}}}`}</span>
              </button>
            ))}
          </div>
        ) : null}
      </div>
    </label>
  );
}

export function SendPlaceholderPanel({
  payload,
  includedCount,
  ignoredCount,
}: {
  payload: BroadcastPayload;
  includedCount: number;
  ignoredCount: number;
}) {
  const [templates, setTemplates] = useState<WhatsAppTemplate[]>([]);
  const [loading, setLoading] = useState(true);
  const [syncing, setSyncing] = useState(false);
  const [loadError, setLoadError] = useState<string | null>(null);
  const [templateName, setTemplateName] = useState("");
  const [values, setValues] = useState<Record<string, string>>({});
  const [headerUrl, setHeaderUrl] = useState("");
  const [sending, setSending] = useState(false);
  const [result, setResult] = useState<BroadcastSendResponse | null>(null);
  const [sendError, setSendError] = useState<string | null>(null);

  async function load() {
    setLoading(true);
    setLoadError(null);
    try {
      const data = await getWhatsAppTemplates();
      setTemplates(data.templates);
    } catch (err) {
      setLoadError(err instanceof Error ? err.message : "Could not load templates");
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => { void load(); }, []);

  async function onSync() {
    setSyncing(true);
    setLoadError(null);
    try {
      const data = await syncWhatsAppTemplates();
      setTemplates(data.templates);
      if (!templateName && data.templates[0]) setTemplateName("");
    } catch (err) {
      setLoadError(err instanceof Error ? err.message : "Could not sync templates");
    } finally {
      setSyncing(false);
    }
  }

  const selected = useMemo(() => templates.find((t) => `${t.name}::${t.language}` === templateName) ?? null, [templates, templateName]);
  const sample = useMemo(() => sampleMap(), []);

  useEffect(() => {
    if (!selected) { setValues({}); setHeaderUrl(""); return; }
    const count = bodyVarCount(selected);
    const examples = bodyExamples(selected);
    setValues((prev) => {
      const next: Record<string, string> = {};
      for (let i = 1; i <= count; i++) next[String(i)] = prev[String(i)] ?? "";
      return next;
    });
    const h = getHeaderComponent(selected);
    const hExample = (h?.example as { header_handle?: string[] } | undefined)?.header_handle?.[0];
    setHeaderUrl((prev) => prev || (typeof hExample === "string" && hExample.startsWith("http") ? hExample : ""));
    setResult(null); setSendError(null);
  }, [selected?.name, selected?.language]);

  const body = getBodyComponent(selected as WhatsAppTemplate);
  const bodyText = String(body?.text || "");
  const footer = getFooterComponent(selected as WhatsAppTemplate);
  const footerText = String(footer?.text || "");
  const buttons = (getButtonsComponent(selected as WhatsAppTemplate)?.buttons as Array<Record<string, unknown>> | undefined) || [];
  const hKind = selected ? headerKind(selected) : "NONE";

  const renderedBody = bodyText.replace(/{{(\d+)}}/g, (_, n: string) => {
    const raw = values[n] ?? "";
    const rendered = renderVars(raw, sample).trim();
    return rendered || `{{${n}}}`;
  });

  async function onSend() {
    if (!selected) return;
    if ((hKind === "IMAGE" || hKind === "VIDEO" || hKind === "DOCUMENT") && !headerUrl.trim()) {
      setSendError("Header image URL is required for this template.");
      return;
    }
    const count = bodyVarCount(selected);
    for (let i = 1; i <= count; i++) {
      if (!(values[String(i)] || "").trim()) {
        setSendError(`Variable {{${i}}} is required.`);
        return;
      }
    }
    setSending(true); setSendError(null); setResult(null);
    try {
      const templateVariables: Record<string, string> = { ...values };
      if (hKind === "IMAGE" || hKind === "VIDEO" || hKind === "DOCUMENT") templateVariables.header_url = headerUrl;
      // Map to the actual send API (uses templateName and templateVariables by field key).
      // For WhatsApp synced templates we send parameters by body order.
      const orderedValues: Record<string, string> = {};
      const count = bodyVarCount(selected);
      for (let i = 1; i <= count; i++) orderedValues[`body_${i}`] = values[String(i)] ?? "";
      if (hKind === "IMAGE" || hKind === "VIDEO" || hKind === "DOCUMENT") orderedValues.image_url = headerUrl;

      const message: BroadcastPayload["message"] = {
        kind: "template",
        templateName: selected.name,
        templateVariables: orderedValues,
        text: null,
        enforce24hWindow: false,
      };
      const res = await sendBroadcast({ ...payload, message, idempotencyKey: crypto.randomUUID() });
      setResult(res);
    } catch (err) {
      setSendError(err instanceof Error ? err.message : "Could not send broadcast");
    } finally {
      setSending(false);
    }
  }

  const templateOptions = templates
    .filter((t) => t.status === "APPROVED")
    .map((t) => ({ value: `${t.name}::${t.language}`, label: `${t.name} (${t.language})` }));

  const varCount = selected ? bodyVarCount(selected) : 0;
  const examples = selected ? bodyExamples(selected) : [];

  return (
    <Panel className="lg:sticky lg:top-4">
      <div className="flex items-start justify-between gap-3">
        <PanelTitle title="Send template" />
        <div className="flex items-center gap-2">
          <Button size="sm" variant="ghost" onClick={() => void onSync()} disabled={syncing} aria-label="Sync templates" title="Sync templates">
            {syncing ? "Syncing…" : "Sync templates"}
          </Button>
          <Lozenge tone="brand" className="flex-none">Kipps</Lozenge>
        </div>
      </div>

      {loadError ? <p className="mb-3 text-[12.5px] text-danger">{loadError}</p> : null}

      <div className="space-y-3">
        <label className="block">
          <span className="mb-1.5 block text-[12px] font-semibold text-ink-2">Template</span>
          <Select
            value={templateName}
            onChange={setTemplateName}
            aria-label="Template"
            className="h-9 w-full rounded-lg border border-line-2 bg-card px-3 text-[13px] text-ink"
            options={templateOptions}
            placeholder={loading ? "Loading templates…" : (templates.length ? "Select a template" : "No templates synced")}
            disabled={loading || templateOptions.length === 0}
          />
          {!loading && templates.length === 0 ? <p className="mt-1.5 text-[11.5px] text-mute">Click “Sync templates” to fetch templates from Kipps.</p> : null}
        </label>

        {selected ? (
          <>
            <div className="space-y-3 rounded-xl border border-line bg-col/30 p-3">
              <div className="flex items-center justify-between gap-2">
                <div className="text-[13px] font-medium text-ink">{selected.name}</div>
                <div className="flex items-center gap-2">
                  <span className="rounded-md bg-card px-2 py-1 text-[10.5px] text-mute">{selected.category}</span>
                  <span className="rounded-md bg-card px-2 py-1 font-mono text-[10.5px] text-mute">{selected.language}</span>
                </div>
              </div>
              <p className="text-[11.5px] text-mute">
                Use <code>{"{{name}}"}</code>, <code>{"{{first_name}}"}</code>, <code>{"{{phone}}"}</code>, <code>{"{{email}}"}</code> in fields (type <code>/</code> to insert).
              </p>

              {(hKind === "IMAGE" || hKind === "VIDEO" || hKind === "DOCUMENT") ? (
                <VarInput label={`Header ${hKind.toLowerCase()} URL`} value={headerUrl} onChange={setHeaderUrl} placeholder="https://..." />
              ) : null}

              {Array.from({ length: varCount }, (_, i) => {
                const n = String(i + 1);
                return (
                  <VarInput
                    key={n}
                    label={`Variable {{${n}}}`}
                    value={values[n] ?? ""}
                    onChange={(v) => setValues((prev) => ({ ...prev, [n]: v }))}
                    placeholder={examples[i] || `Value for {{${n}}}`}
                  />
                );
              })}
            </div>

            <div>
              <div className="mb-1.5 flex items-center justify-between">
                <span className="text-[12px] font-semibold text-ink-2">WhatsApp preview</span>
                <span className="text-[10.5px] text-mute">sample values</span>
              </div>
              <div className="rounded-xl border border-line bg-[#eae6df] p-3 dark:bg-[#1a1a1a]">
                <div className="max-w-[320px] rounded-lg rounded-tl-none bg-white p-2.5 shadow-sm dark:bg-[#2a2a2a]">
                  {hKind === "IMAGE" && headerUrl ? (
                    // eslint-disable-next-line @next/next/no-img-element
                    <img src={renderVars(headerUrl, sample)} alt="Header" className="mb-2 max-h-40 w-full rounded-md object-cover" onError={(e) => { (e.currentTarget as HTMLImageElement).style.display = "none"; }} />
                  ) : null}
                  {hKind === "TEXT" ? <p className="mb-1.5 text-[13px] font-semibold text-[#111b21] dark:text-ink">{String(getHeaderComponent(selected)?.text || "")}</p> : null}
                  <div className="whitespace-pre-wrap text-[13px] leading-relaxed text-[#111b21] dark:text-ink">{renderedBody || <span className="text-mute">Template body</span>}</div>
                  {footerText ? <div className="mt-2 text-[11.5px] text-mute">{footerText}</div> : null}
                  {buttons.length > 0 ? (
                    <div className="mt-2 border-t border-line/60 pt-2">
                      {buttons.map((b, i) => (
                        <div key={i} className="py-1.5 text-center text-[13px] font-medium text-[#00a5f4]">{String(b.text || b.type || "Button")}</div>
                      ))}
                    </div>
                  ) : null}
                  <div className="mt-1 text-right text-[10px] text-mute">now</div>
                </div>
              </div>
            </div>

            {sendError ? <p className="rounded-lg border border-danger/30 bg-danger-bg px-3 py-2 text-[12.5px] text-danger">{sendError}</p> : null}
            {result ? (
              <div className="rounded-lg border border-line bg-col/50 px-3 py-2.5 text-[12.5px]">
                <div className="font-medium text-ink">Send result: {result.templateName}</div>
                <div className="mt-1 text-mute">{result.accepted} accepted · {result.failed} failed · {result.skipped} skipped (of {result.audienceCount})</div>
                {result.results.some((r) => r.status !== "accepted") ? (
                  <div className="mt-2 space-y-1">
                    {result.results.filter((r) => r.status !== "accepted").slice(0, 5).map((r) => (
                      <div key={r.contactId} className="text-[11.5px] text-danger">
                        {r.name || r.phone}: {r.detail || r.status}
                      </div>
                    ))}
                  </div>
                ) : null}
              </div>
            ) : null}

            <div className="flex items-center gap-2 border-t border-line pt-3">
              <div className="text-[11.5px] text-mute">{includedCount} recipient{includedCount === 1 ? "" : "s"} · {ignoredCount} ignored</div>
              <Button variant="pri" size="sm" className="ml-auto" disabled={sending || !selected || includedCount === 0} onClick={() => void onSend()}>
                {sending ? "Sending…" : `Send to ${includedCount}`}
              </Button>
            </div>
          </>
        ) : (
          <p className="text-[12.5px] text-mute">Select a template to configure the message.</p>
        )}
      </div>
    </Panel>
  );
}
