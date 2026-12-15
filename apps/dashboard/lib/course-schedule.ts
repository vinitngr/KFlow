import type { CourseHoliday, CourseSchedule, Weekday } from "./types";

/** Weekdays are 0=Sunday … 6=Saturday, matching JS Date#getDay(). */
export const ALL_WEEKDAYS: { id: Weekday; short: string; label: string }[] = [
  { id: 1, short: "Mon", label: "Monday" },
  { id: 2, short: "Tue", label: "Tuesday" },
  { id: 3, short: "Wed", label: "Wednesday" },
  { id: 4, short: "Thu", label: "Thursday" },
  { id: 5, short: "Fri", label: "Friday" },
  { id: 6, short: "Sat", label: "Saturday" },
  { id: 0, short: "Sun", label: "Sunday" },
];

const MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];

export function toISODate(date: Date): string {
  const y = date.getFullYear();
  const m = String(date.getMonth() + 1).padStart(2, "0");
  const d = String(date.getDate()).padStart(2, "0");
  return `${y}-${m}-${d}`;
}

export function parseISODate(iso: string): Date {
  const [y, m, d] = iso.slice(0, 10).split("-").map(Number);
  return new Date(y, (m || 1) - 1, d || 1);
}

export function todayISO(now: number = Date.now()): string {
  return toISODate(new Date(now));
}

export function addDays(iso: string, days: number): string {
  const d = parseISODate(iso);
  d.setDate(d.getDate() + days);
  return toISODate(d);
}

export function addWeeks(iso: string, weeks: number): string {
  return addDays(iso, weeks * 7);
}

export function diffDays(a: string, b: string): number {
  return Math.round((parseISODate(b).getTime() - parseISODate(a).getTime()) / 86_400_000);
}

export function formatDateShort(iso: string): string {
  const d = parseISODate(iso);
  return `${MONTHS[d.getMonth()]} ${d.getDate()}`;
}

export function formatDateLong(iso: string): string {
  const d = parseISODate(iso);
  return `${ALL_WEEKDAYS.find((w) => w.id === d.getDay())?.short ?? ""}, ${MONTHS[d.getMonth()]} ${d.getDate()}, ${d.getFullYear()}`;
}

export function formatTimeLabel(hhmm: string): string {
  const [hRaw, mRaw] = hhmm.split(":").map(Number);
  const h = Number.isFinite(hRaw) ? hRaw : 0;
  const m = Number.isFinite(mRaw) ? mRaw : 0;
  const suffix = h >= 12 ? "PM" : "AM";
  const hour = h % 12 || 12;
  return `${hour}:${String(m).padStart(2, "0")} ${suffix}`;
}

export function formatDateTime(isoDateTime: string): string {
  const date = new Date(isoDateTime);
  if (Number.isNaN(date.getTime())) return isoDateTime;
  return `${formatDateShort(toISODate(date))} · ${date.toLocaleTimeString([], { hour: "numeric", minute: "2-digit" })}`;
}

export function weekdayLabel(day: Weekday): string {
  return ALL_WEEKDAYS.find((w) => w.id === day)?.short ?? String(day);
}

export function holidayAt(schedule: CourseSchedule, iso: string): CourseHoliday | undefined {
  return schedule.holidays.find((h) => h.date === iso);
}

/** Days explicitly off every week: anything not selected as a running day. */
export function isWeeklyOff(schedule: CourseSchedule, iso: string): boolean {
  const day = parseISODate(iso).getDay() as Weekday;
  return !schedule.days.includes(day);
}

export function isOffDate(schedule: CourseSchedule, iso: string): boolean {
  return isWeeklyOff(schedule, iso) || Boolean(holidayAt(schedule, iso));
}

export function offReason(schedule: CourseSchedule, iso: string): string | null {
  const holiday = holidayAt(schedule, iso);
  if (holiday) return holiday.label;
  if (isWeeklyOff(schedule, iso)) return "Weekly off";
  return null;
}

export function sessionDates(schedule: CourseSchedule, from?: string, to?: string): string[] {
  const start = from ?? schedule.startDate;
  const end = to ?? schedule.endDate;
  if (!start || !end || start > end) return [];
  const out: string[] = [];
  let cursor = start;
  let guard = 0;
  while (cursor <= end && guard < 730) {
    if (!isOffDate(schedule, cursor)) out.push(cursor);
    cursor = addDays(cursor, 1);
    guard += 1;
  }
  return out;
}

export function countSessions(schedule: CourseSchedule): number {
  return sessionDates(schedule).length;
}

export function pastSessionDates(schedule: CourseSchedule, today: string, limit = 24): string[] {
  return sessionDates(schedule, schedule.startDate, today)
    .filter((d) => d <= today)
    .slice(-limit);
}

export function upcomingSessions(schedule: CourseSchedule, today: string, count = 4): string[] {
  return sessionDates(schedule, schedule.startDate > today ? schedule.startDate : today)
    .filter((d) => d >= today)
    .slice(0, count);
}

/** Monday-first week containing `anchor`. */
export function weekDates(anchor: string): string[] {
  const d = parseISODate(anchor);
  const jsDay = d.getDay();
  const mondayOffset = jsDay === 0 ? -6 : 1 - jsDay;
  const monday = addDays(anchor, mondayOffset);
  return Array.from({ length: 7 }, (_, i) => addDays(monday, i));
}

export function latestSessionOnOrBefore(schedule: CourseSchedule, today: string): string | null {
  const past = sessionDates(schedule, schedule.startDate, today).filter((d) => d <= today);
  return past.length ? past[past.length - 1] : null;
}

export function formatCourseMode(mode: string): string {
  if (mode === "Remote live" || mode === "Live") return "Live";
  if (mode === "Online" || mode === "Self-paced") return "Self-paced";
  return mode;
}

export function scheduleLabel(schedule: CourseSchedule): string {
  const days = [...schedule.days]
    .sort((a, b) => (a === 0 ? 7 : a) - (b === 0 ? 7 : b))
    .map(weekdayLabel)
    .join(", ");
  return `${days || "No days"} · ${formatTimeLabel(schedule.startTime)} · ${schedule.durationMinutes} min`;
}
