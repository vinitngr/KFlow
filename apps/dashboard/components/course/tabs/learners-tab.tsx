"use client";

import { useState } from "react";
import { useKFlow } from "@/hooks/use-kflow";
import type { CourseDetailModel } from "@/hooks/use-course-detail";
import { AdminPanel, EmptyState, panelSelectSmClass } from "@/components/course/course-ui";
import { Button, Chip, Pill, SearchInput, Track } from "@/components/ui/primitives";
import { formatShortDateWithWeekday } from "@/lib/course-analytics";
import { formatDateShort } from "@/lib/course-schedule";

const STATUS_TONE = {
  active: "success",
  stalled: "warn",
  completed: "brand",
  dropped: "danger",
} as const;

const ATTENDANCE_CELL = {
  present: "bg-success-bg text-success border border-success/25",
  absent: "bg-danger-bg text-danger border border-danger/25",
  excused: "bg-warn-bg text-warn border border-warn/25",
  unmarked: "bg-col text-mute border border-dashed border-line",
} as const;

const ATTENDANCE_LABEL = {
  present: "Attended",
  absent: "Absent",
  excused: "Excused",
  unmarked: "Unmarked",
} as const;

export function LearnersTab({ detail }: { detail: CourseDetailModel }) {
  const { courseActions } = useKFlow();
  const { course, learners, learnerStats, batchFilter, today } = detail;
  const [query, setQuery] = useState("");
  const [statusFilter, setStatusFilter] = useState("all");
  const [syncBatchId, setSyncBatchId] = useState(
    batchFilter !== "all" ? batchFilter : (course?.batches[0]?.id ?? ""),
  );

  if (!course) return null;

  const activeSyncBatchId =
    batchFilter !== "all" ? batchFilter : (syncBatchId || course.batches[0]?.id || "");

  const filtered = learners.filter((l) => {
    if (statusFilter !== "all" && l.status !== statusFilter) return false;
    if (!query.trim()) return true;
    const q = query.toLowerCase();
    return l.name.toLowerCase().includes(q) || l.email.toLowerCase().includes(q) || l.phone.includes(q);
  });

  const stalledCount = learners.filter((l) => l.status === "stalled").length;

  return (
    <div className="space-y-4">
      <AdminPanel
        title="Learners & daily attendance"
        sub="Click any session cell to mark Present, Absent, or Excused. Sync Meet attendance is simulated for now."
        aside={
          <div className="flex flex-wrap items-center gap-2">
            {course.batches.length > 0 ? (
              <div className="flex items-center gap-1.5">
                {batchFilter === "all" && course.batches.length > 1 ? (
                  <select
                    aria-label="Batch to sync"
                    value={activeSyncBatchId}
                    onChange={(e) => setSyncBatchId(e.target.value)}
                    className={panelSelectSmClass}
                  >
                    {course.batches.map((b) => (
                      <option key={b.id} value={b.id}>{b.name}</option>
                    ))}
                  </select>
                ) : null}
                <Button
                  size="sm"
                  variant="pri"
                  onClick={() => activeSyncBatchId && courseActions.syncMeetAttendance(course.id, activeSyncBatchId)}
                >
                  Sync Meet attendance (mock)
                </Button>
              </div>
            ) : null}
            {stalledCount > 0 ? (
              <Button size="sm" onClick={() => courseActions.nudge(course.id)}>
                Nudge {stalledCount} stalled
              </Button>
            ) : null}
          </div>
        }
      >
        <div className="mb-4 flex flex-wrap items-center gap-2.5">
          <div className="flex flex-wrap gap-1.5">
            {["all", "active", "stalled", "completed", "dropped"].map((s) => (
              <Chip key={s} active={statusFilter === s} onClick={() => setStatusFilter(s)}>
                {s === "all" ? `All (${learners.length})` : s[0].toUpperCase() + s.slice(1)}
              </Chip>
            ))}
          </div>
          <span className="flex-1" />
          <SearchInput
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            placeholder="Search name, email or phone"
            className="w-64"
          />
        </div>

        <div className="mb-3 flex flex-wrap items-center gap-3 text-[11px] text-mute">
          <span>Legend:</span>
          <span className="inline-flex items-center gap-1"><span className="inline-block h-2.5 w-2.5 rounded-sm border border-success/30 bg-success-bg" /> Attended</span>
          <span className="inline-flex items-center gap-1"><span className="inline-block h-2.5 w-2.5 rounded-sm border border-danger/30 bg-danger-bg" /> Absent</span>
          <span className="inline-flex items-center gap-1"><span className="inline-block h-2.5 w-2.5 rounded-sm border border-warn/30 bg-warn-bg" /> Excused</span>
          <span className="inline-flex items-center gap-1"><span className="inline-block h-2.5 w-2.5 rounded-sm border border-dashed border-line bg-col" /> Unmarked</span>
        </div>

        {filtered.length === 0 ? (
          <EmptyState>No learners match the current batch or search filter.</EmptyState>
        ) : (
          <div className="overflow-x-auto rounded-lg border border-line">
            <table className="w-full border-collapse text-left">
              <thead>
                <tr>
                  {["Learner", "Batch", `Today (${formatDateShort(today)})`, "Progress", "Attendance", "Recent sessions", "Last active", "Status"].map((h) => (
                    <th key={h} className="bg-col px-3 py-2 text-[11px] font-semibold tracking-[0.05em] text-mute uppercase">
                      {h}
                    </th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {filtered.map((learner) => {
                  const stat = learnerStats[learner.id];
                  const rows = detail.attendanceForLearner(learner, 10);
                  return (
                    <tr key={learner.id} className="border-t border-line hover:bg-col/40">
                      <td className="px-3 py-2.5 align-top">
                        <div className="text-[12.5px] font-semibold text-ink">{learner.name}</div>
                        <div className="text-[11px] text-mute">{learner.phone} · {learner.email}</div>
                        <div className="mt-0.5 text-[10.5px] text-mute">
                          Module {learner.currentModule} · {learner.source}
                        </div>
                      </td>
                      <td className="px-3 py-2.5 align-top">
                        <select
                          aria-label={`Batch for ${learner.name}`}
                          value={learner.batchId ?? ""}
                          onChange={(e) =>
                            courseActions.assignLearnerToBatch(course.id, learner.id, e.target.value || null)
                          }
                          className={panelSelectSmClass}
                        >
                          <option value="">Unassigned</option>
                          {course.batches.map((b) => (
                            <option key={b.id} value={b.id}>{b.name}</option>
                          ))}
                        </select>
                      </td>
                      <td className="px-3 py-2.5 align-top">
                        <div className="flex items-center gap-1">
                          {(["present", "absent", "excused"] as const).map((mark) => {
                            const active = learner.attendance[today] === mark;
                            const label = mark === "present" ? "Present" : mark === "absent" ? "Absent" : "Excused";
                            const cls = active
                              ? ATTENDANCE_CELL[mark]
                              : "border border-line bg-card text-mute hover:text-ink";
                            return (
                              <button
                                key={mark}
                                type="button"
                                onClick={() => courseActions.setLearnerAttendance(course.id, learner.id, today, mark)}
                                title={`Mark ${label} for today (${today})`}
                                className={`h-7 cursor-pointer rounded px-2 text-[11px] font-medium transition-colors ${cls}`}
                              >
                                {mark === "present" ? "P" : mark === "absent" ? "A" : "E"}
                              </button>
                            );
                          })}
                        </div>
                      </td>
                      <td className="px-3 py-2.5 align-top">
                        <div className="flex items-center gap-2">
                          <Track value={learner.progress} tone={learner.progress >= 60 ? "success" : "brand"} className="w-20" />
                          <span className="font-mono text-[11px] text-mute tabular-nums">{learner.progress}%</span>
                        </div>
                      </td>
                      <td className="px-3 py-2.5 align-top text-[12px] tabular-nums">
                        {stat && stat.total > 0 ? (
                          <div>
                            <span className="font-semibold text-ink">{stat.rate}%</span>
                            <span className="block text-[11px] text-mute">{stat.present}/{stat.total} sessions</span>
                          </div>
                        ) : (
                          <span className="text-mute">—</span>
                        )}
                      </td>
                      <td className="px-3 py-2.5 align-top">
                        <div className="flex items-center gap-1">
                          {rows.map((cell) => (
                            <button
                              key={cell.date}
                              type="button"
                              onClick={() => courseActions.toggleLearnerAttendance(course.id, learner.id, cell.date)}
                              title={`${formatShortDateWithWeekday(cell.date)}: ${ATTENDANCE_LABEL[cell.mark]} (click to change)`}
                              className={`flex h-6 w-6 cursor-pointer items-center justify-center rounded text-[10px] font-semibold transition-opacity hover:opacity-80 ${ATTENDANCE_CELL[cell.mark]}`}
                            >
                              {cell.mark === "present"
                                ? "P"
                                : cell.mark === "absent"
                                  ? "A"
                                  : cell.mark === "excused"
                                    ? "E"
                                    : "·"}
                            </button>
                          ))}
                        </div>
                      </td>
                      <td className="px-3 py-2.5 align-top text-[12px] text-mute tabular-nums">
                        {formatDateShort(learner.lastActiveAt)}
                      </td>
                      <td className="px-3 py-2.5 align-top">
                        <Pill tone={STATUS_TONE[learner.status]}>{learner.status}</Pill>
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        )}
      </AdminPanel>
    </div>
  );
}
