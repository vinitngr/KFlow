"use client";

import type { ActivityPoint } from "@/lib/course-analytics";
import { panelSelectClass } from "@/components/course/course-ui";
import { Select } from "@/components/ui/select";

const BAR_HEIGHT = 92;

export function CourseActivityChart({
  points,
  mode,
  onModeChange,
  title,
  sub,
  averages,
}: {
  points: ActivityPoint[];
  mode: "daily" | "weekly";
  onModeChange: (mode: "daily" | "weekly") => void;
  title: string;
  sub?: string;
  averages?: { avg: number; peak: number; offDays: number };
}) {
  const max = Math.max(1, ...points.map((p) => p.value));

  return (
    <div className="rounded-xl border border-line bg-card px-[18px] py-4">
      <div className="flex flex-wrap items-start gap-3">
        <div className="min-w-0">
          <h3 className="text-[13.5px] font-semibold tracking-[-0.01em]">{title}</h3>
          {sub ? <div className="mt-px text-xs text-mute">{sub}</div> : null}
        </div>
        <div className="ml-auto flex items-center gap-2">
          {averages ? (
            <span className="hidden font-mono text-[11px] text-mute sm:inline">
              avg {averages.avg} · peak {averages.peak} · {averages.offDays} off
            </span>
          ) : null}
          <Select
            className={`${panelSelectClass} h-8 w-auto min-w-[140px]`}
            value={mode}
            onChange={(value) => onModeChange(value as "daily" | "weekly")}
            aria-label="Activity chart mode"
            options={[
              { value: "daily", label: "Last 14 days" },
              { value: "weekly", label: "This week" },
            ]}
          />
        </div>
      </div>

      <div className="mt-4 flex items-end gap-1.5 overflow-x-auto pb-1">
        {points.map((point) => {
          const off = point.state === "off" || point.state === "holiday";
          const future = point.state === "future";
          const height = off ? BAR_HEIGHT : Math.max(future ? 2 : 4, Math.round((point.value / max) * BAR_HEIGHT));
          return (
            <div
              key={point.date}
              className="flex min-w-[34px] flex-1 flex-col items-center gap-1"
              title={`${point.label}: ${off ? (point.reason ?? "Off") : future ? "Upcoming session" : `${point.value} learners active`}`}
            >
              <span className={`text-[10.5px] font-mono ${off ? "text-mute/60" : future ? "text-mute" : "text-ink-2"}`}>
                {off ? "—" : future ? "·" : point.value}
              </span>
              <div
                className="flex w-full max-w-[34px] items-end justify-center rounded-t-md"
                style={{ height: BAR_HEIGHT }}
              >
                {off ? (
                  <div
                    className="w-full rounded-md border border-dashed border-line-2 bg-col"
                    style={{
                      height: BAR_HEIGHT,
                      backgroundImage:
                        "repeating-linear-gradient(135deg, transparent, transparent 4px, color-mix(in srgb, var(--color-line-2) 45%, transparent) 4px, color-mix(in srgb, var(--color-line-2) 45%, transparent) 5px)",
                    }}
                  />
                ) : (
                  <div
                    className={`w-full rounded-t-md ${
                      future ? "border border-dashed border-line-2 bg-transparent" : "bg-brand"
                    }`}
                    style={{ height: mode === "daily" ? height : Math.max(4, Math.round((point.value / max) * BAR_HEIGHT)) }}
                  />
                )}
              </div>
              <span className={`w-full truncate text-center text-[10px] leading-tight ${off ? "text-mute/60" : "text-mute"}`}>
                {mode === "weekly" ? point.label.split(" ")[0] : point.label.split(" ")[1]}
              </span>
              {mode === "weekly" && point.state === "holiday" ? (
                <span className="w-full truncate text-center text-[9.5px] text-mute/60" title={point.reason}>
                  {point.reason}
                </span>
              ) : null}
            </div>
          );
        })}
      </div>

      <div className="mt-2 flex flex-wrap items-center gap-x-4 gap-y-1 text-[11px] text-mute">
        <span className="inline-flex items-center gap-1.5"><i className="h-2.5 w-2.5 rounded-sm bg-brand" /> Learners active</span>
        <span className="inline-flex items-center gap-1.5"><i className="h-2.5 w-2.5 rounded-sm border border-dashed border-line-2 bg-col" /> Weekly off (greyed)</span>
        <span className="inline-flex items-center gap-1.5"><i className="h-2.5 w-2.5 rounded-sm border border-dashed border-line-2 bg-warn-bg" /> Holiday / leave day (greyed)</span>
      </div>
    </div>
  );
}
