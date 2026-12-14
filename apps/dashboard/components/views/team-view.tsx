"use client";

import { useState } from "react";
import { useKFlow } from "@/hooks/use-kflow";
import { SKILLS } from "@/lib/mock-data";
import { Avatar, Button, Chip, Pill, Toggle, Track } from "@/components/ui/primitives";
import { first } from "@/lib/utils";

export function TeamView() {
  const { data, me, loadOf, toggleMember, editMember } = useKFlow();
  const [filter, setFilter] = useState<"all" | "active" | "inactive">("all");

  const self = data.team.find((m) => m.name === me);
  const act = data.team.filter((m) => m.status === "active").length;
  const list = data.team.filter((m) => filter === "all" || m.status === filter);
  const cov = SKILLS.map((s) => [s, data.team.filter((m) => m.status === "active" && m.skills.includes(s)).length] as const);
  return (
    <>
      <header className="px-8 pt-[22px]">
        <div className="text-xs text-mute">Admin / Team</div>
        <h1 className="mt-0.5 mb-1 text-2xl font-semibold tracking-[-0.02em]">Team</h1>
        <div className="text-[13px] text-mute">Skills decide who gets an escalation. Inactive teammates are never picked. You can only flip your own switch.</div>
      </header>

      <div className="px-8 pt-5 pb-11">
        <div className="flex flex-wrap items-center gap-2.5">
          <div className="flex flex-wrap gap-1.5">
            {([["all", `All · ${data.team.length}`], ["active", `Active · ${act}`], ["inactive", `Inactive · ${data.team.length - act}`]] as const).map(([k, l]) => (
              <Chip key={k} active={filter === k} onClick={() => setFilter(k)}>{l}</Chip>
            ))}
          </div>
          <span className="flex-1" />
          {self ? (
            <Button variant={self.status === "active" ? "default" : "pri"} onClick={() => toggleMember(self.id)}>
              {self.status === "active" ? "Go inactive" : "Go active"}
            </Button>
          ) : null}
          <Button variant="pri" className={self ? "ml-0" : undefined} onClick={() => editMember("new")}>+ Add member</Button>
        </div>

        <div className="mt-3.5 flex flex-wrap gap-2">
          <span className="py-1 text-xs text-mute">Active coverage</span>
          {cov.map(([s, n]) => (
            <span key={s} className={`rounded-lg border px-2.5 py-[5px] text-xs ${n ? "border-line text-ink-2" : "border-line bg-col text-mute"}`}>
              {s}<b className={`ml-1.5 font-mono font-medium ${n ? "" : "text-warn"}`}>{n}</b>
            </span>
          ))}
        </div>

        {self && self.status !== "active" ? (
          <div className="mt-2.5 flex items-center gap-2.5 rounded-lg border border-line bg-col px-3 py-2 text-xs text-ink-2">
            <span className="h-1.5 w-1.5 flex-none rounded-full bg-amber" />
            You're inactive — escalations skip you, and you're hidden from the "Active" filter.
            <Button size="sm" className="ml-auto" onClick={() => toggleMember(self.id)}>Go active</Button>
          </div>
        ) : null}

        <table className="mt-4 w-full border-collapse overflow-hidden rounded-lg border border-line">
          <thead>
            <tr>
              {["Member", "Role", "Skills", "Load", "Rating", "Avg reply", "Handled", "Status", ""].map((h, i) => (
                <th key={i} className="bg-col px-3.5 py-2.5 text-left text-[11px] font-semibold tracking-[0.06em] text-mute uppercase">{h}</th>
              ))}
            </tr>
          </thead>
          <tbody>
            {list.map((m) => {
              const l = loadOf(m);
              return (
                <tr key={m.id} className={`border-t border-line ${m.name === me ? "bg-brand-bg/40" : ""}`}>
                  <td className="px-3.5 py-2.5 align-middle">
                    <div className="flex items-center gap-2.5">
                      <Avatar name={m.name} hue={m.hue} size="sm" className={m.status === "active" ? "" : "opacity-65 grayscale"} />
                      <span>
                        <b className="flex items-center gap-1.5 text-[13px] font-semibold">
                          {m.name}
                          {m.name === me ? <Pill tone={m.status === "active" ? "success" : "warn"}>You</Pill> : null}
                        </b>
                        <small className="text-xs text-mute">{m.email}</small>
                      </span>
                    </div>
                  </td>
                  <td className="px-3.5 py-2.5 align-middle text-[13px]">{m.role}</td>
                  <td className="max-w-[260px] px-3.5 py-2.5 align-middle">
                    <div className="flex flex-wrap gap-1">
                      {m.skills.map((s) => (
                        <span key={s} className={`rounded-full px-2 py-0.5 text-[11px] font-medium ${m.status === "active" ? "bg-brand-bg text-brand-dark" : "bg-hover text-mute"}`}>{s}</span>
                      ))}
                    </div>
                  </td>
                  <td className="w-[150px] px-3.5 py-2.5 align-middle">
                    {m.status === "active" ? (
                      <div className="flex items-center gap-2 text-xs">
                        <Track value={(l / m.cap) * 100} tone={l >= m.cap ? "warn" : "brand"} className="w-[80px]" />
                        <em className="w-10 text-right font-mono text-[11px] font-medium not-italic text-mute">{l}/{m.cap}</em>
                      </div>
                    ) : (
                      <span className="text-xs text-mute">—</span>
                    )}
                  </td>
                  <td className="px-3.5 py-2.5 align-middle text-[13px] tabular-nums">{m.rating ? `${m.rating.toFixed(1)} ★` : "new"}</td>
                  <td className="px-3.5 py-2.5 align-middle font-mono text-xs text-mute">{m.resp}</td>
                  <td className="px-3.5 py-2.5 align-middle text-[13px] tabular-nums">{m.done}</td>
                  <td className="px-3.5 py-2.5 align-middle">
                    <div className="flex items-center gap-2.5">
                      <Toggle
                        on={m.status === "active"}
                        onClick={() => toggleMember(m.id)}
                        disabled={m.name !== me}
                        title={m.name === me ? "Flip your own availability" : `Only ${first(m.name)} can flip their own switch`}
                        aria-label="Active"
                      />
                      <span className="text-xs text-mute">
                        {m.name === me
                          ? m.status === "active" ? "You · active" : "You · inactive"
                          : m.status === "active" ? "Active" : m.away || "Inactive"}
                      </span>
                    </div>
                  </td>
                  <td className="px-3.5 py-2.5 text-right align-middle">
                    <Button size="sm" onClick={() => editMember(m.id)}>Edit</Button>
                  </td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>
    </>
  );
}
