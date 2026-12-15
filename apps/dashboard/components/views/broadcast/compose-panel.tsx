"use client";

import { useState } from "react";
import { Button, Panel, PanelTitle } from "@/components/ui/primitives";
import { VariableInput, resolveVariableTokens } from "@/components/ui/variable-input";
import { cn } from "@/lib/cn";
import {
  BROADCAST_TEMPLATES,
  BROADCAST_VARIABLES,
  SAMPLE_RECIPIENT,
  composeTemplateBody,
  defaultSlotValues,
  resolveBroadcastVariable,
  slotIsUnfilled,
  variableScope,
  type MergeMode,
  type PreviewRecipient,
} from "./broadcast-data";
import { ImageAttach } from "./image-attach";
import { WhatsAppPreview } from "./whatsapp-preview";

const selectCls =
  "h-9 w-full appearance-none rounded-md border border-line-2 bg-col px-2.5 pr-9 text-[13px] font-medium text-ink outline-none focus:border-brand focus:ring-2 focus:ring-brand-bg";

export function ComposePanel({
  recipient,
  recipientCount,
  mode,
  onSend,
}: {
  /** First recipient of the picked pools — used to resolve per-recipient variables in the preview. */
  recipient: PreviewRecipient | null;
  recipientCount: number;
  mode: MergeMode;
  onSend: (subject: string, body: string) => void;
}) {
  const [templateId, setTemplateId] = useState("");
  const [values, setValues] = useState<Record<string, string>>({});
  const [imageFile, setImageFile] = useState<File | null>(null);
  const [imageUrl, setImageUrl] = useState<string | null>(null);

  const template = BROADCAST_TEMPLATES.find((t) => t.id === templateId) ?? null;
  const previewRecipient = recipient ?? SAMPLE_RECIPIENT;
  const previewBody = template ? composeTemplateBody(template, values, previewRecipient) : "";
  const missingCount = template ? template.slots.filter((s) => slotIsUnfilled(values[s.token] ?? "")).length : 0;

  const pickTemplate = (id: string) => {
    setTemplateId(id);
    const next = BROADCAST_TEMPLATES.find((t) => t.id === id) ?? null;
    setValues(next ? defaultSlotValues(next) : {});
    if (imageUrl) URL.revokeObjectURL(imageUrl);
    setImageUrl(null);
    setImageFile(null);
  };

  const onPickImage = (file: File | null) => {
    if (imageUrl) URL.revokeObjectURL(imageUrl);
    setImageUrl(file ? URL.createObjectURL(file) : null);
    setImageFile(file);
  };

  const send = () => {
    if (!template) return;
    // Per-recipient variables stay as tokens at queue time; shared ones fill from the catalog.
    onSend(template.name, composeTemplateBody(template, values, null));
  };

  return (
    <Panel>
      <PanelTitle
        title="Compose"
        sub="Every send uses an approved template. Type / in any field for variables — per-recipient ones fill for each contact."
      />

      <div className="relative">
        <select
          value={templateId}
          onChange={(e) => pickTemplate(e.target.value)}
          aria-label="Message template"
          className={selectCls}
        >
          <option value="">Choose a template…</option>
          {BROADCAST_TEMPLATES.map((t) => (
            <option key={t.id} value={t.id}>
              {t.name}
              {t.image ? " · with image" : ""}
            </option>
          ))}
        </select>
        <svg
          className="pointer-events-none absolute top-1/2 right-2.5 -translate-y-1/2 text-mute"
          width="12"
          height="12"
          viewBox="0 0 16 16"
          fill="none"
          stroke="currentColor"
          strokeWidth="1.8"
          strokeLinecap="round"
          strokeLinejoin="round"
        >
          <path d="m4 6 4 4 4-4" />
        </svg>
      </div>
      {template ? <div className="mt-1.5 text-[11px] text-mute">{template.desc}</div> : null}

      {template ? (
        <>
          <div className="mt-3.5 mb-1.5 flex items-baseline justify-between gap-2">
            <span className="text-[11.5px] font-semibold tracking-[0.06em] text-mute uppercase">
              Fill the placeholders
            </span>
            <span className="text-[10.5px] text-mute">type / in a field for variables</span>
          </div>
          <div className="grid gap-2.5 sm:grid-cols-2">
            {template.slots.map((slot) => {
              const raw = values[slot.token] ?? "";
              const scope = variableScope(raw);
              const resolved = raw.trim()
                ? resolveVariableTokens(raw, (path) => resolveBroadcastVariable(path, previewRecipient))
                : "";
              const unresolved = /{{[\w.]+}}/.test(resolved);
              const fieldId = `slot-${template.id}-${slot.token}`;
              return (
                <div key={slot.token} className="grid content-start gap-[5px]">
                  <label htmlFor={fieldId} className="flex items-center gap-1.5 text-xs font-semibold text-ink-2">
                    {slot.label}
                    <span className="font-mono text-[10px] font-normal text-mute">{`{{${slot.token}}}`}</span>
                    {scope ? (
                      <span
                        className={cn(
                          "ml-auto rounded px-1.5 py-px text-[9.5px] font-semibold tracking-wide uppercase",
                          scope === "recipient" ? "bg-brand-bg text-brand-dark" : "bg-col text-mute",
                        )}
                      >
                        {scope === "recipient" ? "per recipient" : "shared"}
                      </span>
                    ) : null}
                  </label>
                  <VariableInput
                    id={fieldId}
                    value={raw}
                    onChange={(next) => setValues({ ...values, [slot.token]: next })}
                    variables={BROADCAST_VARIABLES}
                    placeholder={slot.example}
                  />
                  {raw.trim() ? (
                    <span
                      className={cn("truncate text-[11px]", unresolved ? "text-warn" : "text-mute")}
                      title={resolved}
                    >
                      → {resolved}
                    </span>
                  ) : null}
                </div>
              );
            })}
          </div>

          {template.image ? (
            <div className="mt-2.5">
              <ImageAttach imageUrl={imageUrl} fileName={imageFile?.name ?? null} onPick={onPickImage} />
            </div>
          ) : null}

          <div className="mt-4 mb-2 flex flex-wrap items-baseline justify-between gap-x-2 gap-y-0.5">
            <span className="text-[11.5px] font-semibold tracking-[0.06em] text-mute uppercase">
              What learners receive
            </span>
            <span className="text-[11px] text-mute">
              {recipient ? (
                <>
                  for <b className="font-medium text-ink-2">{recipient.name}</b> — first recipient
                </>
              ) : (
                "sample contact — pick a pool for a real preview"
              )}
            </span>
          </div>
          <WhatsAppPreview
            body={previewBody}
            hasImage={Boolean(template.image)}
            imageUrl={template.image ? imageUrl : null}
          />

          <div className="mt-4 flex flex-wrap items-center gap-x-3 gap-y-1.5 border-t border-line pt-3.5">
            <span className="text-xs text-mute">
              {recipientCount} recipient{recipientCount === 1 ? "" : "s"} · {mode}
            </span>
            {missingCount ? (
              <span className="text-xs font-medium text-warn">
                {missingCount} field{missingCount === 1 ? "" : "s"} left to fill
              </span>
            ) : null}
            <Button
              variant="pri"
              className="ml-auto"
              disabled={missingCount > 0 || recipientCount === 0}
              onClick={send}
            >
              Queue broadcast
            </Button>
          </div>
          <div className="mt-2 text-[11px] text-mute">
            Mock only — per-recipient variables are filled per contact at send time; WhatsApp delivery starts when
            Kipps is connected.
          </div>
        </>
      ) : (
        <div className="mt-3 rounded-lg border border-dashed border-line-2 px-3 py-5 text-center text-xs text-mute">
          Pick a template above — no free-form typing, every send uses an approved template.
        </div>
      )}
    </Panel>
  );
}
