"use client";

import { ContactDetail } from "@/components/ui/contact-detail";
import { useMemo, useState } from "react";
import { cn } from "@/lib/cn";
import { Button, Panel, PanelTitle, Pill, SearchInput } from "@/components/ui/primitives";
import { matchesRecipientSearch, type AudienceRecipient, type MergeMode } from "./broadcast-data";

const th = "bg-col px-3 py-2.5 text-left text-[11px] font-semibold tracking-[0.06em] text-mute uppercase";

export function RecipientsPanel({
  recipients,
  ignoredIds,
  pickedTagCount,
  mode,
  busyContactId,
  onToggleIgnore,
  onSetAllIncluded,
  onRemove,
}: {
  recipients: AudienceRecipient[];
  ignoredIds: Set<string>;
  pickedTagCount: number;
  mode: MergeMode;
  busyContactId: string | null;
  onToggleIgnore: (contactId: string) => void;
  onSetAllIncluded: (included: boolean) => void;
  onRemove: (recipient: AudienceRecipient) => void;
}) {
  const [search, setSearch] = useState("");
  const filtered = useMemo(
    () => recipients.filter((recipient) => matchesRecipientSearch(recipient, search)),
    [recipients, search]
  );
  const ignoredCount = recipients.filter((recipient) => ignoredIds.has(recipient.contact.id)).length;
  const includedCount = recipients.length - ignoredCount;
  const allIncluded = recipients.length > 0 && ignoredCount === 0;

  const sub =
    pickedTagCount === 0
      ? "Pick tags on the left to build the recipient list."
      : `${includedCount} included · ${ignoredCount} ignored · ${recipients.length} matched (${mode}).`;

  return (
    <Panel>
      <PanelTitle title="Recipients" sub={sub} />

      {pickedTagCount > 0 ? (
        <div className="mb-2.5 flex flex-wrap items-center gap-2.5">
          <SearchInput
            value={search}
            placeholder="Name, phone, email or tag"
            onChange={(event) => setSearch(event.target.value)}
          />
          {search.trim() ? (
            <span className="text-[11.5px] text-mute">
              {filtered.length} of {recipients.length} shown
            </span>
          ) : null}
        </div>
      ) : null}

      {pickedTagCount === 0 ? (
        <div className="rounded-lg border border-dashed border-line-2 px-3 py-6 text-center">
          <div className="text-[13px] font-medium text-ink-2">No tags picked yet</div>
          <div className="mt-1 text-xs text-mute">Pick tag pools on the left to see exactly who gets the message.</div>
        </div>
      ) : recipients.length === 0 ? (
        <div className="rounded-lg border border-dashed border-line-2 px-3 py-6 text-center">
          <div className="text-[13px] font-medium text-ink-2">No contacts match these tags</div>
          <div className="mt-1 text-xs text-mute">
            {mode === "intersect"
              ? "Try union, or pick fewer tags — intersect requires every picked tag."
              : "Assign these tags to contacts on Tags & contacts first."}
          </div>
        </div>
      ) : filtered.length === 0 ? (
        <div className="rounded-lg border border-dashed border-line-2 px-3 py-6 text-center text-xs text-mute">
          No recipients match that search.
        </div>
      ) : (
        <div className="max-h-[520px] overflow-auto rounded-lg border border-line">
          <table className="w-full border-collapse">
            <thead className="sticky top-0 z-10">
              <tr>
                <th className={cn(th, "w-9 pr-0")}>
                  <input
                    type="checkbox"
                    className="h-[15px] w-[15px] accent-brand"
                    checked={allIncluded}
                    onChange={(event) => onSetAllIncluded(event.target.checked)}
                    aria-label="Include all recipients"
                  />
                </th>
                <th className={th}>Contact</th>
                <th className={th}>In pools</th>
                <th className={cn(th, "w-20 text-right")}></th>
              </tr>
            </thead>
            <tbody>
              {filtered.map((recipient) => {
                const contact = recipient.contact;
                const ignored = ignoredIds.has(contact.id);
                const busy = busyContactId === contact.id;
                return (
                  <tr
                    key={contact.id}
                    className={cn("border-t border-line align-top", ignored ? "bg-col/50" : undefined)}
                  >
                    <td className="px-3 py-2.5">
                      <input
                        type="checkbox"
                        className="h-[15px] w-[15px] accent-brand"
                        checked={!ignored}
                        onChange={() => onToggleIgnore(contact.id)}
                        aria-label={`${ignored ? "Include" : "Ignore"} ${contact.name}`}
                      />
                    </td>
                    <td className="px-3 py-2.5">
                      <div className="flex flex-wrap items-center gap-1.5">
                        <b className={cn("text-[13px] font-medium", ignored && "text-mute")}>{contact.name}</b>
                        {ignored ? <Pill tone="warn">Ignored</Pill> : null}
                      </div>
                      <div className="font-mono text-[11px] text-mute"><ContactDetail value={contact.phone} kind="phone" /></div>
                      {contact.email ? <div className="text-[11px] text-mute"><ContactDetail value={contact.email} kind="email" /></div> : null}
                      <div className="text-[11px] text-mute capitalize">Source: {contact.source}</div>
                    </td>
                    <td className="px-3 py-2.5">
                      <div className="flex flex-wrap gap-1.5" title={contact.tags.map((tag) => tag.name).join(" · ")}>
                        {recipient.pools.map((tag) => (
                          <span
                            key={tag.id}
                            className="inline-flex rounded-full border border-line-2 bg-card px-2 py-0.5 text-[11px] font-medium text-ink-2"
                          >
                            {tag.name}
                          </span>
                        ))}
                      </div>
                      {contact.tags.length > recipient.pools.length ? (
                        <div className="mt-1 text-[11px] text-mute">
                          +{contact.tags.length - recipient.pools.length} more tag
                          {contact.tags.length - recipient.pools.length === 1 ? "" : "s"} on contact
                        </div>
                      ) : null}
                    </td>
                    <td className="px-3 py-2.5 text-right">
                      <Button size="sm" variant="ghost" disabled={busy} onClick={() => onRemove(recipient)}>
                        {busy ? "Removing…" : "Remove"}
                      </Button>
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      )}
    </Panel>
  );
}
