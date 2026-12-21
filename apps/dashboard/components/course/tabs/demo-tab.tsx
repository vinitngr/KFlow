"use client";

import { ContactDetail } from "@/components/ui/contact-detail";
import { useState } from "react";
import { useKFlow } from "@/hooks/use-kflow";
import { useConfirm } from "@/hooks/use-confirm";
import type { CourseDetailModel } from "@/hooks/use-course-detail";
import type { DemoJoiner } from "@/lib/types";
import { AdminLabel, AdminPanel, EmptyState, panelInputClass, panelSelectSmClass } from "@/components/course/course-ui";
import { Button, Lozenge, Pill, Toggle } from "@/components/ui/primitives";
import { formatDateTime } from "@/lib/course-schedule";

const DEMO_STATUS_TONE = {
  pending: "warn",
  approved: "success",
  waitlisted: "brand",
  rejected: "danger",
} as const;

export function DemoTab({ detail }: { detail: CourseDetailModel }) {
  const { courseActions } = useKFlow();
  const { confirm, dialog } = useConfirm();
  const { course, batchFilter } = detail;
  const [approveBatch, setApproveBatch] = useState<Record<string, string>>({});

  if (!course) return null;

  async function handleApprove(joiner: DemoJoiner, chosenBatch: string) {
    if (!course) return;
    const ok = await confirm({
      title: `Approve ${joiner.name} for ${course.title}?`,
      message: "They are admitted to the demo and enrolled in the course if they aren't already.",
      confirmLabel: "Approve joiner",
    });
    if (!ok) return;
    await courseActions.approveDemoJoiner(course.id, joiner.id, chosenBatch || null);
  }

  async function handleReject(joiner: DemoJoiner) {
    if (!course) return;
    const ok = await confirm({
      title: `Reject ${joiner.name}?`,
      message: "Their demo request is marked rejected. This can't be undone from here.",
      confirmLabel: "Reject joiner",
      danger: true,
    });
    if (!ok) return;
    await courseActions.rejectDemoJoiner(course.id, joiner.id);
  }

  const { demo, demoJoiners } = course;
  const visibleJoiners =
    batchFilter === "all"
      ? demoJoiners
      : demoJoiners.filter((j) => !j.preferredBatchId || j.preferredBatchId === batchFilter);

  return (
    <div className="space-y-4">
      <AdminPanel
        title="Demo class policy & Meet link"
        sub="Controls how many free demo sessions one learner can join before requiring admin approval (mock)."
        aside={
          <div className="flex items-center gap-2 text-[12px]">
            <span className="text-mute">Demo open</span>
            <Toggle
              aria-label="Toggle demo class"
              on={demo.enabled}
              onClick={() => courseActions.updateDemoSettings(course.id, { enabled: !demo.enabled })}
            />
          </div>
        }
      >
        <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
          <label className="block">
            <AdminLabel hint="max free demos">Limit per learner</AdminLabel>
            <input
              type="number"
              min={1}
              max={5}
              value={demo.maxPerLearner}
              onChange={(e) =>
                courseActions.updateDemoSettings(course.id, { maxPerLearner: Math.max(1, Number(e.target.value) || 1) })
              }
              className={`${panelInputClass} w-full`}
            />
          </label>
          <label className="block">
            <AdminLabel>Demo seat capacity</AdminLabel>
            <input
              type="number"
              min={1}
              value={demo.capacity}
              onChange={(e) =>
                courseActions.updateDemoSettings(course.id, { capacity: Math.max(1, Number(e.target.value) || 1) })
              }
              className={`${panelInputClass} w-full`}
            />
          </label>
          <label className="block">
            <AdminLabel>Next demo session</AdminLabel>
            <input
              type="datetime-local"
              value={demo.nextSession.slice(0, 16)}
              onChange={(e) => courseActions.updateDemoSettings(course.id, { nextSession: e.target.value })}
              className={`${panelInputClass} w-full`}
            />
          </label>
          <label className="block">
            <AdminLabel hint="optional">Demo Meet URL</AdminLabel>
            <input
              value={demo.meetUrl}
              placeholder="Leave blank to use batch Meet link"
              onChange={(e) => courseActions.updateDemoSettings(course.id, { meetUrl: e.target.value })}
              className={`${panelInputClass} w-full`}
            />
          </label>
        </div>
        <div className="mt-3 text-[12px] text-mute">
          Scheduled for <b className="text-ink">{formatDateTime(demo.nextSession)}</b> · {demo.assigned}/{demo.capacity} seats assigned by AI
        </div>
      </AdminPanel>

      <AdminPanel
        title={`Demo joiner register (${visibleJoiners.length})`}
        sub="Check prior demo attendance before letting a joiner into the Google Meet or approving them into a batch."
      >
        {visibleJoiners.length === 0 ? (
          <EmptyState>No demo class requests match the selected batch.</EmptyState>
        ) : (
          <div className="space-y-2.5">
            {visibleJoiners.map((joiner) => {
              const attendedCount = joiner.history.filter((h) => h.attended).length;
              const atLimit = attendedCount >= demo.maxPerLearner;
              const chosenBatch = approveBatch[joiner.id] ?? joiner.preferredBatchId ?? course.batches[0]?.id ?? "";

              return (
                <div
                  key={joiner.id}
                  className="flex flex-wrap items-start gap-3 rounded-lg border border-line bg-col/40 px-3.5 py-3"
                >
                  <div className="min-w-0 flex-1">
                    <div className="flex flex-wrap items-center gap-2">
                      <span className="text-[13px] font-semibold text-ink">{joiner.name}</span>
                      <Pill tone={DEMO_STATUS_TONE[joiner.status]}>{joiner.status}</Pill>
                      {joiner.assignedSeat ? (
                        <Lozenge tone="brand">Seat {joiner.assignedSeat}</Lozenge>
                      ) : (
                        <Lozenge tone="neutral">No AI seat</Lozenge>
                      )}
                      <Pill tone={atLimit ? "danger" : "neutral"}>
                        {attendedCount}/{demo.maxPerLearner} demos used
                      </Pill>
                    </div>
                    <div className="mt-1 text-[11.5px] text-mute">
                      <ContactDetail value={joiner.phone} kind="phone" /> · <ContactDetail value={joiner.email} kind="email" /> · {joiner.source} · Requested {formatDateTime(joiner.requestedAt)}
                    </div>
                    <p className="mt-1.5 text-[12px] text-ink-2">{joiner.note}</p>
                    {atLimit ? (
                      <div className="mt-1.5 text-[11.5px] font-medium text-danger">
                        Reached the {demo.maxPerLearner}-demo cap — review before admitting again.
                      </div>
                    ) : null}
                  </div>

                  <div className="flex flex-wrap items-center gap-1.5">
                    {course.batches.length > 0 ? (
                      <select
                        aria-label={`Target batch for ${joiner.name}`}
                        value={chosenBatch}
                        onChange={(e) => setApproveBatch((prev) => ({ ...prev, [joiner.id]: e.target.value }))}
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
                      onClick={() => void handleApprove(joiner, chosenBatch)}
                    >
                      Approve
                    </Button>
                    <Button
                      size="sm"
                      onClick={() => courseActions.markDemoAttended(course.id, joiner.id)}
                    >
                      Mark attended
                    </Button>
                    <Button
                      size="sm"
                      onClick={() => courseActions.waitlistDemoJoiner(course.id, joiner.id)}
                    >
                      Waitlist
                    </Button>
                    <Button
                      size="sm"
                      variant="ghost"
                      onClick={() => void handleReject(joiner)}
                    >
                      Reject
                    </Button>
                  </div>
                </div>
              );
            })}
          </div>
        )}
      </AdminPanel>
      {dialog}
    </div>
  );
}
