"use client";

import { useMemo, useState } from "react";
import { useConfirm } from "@/hooks/use-confirm";
import { useKFlow } from "@/hooks/use-kflow";
import { useTags } from "@/hooks/use-tags";
import { buildBroadcastPayload } from "@/lib/broadcast-payload";
import { Button, Kpi } from "@/components/ui/primitives";
import {
  buildTagPools,
  resolveRecipients,
  type AudienceRecipient,
  type MergeMode,
} from "./broadcast/broadcast-data";
import { RecipientsPanel } from "./broadcast/recipients-panel";
import { SendPlaceholderPanel } from "./broadcast/send-placeholder-panel";
import { TagPoolsPanel } from "./broadcast/tag-pools-panel";

function errorText(error: unknown, fallback: string): string {
  return error instanceof Error && error.message ? error.message : fallback;
}

export function BroadcastView() {
  const { toast } = useKFlow();
  const { confirm, dialog } = useConfirm();
  const { tags, contacts, total, loading, error, removeContactTag } = useTags({ allContacts: true });

  const [selectedTagIds, setSelectedTagIds] = useState<string[]>([]);
  const [mode, setMode] = useState<MergeMode>("union");
  const [ignoredIds, setIgnoredIds] = useState<Set<string>>(() => new Set());
  const [busyContactId, setBusyContactId] = useState<string | null>(null);

  const pools = useMemo(() => buildTagPools(tags, contacts), [tags, contacts]);
  const recipients = useMemo(
    () => resolveRecipients(pools, selectedTagIds, mode),
    [pools, selectedTagIds, mode]
  );
  const ignoredRecipients = useMemo(
    () => recipients.filter((recipient) => ignoredIds.has(recipient.contact.id)),
    [recipients, ignoredIds]
  );
  const includedCount = recipients.length - ignoredRecipients.length;

  const payload = useMemo(
    () =>
      buildBroadcastPayload({
        mode,
        tagIds: selectedTagIds,
        ignoredContacts: ignoredRecipients.map((recipient) => recipient.contact),
      }),
    [mode, selectedTagIds, ignoredRecipients]
  );

  const toggleTag = (tagId: string) =>
    setSelectedTagIds((prev) => (prev.includes(tagId) ? prev.filter((id) => id !== tagId) : [...prev, tagId]));

  const setAllTags = (selected: boolean, tagIds: string[]) =>
    setSelectedTagIds((prev) => {
      if (selected) return Array.from(new Set([...prev, ...tagIds]));
      const remove = new Set(tagIds);
      return prev.filter((id) => !remove.has(id));
    });

  const toggleIgnore = (contactId: string) =>
    setIgnoredIds((prev) => {
      const next = new Set(prev);
      if (next.has(contactId)) next.delete(contactId);
      else next.add(contactId);
      return next;
    });

  const setAllIncluded = (included: boolean) =>
    setIgnoredIds((prev) => {
      const next = new Set(prev);
      for (const recipient of recipients) {
        if (included) next.delete(recipient.contact.id);
        else next.add(recipient.contact.id);
      }
      return next;
    });

  const handleRemove = async (recipient: AudienceRecipient) => {
    const tagsToRemove = recipient.pools;
    const names = tagsToRemove.map((tag) => tag.name);
    const ok = await confirm({
      title: `Remove ${recipient.contact.name} from ${names.length === 1 ? `"${names[0]}"` : `${names.length} pools`}?`,
      message: `This takes ${names.map((name) => `"${name}"`).join(", ")} off the contact's tags in KFlow (mirrored to Kipps when configured). The contact itself is kept.`,
      confirmLabel: "Remove from pools",
      danger: true,
    });
    if (!ok) return;

    setBusyContactId(recipient.contact.id);
    try {
      for (const tag of tagsToRemove) {
        await removeContactTag(recipient.contact.id, tag.id);
      }
      toast(
        `Removed ${recipient.contact.name}`,
        `Removed from ${names.length === 1 ? `"${names[0]}"` : `${names.length} tag pools`}`
      );
    } catch (err) {
      toast("Could not remove contact from pool", errorText(err, "Try again."));
    } finally {
      setBusyContactId(null);
    }
  };

  return (
    <>
      <header className="px-8 pt-[22px]">
        <div className="text-xs text-mute">Growth / Broadcast</div>
        <h1 className="mt-0.5 mb-1 text-2xl font-semibold tracking-[-0.02em]">Broadcast</h1>
        <div className="text-[13px] text-mute">
          Group contacts by tags, combine pools with union or intersect, and review exactly who will receive the bulk
          message before sending.
        </div>
      </header>

      <div className="px-8 pt-5 pb-11">
        {error ? (
          <div className="mb-3 rounded-lg border border-danger bg-danger-bg px-3 py-2 text-[13px] text-danger">
            {error}
          </div>
        ) : null}

        <div className="grid grid-cols-2 gap-3 lg:grid-cols-4">
          <Kpi
            label="Contacts"
            value={total.toLocaleString("en-IN")}
            detail={`${tags.length} tag pool${tags.length === 1 ? "" : "s"}`}
          />
          <Kpi
            label="Tag pools"
            value={pools.filter((pool) => pool.count > 0).length}
            detail={`${pools.length} total · sorted by contacts`}
          />
          <Kpi
            label="Recipients"
            value={includedCount}
            detail={`${selectedTagIds.length} tag${selectedTagIds.length === 1 ? "" : "s"} picked · ${mode}`}
            detailClass="text-success"
          />
          <Kpi label="Ignored" value={ignoredRecipients.length} detail="unchecked · excluded from send" />
        </div>

        {loading ? (
          <div className="mt-3.5 rounded-xl border border-line bg-card px-3.5 py-8 text-center text-[13px] text-mute">
            Loading tags and contacts…
          </div>
        ) : (
          <div className="mt-3.5 grid items-start gap-3.5 lg:grid-cols-[minmax(0,1.25fr)_minmax(320px,0.75fr)]">
            <div className="grid gap-3.5">
              <TagPoolsPanel
                pools={pools}
                selectedIds={selectedTagIds}
                mode={mode}
                recipientCount={recipients.length}
                onModeChange={setMode}
                onToggleTag={toggleTag}
                onSetAllTags={setAllTags}
              />
              <RecipientsPanel
                recipients={recipients}
                ignoredIds={ignoredIds}
                pickedTagCount={selectedTagIds.length}
                mode={mode}
                busyContactId={busyContactId}
                onToggleIgnore={toggleIgnore}
                onSetAllIncluded={setAllIncluded}
                onRemove={(recipient) => void handleRemove(recipient)}
              />
            </div>

            <div className="grid gap-3.5">
              <SendPlaceholderPanel
                payload={payload}
                includedCount={includedCount}
                ignoredCount={ignoredRecipients.length}
              />
              <div className="rounded-xl border border-dashed border-line-2 px-3.5 py-3 text-[11.5px] leading-relaxed text-mute">
                <b className="font-semibold text-ink-2">How the audience works:</b> union keeps each contact once if they
                have any picked tag; intersect keeps only contacts who have every picked tag. Unchecking a recipient adds
                their id and phone to <code>audience.ignore</code>.
                {selectedTagIds.length > 0 ? (
                  <div className="mt-2">
                    <Button
                      size="sm"
                      variant="ghost"
                      disabled={selectedTagIds.length === 0}
                      onClick={() => {
                        setSelectedTagIds([]);
                        setIgnoredIds(new Set());
                      }}
                    >
                      Clear tag selection
                    </Button>
                  </div>
                ) : null}
              </div>
            </div>
          </div>
        )}
      </div>
      {dialog}
    </>
  );
}
