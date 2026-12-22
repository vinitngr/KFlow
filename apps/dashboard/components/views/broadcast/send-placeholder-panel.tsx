"use client";

import { useEffect, useMemo, useRef, useState } from "react";
import { Button, Lozenge, Panel, PanelTitle } from "@/components/ui/primitives";
import { Select } from "@/components/ui/select";
import { cn } from "@/lib/cn";
import type { BroadcastPayload } from "@/lib/broadcast-payload";
import {
  getBroadcastTemplates,
  sendBroadcast,
  type BroadcastSendResponse,
  type BroadcastTemplate,
  type BroadcastTemplateVariable,
} from "@/lib/broadcast-api";

function renderPreview(text: string, sample: Record<string, string>) {
  return text.replace(/{{\s*([a-zA-Z0-9_]+)\s*}}/g, (_, key: string) => sample[key] ?? `{{${key}}}`);
}

function sampleFor(vars: BroadcastTemplateVariable[]) {
  const out: Record<string, string> = {};
  for (const v of vars) out[v.key] = v.example;
  return out;
}

function buildTemplatePreview(
  template: BroadcastTemplate,
  values: Record<string, string>,
  sample: Record<string, string>,
) {
  const v = (key: string) => renderPreview(values[key] ?? "", sample).trim();
  const name = v("learner_name") || sample.name || "there";

  const byName: Record<string, () => string> = {
    waitlist_joined: () =>
      `Hi ${name}, you're on the waitlist for ${v("course_title") || "this course"}.\n\n${v("detail") || ""}`.trim(),
    program_update: () =>
      `Hi ${name}, here's an update about ${v("course_title") || "your course"}.\n\n${v("detail") || ""}`.trim(),
    post_demo_offer: () =>
      `Hi ${name}, thanks for attending the ${v("course_title") || "demo"}.\n\nPrice: ${v("price") || "—"}\n${v("detail") || ""}`.trim(),
    demo_reminder: () =>
      `Hi ${name}, reminder for your ${v("course_title") || "demo"}.\n\nWhen: ${v("date_time") || "—"}\nJoin: ${v("meet_url") || "—"}`,
    class_reminder: () =>
      `Hi ${name}, your class ${v("course_title") || ""} is starting soon.\n\nWhen: ${v("date_time") || "—"}\nJoin: ${v("meet_url") || "—"}`.trim(),
    payment_received: () =>
      `Hi ${name}, we received your payment of ${v("amount") || "—"} for ${v("course_title") || "your course"}.\n\nOrder ID: ${v("order_id") || "—"}`,
    payment_failed: () =>
      `Hi ${name}, your payment of ${v("amount") || "—"} for ${v("course_title") || "your course"} could not be completed.\n\nOrder ID: ${v("order_id") || "—"}\nPay here: ${v("payment_url") || "—"}`,
    payment_link_expired: () =>
      `Hi ${name}, your payment link for ${v("course_title") || "your course"} expired.\n\nOrder ID: ${v("order_id") || "—"}\nNew link: ${v("payment_url") || "—"}\nAmount: ${v("amount") || "—"}`,
    payment_reminder: () =>
      `Hi ${name}, reminder to complete your payment of ${v("amount") || "—"} for ${v("course_title") || "your course"}.\n\nOrder ID: ${v("order_id") || "—"}\nPay here: ${v("payment_url") || "—"}`,
    refund_received: () =>
      `Hi ${name}, we received your refund request for ${v("course_title") || "your course"}.\n\nRequest ID: ${v("request_id") || "—"}`,
    refund_approved: () =>
      `Hi ${name}, your refund request for ${v("course_title") || "your course"} was approved.\n\nRequest ID: ${v("request_id") || "—"}\nAmount: ${v("amount") || "—"}`,
    refund_rejected: () =>
      `Hi ${name}, your refund request for ${v("course_title") || "your course"} was declined.\n\nRequest ID: ${v("request_id") || "—"}\nNote: ${v("note") || "—"}`,
    refund_need_info: () =>
      `Hi ${name}, we need more info for your refund request (${v("course_title") || "your course"}).\n\nRequest ID: ${v("request_id") || "—"}\nNote: ${v("note") || "—"}`,
    batch_link_updated: () =>
      `Hi ${name}, the meeting link for ${v("course_title") || "your course"} (${v("batch_name") || "your batch"}) was updated.\n\nJoin: ${v("meet_url") || "—"}`,
    batch_changed: () =>
      `Hi ${name}, your batch for ${v("course_title") || "your course"} was changed.\n\nBatch: ${v("batch_name") || "—"}\nSchedule: ${v("schedule") || "—"}`,
    batch_switch_confirmed: () =>
      `Hi ${name}, your batch switch for ${v("course_title") || "your course"} is confirmed.\n\nSchedule: ${v("schedule") || "—"}\nJoin: ${v("meet_url") || "—"}`,
    course_launch: () =>
      `Hi ${name}, you asked about ${v("requested_topic") || "this topic"}.\n\n${v("course_title") || "New course"} is now open.\nPrice: ${v("price") || "—"}\nEarly bird until: ${v("early_bird_until") || "—"}`,
  };

  const builder = byName[template.name];
  if (builder) return builder();

  // Fallback: show values as a single message block.
  const lines = template.fields
    .filter((f) => f.key !== "image_url")
    .map((f) => v(f.key))
    .filter(Boolean);
  return lines.join("\n");
}

function insertAt(input: HTMLInputElement | HTMLTextAreaElement, token: string) {
  const start = input.selectionStart ?? input.value.length;
  const end = input.selectionEnd ?? start;
  const before = input.value.slice(0, start);
  const after = input.value.slice(end);
  // Replace a trailing "/" or "{{" trigger if present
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
  multiline,
  variables,
}: {
  label: string;
  value: string;
  onChange: (v: string) => void;
  placeholder?: string;
  multiline?: boolean;
  variables: BroadcastTemplateVariable[];
}) {
  const [open, setOpen] = useState(false);
  const [query, setQuery] = useState("");
  const ref = useRef<HTMLInputElement | HTMLTextAreaElement | null>(null);

  const filtered = variables.filter((v) => {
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

  function pick(variable: BroadcastTemplateVariable) {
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

  const common = {
    value,
    placeholder,
    onChange: (e: React.ChangeEvent<HTMLInputElement | HTMLTextAreaElement>) => {
      onChange(e.target.value);
      maybeOpen(e.target.value, e.target.selectionStart ?? e.target.value.length);
    },
    onKeyDown: (e: React.KeyboardEvent) => {
      if (open && (e.key === "Escape" || e.key === "Tab")) setOpen(false);
      if (open && e.key === "Enter" && filtered.length > 0 && !multiline) {
        e.preventDefault();
        pick(filtered[0]);
      }
    },
    onBlur: () => window.setTimeout(() => setOpen(false), 120),
    className:
      "w-full rounded-lg border border-line-2 bg-card px-3 text-[13px] text-ink outline-none transition-[border-color,box-shadow] placeholder:text-mute hover:border-mute/50 focus:border-brand focus:ring-2 focus:ring-brand/20",
  };

  return (
    <label className="block">
      <div className="mb-1.5">
        <span className="text-[12px] font-semibold text-ink-2">{label}</span>
      </div>
      <div className="relative">
        {multiline ? (
          <textarea ref={ref as React.RefObject<HTMLTextAreaElement>} {...common} rows={3} className={cn(common.className, "py-2 leading-relaxed")} />
        ) : (
          <input ref={ref as React.RefObject<HTMLInputElement>} {...common} className={cn(common.className, "h-9")} />
        )}
        {open && filtered.length > 0 ? (
          <div className="absolute z-20 mt-1 w-full overflow-hidden rounded-lg border border-line bg-card p-1 shadow-[0_10px_30px_-8px_rgba(9,30,66,0.3)]">
            {filtered.map((v) => (
              <button
                key={v.key}
                type="button"
                onMouseDown={(e) => { e.preventDefault(); pick(v); }}
                className="flex w-full items-center justify-between gap-3 rounded-md px-2.5 py-1.5 text-left text-[12.5px] hover:bg-col"
              >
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
  const [templates, setTemplates] = useState<BroadcastTemplate[]>([]);
  const [variables, setVariables] = useState<BroadcastTemplateVariable[]>([]);
  const [loading, setLoading] = useState(true);
  const [loadError, setLoadError] = useState<string | null>(null);
  const [templateName, setTemplateName] = useState("");
  const [values, setValues] = useState<Record<string, string>>({});
  const [sending, setSending] = useState(false);
  const [result, setResult] = useState<BroadcastSendResponse | null>(null);
  const [sendError, setSendError] = useState<string | null>(null);

  useEffect(() => {
    let alive = true;
    (async () => {
      try {
        const data = await getBroadcastTemplates();
        if (!alive) return;
        setTemplates(data.templates);
        setVariables(data.variables);
      } catch (err) {
        if (alive) setLoadError(err instanceof Error ? err.message : "Could not load templates");
      } finally {
        if (alive) setLoading(false);
      }
    })();
    return () => { alive = false; };
  }, []);

  const selected = useMemo(() => templates.find((t) => t.name === templateName) ?? null, [templates, templateName]);
  const sample = useMemo(() => sampleFor(variables), [variables]);

  useEffect(() => {
    // reset values when template changes, but keep shared keys
    setValues((prev) => {
      if (!selected) return {};
      const next: Record<string, string> = {};
      for (const field of selected.fields) next[field.key] = prev[field.key] ?? "";
      return next;
    });
    setResult(null);
    setSendError(null);
  }, [selected?.name]);

  const previewText = selected ? buildTemplatePreview(selected, values, sample) : "";
  const headerImage = selected?.headerImage ? renderPreview(values.image_url ?? "", sample) : "";

  async function onSend() {
    if (!selected) return;
    setSending(true);
    setSendError(null);
    setResult(null);
    try {
      const message: BroadcastPayload["message"] = {
        kind: "template",
        templateName: selected.name,
        templateVariables: values,
        text: null,
        enforce24hWindow: false,
      };
      const res = await sendBroadcast({
        ...payload,
        message,
        idempotencyKey: crypto.randomUUID(),
      });
      setResult(res);
    } catch (err) {
      setSendError(err instanceof Error ? err.message : "Could not send broadcast");
    } finally {
      setSending(false);
    }
  }

  return (
    <Panel className="lg:sticky lg:top-4">
      <div className="flex items-start justify-between gap-3">
        <PanelTitle title="Send template" />
        <Lozenge tone="brand" className="flex-none">
          Kipps
        </Lozenge>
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
            options={templates.map((t) => ({ value: t.name, label: `${t.label} (${t.name})` }))}
            placeholder={loading ? "Loading templates…" : "Select a template"}
            disabled={loading || templates.length === 0}
          />
        </label>

        {selected ? (
          <>
            <div className="space-y-3 rounded-xl border border-line bg-col/30 p-3">
              <div className="flex items-center justify-between gap-2">
                <div className="text-[13px] font-medium text-ink">{selected.label}</div>
                <span className="rounded-md bg-card px-2 py-1 font-mono text-[10.5px] text-mute">{selected.name}</span>
              </div>
              <p className="text-[11.5px] text-mute">
                Use <code>{"{{name}}"}</code>, <code>{"{{first_name}}"}</code>, <code>{"{{last_name}}"}</code>, or <code>{"{{phone}}"}</code> in fields (type <code>/</code> to insert).
              </p>

              {selected.fields.map((field) => (
                <VarInput
                  key={field.key}
                  label={field.label}
                  value={values[field.key] ?? ""}
                  onChange={(v) => setValues((prev) => ({ ...prev, [field.key]: v }))}
                  placeholder={field.key === "learner_name" ? "{{name}}" : field.placeholder || field.label}
                  multiline={field.multiline}
                  variables={variables}
                />
              ))}
            </div>

            <div>
              <div className="mb-1.5 flex items-center justify-between">
                <span className="text-[12px] font-semibold text-ink-2">WhatsApp preview</span>
                <span className="text-[10.5px] text-mute">sample values</span>
              </div>
              <div className="rounded-xl border border-line bg-[#eae6df] p-3 dark:bg-[#1a1a1a]">
                <div className="max-w-[320px] rounded-lg rounded-tl-none bg-white p-2.5 shadow-sm dark:bg-[#2a2a2a]">
                  {headerImage ? (
                    // eslint-disable-next-line @next/next/no-img-element
                    <img src={headerImage} alt="Template header" className="mb-2 max-h-40 w-full rounded-md object-cover" onError={(e) => { (e.currentTarget as HTMLImageElement).style.display = "none"; }} />
                  ) : null}
                  <div className="whitespace-pre-wrap text-[13px] leading-relaxed text-[#111b21] dark:text-ink">
                    {previewText || <span className="text-mute">Fill the fields to see a preview.</span>}
                  </div>
                  <div className="mt-1 text-right text-[10px] text-mute">now</div>
                </div>
              </div>
            </div>

            {sendError ? <p className="rounded-lg border border-danger/30 bg-danger-bg px-3 py-2 text-[12.5px] text-danger">{sendError}</p> : null}
            {result ? (
              <div className="rounded-lg border border-line bg-col/50 px-3 py-2.5 text-[12.5px]">
                <div className="font-medium text-ink">Send result: {result.templateName}</div>
                <div className="mt-1 text-mute">
                  {result.accepted} accepted · {result.failed} failed · {result.skipped} skipped (of {result.audienceCount})
                </div>
              </div>
            ) : null}

            <div className="flex items-center gap-2 border-t border-line pt-3">
              <div className="text-[11.5px] text-mute">{includedCount} recipient{includedCount === 1 ? "" : "s"} · {ignoredCount} ignored</div>
              <Button
                variant="pri"
                size="sm"
                className="ml-auto"
                disabled={sending || !selected || includedCount === 0}
                onClick={() => void onSend()}
              >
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
