/**
 * Request builders for the course API.
 *
 * Outgoing payloads live apart from the response mappers in `course-wire.ts`:
 * this file turns UI form state into API bodies and keeps the trimming/nulling
 * rules (empty string → null, clamped numbers) in one place.
 */

import type {
  CourseBatchInput,
  CourseCreatePayload,
  CourseDemoInput,
  CourseHoliday,
  CoursePatchPayload,
  CourseSchedule,
  SyllabusModuleInput,
} from "./types";

export interface ApiScheduleInput {
  startDate: string;
  endDate: string;
  days: number[];
  startTime: string;
  durationMinutes: number;
  timezone: string;
  meetUrl: string | null;
  holidays: CourseHoliday[];
}

export interface ApiBatchInput {
  name: string;
  capacity: number;
  mentor: string | null;
  schedule: ApiScheduleInput;
}

export interface ApiCourseInput {
  title: string;
  category: string;
  mode: string;
  level: string | null;
  language: string | null;
  instructor: string | null;
  description: string | null;
  tags: string[];
  price: number;
  seats: number;
  durationWeeks: number;
  batches: ApiBatchInput[];
  syllabus: {
    title: string;
    summary: string | null;
    topics: string[];
    sessions: number;
    status: "published" | "draft";
  }[];
  demo: {
    enabled: boolean;
    maxPerLearner: number;
    capacity: number;
    meetUrl: string | null;
    nextSession: string | null;
  };
  assets: { name: string; kind: string; description: string | null }[];
  demandId: string | null;
  publish: boolean;
}

/**
 * A batch calendar needs real start/end dates and a time; the create form can
 * be submitted with an empty date picker, so return null and let the caller
 * show one message instead of a 422.
 */
export function scheduleInput(schedule: CourseSchedule): ApiScheduleInput | null {
  if (!schedule.startDate || !schedule.endDate || !schedule.startTime || !schedule.timezone) {
    return null;
  }
  if (!schedule.days.length) return null;
  return {
    startDate: schedule.startDate,
    endDate: schedule.endDate,
    days: schedule.days,
    startTime: schedule.startTime,
    durationMinutes: schedule.durationMinutes,
    timezone: schedule.timezone,
    meetUrl: schedule.meetUrl || null,
    holidays: schedule.holidays,
  };
}

export function batchInput(batch: CourseBatchInput): ApiBatchInput | null {
  const schedule = scheduleInput(batch.schedule);
  if (!schedule) return null;
  return {
    name: batch.name.trim() || "New batch",
    capacity: Math.max(0, batch.capacity),
    mentor: batch.mentor.trim() || null,
    schedule,
  };
}

export function demoInput(demo: CourseDemoInput) {
  return {
    enabled: demo.enabled,
    maxPerLearner: Math.max(0, demo.maxPerLearner),
    capacity: Math.max(0, demo.capacity),
    meetUrl: demo.meetUrl.trim() || null,
    nextSession: demo.nextSession || null,
  };
}

export function moduleInput(module: SyllabusModuleInput) {
  return {
    title: module.title.trim(),
    summary: module.summary.trim() || null,
    topics: module.topics.map((topic) => topic.trim()).filter(Boolean),
    sessions: Math.max(0, module.sessions),
    status: module.status,
  };
}

export function coursePatchInput(patch: CoursePatchPayload): Record<string, unknown> {
  const body: Record<string, unknown> = {};
  if (patch.title !== undefined) body.title = patch.title.trim();
  if (patch.category !== undefined) body.category = patch.category;
  if (patch.mode !== undefined) body.mode = patch.mode;
  if (patch.level !== undefined) body.level = patch.level?.trim() || null;
  if (patch.language !== undefined) body.language = patch.language?.trim() || null;
  if (patch.instructor !== undefined) body.instructor = patch.instructor?.trim() || null;
  if (patch.description !== undefined) body.description = patch.description?.trim() || null;
  if (patch.tags !== undefined) {
    body.tags = patch.tags.map((tag) => tag.trim()).filter(Boolean);
  }
  if (patch.price !== undefined) body.price = Math.max(0, patch.price);
  if (patch.seats !== undefined) body.seats = Math.max(0, patch.seats);
  if (patch.durationWeeks !== undefined) body.durationWeeks = Math.max(0, patch.durationWeeks);
  return body;
}

export function courseInput(payload: CourseCreatePayload, publish: boolean): ApiCourseInput {
  const batches = payload.batches.map(batchInput);
  if (batches.some((batch) => batch === null)) {
    throw new Error("Every batch needs start and end dates, a start time, and a timezone.");
  }
  return {
    title: payload.title.trim(),
    category: payload.category,
    mode: payload.mode,
    level: payload.level.trim() || null,
    language: payload.language.trim() || null,
    instructor: payload.instructor.trim() || null,
    description: payload.description.trim() || null,
    tags: payload.tags.map((tag) => tag.trim()).filter(Boolean),
    price: Math.max(0, payload.price),
    seats: Math.max(0, payload.seats),
    durationWeeks: Math.max(0, payload.durationWeeks),
    batches: batches as ApiBatchInput[],
    syllabus: payload.syllabus.map(moduleInput),
    demo: demoInput(payload.demo),
    assets: payload.assets.map((asset) => ({
      name: asset.name,
      kind: asset.kind,
      description: asset.description ?? null,
    })),
    demandId: payload.demandId ?? null,
    publish,
  };
}
