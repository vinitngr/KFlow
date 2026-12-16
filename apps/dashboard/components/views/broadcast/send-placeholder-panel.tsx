"use client";

import { useState } from "react";
import { Button, Lozenge, Panel, PanelTitle } from "@/components/ui/primitives";
import type { BroadcastPayload } from "@/lib/broadcast-payload";

export function SendPlaceholderPanel({
  payload,
  includedCount,
  ignoredCount,
}: {
  payload: BroadcastPayload;
  includedCount: number;
  ignoredCount: number;
}) {
  const [copied, setCopied] = useState(false);
  const json = JSON.stringify(payload, null, 2);

  const copy = async () => {
    try {
      await navigator.clipboard.writeText(json);
      setCopied(true);
      window.setTimeout(() => setCopied(false), 1500);
    } catch {
      setCopied(false);
    }
  };

  return (
    <Panel className="lg:sticky lg:top-4">
      <div className="flex items-start justify-between gap-3">
        <PanelTitle title="Send message" sub="Reserved for the reliable bulk-message composer." />
        <Lozenge tone="warn" className="flex-none">
          Coming soon
        </Lozenge>
      </div>

      <div className="rounded-lg border border-dashed border-line-2 bg-col/40 px-3.5 py-3.5">
        <div className="text-[13px] font-medium text-ink-2">Template or free-form message</div>
        <p className="mt-1 text-xs leading-relaxed text-mute">
          The composer lands with the Kipps send API. Sends outside the 24-hour WhatsApp window need an approved
          template; contacts inside the window can receive a plain message.
        </p>
        <div className="mt-3 grid gap-1.5 text-[11.5px] text-mute">
          <div>· Per-contact 24-hour window check</div>
          <div>· Approved template variables</div>
          <div>· Idempotent queue + delivery status</div>
        </div>
      </div>

      <div className="mt-4 flex flex-wrap items-center gap-2">
        <span className="text-[11.5px] font-semibold tracking-[0.06em] text-mute uppercase">Audience payload</span>
        <span className="ml-auto text-[11px] text-mute">
          {includedCount} included · {ignoredCount} ignored
        </span>
        <Button size="sm" className="flex-none" onClick={() => void copy()}>
          {copied ? "Copied" : "Copy JSON"}
        </Button>
      </div>
      <pre className="mt-2 max-h-[420px] overflow-auto rounded-lg border border-line bg-col/60 p-3 font-mono text-[11px] leading-relaxed text-ink-2">
        {json}
      </pre>
      <p className="mt-2 text-[11px] leading-relaxed text-mute">
        Updates live from the tag pools and unchecked contacts. <code>message</code> stays null until the composer is
        added; the backend can already accept and validate this audience shape.
      </p>
    </Panel>
  );
}
