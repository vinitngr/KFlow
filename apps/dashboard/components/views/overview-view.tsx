"use client";

import { useKFlow } from "@/hooks/use-kflow";
import { useRefunds } from "@/hooks/use-refunds";
import { Spark } from "@/components/charts";
import { Kpi, Lozenge, Panel, PanelTitle, Pill, Track } from "@/components/ui/primitives";
import { inr, sum } from "@/lib/utils";

export function OverviewView() {
  const { data, goAndOpen } = useKFlow();
  const { refunds } = useRefunds();

  const openRef = refunds.filter((r) => r.status !== "COMPLETED" && r.status !== "DECLINED");
  const refVal = sum(openRef.map((r) => r.amount ?? 0));
  const lives = data.courses.filter((c) => c.status === "Live");
  const avgProg = lives.length ? Math.round(sum(lives.map((c) => c.prog)) / lives.length) : 0;
  const topD = [...data.demand].filter((d) => d.status !== "live").sort((a, b) => b.asks - a.asks).slice(0, 4);
  const needReview = refunds.filter((r) => r.status === "MANUAL_REVIEW").length;

  return (
    <>
      <header className="px-8 pt-[22px]">
        <div className="text-xs text-mute">Workspace / Overview</div>
        <h1 className="mt-0.5 mb-1 text-2xl font-semibold tracking-[-0.02em]">Overview</h1>
        <div className="text-[13px] text-mute">
          <b className="font-semibold text-ink">{lives.length}</b> live course{lives.length === 1 ? "" : "s"} ·{" "}
          <b className="font-semibold text-ink">{data.demand.length}</b> demand signal{data.demand.length === 1 ? "" : "s"} ·{" "}
          <b className="font-semibold text-ink">{openRef.length}</b> open refund claim{openRef.length === 1 ? "" : "s"}
        </div>
      </header>

      <div className="px-8 pt-5 pb-11">
        <div className="grid grid-cols-2 gap-3 lg:grid-cols-4">
          <Kpi label="Open refund value" value={inr(refVal)} detail={`${openRef.length} claims open`} />
          <Kpi label="Needs review" value={String(needReview)} detail={`${refunds.length} claims total`} />
          <Kpi label="Live courses" value={String(lives.length)} detail={`${data.courses.length} total`} />
          <Kpi label="Avg course progress" value={`${avgProg}%`} detail="across live courses" />
        </div>

        <div className="mt-3.5 grid gap-3.5 lg:grid-cols-2">
          <Panel>
            <PanelTitle title="Demand radar" sub="Unmet asks captured from conversations" />
            {topD.length ? (
              topD.map((d) => (
                <button key={d.id} onClick={() => goAndOpen("/demand", "demand", d.id)} className="mb-1.5 flex w-full items-center gap-2.5 rounded-lg border border-line px-3 py-2 text-left text-[13px] hover:bg-col">
                  <span className="min-w-0 flex-1">
                    <b className="font-semibold">{d.topic}</b>
                    <br />
                    <span className="text-[11.5px] text-mute">{d.cat} · {d.mode} · {d.wait} waiting</span>
                  </span>
                  <Spark values={d.spark} color={d.trend > 20 ? "var(--color-success)" : "var(--color-brand)"} />
                  <Pill tone={d.trend > 0 ? "success" : "neutral"}>{d.trend > 0 ? "+" : ""}{d.trend}%</Pill>
                </button>
              ))
            ) : (
              <div className="py-8 text-center text-[12.5px] text-mute">No demand signals yet.</div>
            )}
          </Panel>

          <Panel className="flex flex-col">
            <PanelTitle title="Courses" sub="Enrollment and progress at a glance" />
            <div className="flex-1">
              {data.courses.length ? (
                data.courses.map((c) => {
                  const state = c.status === "Live" ? "Started" : "Starting";
                  return (
                    <div key={c.id} className="my-2 grid gap-1.5 text-[12.5px]">
                      <div className="flex items-center gap-2">
                        <b className="min-w-0 flex-1 truncate font-semibold" title={c.title}>{c.title}</b>
                        <Lozenge tone={c.status === "Live" ? "success" : "neutral"}>{c.status}</Lozenge>
                      </div>
                      <div className="flex items-center gap-2.5">
                        <span className="w-[112px] flex-none text-mute">{state} · {c.enrolled}/{c.seats}</span>
                        <Track value={c.prog} tone={c.prog >= 60 ? "success" : "brand"} className="flex-1" />
                        <em className="w-[34px] text-right font-mono text-[11px] font-medium not-italic text-mute">{c.prog}%</em>
                      </div>
                    </div>
                  );
                })
              ) : (
                <div className="py-8 text-center text-[12.5px] text-mute">No courses yet. Create one to see it here.</div>
              )}
            </div>
            <div className="mt-auto border-t border-line pt-2.5 text-[11.5px] text-mute">
              <b className="font-medium text-ink">{avgProg}%</b> average progress across {lives.length} live course{lives.length === 1 ? "" : "s"}
            </div>
          </Panel>
        </div>
      </div>
    </>
  );
}
