"use client";

import { useState } from "react";
import { useKFlow } from "@/hooks/use-kflow";
import type { AudienceGroup } from "@/lib/types";
import { Button, Kpi, Panel, PanelTitle, Pill } from "@/components/ui/primitives";
import { ago, sum } from "@/lib/utils";
import { cn } from "@/lib/cn";
import { ComposePanel } from "./broadcast/compose-panel";
import { KIND_LABEL, KIND_TONE, type MergeMode, type PreviewRecipient } from "./broadcast/broadcast-data";
import { NewGroupModal } from "./broadcast/new-group-modal";
import { AddPersonModal } from "./broadcast/add-person-modal";

const MODE_HINT: Record<MergeMode, string> = {
  union: "Everyone who is in at least one picked pool, deduped by phone.",
  intersect: "Only people who are in every picked pool.",
};

interface PersonRef {
  name: string;
  phone: string;
  email?: string;
  source: string;
  pools: AudienceGroup[];
  refs: { pool: string; id: string }[];
}

const th = "bg-col px-3 py-2.5 text-left text-[11px] font-semibold tracking-[0.06em] text-mute uppercase";

/** Union/intersect as a segmented control. */
function Segmented({ value, onChange }: { value: MergeMode; onChange: (m: MergeMode) => void }) {
  return (
    <div className="inline-flex flex-none rounded-lg border border-line-2 bg-col p-[3px]">
      {(["union", "intersect"] as MergeMode[]).map((m) => (
        <button
          key={m}
          onClick={() => onChange(m)}
          className={cn(
            "h-[26px] rounded-[6px] px-3 text-[12px] font-medium transition-colors",
            value === m ? "bg-card text-ink shadow-sm" : "text-mute hover:text-ink",
          )}
        >
          {m === "union" ? "Union" : "Intersect"}
        </button>
      ))}
    </div>
  );
}

export function BroadcastView() {
  const { data, sendBroadcast, removePerson } = useKFlow();

  const [selected, setSelected] = useState<string[]>([]);
  const [mode, setMode] = useState<MergeMode>("union");
  const [showNewGroup, setShowNewGroup] = useState(false);
  const [showAddPerson, setShowAddPerson] = useState(false);
  const [addPersonPool, setAddPersonPool] = useState("");

  const totalPeople = sum(data.groups.map((g) => g.members.length));
  const autoCount = data.groups.filter((g) => g.auto).length;
  const lastBroadcast = data.log.find((l) => l.type === "broadcast");
  const picked = data.groups.filter((g) => selected.includes(g.id));

  // Resolve recipients across the picked pools with union/intersect semantics.
  const people: PersonRef[] = [];
  const byPhone = new Map<string, PersonRef>();
  for (const g of picked) {
    for (const m of g.members) {
      let p = byPhone.get(m.phone);
      if (!p) {
        p = { name: m.name, phone: m.phone, email: m.email, source: m.source, pools: [], refs: [] };
        byPhone.set(m.phone, p);
        people.push(p);
      }
      p.pools.push(g);
      p.refs.push({ pool: g.id, id: m.id });
    }
  }
  const recipients =
    mode === "intersect" && picked.length > 1 ? people.filter((p) => p.refs.length === picked.length) : people;

  const previewRecipient: PreviewRecipient | null = recipients[0]
    ? {
        name: recipients[0].name,
        phone: recipients[0].phone,
        email: recipients[0].email,
        source: recipients[0].source,
        poolName: recipients[0].pools[0]?.name ?? "",
        poolKind: KIND_LABEL[recipients[0].pools[0]?.kind ?? "manual"],
      }
    : null;

  const toggle = (id: string) =>
    setSelected((prev) => (prev.includes(id) ? prev.filter((x) => x !== id) : [...prev, id]));

  const removeFromPools = (p: PersonRef) => {
    for (const r of p.refs) removePerson(r.pool, r.id);
  };

  return (
    <>
      <header className="px-8 pt-[22px]">
        <div className="text-xs text-mute">Growth / Broadcast</div>
        <h1 className="mt-0.5 mb-1 text-2xl font-semibold tracking-[-0.02em]">Broadcast</h1>
        <div className="text-[13px] text-mute">
          Pick pools, combine them, choose a template, and queue the send. Delivery over WhatsApp starts once Kipps is
          connected.
        </div>
      </header>

      <div className="px-8 pt-5 pb-11">
        <div className="grid grid-cols-2 gap-3 lg:grid-cols-4">
          <Kpi label="People in pools" value={totalPeople.toLocaleString("en-IN")} detail="deduped at send time" />
          <Kpi label="Pools" value={data.groups.length} detail={`${autoCount} maintained automatically`} />
          <Kpi
            label="Selected now"
            value={recipients.length}
            detail={`${picked.length} pool${picked.length === 1 ? "" : "s"} picked · ${mode}`}
            detailClass="text-success"
          />
          <Kpi
            label="Last broadcast"
            value={lastBroadcast ? ago(lastBroadcast.ts) : "—"}
            detail={lastBroadcast?.subj ?? "nothing sent yet"}
          />
        </div>

        <div className="mt-3.5 grid items-start gap-3.5 lg:grid-cols-[1.05fr_1fr]">
          <div className="grid gap-3.5">
            <Panel>
              <div className="flex items-start justify-between gap-3">
                <PanelTitle title="Audience pools" sub="Pick one or more pools on the left to build the recipient list." />
                <Button size="sm" className="flex-none" onClick={() => setShowNewGroup(true)}>
                  + New pool
                </Button>
              </div>

              <div className="mb-2.5 flex flex-wrap items-center gap-2.5 rounded-lg bg-col/60 px-2.5 py-2">
                <Segmented value={mode} onChange={setMode} />
                <span className="min-w-0 text-[11.5px] text-mute">
                  {mode === "intersect" && picked.length <= 1
                    ? "Pick 2+ pools — intersect keeps only people present in all of them."
                    : MODE_HINT[mode]}
                </span>
                <span className="ml-auto flex-none font-mono text-[11.5px] font-semibold text-ink-2">
                  {recipients.length} people
                </span>
              </div>

              <table className="w-full border-collapse overflow-hidden rounded-lg border border-line">
                <thead>
                  <tr>
                    <th className={cn(th, "w-9 pr-0")}>
                      <input
                        type="checkbox"
                        className="h-[15px] w-[15px] accent-brand"
                        checked={selected.length === data.groups.length && data.groups.length > 0}
                        onChange={(e) => setSelected(e.target.checked ? data.groups.map((g) => g.id) : [])}
                        aria-label="Select all pools"
                      />
                    </th>
                    <th className={th}>Pool</th>
                    <th className={th}>Kept by</th>
                    <th className={cn(th, "text-right")}>People</th>
                  </tr>
                </thead>
                <tbody>
                  {data.groups.map((g) => {
                    const on = selected.includes(g.id);
                    return (
                      <tr
                        key={g.id}
                        onClick={() => toggle(g.id)}
                        className={cn(
                          "cursor-pointer border-t border-line transition-colors",
                          on ? "bg-brand-bg/40" : "hover:bg-col/60",
                        )}
                      >
                        <td className="px-3 py-2.5" onClick={(e) => e.stopPropagation()}>
                          <input
                            type="checkbox"
                            className="h-[15px] w-[15px] accent-brand"
                            checked={on}
                            onChange={() => toggle(g.id)}
                            aria-label={`Select ${g.name}`}
                          />
                        </td>
                        <td className="px-3 py-2.5 align-top">
                          <b className="text-[13px] font-semibold">{g.name}</b>
                          <div className="mt-0.5 text-xs text-mute">{g.desc}</div>
                        </td>
                        <td className="px-3 py-2.5 align-top">
                          <Pill tone={KIND_TONE[g.kind]}>{KIND_LABEL[g.kind]}</Pill>
                          <div className="mt-1 text-[11px] text-mute">
                            {g.auto ? g.source : `${g.source} · ${ago(g.ts)}`}
                          </div>
                        </td>
                        <td className="px-3 py-2.5 text-right align-top text-[13px] font-medium tabular-nums">
                          {g.members.length}
                        </td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </Panel>

            <Panel>
              <PanelTitle
                title="Recipients"
                sub={
                  picked.length
                    ? `${recipients.length} of ${totalPeople} people match (${mode}).`
                    : "Pick a pool above to see exactly who gets the message."
                }
              />
              {picked.length ? (
                <>
                  <table className="w-full border-collapse overflow-hidden rounded-lg border border-line">
                    <thead>
                      <tr>
                        <th className={th}>Person</th>
                        <th className={th}>In pools</th>
                        <th className={cn(th, "w-20 text-right")}></th>
                      </tr>
                    </thead>
                    <tbody>
                      {recipients.slice(0, 25).map((p) => (
                        <tr key={p.phone} className="border-t border-line">
                          <td className="px-3 py-2">
                            <b className="text-[13px] font-medium">{p.name}</b>
                            <div className="font-mono text-[11px] text-mute">{p.phone}</div>
                          </td>
                          <td className="px-3 py-2 text-xs text-mute">
                            <span title={p.pools.map((g) => g.name).join(" · ")}>
                              {p.pools.length > 1 ? `${p.pools[0].name} +${p.pools.length - 1}` : p.pools[0].name}
                            </span>
                          </td>
                          <td className="px-3 py-2 text-right">
                            <Button size="sm" variant="ghost" onClick={() => removeFromPools(p)}>
                              Remove
                            </Button>
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                  {recipients.length > 25 ? (
                    <div className="pt-2 text-center text-xs text-mute">
                      +{recipients.length - 25} more people in these pools
                    </div>
                  ) : null}
                </>
              ) : (
                <div className="rounded-lg border border-dashed border-line-2 px-3 py-6 text-center">
                  <div className="text-[13px] font-medium text-ink-2">No pool picked yet</div>
                  <div className="mt-1 text-xs text-mute">{MODE_HINT[mode]}</div>
                </div>
              )}

              <div className="mt-3 flex items-center gap-2.5 border-t border-line pt-3">
                <Button
                  size="sm"
                  onClick={() => {
                    setAddPersonPool(picked[0]?.id ?? data.groups[0]?.id ?? "");
                    setShowAddPerson(true);
                  }}
                >
                  + Add person
                </Button>
                <span className="text-[11px] text-mute">Adds someone to a pool so future broadcasts reach them.</span>
              </div>
            </Panel>
          </div>

          <ComposePanel
            recipient={previewRecipient}
            recipientCount={recipients.length}
            mode={mode}
            onSend={(subject, body) => sendBroadcast(selected, subject, body)}
          />
        </div>
      </div>

      {showNewGroup ? <NewGroupModal onClose={() => setShowNewGroup(false)} /> : null}
      {showAddPerson ? (
        <AddPersonModal defaultPool={addPersonPool} onClose={() => setShowAddPerson(false)} />
      ) : null}
    </>
  );
}
