"use client";

import { useState } from "react";
import { useKFlow } from "@/hooks/use-kflow";
import { Spark } from "@/components/charts";
import { DSTATE } from "@/lib/mock-data";
import type { Tone } from "@/components/ui/primitives";
import { Chip, Kpi, Lozenge, Pill, Track } from "@/components/ui/primitives";
import { inr, sum } from "@/lib/utils";

export function DemandView() {
  const { data, openModal } = useKFlow();
  const [filter, setFilter] = useState<"all" | "detected" | "considering" | "building" | "live">("all");

  const demand = data.demand;
  const act = demand.filter((d) => d.status !== "live");
  const pot = sum(act.map((d) => d.potentialRevenue));
  const rows = demand.filter((d) => filter === "all" || d.status === filter).sort((a, b) => b.asks - a.asks);
  const maxAsks = Math.max(...demand.map((d) => d.asks), 1);

  const filters: [typeof filter, string][] = [
    ["all", "All"], ["detected", "New"], ["considering", "Under review"], ["building", "Drafted"], ["live", "Launched"],
  ];

  return (
    <>
      <header className="px-8 pt-[22px]">
        <div className="text-xs text-mute">Growth / Demand</div>
        <h1 className="mt-0.5 mb-1 text-2xl font-semibold tracking-[-0.02em]">Course demand</h1>
        <div className="text-[13px] text-mute">Things learners ask for that you don’t offer yet. AI collects them from chats; your team decides what to build.</div>
      </header>

      <div className="px-8 pt-5 pb-11">
        <div className="grid grid-cols-2 gap-3 lg:grid-cols-4">
          <Kpi label="Unmet asks" value={sum(act.map((d) => d.asks))} detail={`across ${act.length} topics`} />
          <Kpi label="People waiting" value={sum(act.map((d) => d.waitlistCount))} detail="get notified on launch" />
          <Kpi label="Potential revenue" value={inr(pot)} detail="if every waitlisted learner enrols" />
          <Kpi label="Launched from demand" value={demand.filter((d) => d.status === "live").length} detail={`${demand.filter((d) => d.status === "live").length} topics live`} detailClass="text-success" />
        </div>

        <div className="mt-[18px] mb-3 flex flex-wrap gap-1.5">
          {filters.map(([k, l]) => (
            <Chip key={k} active={filter === k} onClick={() => setFilter(k)}>
              {l} · {k === "all" ? demand.length : demand.filter((d) => d.status === k).length}
            </Chip>
          ))}
        </div>

        <table className="w-full border-collapse overflow-hidden rounded-lg border border-line">
          <thead>
            <tr>
              {["Topic", "Format", "Asks", "Verified", "Anonymous", "7-day trend", "Potential", "Status"].map((h) => (
                <th key={h} className="bg-col px-3.5 py-2.5 text-left text-[11px] font-semibold tracking-[0.06em] text-mute uppercase">{h}</th>
              ))}
            </tr>
          </thead>
          <tbody>
            {rows.map((d) => (
              <tr key={d.id} onClick={() => openModal("demand", d.id)} className="cursor-pointer border-t border-line hover:bg-col/60">
                <td className="px-3.5 py-2.5 align-top text-[13px]">
                  <b className="font-semibold">{d.topic}</b>
                  <br />
                  <Lozenge tone={d.category === "Tech" ? "brand" : "accent"} className="mt-1">{d.category}</Lozenge>
                </td>
                <td className="px-3.5 py-2.5 align-top text-[13px]">{d.mode}</td>
                <td className="w-[140px] px-3.5 py-2.5 align-top text-[13px]">
                  <div className="flex items-center gap-2.5 text-xs">
                    <Track value={Math.min(100, (d.asks / maxAsks) * 100)} className="flex-1" />
                    <em className="w-8 text-right font-mono text-[11px] font-medium not-italic text-mute">{d.asks}</em>
                  </div>
                </td>
                <td className="px-3.5 py-2.5 align-top text-[13px]">
                  <span className="font-medium text-ink">{d.waitlistCount}</span>
                  {d.waitlistCount > 0 ? <Lozenge tone="success" className="ml-1.5">verified</Lozenge> : null}
                </td>
                <td className="px-3.5 py-2.5 align-top text-[13px] text-mute">{d.asks - d.waitlistCount}</td>
                <td className="px-3.5 py-2.5 align-top text-[13px]">
                  <span className="inline-flex items-center gap-1.5">
                    {d.spark.length > 1 ? (
                      <Spark values={d.spark} color={d.trendPct > 20 ? "var(--color-success)" : "var(--color-brand)"} />
                    ) : null}
                    <span className={`text-xs font-semibold ${d.trendPct > 0 ? "text-success" : "text-mute"}`}>{d.trendPct > 0 ? "+" : ""}{d.trendPct}%</span>
                  </span>
                </td>
                <td className="px-3.5 py-2.5 align-top font-mono text-xs text-mute whitespace-nowrap">{inr(d.potentialRevenue)}</td>
                <td className="px-3.5 py-2.5 align-top text-[13px]">
                  <Pill tone={DSTATE[d.status][1] as Tone}>{DSTATE[d.status][0]}</Pill>
                </td>
              </tr>
            ))}
            {rows.length === 0 ? (
              <tr><td colSpan={8} className="py-[22px] text-center text-[12.5px] text-mute">Nothing here yet — demand recorded by the AI will appear here.</td></tr>
            ) : null}
          </tbody>
        </table>
      </div>
    </>
  );
}
