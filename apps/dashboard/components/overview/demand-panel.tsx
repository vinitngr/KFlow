"use client";

import { useState } from "react";
import Link from "next/link";
import { Spark } from "@/components/charts";
import { Panel, PanelTitle, Pill } from "@/components/ui/primitives";
import type { Demand, DemandDay } from "@/lib/types";
import { inr } from "@/lib/utils";

const W = 640;
const H = 220;
const L = 28;
const R = 8;
const T = 10;
const B = 28;

function dayLabel(iso: string): string {
  const date = new Date(`${iso}T00:00:00`);
  return date.toLocaleDateString("en-GB", { day: "numeric", month: "short" });
}

function fmt(value: number): number {
  return Number(value.toFixed(2));
}

/** Smooth cubic path between points without overshooting their values. */
function smoothPath(points: [number, number][]): string {
  if (!points.length) return "";
  let d = `M ${points[0][0]} ${points[0][1]}`;
  for (let i = 1; i < points.length; i++) {
    const [x0, y0] = points[i - 1];
    const [x1, y1] = points[i];
    const mx = fmt((x0 + x1) / 2);
    d += ` C ${mx} ${y0}, ${mx} ${y1}, ${x1} ${y1}`;
  }
  return d;
}

export function DemandPanel({
  days,
  signals,
  asks,
  waiting,
  potential,
  onOpen,
}: {
  days: DemandDay[];
  signals: Demand[];
  asks: number;
  waiting: number;
  potential: number;
  onOpen: (id: string) => void;
}) {
  const [hovered, setHovered] = useState<number | null>(null);
  const top = [...signals].sort((a, b) => b.asks - a.asks).slice(0, 3);
  const hasActivity = days.some((day) => day.asks > 0 || day.waitlist > 0);
  const maxRaw = Math.max(...days.map((day) => Math.max(day.asks, day.waitlist)), 4);
  const max = Math.ceil(maxRaw / 4) * 4;
  const ih = H - T - B;
  const left = L + 12;
  const right = W - R - 12;
  const plotW = right - left;
  const x = (index: number) => (days.length > 1 ? left + (index / (days.length - 1)) * plotW : left + plotW / 2);
  const y = (value: number) => T + ih - (value / max) * ih;
  const baseY = T + ih;
  const askPts: [number, number][] = days.map((day, index) => [fmt(x(index)), fmt(y(day.asks))]);
  const waitPts: [number, number][] = days.map((day, index) => [fmt(x(index)), fmt(y(day.waitlist))]);
  const askLine = smoothPath(askPts);
  const waitLine = smoothPath(waitPts);
  const askArea =
    askPts.length > 0
      ? `${askLine} L ${askPts[askPts.length - 1][0]} ${baseY} L ${askPts[0][0]} ${baseY} Z`
      : "";
  const bandW = days.length > 1 ? plotW / (days.length - 1) : plotW;
  const active = hovered !== null && hovered < days.length ? days[hovered] : null;
  const activeX = hovered !== null ? x(hovered) : 0;
  const tipLeft = active ? Math.min(88, Math.max(12, (activeX / W) * 100)) : 50;
  const tipTop = active
    ? Math.min(82, Math.max(36, (Math.min(y(active.asks), y(active.waitlist)) / H) * 100))
    : 50;

  return (
    <Panel className="flex h-full w-full flex-col">
      <div className="flex items-start justify-between gap-3">
        <PanelTitle title="Demand" sub="Unmet asks captured from conversations over the last 14 days" />
        <Link href="/demand" className="text-[11.5px] font-medium text-brand hover:underline">
          Open demand
        </Link>
      </div>

      <div className="grid gap-6 lg:grid-cols-[1.35fr_1fr]">
        <div className="flex min-w-0 flex-col">
          <div className="flex flex-wrap gap-x-7 gap-y-2">
            <div>
              <b className="block text-[22px] leading-none font-bold tracking-[-0.03em]">{inr(potential)}</b>
              <span className="mt-1 block text-[11px] text-mute">potential</span>
            </div>
            <div>
              <b className="block text-[22px] leading-none font-bold tracking-[-0.03em]">{asks}</b>
              <span className="mt-1 block text-[11px] text-mute">asks</span>
            </div>
            <div>
              <b className="block text-[22px] leading-none font-bold tracking-[-0.03em]">{waiting}</b>
              <span className="mt-1 block text-[11px] text-mute">waiting</span>
            </div>
          </div>

          <div className="mt-2.5 flex items-center gap-4 text-[11px] text-mute">
            <span className="inline-flex items-center gap-1.5">
              <i className="h-0.5 w-3.5 rounded-full bg-brand" /> Asks
            </span>
            <span className="inline-flex items-center gap-1.5">
              <i className="h-2 w-2 rounded-full border-[1.5px] border-amber bg-card" /> Waitlist
            </span>
          </div>

          {days.length && hasActivity ? (
            <div className="relative mt-1" onMouseLeave={() => setHovered(null)}>
              <svg
                viewBox={`0 0 ${W} ${H}`}
                className="block h-auto w-full"
                role="img"
                aria-label="Demand asks and waitlist over the last 14 days"
              >
                <defs>
                  <linearGradient id="kflow-demand-area" x1="0" y1="0" x2="0" y2="1">
                    <stop offset="0" stopColor="var(--color-brand)" stopOpacity="0.28" />
                    <stop offset="1" stopColor="var(--color-brand)" stopOpacity="0.02" />
                  </linearGradient>
                </defs>

                {Array.from({ length: 5 }, (_, i) => {
                  const value = (max / 4) * i;
                  const yy = y(value);
                  return (
                    <g key={i}>
                      <line
                        x1={L}
                        x2={W - R}
                        y1={yy}
                        y2={yy}
                        stroke="var(--color-line)"
                        strokeDasharray={i ? "3 4" : undefined}
                        strokeOpacity={i ? 0.8 : 1}
                      />
                      <text x={L - 8} y={yy + 3} textAnchor="end" fontSize="10" fill="var(--color-mute)">
                        {value}
                      </text>
                    </g>
                  );
                })}

                {hovered !== null ? (
                  <rect
                    x={x(hovered) - bandW / 2}
                    y={T}
                    width={bandW}
                    height={ih}
                    rx="4"
                    fill="var(--color-col)"
                    pointerEvents="none"
                  />
                ) : null}

                <path d={askArea} fill="url(#kflow-demand-area)" pointerEvents="none" />
                <path
                  d={askLine}
                  fill="none"
                  stroke="var(--color-brand)"
                  strokeWidth="2.5"
                  strokeLinejoin="round"
                  strokeLinecap="round"
                  pointerEvents="none"
                />

                {days.length > 1 ? (
                  <path
                    d={waitLine}
                    fill="none"
                    stroke="var(--color-amber)"
                    strokeWidth="2"
                    strokeLinejoin="round"
                    strokeLinecap="round"
                    pointerEvents="none"
                  />
                ) : null}
                {waitPts.map(([cx, cy], index) => (
                  <circle
                    key={days[index].date}
                    cx={cx}
                    cy={cy}
                    r={hovered === index ? 4.5 : 3.2}
                    fill={hovered === index ? "var(--color-amber)" : "var(--color-card)"}
                    stroke={hovered === index ? "var(--color-card)" : "var(--color-amber)"}
                    strokeWidth="2"
                    pointerEvents="none"
                  />
                ))}

                {active ? (
                  <g pointerEvents="none">
                    <line
                      x1={activeX}
                      x2={activeX}
                      y1={T}
                      y2={baseY}
                      stroke="var(--color-line-2)"
                      strokeDasharray="3 3"
                    />
                    <circle
                      cx={activeX}
                      cy={y(active.asks)}
                      r="4.5"
                      fill="var(--color-brand)"
                      stroke="var(--color-card)"
                      strokeWidth="2"
                    />
                  </g>
                ) : null}

                {days.map((day, index) =>
                  index % 2 === 0 ? (
                    <text
                      key={day.date}
                      x={x(index)}
                      y={H - 8}
                      textAnchor="middle"
                      fontSize="10"
                      fill="var(--color-mute)"
                      pointerEvents="none"
                    >
                      {dayLabel(day.date)}
                    </text>
                  ) : null,
                )}

                {days.map((day, index) => (
                  <rect
                    key={day.date}
                    x={x(index) - bandW / 2}
                    y={T}
                    width={bandW}
                    height={ih}
                    fill="transparent"
                    onMouseEnter={() => setHovered(index)}
                  />
                ))}
              </svg>

              {active ? (
                <div
                  className="pointer-events-none absolute z-10 w-[132px] -translate-x-1/2 -translate-y-full rounded-lg border border-line bg-card px-2.5 py-2 text-[11px] shadow-card-hover"
                  style={{ left: `${tipLeft}%`, top: `${tipTop}%` }}
                >
                  <div className="mb-1 font-semibold">{dayLabel(active.date)}</div>
                  <div className="flex items-center gap-1.5">
                    <i className="h-2 w-2 rounded-full bg-brand" />
                    <span className="text-mute">Asks</span>
                    <b className="ml-auto font-mono tabular-nums">{active.asks}</b>
                  </div>
                  <div className="mt-0.5 flex items-center gap-1.5">
                    <i className="h-2 w-2 rounded-full bg-amber" />
                    <span className="text-mute">Waiting</span>
                    <b className="ml-auto font-mono tabular-nums">{active.waitlist}</b>
                  </div>
                </div>
              ) : null}
            </div>
          ) : (
            <div className="mt-2 grid min-h-[180px] flex-1 place-items-center rounded-lg bg-col text-[12px] text-mute">
              No demand recorded in the last 14 days.
            </div>
          )}
        </div>

        <div className="flex min-w-0 flex-col">
          <div className="text-[10.5px] font-semibold tracking-[0.07em] text-mute uppercase">
            Top demand · topics you do not offer yet
          </div>

          {top.length ? (
            <div className="mt-2 flex flex-1 flex-col">
              {top.map((signal) => (
                <button
                  key={signal.id}
                  type="button"
                  onClick={() => onOpen(signal.id)}
                  className="group flex min-h-[54px] flex-1 items-center gap-3 border-t border-line py-2.5 text-left first:border-t-0 first:pt-0 last:pb-0"
                >
                  <span className="min-w-0 flex-1">
                    <b className="block truncate text-[12.5px] font-semibold transition-colors group-hover:text-brand" title={signal.topic}>
                      {signal.topic}
                    </b>
                    <span className="mt-0.5 flex flex-wrap items-center gap-x-1.5 text-[11px] text-mute">
                      <span>
                        {signal.asks} asks · {signal.wait} waiting
                      </span>
                      <span className="rounded-full bg-col px-1.5 py-px text-[10px]">{signal.cat}</span>
                    </span>
                  </span>
                  {signal.spark.length > 1 ? (
                    <Spark
                      values={signal.spark}
                      color={signal.trend > 20 ? "var(--color-success)" : "var(--color-brand)"}
                    />
                  ) : null}
                  <Pill tone={signal.trend > 0 ? "success" : "neutral"} className="font-mono tabular-nums">
                    {signal.trend > 0 ? "+" : signal.trend < 0 ? "−" : ""}
                    {Math.abs(signal.trend)}%
                  </Pill>
                </button>
              ))}
            </div>
          ) : (
            <div className="mt-2 grid flex-1 place-items-center rounded-lg bg-col py-8 text-center text-[12px] text-mute">
              No unmet demand captured yet.
            </div>
          )}
        </div>
      </div>
    </Panel>
  );
}
