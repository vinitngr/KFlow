"use client";

import { useState } from "react";
import { useKFlow } from "@/hooks/use-kflow";
import type { LogType } from "@/lib/types";
import type { Tone } from "@/components/ui/primitives";
import { Chip, Pill } from "@/components/ui/primitives";
import { Icon } from "@/components/ui/icons";
import { ago } from "@/lib/utils";

const T: Record<LogType, [string, Tone]> = {
  escalation: ["Escalation", "brand"],
  email: ["Team email", "brand"],
  whatsapp: ["WhatsApp", "success"],
  broadcast: ["Broadcast", "accent"],
  voice: ["Voice call", "accent"],
};

const STATE: Record<string, [string, Tone]> = {
  waiting: ["Waiting", "warn"],
  picked: ["Picked up", "success"],
  none: ["No match", "danger"],
};

export function ActivityView() {
  const { data, openModal } = useKFlow();
  const [filter, setFilter] = useState<"all" | LogType>("all");

  const rows = [...data.log].filter((l) => filter === "all" || l.type === filter).sort((a, b) => b.ts - a.ts);
  const filters: ["all" | LogType, string][] = [
    ["all", "All"], ["escalation", "Escalations"], ["voice", "Voice calls"], ["whatsapp", "Customer WhatsApp"], ["broadcast", "Broadcasts"],
  ];

  return (
    <>
      <header className="px-8 pt-[22px]">
        <div className="text-xs text-mute">Admin / Activity</div>
        <h1 className="mt-0.5 mb-1 text-2xl font-semibold tracking-[-0.02em]">Activity</h1>
        <div className="text-[13px] text-mute">Every escalation, email and customer message sent from this panel.</div>
      </header>

      <div className="px-8 pt-5 pb-11">
        <div className="mt-0 mb-3.5 flex flex-wrap gap-1.5">
          {filters.map(([k, l]) => (
            <Chip key={k} active={filter === k} onClick={() => setFilter(k)}>
              {l} · {k === "all" ? data.log.length : data.log.filter((x) => x.type === k).length}
            </Chip>
          ))}
        </div>

        <table className="w-full border-collapse overflow-hidden rounded-lg border border-line">
          <thead>
            <tr>
              {["When", "Type", "Ref", "To", "Message"].map((h) => (
                <th key={h} className="bg-col px-3.5 py-2.5 text-left text-[11px] font-semibold tracking-[0.06em] text-mute uppercase">{h}</th>
              ))}
            </tr>
          </thead>
          <tbody>
            {rows.map((e, i) => (
              <tr key={i} className="border-t border-line">
                <td className="px-3.5 py-2.5 align-top font-mono text-xs whitespace-nowrap text-mute">{ago(e.ts)} ago</td>
                <td className="px-3.5 py-2.5 align-top text-[13px]">
                  <span className="inline-flex flex-wrap items-center gap-1.5">
                    {e.type === "voice" ? <Icon name="call" size={12} /> : null}
                    {e.type === "escalation" ? <Icon name="routing" size={12} /> : null}
                    <Pill tone={T[e.type][1]}>{T[e.type][0]}</Pill>
                    {e.state ? <Pill tone={STATE[e.state][1]}>{STATE[e.state][0]}</Pill> : null}
                  </span>
                </td>
                <td className="px-3.5 py-2.5 align-top font-mono text-xs whitespace-nowrap text-mute">
                  {e.type === "escalation" && e.ref && data.chats.some((c) => c.id === e.ref) ? (
                    <button className="font-mono text-xs text-brand hover:underline" onClick={() => openModal("chat", e.ref!)}>
                      {e.ref}
                    </button>
                  ) : (
                    e.ref || ""
                  )}
                </td>
                <td className="px-3.5 py-2.5 align-top text-[13px]">
                  {e.to}
                  {e.type === "escalation" && e.sla ? <small className="block font-mono text-[11px] text-mute">SLA {e.sla} min</small> : null}
                </td>
                <td className="px-3.5 py-2.5 align-top text-[13px]">
                  {e.subj ? <><b className="font-semibold">{e.subj}</b><br /></> : null}
                  <span className="text-ink-2">{e.msg}</span>
                  {e.dur ? <div className="mt-0.5 font-mono text-[11px] text-mute">duration {e.dur}</div> : null}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </>
  );
}
