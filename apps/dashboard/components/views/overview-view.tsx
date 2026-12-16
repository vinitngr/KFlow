"use client";

import { useState } from "react";
import { useKFlow } from "@/hooks/use-kflow";
import { Bars, AreaLine, Spark } from "@/components/charts";
import { Chip, Kpi, Panel, PanelTitle, Pill, Track } from "@/components/ui/primitives";
import { DIST, DS, SKILLS } from "@/lib/mock-data";
import { first, inr, mAgo, sum } from "@/lib/utils";

export function OverviewView() {
  const { data, loadOf, goAndOpen } = useKFlow();
  const [range, setRange] = useState<7 | 30>(7);

  const R = DS[range];
  const ai = sum(R.ai);
  const es = sum(R.esc);
  const pct = Math.round((ai / (ai + es)) * 100);
  const cs = (sum(R.csat) / R.csat.length).toFixed(1);

  const wait = data.chats.filter((c) => c.status === "ESCALATED");
  const longest = wait.length ? Math.max(...wait.map((c) => mAgo(c.notified?.at ?? c.ts))) : 0;
  const topics = Object.entries(R.topics).sort((a, b) => b[1] - a[1]);
  const tmax = topics[0][1];
  const tot = sum(Object.values(R.topics));
  const convTotal = ai + es;
  const openRef = data.tickets.filter((t) => t.st !== "COMPLETED");
  const refVal = sum(openRef.map((t) => t.amt));
  const topD = [...data.demand].filter((d) => d.status !== "live").sort((a, b) => b.asks - a.asks).slice(0, 4);
  const topTopic = topD[0];
  const lives = data.courses.filter((c) => c.status === "Live");
  const handsOn = sum(data.chats.filter((c) => c.status === "ACTIVE").map(() => 1));
  const avgProg = lives.length ? Math.round(sum(lives.map((c) => c.prog)) / lives.length) : 0;

  // Courses are server-owned and a fresh workspace has none yet.
  function liveInsight(): [string, string, string, string] {
    const low = [...lives].sort((a, b) => a.rating - b.rating)[0];
    const icon: [string, string, string] = ["★", "var(--color-accent-bg)", "var(--color-accent)"];
    return low
      ? [...icon, `${low.title} has the lowest rating (${low.rating.toFixed(1)}) and the biggest drop at module ${low.drop.m}. A fix there would also cut refunds.`]
      : [...icon, "No live course yet. Publish one to start tracking completion, ratings, and drop-off here."];
  }
  const gaps = SKILLS.filter((s) => !data.team.some((m) => m.status === "active" && m.skills.includes(s)));

  const insights: [string, string, string, string][] = [
    ["!", "var(--color-warn-bg)", "var(--color-warn)", "Refund chats rose 18% this week. 6 of 9 mention the Go for Backend syllabus, so the missing gRPC module is the likely cause."],
    [
      wait.length ? "!" : "✓",
      wait.length ? "var(--color-warn-bg)" : "var(--color-success-bg)",
      wait.length ? "var(--color-warn)" : "var(--color-success)",
      wait.length
        ? `${wait.length} chat${wait.length > 1 ? "s" : ""} waiting for an owner. The longest has waited ${longest} min since the first email.`
        : "No chats are waiting. Every escalation has an owner.",
    ],
    [
      topTopic ? "↗" : "✓",
      topTopic ? "var(--color-brand-bg)" : "var(--color-success-bg)",
      topTopic ? "var(--color-brand-dark)" : "var(--color-success)",
      topTopic
        ? `${topTopic.topic} has the most unmet demand (${topTopic.asks} asks, ${topTopic.trend > 0 ? "+" : ""}${topTopic.trend}%). ${topTopic.wait} people would be notified on launch.`
        : "No unmet demand recorded yet. Waitlist asks from Kipps will appear here.",
    ],
    [
      gaps.length ? "!" : "✓",
      gaps.length ? "var(--color-danger-bg)" : "var(--color-success-bg)",
      gaps.length ? "var(--color-danger)" : "var(--color-success)",
      gaps.length ? `No active teammate covers ${gaps.join(", ")}. Chats on these will fall back to the admin.` : "Every skill has at least one active teammate.",
    ],
    liveInsight(),
  ];

  return (
    <>
      <header className="px-8 pt-[22px]">
        <div className="text-xs text-mute">Workspace / Overview</div>
        <h1 className="mt-0.5 mb-1 text-2xl font-semibold tracking-[-0.02em]">Overview</h1>
        <div className="text-[13px] text-mute">
          <b className="font-semibold text-ink">{wait.length}</b> chat{wait.length === 1 ? "" : "s"} waiting for an owner ·{" "}
          <b className="font-semibold text-ink">{data.team.filter((m) => m.status === "active").length}</b> of {data.team.length} teammates active
        </div>
      </header>

      <div className="px-8 pt-5 pb-11">
        <div className="mt-0 mb-3.5 flex items-center gap-2.5">
          <div className="flex gap-1.5">
            {[7, 30].map((d) => (
              <Chip key={d} active={range === d} onClick={() => setRange(d as 7 | 30)}>{DS[d].lbl}</Chip>
            ))}
          </div>
        </div>

        <div className="grid grid-cols-2 gap-3 lg:grid-cols-5">
          <Kpi label="Conversations" value={convTotal.toLocaleString("en-IN")} detail="+12% vs previous" detailClass="text-success" />
          <Kpi label="Resolved by AI" value={`${pct}%`} detail="+3 pts vs previous" detailClass="text-success" />
          <Kpi label="Human pickup time" value={R.pick} detail="45s faster" detailClass="text-success" />
          <Kpi label="Customer rating" value={<>{cs}<span className="text-sm font-medium text-mute"> / 5</span></>} detail="from ratings on WhatsApp" />
          <Kpi label="Open refund value" value={inr(refVal)} detail={`${openRef.length} claims open`} />
        </div>

        <div className="mt-3.5 grid gap-3.5 lg:grid-cols-[1.55fr_1fr]">
          <Panel>
            <PanelTitle title="Conversations" sub={`AI-resolved vs escalated to a person · ${R.lbl}`} />
            <Bars labels={R.labels} a={R.ai} b={R.esc} />
            <div className="mt-1.5 flex flex-wrap items-center gap-x-4 gap-y-1 border-t border-line pt-2.5 text-[11.5px] text-mute">
              <span><i className="mr-1.5 inline-block h-[9px] w-[9px] rounded-[2px] bg-brand" />Resolved by AI · <b className="font-medium text-ink">{ai}</b></span>
              <span><i className="mr-1.5 inline-block h-[9px] w-[9px] rounded-[2px] bg-amber" />Escalated · <b className="font-medium text-ink">{es}</b></span>
              <span className="ml-auto font-mono">{pct}% handled by AI</span>
            </div>
          </Panel>

          <Panel className="flex flex-col">
            <PanelTitle title="What people ask about" sub={`Tags AI added to chats · ${R.lbl}`} />
            <div className="flex-1">
              {topics.map(([t, n]) => (
                <div key={t} className="my-2 grid grid-cols-[118px_1fr_44px] items-center gap-2.5 text-[12.5px]">
                  <span className="truncate">{t}</span>
                  <Track value={(n / tmax) * 100} />
                  <em className="text-right font-mono text-[11.5px] font-medium not-italic text-mute">{n}</em>
                </div>
              ))}
            </div>
            <div className="mt-auto border-t border-line pt-2.5 text-[11.5px] text-mute">
              <span className="font-mono">{tot}</span> tagged conversations in total
            </div>
          </Panel>
        </div>

        <div className="mt-3.5 grid gap-3.5 lg:grid-cols-3">
          <Panel>
            <PanelTitle title="Customer rating" sub="Trend across the period, and how ratings spread" />
            <AreaLine vals={R.csat} labels={R.labels} />
            <div className="mt-3">
              {DIST.map(([s, p]) => (
                <div key={s} className="my-[5px] grid grid-cols-[28px_1fr_40px] items-center gap-2.5 text-[12.5px]">
                  <span>{s}★</span>
                  <Track value={p} tone={s >= 4 ? "success" : s === 3 ? "warn" : "danger"} />
                  <em className="text-right font-mono text-[11.5px] font-medium not-italic text-mute">{p}%</em>
                </div>
              ))}
            </div>
          </Panel>

          <Panel className="flex flex-col">
            <PanelTitle title="Team right now" sub="Chats in hand vs capacity" />
            <div className="flex-1">
              {data.team.map((m) => {
                const l = loadOf(m);
                return (
                  <div key={m.id} className="my-[9px] flex items-center gap-2.5 text-[12.5px]">
                    <span className={`h-2 w-2 flex-none rounded-full ${m.status === "active" ? "bg-success" : "bg-line-2"}`} />
                    <span className="w-[78px] truncate font-medium">{first(m.name)}</span>
                    <Track value={(l / m.cap) * 100} tone={l >= m.cap ? "warn" : "brand"} className="flex-1" />
                    <em className="w-[34px] text-right font-mono text-[11px] font-medium not-italic text-mute">{m.status === "active" ? `${l}/${m.cap}` : "away"}</em>
                  </div>
                );
              })}
            </div>
            <div className="mt-auto border-t border-line pt-2.5 text-[11.5px] text-mute">
              <b className="font-medium text-ink">{handsOn}</b> chats in hand of {data.team.reduce((n, m) => n + m.cap, 0)} seats
            </div>
          </Panel>

          <Panel className="flex flex-col">
            <PanelTitle title="Course progress" sub="Average progress of enrolled learners" />
            <div className="flex-1">
              {lives.map((c) => (
                <div key={c.id} className="my-[9px] flex items-center gap-2.5 text-[12.5px]">
                  <span className="w-28 overflow-hidden text-ellipsis whitespace-nowrap font-medium" title={c.title}>{c.title}</span>
                  <Track value={c.prog} tone={c.prog >= 60 ? "success" : "brand"} className="flex-1" />
                  <em className="w-[34px] text-right font-mono text-[11px] font-medium not-italic text-mute">{c.prog}%</em>
                </div>
              ))}
            </div>
            <div className="mt-auto border-t border-line pt-2.5 text-[11.5px] text-mute">
              <b className="font-medium text-ink">{avgProg}%</b> average across {lives.length} live courses
            </div>
          </Panel>
        </div>

        <div className="mt-3.5 grid gap-3.5 lg:grid-cols-2">
          <Panel>
            <PanelTitle title="Demand radar" sub="Unmet asks, found by AI in chats" />
            {topD.map((d) => (
              <button key={d.id} onClick={() => goAndOpen("/demand", "demand", d.id)} className="mb-1.5 flex w-full items-center gap-2.5 rounded-lg border border-line px-3 py-2 text-left text-[13px] hover:bg-col">
                <span className="min-w-0 flex-1">
                  <b className="font-semibold">{d.topic}</b>
                  <br />
                  <span className="text-[11.5px] text-mute">{d.cat} · {d.mode} · {d.wait} waiting</span>
                </span>
                <Spark values={d.spark} color={d.trend > 20 ? "var(--color-success)" : "var(--color-brand)"} />
                <Pill tone={d.trend > 0 ? "success" : "neutral"}>{d.trend > 0 ? "+" : ""}{d.trend}%</Pill>
              </button>
            ))}
          </Panel>

          <Panel>
            <PanelTitle title="AI insights" sub="Computed from current data" />
            <div className="grid gap-2.5">
              {insights.map(([mark, bg, color, text], i) => (
                <div key={i} className="flex gap-2.5 text-[12.5px] leading-relaxed text-ink-2">
                  <i className="mt-px grid h-[18px] w-[18px] flex-none place-items-center rounded-full text-[11px] font-bold not-italic" style={{ background: bg, color }}>{mark}</i>
                  <span>{text}</span>
                </div>
              ))}
            </div>
          </Panel>
        </div>
      </div>
    </>
  );
}
