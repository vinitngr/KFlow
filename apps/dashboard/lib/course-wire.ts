/**
 * Course wire shapes and mapping.
 *
 * The API is the source of truth for courses. Its JSON is camelCase like the
 * UI types, but optional columns arrive as `null` (a draft batch may not have
 * dates yet) and the UI renders plain strings. Keep the null handling in this
 * one module so screens and analytics never branch on nullish schedule fields.
 *
 * Wire types are hand-written here because `packages/shared` is still TBD; this
 * file is the dashboard's half of that contract and must match
 * `apps/api/src/kflow_api/schemas/course_*.py`.
 */

import type {
  AttendanceMark,
  Course,
  CourseBatch,
  CourseDemoSettings,
  CourseFile,
  CourseLearner,
  CourseSchedule,
  DemoJoiner,
  DemoJoinerStatus,
  LearnerStatus,
  SyllabusModule,
  Weekday,
} from "./types";

/* ---------- Wire (API) types ---------- */

export interface ApiHoliday {
  date: string;
  label: string;
}

export interface ApiSchedule {
  startDate: string | null;
  endDate: string | null;
  days: number[];
  startTime: string | null;
  durationMinutes: number;
  timezone: string | null;
  meetUrl: string | null;
  holidays: ApiHoliday[];
}

export interface ApiBatch {
  id: string;
  name: string;
  schedule: ApiSchedule;
  capacity: number;
  enrolled: number;
  mentor: string | null;
  status: string;
  progress: number | null;
}

export interface ApiModule {
  id: string;
  order: number;
  title: string;
  summary: string | null;
  topics: string[];
  sessions: number;
  status: string;
}

export interface ApiFile {
  id: string;
  name: string;
  kind: string;
  description: string | null;
  size: string | null;
  chunks: number;
  status: string;
}

export interface ApiLearner {
  id: string;
  name: string;
  email: string | null;
  phone: string;
  enrolledAt: string;
  progress: number;
  currentModule: number;
  lastActiveAt: string | null;
  status: string;
  source: string;
  paymentStatus: "paid" | "unpaid" | "none";
  batchId: string | null;
  attendance: Record<string, string>;
}

export interface ApiJoiner {
  id: string;
  name: string;
  phone: string;
  email: string | null;
  requestedAt: string;
  source: string | null;
  note: string | null;
  assignedSeat: string | null;
  preferredBatchId: string | null;
  history: { date: string; attended: boolean }[];
  status: string;
}

export interface ApiDemo {
  enabled: boolean;
  maxPerLearner: number;
  capacity: number;
  meetUrl: string | null;
  nextSession: string | null;
  assigned: number;
}

export interface ApiCourse {
  id: string;
  title: string;
  cat: string;
  mode: string;
  price: number;
  status: string;
  bannerUrl?: string | null;
  enrolled: number;
  prog: number;
  comp: number;
  rating: number;
  modules: number;
  drop: { m: number; name: string };
  dist: number[];
  stalled: number;
  demand: string | null;
  files: ApiFile[];
  description: string | null;
  level: string | null;
  language: string | null;
  tags: string[];
  instructor: string | null;
  durationWeeks: number;
  seats: number;
  batches: ApiBatch[];
  syllabus: ApiModule[];
  learners: ApiLearner[];
  demo: ApiDemo;
  demoJoiners: ApiJoiner[];
  lastMeetSyncAt: string | null;
}

/* ---------- Wire → UI ---------- */

function text(value: string | null | undefined): string {
  return value ?? "";
}

export function toSchedule(schedule: ApiSchedule): CourseSchedule {
  return {
    startDate: text(schedule.startDate),
    endDate: text(schedule.endDate),
    days: schedule.days as Weekday[],
    startTime: text(schedule.startTime),
    durationMinutes: schedule.durationMinutes,
    timezone: text(schedule.timezone),
    meetUrl: text(schedule.meetUrl),
    holidays: schedule.holidays.map((holiday) => ({ date: holiday.date, label: holiday.label })),
  };
}

export function toBatch(batch: ApiBatch): CourseBatch {
  return {
    id: batch.id,
    name: batch.name,
    schedule: toSchedule(batch.schedule),
    capacity: batch.capacity,
    enrolled: batch.enrolled ?? 0,
    mentor: text(batch.mentor),
    status: batch.status as CourseBatch["status"],
    progress: batch.progress ?? null,
  };
}

export function toModule(module: ApiModule): SyllabusModule {
  return {
    id: module.id,
    order: module.order,
    title: module.title,
    summary: text(module.summary),
    topics: module.topics,
    sessions: module.sessions,
    status: module.status as SyllabusModule["status"],
  };
}

export function toFile(file: ApiFile): CourseFile {
  return {
    id: file.id,
    name: file.name,
    kind: file.kind,
    description: text(file.description),
    size: text(file.size),
    chunks: file.chunks,
    status: file.status === "indexed" ? "indexed" : "pending",
  };
}

export function toLearner(learner: ApiLearner): CourseLearner {
  return {
    id: learner.id,
    name: learner.name,
    email: text(learner.email),
    phone: learner.phone,
    enrolledAt: learner.enrolledAt,
    progress: learner.progress,
    currentModule: learner.currentModule,
    lastActiveAt: text(learner.lastActiveAt),
    status: learner.status as LearnerStatus,
    source: learner.source as CourseLearner["source"],
    paymentStatus: learner.paymentStatus ?? "none",
    batchId: learner.batchId,
    attendance: learner.attendance as Record<string, AttendanceMark>,
  };
}

export function toJoiner(joiner: ApiJoiner): DemoJoiner {
  return {
    id: joiner.id,
    name: joiner.name,
    phone: joiner.phone,
    email: text(joiner.email),
    requestedAt: joiner.requestedAt,
    source: text(joiner.source),
    note: text(joiner.note),
    assignedSeat: joiner.assignedSeat,
    preferredBatchId: joiner.preferredBatchId,
    history: joiner.history,
    status: joiner.status as DemoJoinerStatus,
  };
}

export function toDemo(demo: ApiDemo): CourseDemoSettings {
  return {
    enabled: demo.enabled,
    maxPerLearner: demo.maxPerLearner,
    capacity: demo.capacity,
    meetUrl: text(demo.meetUrl),
    nextSession: text(demo.nextSession),
    assigned: demo.assigned,
  };
}

export function toCourse(course: ApiCourse): Course {
  return {
    id: course.id,
    title: course.title,
    cat: course.cat,
    mode: course.mode,
    price: course.price,
    status: course.status === "Live" ? "Live" : "Draft",
    enrolled: course.enrolled,
    prog: course.prog,
    comp: course.comp,
    rating: course.rating,
    modules: course.modules,
    drop: course.drop,
    dist: course.dist,
    stalled: course.stalled,
    demand: course.demand,
    files: course.files.map(toFile),
    bannerUrl: course.bannerUrl ?? null,
    description: text(course.description),
    level: text(course.level),
    language: text(course.language),
    tags: course.tags,
    instructor: text(course.instructor),
    durationWeeks: course.durationWeeks,
    seats: course.seats,
    batches: course.batches.map(toBatch),
    syllabus: course.syllabus.map(toModule),
    learners: course.learners.map(toLearner),
    demo: toDemo(course.demo),
    demoJoiners: course.demoJoiners.map(toJoiner),
    lastMeetSyncAt: course.lastMeetSyncAt,
  };
}
