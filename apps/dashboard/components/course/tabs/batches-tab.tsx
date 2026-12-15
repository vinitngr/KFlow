"use client";

import { useState } from "react";
import { useKFlow } from "@/hooks/use-kflow";
import type { CourseDetailModel } from "@/hooks/use-course-detail";
import { AdminLabel, AdminPanel, EmptyState, panelInputClass } from "@/components/course/course-ui";
import { Button, Pill } from "@/components/ui/primitives";
import { ALL_WEEKDAYS, countSessions, formatDateShort, scheduleLabel, todayISO } from "@/lib/course-schedule";
import type { CourseBatch, Weekday } from "@/lib/types";

const BATCH_STATUSES: CourseBatch["status"][] = ["enrolling", "active", "paused", "completed"];

function BatchCard({ courseId, batch, enrolledCount }: { courseId: string; batch: CourseBatch; enrolledCount: number }) {
  const { courseActions } = useKFlow();
  const [holidayDate, setHolidayDate] = useState("");
  const [holidayLabel, setHolidayLabel] = useState("");

  function toggleWeekday(day: Weekday) {
    const exists = batch.schedule.days.includes(day);
    const next = exists
      ? batch.schedule.days.filter((d) => d !== day)
      : [...batch.schedule.days, day].sort((a, b) => a - b);
    if (next.length === 0) return;
    courseActions.updateBatchSchedule(courseId, batch.id, { days: next });
  }

  return (
    <AdminPanel
      title={
        <span className="flex flex-wrap items-center gap-2">
          <span>{batch.name}</span>
          <span className="font-mono text-[11px] font-normal text-mute">{batch.id}</span>
          <Pill tone={batch.status === "active" ? "success" : batch.status === "enrolling" ? "brand" : "neutral"}>
            {batch.status}
          </Pill>
        </span>
      }
      sub={`${scheduleLabel(batch.schedule)} · ${countSessions(batch.schedule)} scheduled sessions · ${enrolledCount}/${batch.capacity} seats`}
    >
      <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
        <label className="block">
          <AdminLabel>Batch name</AdminLabel>
          <input
            value={batch.name}
            onChange={(e) => courseActions.updateBatchDetails(courseId, batch.id, { name: e.target.value })}
            className={`${panelInputClass} w-full`}
          />
        </label>
        <label className="block">
          <AdminLabel>Mentor</AdminLabel>
          <input
            value={batch.mentor}
            onChange={(e) => courseActions.updateBatchDetails(courseId, batch.id, { mentor: e.target.value })}
            className={`${panelInputClass} w-full`}
          />
        </label>
        <label className="block">
          <AdminLabel>Seat capacity</AdminLabel>
          <input
            type="number"
            min={1}
            value={batch.capacity}
            onChange={(e) => courseActions.updateBatchDetails(courseId, batch.id, { capacity: Number(e.target.value) || 1 })}
            className={`${panelInputClass} w-full`}
          />
        </label>
        <label className="block">
          <AdminLabel>Status</AdminLabel>
          <select
            value={batch.status}
            onChange={(e) => courseActions.updateBatchDetails(courseId, batch.id, { status: e.target.value as CourseBatch["status"] })}
            className={`${panelInputClass} w-full`}
          >
            {BATCH_STATUSES.map((s) => (
              <option key={s} value={s}>{s}</option>
            ))}
          </select>
        </label>
      </div>

      <div className="mt-4 grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
        <label className="block">
          <AdminLabel>Start date</AdminLabel>
          <input
            type="date"
            value={batch.schedule.startDate}
            onChange={(e) => courseActions.updateBatchSchedule(courseId, batch.id, { startDate: e.target.value })}
            className={`${panelInputClass} w-full`}
          />
        </label>
        <label className="block">
          <AdminLabel>End date</AdminLabel>
          <input
            type="date"
            value={batch.schedule.endDate}
            onChange={(e) => courseActions.updateBatchSchedule(courseId, batch.id, { endDate: e.target.value })}
            className={`${panelInputClass} w-full`}
          />
        </label>
        <label className="block">
          <AdminLabel>Start time</AdminLabel>
          <input
            type="time"
            value={batch.schedule.startTime}
            onChange={(e) => courseActions.updateBatchSchedule(courseId, batch.id, { startTime: e.target.value })}
            className={`${panelInputClass} w-full`}
          />
        </label>
        <label className="block">
          <AdminLabel>Duration (mins)</AdminLabel>
          <input
            type="number"
            min={15}
            step={15}
            value={batch.schedule.durationMinutes}
            onChange={(e) => courseActions.updateBatchSchedule(courseId, batch.id, { durationMinutes: Number(e.target.value) || 60 })}
            className={`${panelInputClass} w-full`}
          />
        </label>
      </div>

      <div className="mt-4 grid gap-3 lg:grid-cols-2">
        <div>
          <AdminLabel hint="unselected days are greyed out as weekly off">Running days</AdminLabel>
          <div className="flex flex-wrap gap-1.5">
            {ALL_WEEKDAYS.map((day) => {
              const active = batch.schedule.days.includes(day.id);
              return (
                <button
                  key={day.id}
                  type="button"
                  onClick={() => toggleWeekday(day.id)}
                  className={`rounded-md border px-2.5 py-1 text-[11.5px] font-medium transition-colors ${
                    active
                      ? "border-brand/40 bg-brand-bg text-brand"
                      : "border-line bg-col text-mute hover:text-ink"
                  }`}
                >
                  {day.short}
                </button>
              );
            })}
          </div>
        </div>
        <label className="block">
          <AdminLabel>Google Meet URL</AdminLabel>
          <input
            value={batch.schedule.meetUrl}
            onChange={(e) => courseActions.updateBatchSchedule(courseId, batch.id, { meetUrl: e.target.value })}
            placeholder="https://meet.google.com/..."
            className={`${panelInputClass} w-full`}
          />
        </label>
      </div>

      <div className="mt-4 border-t border-line pt-3.5">
        <AdminLabel hint="explicit leave dates appear greyed out on the activity chart">
          Holidays &amp; leave dates ({batch.schedule.holidays.length})
        </AdminLabel>
        <div className="flex flex-wrap items-center gap-2">
          {batch.schedule.holidays.map((h) => (
            <span
              key={h.date}
              className="inline-flex items-center gap-1.5 rounded-full border border-line bg-col px-2.5 py-1 text-[11.5px]"
            >
              <span className="font-mono text-ink-2">{formatDateShort(h.date)}</span>
              <span className="text-mute">{h.label}</span>
              <button
                type="button"
                aria-label={`Remove holiday ${h.date}`}
                onClick={() => courseActions.removeBatchHoliday(courseId, batch.id, h.date)}
                className="ml-0.5 text-mute hover:text-danger"
              >
                ×
              </button>
            </span>
          ))}
        </div>
        <div className="mt-2.5 flex flex-wrap items-center gap-2">
          <input
            type="date"
            value={holidayDate}
            onChange={(e) => setHolidayDate(e.target.value)}
            className={panelInputClass}
          />
          <input
            value={holidayLabel}
            onChange={(e) => setHolidayLabel(e.target.value)}
            placeholder="Reason (e.g. Mentor leave)"
            className={`${panelInputClass} w-52`}
          />
          <Button
            onClick={() => {
              if (!holidayDate) return;
              courseActions.addBatchHoliday(courseId, batch.id, holidayDate, holidayLabel || "Scheduled leave");
              setHolidayDate("");
              setHolidayLabel("");
            }}
          >
            + Add leave date
          </Button>
        </div>
      </div>
    </AdminPanel>
  );
}

export function BatchesTab({ detail }: { detail: CourseDetailModel }) {
  const { courseActions } = useKFlow();
  const { course, batchFilter } = detail;
  const today = todayISO();
  const [name, setName] = useState("");
  const [mentor, setMentor] = useState(course?.instructor ?? "");
  const [capacity, setCapacity] = useState(25);
  const [startTime, setStartTime] = useState("19:30");

  if (!course) return null;

  const visibleBatches =
    batchFilter === "all" ? course.batches : course.batches.filter((b) => b.id === batchFilter);

  return (
    <div className="space-y-4">
      <div>
        <h2 className="text-[14px] font-semibold">Batches &amp; schedules</h2>
        <p className="text-[12px] text-mute">Split cohorts into separate time slots, mentors, Meet links and leave calendars.</p>
      </div>

      {visibleBatches.length === 0 ? (
        <EmptyState>No batches match the current filter.</EmptyState>
      ) : (
        visibleBatches.map((batch) => (
          <BatchCard
            key={batch.id}
            courseId={course.id}
            batch={batch}
            enrolledCount={course.learners.filter((l) => l.batchId === batch.id).length}
          />
        ))
      )}

      <AdminPanel title="Add a new batch" sub="Create another time slot or cohort for this course.">
        <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
          <label className="block">
            <AdminLabel>Batch name</AdminLabel>
            <input
              value={name}
              onChange={(e) => setName(e.target.value)}
              placeholder="e.g. Weekend Morning"
              className={`${panelInputClass} w-full`}
            />
          </label>
          <label className="block">
            <AdminLabel>Mentor</AdminLabel>
            <input
              value={mentor}
              onChange={(e) => setMentor(e.target.value)}
              placeholder={course.instructor || "Mentor name"}
              className={`${panelInputClass} w-full`}
            />
          </label>
          <label className="block">
            <AdminLabel>Capacity</AdminLabel>
            <input
              type="number"
              min={1}
              value={capacity}
              onChange={(e) => setCapacity(Number(e.target.value) || 20)}
              className={`${panelInputClass} w-full`}
            />
          </label>
          <label className="block">
            <AdminLabel>Start time</AdminLabel>
            <input
              type="time"
              value={startTime}
              onChange={(e) => setStartTime(e.target.value)}
              className={`${panelInputClass} w-full`}
            />
          </label>
        </div>
        <div className="mt-3">
          <Button
            variant="pri"
            onClick={() => {
              courseActions.addCourseBatch(course.id, {
                name: name.trim() || `Batch ${course.batches.length + 1}`,
                mentor: mentor.trim() || course.instructor || "Unassigned",
                capacity: Math.max(1, capacity),
                schedule: {
                  startDate: today,
                  endDate: course.batches[0]?.schedule.endDate ?? today,
                  days: [1, 3, 5],
                  startTime,
                  durationMinutes: 75,
                  timezone: "Asia/Kolkata",
                  meetUrl: `https://meet.google.com/${course.id.toLowerCase()}-b${course.batches.length + 1}`,
                  holidays: [],
                },
              });
              setName("");
            }}
          >
            + Add batch
          </Button>
        </div>
      </AdminPanel>
    </div>
  );
}
