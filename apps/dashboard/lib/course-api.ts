/**
 * Course admin API client (session cookie auth through the dashboard proxy).
 *
 * Every call returns UI shapes mapped by `course-wire.ts`; nothing here knows
 * about SQLAlchemy or the pattern of `response_model` objects. Errors surface
 * as `Error` with the API's message so a toast can show it verbatim.
 */

import { apiErrorMessage } from "./api-error";
import {
  type ApiBatch,
  type ApiCourse,
  type ApiDemo,
  type ApiFile,
  type ApiJoiner,
  type ApiLearner,
  type ApiModule,
  toBatch,
  toCourse,
  toDemo,
  toFile,
  toJoiner,
  toLearner,
  toModule,
} from "./course-wire";
import { batchInput, courseInput, coursePatchInput, type ApiScheduleInput } from "./course-wire-input";
import type {
  AttendanceMark,
  Course,
  CourseBatch,
  CourseBatchInput,
  CourseCreatePayload,
  CourseDemoSettings,
  CourseFile,
  CourseLearner,
  CoursePatchPayload,
  DemoJoiner,
  SyllabusModule,
  SyllabusModuleInput,
} from "./types";

const BASE = "/api/admin";

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await fetch(`${BASE}${path}`, {
    ...init,
    cache: "no-store",
    headers: init?.body ? { "content-type": "application/json" } : undefined,
  });
  if (!response.ok) {
    throw new Error(await apiErrorMessage(response, "The course API rejected the request."));
  }
  return (await response.json()) as T;
}

/** Best-effort message for a caught error; never leak a stack or raw body. */
export function messageOf(error: unknown, fallback: string): string {
  return error instanceof Error && error.message ? error.message : fallback;
}

/* ---------- Courses ---------- */

export async function listCourses(): Promise<Course[]> {
  const body = await request<{ courses: ApiCourse[] }>("/courses");
  return body.courses.map(toCourse);
}

export async function getCourse(courseId: string): Promise<Course> {
  const body = await request<{ course: ApiCourse }>(`/courses/${courseId}`);
  return toCourse(body.course);
}

/** Multipart upload — no JSON content-type header, the browser sets it. */
export async function uploadCourseBanner(courseId: string, file: File): Promise<void> {
  const body = new FormData();
  body.append("banner", file);
  const response = await fetch(`${BASE}/courses/${courseId}/banner`, {
    method: "POST",
    body,
    cache: "no-store",
  });
  if (!response.ok) {
    throw new Error(await apiErrorMessage(response, "The banner upload failed."));
  }
}

export async function createCourse(payload: CourseCreatePayload, publish: boolean): Promise<Course> {
  const body = await request<{ course: ApiCourse }>("/courses", {
    method: "POST",
    body: JSON.stringify(courseInput(payload, publish)),
  });
  return toCourse(body.course);
}

export async function updateCourse(
  courseId: string,
  patch: CoursePatchPayload,
): Promise<Course> {
  const body = await request<{ course: ApiCourse }>(`/courses/${courseId}`, {
    method: "PATCH",
    body: JSON.stringify(coursePatchInput(patch)),
  });
  return toCourse(body.course);
}

export async function removeCourseBanner(courseId: string): Promise<Course> {
  const body = await request<{ course: ApiCourse }>(`/courses/${courseId}/banner`, {
    method: "DELETE",
  });
  return toCourse(body.course);
}

export async function publishCourse(courseId: string): Promise<Course> {
  const body = await request<{ course: ApiCourse }>(`/courses/${courseId}/publish`, {
    method: "POST",
  });
  return toCourse(body.course);
}

export async function deleteCourse(courseId: string): Promise<string> {
  const body = await request<{ removedId: string }>(`/courses/${courseId}`, { method: "DELETE" });
  return body.removedId;
}

/* ---------- Batches ---------- */

export async function addBatch(courseId: string, input: CourseBatchInput): Promise<CourseBatch> {
  const batch = batchInput(input);
  if (!batch) throw new Error("Every batch needs start and end dates, a start time, and a timezone.");
  const body = await request<{ batch: ApiBatch }>(`/courses/${courseId}/batches`, {
    method: "POST",
    body: JSON.stringify(batch),
  });
  return toBatch(body.batch);
}

export interface BatchPatch {
  name?: string;
  capacity?: number;
  mentor?: string | null;
  status?: CourseBatch["status"];
  schedule?: ApiScheduleInput;
}

export async function patchBatch(
  courseId: string,
  batchId: string,
  patch: BatchPatch,
): Promise<CourseBatch> {
  const body = await request<{ batch: ApiBatch }>(
    `/courses/${courseId}/batches/${batchId}`,
    { method: "PATCH", body: JSON.stringify(patch) },
  );
  return toBatch(body.batch);
}

export async function addHoliday(
  courseId: string,
  batchId: string,
  date: string,
  label: string,
): Promise<CourseBatch> {
  const body = await request<{ batch: ApiBatch }>(
    `/courses/${courseId}/batches/${batchId}/holidays`,
    { method: "POST", body: JSON.stringify({ date, label }) },
  );
  return toBatch(body.batch);
}

export async function removeHoliday(
  courseId: string,
  batchId: string,
  date: string,
): Promise<CourseBatch> {
  const body = await request<{ batch: ApiBatch }>(
    `/courses/${courseId}/batches/${batchId}/holidays/${date}`,
    { method: "DELETE" },
  );
  return toBatch(body.batch);
}

/* ---------- Syllabus and files ---------- */

export async function appendModule(
  courseId: string,
  input: SyllabusModuleInput,
): Promise<SyllabusModule[]> {
  const body = await request<{ modules: ApiModule[] }>(`/courses/${courseId}/syllabus`, {
    method: "POST",
    body: JSON.stringify({
      title: input.title.trim(),
      summary: input.summary.trim() || null,
      topics: input.topics.map((topic) => topic.trim()).filter(Boolean),
      sessions: Math.max(0, input.sessions),
      status: input.status,
    }),
  });
  return body.modules.map(toModule);
}

export async function deleteModule(courseId: string, moduleId: string): Promise<SyllabusModule[]> {
  const body = await request<{ modules: ApiModule[] }>(
    `/courses/${courseId}/syllabus/${moduleId}`,
    { method: "DELETE" },
  );
  return body.modules.map(toModule);
}

export async function addFile(
  courseId: string,
  name: string,
  kind: string,
  description: string,
): Promise<CourseFile> {
  const body = await request<{ asset: ApiFile }>(`/courses/${courseId}/files`, {
    method: "POST",
    body: JSON.stringify({ name, kind, description: description.trim() || null }),
  });
  return toFile(body.asset);
}

export async function deleteFile(courseId: string, fileId: string): Promise<string> {
  const body = await request<{ removedId: string }>(`/courses/${courseId}/files/${fileId}`, {
    method: "DELETE",
  });
  return body.removedId;
}

/* ---------- Learners ---------- */

export interface EnrollmentInput {
  name: string;
  phone: string;
  email: string | null;
  batchId: string | null;
  source: "order" | "demo" | "manual";
}

export async function enrollLearner(
  courseId: string,
  input: EnrollmentInput,
): Promise<CourseLearner> {
  const body = await request<{ learner: ApiLearner }>(`/courses/${courseId}/learners`, {
    method: "POST",
    body: JSON.stringify(input),
  });
  return toLearner(body.learner);
}

export async function assignBatch(
  courseId: string,
  learnerId: string,
  batchId: string | null,
): Promise<CourseLearner> {
  const body = await request<{ learner: ApiLearner }>(
    `/courses/${courseId}/learners/${learnerId}/batch`,
    { method: "PATCH", body: JSON.stringify({ batchId }) },
  );
  return toLearner(body.learner);
}

export async function markAttendance(
  courseId: string,
  batchId: string,
  learnerId: string,
  date: string,
  mark: AttendanceMark,
): Promise<CourseLearner> {
  const body = await request<{ learner: ApiLearner }>(
    `/courses/${courseId}/batches/${batchId}/attendance`,
    { method: "POST", body: JSON.stringify({ learnerId, date, mark }) },
  );
  return toLearner(body.learner);
}

export type DemoPatch = Partial<
  Pick<CourseDemoSettings, "enabled" | "maxPerLearner" | "capacity" | "meetUrl" | "nextSession">
>;

export async function patchDemo(courseId: string, patch: DemoPatch): Promise<CourseDemoSettings> {
  // Send only the keys the caller changed: the API keeps absent fields.
  const body: Record<string, unknown> = {};
  if (patch.enabled !== undefined) body.enabled = patch.enabled;
  if (patch.maxPerLearner !== undefined) body.maxPerLearner = patch.maxPerLearner;
  if (patch.capacity !== undefined) body.capacity = patch.capacity;
  if (patch.meetUrl !== undefined) body.meetUrl = patch.meetUrl.trim() || null;
  if (patch.nextSession !== undefined) body.nextSession = patch.nextSession || null;
  const response = await request<{ demo: ApiDemo }>(`/courses/${courseId}/demo`, {
    method: "PATCH",
    body: JSON.stringify(body),
  });
  return toDemo(response.demo);
}

export type DemoAction = "approve" | "waitlist" | "reject" | "mark_attended";

export async function decideJoiner(
  courseId: string,
  joinerId: string,
  action: DemoAction,
  batchId?: string | null,
): Promise<DemoJoiner> {
  const body = await request<{ joiner: ApiJoiner }>(
    `/courses/${courseId}/demo/joiners/${joinerId}/decision`,
    { method: "POST", body: JSON.stringify({ action, batchId: batchId ?? null }) },
  );
  return toJoiner(body.joiner);
}
