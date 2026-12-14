"use client";

import { useState } from "react";
import { useKFlow } from "@/hooks/use-kflow";
import type { GroupKind } from "@/lib/types";
import { Button, Chip, Kpi, Panel, PanelTitle, Pill } from "@/components/ui/primitives";
import { ago, sum } from "@/lib/utils";

const KIND_TONE: Record<GroupKind, "brand" | "accent" | "danger" | "warn" | "neutral"> = {
  waitlist: "brand",
  cohort: "accent",
  refund: "danger",
  segment: "warn",
  manual: "neutral",
};

const KIND_LABEL: Record<GroupKind, string> = {
  waitlist: "Waitlist",
  cohort: "Cohort",
  refund: "Refund",
  segment: "Segment",
  manual: "Manual",
};

export function BroadcastView() {
  const { data, sendBroadcast, createGroup, addPerson, removePerson } = useKFlow();

  const [selected, setSelected] = useState<string[]>([]);
  const [subject, setSubject] = useState("");
  const [message, setMessage] = useState("");
  const [showNew, setShowNew] = useState(false);
  const [newName, setNewName] = useState("");
  const [newDesc, setNewDesc] = useState("");
  const [newKind, setNewKind] = useState<GroupKind>("manual");
  const [personName, setPersonName] = useState("");
  const [personPhone, setPersonPhone] = useState("");
  const [targetGroup, setTargetGroup] = useState("");

  const totalPeople = sum(data.groups.map((g) => g.members.length));
  const autoCount = data.groups.filter((g) => g.auto).length;
  const lastBroadcast = data.log.filter((l) => l.type === "broadcast")[0];
  const picked = data.groups.filter((g) => selected.includes(g.id));
  const pickedPeople = sum(picked.map((g) => g.members.length));

  const toggle = (id: string) =>
    setSelected((prev) => (prev.includes(id) ? prev.filter((x) => x !== id) : [...prev, id]));

  const memberRows = picked.flatMap((g) => g.members.map((m) => ({ g, m })));

  return (
    <>
      <header className="px-8 pt-[22px]">
        <div className="text-xs text-mute">Growth / Broadcast</div>
        <h1 className="mt-0.5 mb-1 text-2xl font-semibold tracking-[-0.02em]">Broadcast</h1>
        <div className="text-[13px] text-mute">
          Pools of people kept fresh automatically — by AI, the refund board or cohorts. Send to everyone, one group, or any mix.
        </div>
      </header>

      <div className="px-8 pt-5 pb-11">
        <div className="grid grid-cols-2 gap-3 lg:grid-cols-4">
          <Kpi label="People in pools" value={totalPeople.toLocaleString("en-IN")} detail="deduped at send time" />
          <Kpi label="Groups" value={data.groups.length} detail={`${autoCount} maintained automatically`} />
          <Kpi label="Selected now" value={pickedPeople} detail={`${picked.length} group${picked.length === 1 ? "" : "s"} picked`} detailClass="text-success" />
          <Kpi label="Last broadcast" value={lastBroadcast ? ago(lastBroadcast.ts) : "—"} detail={lastBroadcast?.subj ?? "nothing sent yet"} />
        </div>

        <div className="mt-3.5 grid items-start gap-3.5 lg:grid-cols-[1.15fr_1fr]">
          <Panel>
            <div className="flex items-center">
              <PanelTitle title="Groups" sub="AI and the internal system keep these pools updated; you can pull people out any time" />
              <Button size="sm" className="ml-auto" onClick={() => setShowNew((v) => !v)}>+ New group</Button>
            </div>

            {showNew ? (
              <div className="mb-3 rounded-lg border border-dashed border-line-2 p-3">
                <div className="grid gap-3">
                  <input className="h-9 rounded-md border border-line-2 px-2.5 text-[13px] outline-none focus:border-brand focus:ring-2 focus:ring-brand-bg" placeholder="Group name e.g. January cohort leads" value={newName} onChange={(e) => setNewName(e.target.value)} />
                  <input className="h-9 rounded-md border border-line-2 px-2.5 text-[13px] outline-none focus:border-brand focus:ring-2 focus:ring-brand-bg" placeholder="What is it for?" value={newDesc} onChange={(e) => setNewDesc(e.target.value)} />
                  <div className="flex items-center gap-2">
                    {(["manual", "waitlist", "cohort", "refund", "segment"] as GroupKind[]).map((k) => (
                      <Chip key={k} active={newKind === k} onClick={() => setNewKind(k)}>{KIND_LABEL[k]}</Chip>
                    ))}
                  </div>
                  <div className="flex justify-end gap-2">
                    <Button size="sm" onClick={() => setShowNew(false)}>Cancel</Button>
                    <Button size="sm" variant="pri" onClick={() => { createGroup(newName, newDesc, newKind); setNewName(""); setNewDesc(""); setShowNew(false); }}>Create group</Button>
                  </div>
                </div>
              </div>
            ) : null}

            <table className="w-full border-collapse overflow-hidden rounded-lg border border-line">
              <thead>
                <tr>
                  <th className="w-9 bg-col px-3 py-2.5">
                    <input
                      type="checkbox"
                      className="h-[15px] w-[15px] accent-brand"
                      checked={selected.length === data.groups.length && data.groups.length > 0}
                      onChange={(e) => setSelected(e.target.checked ? data.groups.map((g) => g.id) : [])}
                      aria-label="Select all groups"
                    />
                  </th>
                  <th className="bg-col px-3 py-2.5 text-left text-[11px] font-semibold tracking-[0.06em] text-mute uppercase">Group</th>
                  <th className="bg-col px-3 py-2.5 text-left text-[11px] font-semibold tracking-[0.06em] text-mute uppercase">Kept by</th>
                  <th className="bg-col px-3 py-2.5 text-right text-[11px] font-semibold tracking-[0.06em] text-mute uppercase">People</th>
                </tr>
              </thead>
              <tbody>
                {data.groups.map((g) => (
                  <tr key={g.id} onClick={() => toggle(g.id)} className={`cursor-pointer border-t border-line ${selected.includes(g.id) ? "bg-brand-bg/40" : "hover:bg-col/60"}`}>
                    <td className="px-3 py-2.5" onClick={(e) => e.stopPropagation()}>
                      <input type="checkbox" className="h-[15px] w-[15px] accent-brand" checked={selected.includes(g.id)} onChange={() => toggle(g.id)} aria-label={`Select ${g.name}`} />
                    </td>
                    <td className="px-3 py-2.5 align-top">
                      <b className="text-[13px] font-semibold">{g.name}</b>
                      <div className="mt-0.5 text-xs text-mute">{g.desc}</div>
                    </td>
                    <td className="px-3 py-2.5 align-top">
                      <Pill tone={KIND_TONE[g.kind]}>{KIND_LABEL[g.kind]}</Pill>
                      <div className="mt-1 text-[11px] text-mute">{g.auto ? g.source : `${g.source} · ${ago(g.ts)}`}</div>
                    </td>
                    <td className="px-3 py-2.5 text-right align-top text-[13px] font-medium tabular-nums">{g.members.length}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </Panel>

          <div className="grid gap-3.5">
            <Panel>
              <PanelTitle title="Compose" sub="Goes out as WhatsApp + email when the backend is connected" />
              <div className="grid gap-3">
                <div className="flex flex-wrap gap-1.5">
                  {picked.length ? (
                    picked.map((g) => (
                      <Chip key={g.id} active onClick={() => toggle(g.id)}>
                        {g.name} · {g.members.length} ×
                      </Chip>
                    ))
                  ) : (
                    <span className="text-xs text-mute">No group picked yet — tick one or more groups on the left.</span>
                  )}
                </div>
                <input className="h-9 rounded-md border border-line-2 px-2.5 text-[13px] outline-none focus:border-brand focus:ring-2 focus:ring-brand-bg" placeholder="Subject e.g. Kubernetes course is live" value={subject} onChange={(e) => setSubject(e.target.value)} />
                <textarea className="h-[110px] resize-y rounded-md border border-line-2 px-2.5 py-2 text-[13px] outline-none focus:border-brand focus:ring-2 focus:ring-brand-bg" placeholder={'Hi {name}, ...'} value={message} onChange={(e) => setMessage(e.target.value)} />
                <div className="flex items-center gap-2">
                  <span className="text-xs text-mute">{pickedPeople ? `Will be personalised for ${pickedPeople} people` : "Pick a group first"}</span>
                  <Button variant="pri" className="ml-auto" onClick={() => { sendBroadcast(selected, subject, message); setSubject(""); setMessage(""); }}>Send broadcast</Button>
                </div>
              </div>
            </Panel>

            <Panel>
              <PanelTitle
                title="People in the picked pools"
                sub={picked.length ? `${memberRows.length} people · remove anyone you don't want to message` : "Pick a group to see who is in it"}
              />
              {picked.length ? (
                <>
                  <table className="w-full border-collapse overflow-hidden rounded-lg border border-line">
                    <thead>
                      <tr>
                        <th className="bg-col px-3 py-2 text-left text-[11px] font-semibold tracking-[0.06em] text-mute uppercase">Person</th>
                        <th className="bg-col px-3 py-2 text-left text-[11px] font-semibold tracking-[0.06em] text-mute uppercase">Pool</th>
                        <th className="bg-col px-3 py-2 text-left text-[11px] font-semibold tracking-[0.06em] text-mute uppercase">Why they’re here</th>
                        <th className="bg-col px-3 py-2" />
                      </tr>
                    </thead>
                    <tbody>
                      {memberRows.slice(0, 30).map(({ g, m }) => (
                        <tr key={g.id + m.id} className="border-t border-line">
                          <td className="px-3 py-2">
                            <b className="text-[13px] font-medium">{m.name}</b>
                            <div className="font-mono text-[11px] text-mute">{m.phone}</div>
                          </td>
                          <td className="px-3 py-2 text-xs text-mute">{g.name}</td>
                          <td className="px-3 py-2 text-xs text-mute">{m.source}</td>
                          <td className="px-3 py-2 text-right">
                            <Button size="sm" variant="ghost" onClick={() => removePerson(g.id, m.id)}>Remove</Button>
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                  {memberRows.length > 30 ? (
                    <div className="pt-2 text-center text-xs text-mute">+{memberRows.length - 30} more people in these pools</div>
                  ) : null}
                </>
              ) : null}

              <div className="mt-3 flex items-center gap-2 border-t border-line pt-3">
                <select className="h-[30px] rounded-md border border-line-2 bg-card px-2 text-[12.5px] outline-none focus:border-brand focus:ring-2 focus:ring-brand-bg" value={targetGroup || data.groups[0]?.id || ""} onChange={(e) => setTargetGroup(e.target.value)}>
                  {data.groups.map((g) => (
                    <option key={g.id} value={g.id}>{g.name}</option>
                  ))}
                </select>
                <input className="h-[30px] w-32 rounded-md border border-line-2 px-2 text-[12.5px] outline-none focus:border-brand focus:ring-2 focus:ring-brand-bg" placeholder="Name" value={personName} onChange={(e) => setPersonName(e.target.value)} />
                <input className="h-[30px] w-36 rounded-md border border-line-2 px-2 text-[12.5px] outline-none focus:border-brand focus:ring-2 focus:ring-brand-bg" placeholder="+91 …" value={personPhone} onChange={(e) => setPersonPhone(e.target.value)} />
                <Button size="sm" className="ml-auto" onClick={() => { addPerson(targetGroup || data.groups[0]?.id || "", personName, personPhone); setPersonName(""); setPersonPhone(""); }}>Add person</Button>
              </div>
            </Panel>
          </div>
        </div>
      </div>
    </>
  );
}
