import {
  addDays,
  formatDateShort,
  holidayAt,
  isOffDate,
  parseISODate,
  pastSessionDates,
  sessionDates,
  todayISO,
  weekDates,
  weekdayLabel,
} from "./course-schedule";
import type { AttendanceMark, Course, CourseBatch, CourseLearner } from "./types";

export type ActivityState = "active" | "future" | "off" | "holiday";

export interface ActivityPoint {
  date: string;
  label: string;
  value: number;
  state: ActivityState;
  reason?: string;
}

export interface LearnerAttendanceStats {
  present: number;
  absent: number;
  excused: number;
  total: number;
  rate: number | null;
}

export interface BatchSummary {
  batch: CourseBatch;
  learners: number;
  enrolledCount: number;
  capacity: number;
  fill: number;
  sessionsDone: number;
  sessionsTotal: number;
  attendanceRate: number | null;
}

export interface LearnerAttendanceRow {
  date: string;
  mark: AttendanceMark | "unmarked";
}

export function attendanceStats(learner: CourseLearner): LearnerAttendanceStats {
  const marks = Object.values(learner.attendance);
  const present = marks.filter((m) => m === "present").length;
  const absent = marks.filter((m) => m === "absent").length;
  const excused = marks.filter((m) => m === "excused").length;
  const total = marks.length;
  return {
    present,
    absent,
    excused,
    total,
    rate: total ? Math.round((present / total) * 100) : null,
  };
}

/** Newest-first session history for one learner, including days with no mark. */
export function learnerAttendanceRows(
  learner: CourseLearner,
  batch: CourseBatch | undefined,
  today: string,
  limit = 8,
): LearnerAttendanceRow[] {
  if (!batch) {
    return Object.entries(learner.attendance)
      .sort(([a], [b]) => b.localeCompare(a))
      .slice(0, limit)
      .map(([date, mark]) => ({ date, mark }));
  }
  const dates = pastSessionDates(batch.schedule, today, limit).reverse();
  return dates.map((date) => ({
    date,
    mark: learner.attendance[date] ?? "unmarked",
  }));
}

function activityForDate(
  batches: CourseBatch[],
  learners: CourseLearner[],
  date: string,
  today: string,
): ActivityPoint {
  const base = { date, label: `${weekdayLabel(parseISODate(date).getDay() as 0 | 1 | 2 | 3 | 4 | 5 | 6)} ${parseISODate(date).getDate()}` };
  if (!batches.length) return { ...base, value: 0, state: "off", reason: "No batches scheduled" };

  const running = batches.filter((b) => !isOffDate(b.schedule, date));
  if (!running.length) {
    const holiday = batches.map((b) => holidayAt(b.schedule, date)).find(Boolean);
    return {
      ...base,
      label: parseISODate(date).getDate().toString(),
      value: 0,
      state: holiday ? "holiday" : "off",
      reason: holiday ? holiday.label : "Weekly off",
    };
  }

  const batchIds = new Set(running.map((b) => b.id));
  const scoped = learners.filter((l) => l.batchId && batchIds.has(l.batchId));
  let value = 0;
  for (const learner of scoped) {
    if (learner.attendance[date] === "present" || learner.lastActiveAt === date) value += 1;
  }
  const isFuture = date > today;
  return {
    ...base,
    value: isFuture ? 0 : value,
    state: isFuture ? "future" : "active",
  };
}

export function buildActivityPoints(
  course: Course,
  learners: CourseLearner[],
  batchId: string,
  mode: "daily" | "weekly",
  now: number = Date.now(),
): ActivityPoint[] {
  const today = todayISO(now);
  const batches = batchId === "all" ? course.batches : course.batches.filter((b) => b.id === batchId);
  const dates = mode === "weekly" ? weekDates(today) : Array.from({ length: 14 }, (_, i) => addDays(today, i - 13));
  return dates.map((date) => activityForDate(batches, learners, date, today));
}

export function batchSummaries(course: Course, now: number = Date.now()): BatchSummary[] {
  const today = todayISO(now);
  return course.batches.map((batch) => {
    const members = course.learners.filter((l) => l.batchId === batch.id);
    const stats = members.map(attendanceStats).filter((s) => s.total > 0);
    const attendanceRate = stats.length
      ? Math.round(stats.reduce((sum, s) => sum + (s.rate ?? 0), 0) / stats.length)
      : null;
    const total = sessionDates(batch.schedule).length;
    let past = sessionDates(batch.schedule, batch.schedule.startDate, today).filter((d) => d <= today).length;
    // Mirror the server: only an active batch accrues sessions.
    if (batch.status === "enrolling") past = 0;
    else if (batch.status === "completed") past = total;
    return {
      batch,
      learners: members.length,
      enrolledCount: course.learners.filter((l) => l.batchId === batch.id && l.status !== "dropped").length,
      capacity: batch.capacity,
      fill: batch.capacity ? Math.round((members.length / batch.capacity) * 100) : 0,
      sessionsDone: past,
      sessionsTotal: total,
      attendanceRate,
    };
  });
}

export function nextSessionForBatch(batch: CourseBatch, now: number = Date.now()): string | null {
  const today = todayISO(now);
  const from = batch.schedule.startDate > today ? batch.schedule.startDate : today;
  return sessionDates(batch.schedule, from).find((d) => d >= today) ?? null;
}

export function activitySummary(points: ActivityPoint[]): { activeDays: number; offDays: number; avg: number; peak: number } {
  const active = points.filter((p) => p.state === "active");
  const offDays = points.filter((p) => p.state === "off" || p.state === "holiday").length;
  const avg = active.length ? Math.round(active.reduce((sum, p) => sum + p.value, 0) / active.length) : 0;
  const peak = active.reduce((max, p) => Math.max(max, p.value), 0);
  return { activeDays: active.length, offDays, avg, peak };
}

export function formatShortDateWithWeekday(date: string): string {
  return `${weekdayLabel(parseISODate(date).getDay() as 0 | 1 | 2 | 3 | 4 | 5 | 6)}, ${formatDateShort(date)}`;
}
