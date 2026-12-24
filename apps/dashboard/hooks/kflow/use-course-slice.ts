"use client";

/**
 * Course, batch, content and publish actions against the real course API.
 *
 * Learner / attendance / demo actions live in `use-course-people-slice.ts` and
 * are composed here so `useKFlow().courseActions` stays one object. Every
 * mutation updates the course list from the server response; nothing is
 * invented locally except the still-mock demand link and the log of what the
 * admin would have sent once Kipps outbound exists.
 */

import { useEffect, useState } from "react";
import { messageOf } from "@/lib/course-api";
import * as api from "@/lib/course-api";
import { scheduleInput } from "@/lib/course-wire-input";
import { SaveQueue } from "@/lib/save-queue";
import { formatDateShort } from "@/lib/course-schedule";
import type {
  Course,
  CourseBatch,
  CourseBatchInput,
  CourseCreatePayload,
  CoursePatchPayload,
  CourseSchedule,
} from "@/lib/types";
import type { Data as MockData } from "@/lib/mock-data";
import { useCourseContentSlice, type ContentActions } from "./use-course-content-slice";
import { useCoursePeopleSlice, type PeopleActions } from "./use-course-people-slice";

type DataRef = { current: MockData };

export interface CourseActions extends PeopleActions, ContentActions {
  createCourse: (payload: CourseCreatePayload, publish: boolean) => Promise<Course | null>;
  updateCourse: (courseId: string, patch: CoursePatchPayload) => Promise<boolean>;
  uploadBanner: (courseId: string, file: File) => Promise<void>;
  removeBanner: (courseId: string) => Promise<void>;
  deleteCourse: (courseId: string) => Promise<boolean>;
  publishCourse: (id: string) => Promise<void>;
  addCourseBatch: (courseId: string, input: CourseBatchInput) => Promise<boolean>;
  updateBatchDetails: (
    courseId: string,
    batchId: string,
    patch: Partial<Pick<CourseBatch, "name" | "capacity" | "mentor" | "status">>,
  ) => Promise<void>;
  updateBatchSchedule: (
    courseId: string,
    batchId: string,
    patch: Partial<CourseSchedule>,
  ) => Promise<void>;
  addBatchHoliday: (courseId: string, batchId: string, date: string, label: string) => Promise<void>;
  removeBatchHoliday: (courseId: string, batchId: string, date: string) => Promise<void>;
  /** Refetch one course, including its learner list. */
  refreshCourse: (courseId: string) => Promise<void>;
}

interface SliceDeps {
  dataRef: DataRef;
  commit: (next: MockData) => void;
  toast: (msg: string, sub?: string) => void;
  /** True once the auth session is resolved; avoids a 401 on /login. */
  hydrated: boolean;
  identity: string | null;
}

export function useCourseSlice({ dataRef, commit, toast, hydrated, identity }: SliceDeps): CourseActions {
  // Text inputs in the batch form call on every keystroke; coalesce their PATCHes.
  const [saves] = useState(() => new SaveQueue());

  const applyCourse = (course: Course): void => {
    const d = dataRef.current;
    const exists = d.courses.some((item) => item.id === course.id);
    commit({
      ...d,
      courses: exists
        ? d.courses.map((item) => (item.id === course.id ? course : item))
        : [course, ...d.courses],
    });
  };

  const patchCourse = (
    courseId: string,
    update: (course: Course) => Course,
  ): Course | null => {
    const d = dataRef.current;
    const course = d.courses.find((item) => item.id === courseId);
    if (!course) return null;
    const next = update(course);
    commit({ ...d, courses: d.courses.map((item) => (item.id === courseId ? next : item)) });
    return next;
  };

  // Hydrate the catalog once the session exists (the provider also mounts on
  // /login, so an unauthenticated mount would cache a 401). One retry covers a
  // brief API restart; if it still fails, say so instead of showing empty data.
  useEffect(() => {
    if (!hydrated || !identity) return;
    let cancelled = false;
    async function hydrate(attempt: number): Promise<void> {
      try {
        const courses = await api.listCourses();
        if (!cancelled) commit({ ...dataRef.current, courses });
      } catch {
        if (cancelled) return;
        if (attempt > 0) {
          toast("Could not load courses", "Check that the KFlow API is running, then refresh.");
        } else {
          setTimeout(() => void hydrate(attempt + 1), 1200);
        }
      }
    }
    void hydrate(0);
    return () => {
      cancelled = true;
    };
    // commit/dataRef/toast are stable-by-design helpers from the provider.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [hydrated, identity]);

  async function refreshCourse(courseId: string): Promise<void> {
    try {
      applyCourse(await api.getCourse(courseId));
    } catch (error) {
      toast("Could not load the course", messageOf(error, "Try again in a moment."));
    }
  }

  async function uploadBanner(courseId: string, file: File): Promise<void> {
    try {
      await api.uploadCourseBanner(courseId, file);
      await refreshCourse(courseId);
      toast("Cover image updated");
    } catch (error) {
      toast("Banner upload failed", messageOf(error, "Try a smaller PNG, JPEG or WebP image."));
    }
  }

  async function removeBanner(courseId: string): Promise<void> {
    try {
      applyCourse(await api.removeCourseBanner(courseId));
      toast("Cover image removed");
    } catch (error) {
      toast("Could not remove the cover image", messageOf(error, "Try again in a moment."));
    }
  }

  async function updateCourse(courseId: string, patch: CoursePatchPayload): Promise<boolean> {
    try {
      applyCourse(await api.updateCourse(courseId, patch));
      toast("Course settings saved");
      return true;
    } catch (error) {
      toast("Could not save course settings", messageOf(error, "Try again in a moment."));
      return false;
    }
  }

  async function createCourse(payload: CourseCreatePayload, publish: boolean): Promise<Course | null> {
    try {
      const course = await api.createCourse(payload, publish);
      const d = dataRef.current;
      // Demand is still demo state; keep its link coherent when a course was
      // created from a demand signal.
      const demand = payload.demandId
        ? d.demand.map((item) =>
            item.id === payload.demandId
              ? { ...item, status: publish ? ("live" as const) : ("building" as const), course: course.id }
              : item,
          )
        : d.demand;
      commit({ ...d, courses: [course, ...d.courses], demand });
      toast(
        publish ? `${course.title} published` : `Draft created: ${course.title}`,
        publish ? "Course is live in the catalog" : "Publish it when content is ready",
      );
      return course;
    } catch (error) {
      toast("Could not create the course", messageOf(error, "Try again in a moment."));
      return null;
    }
  }

  async function deleteCourse(courseId: string): Promise<boolean> {
    const course = dataRef.current.courses.find((item) => item.id === courseId);
    if (!course) return false;
    try {
      await api.deleteCourse(courseId);
      const d = dataRef.current;
      commit({
        ...d,
        courses: d.courses.filter((item) => item.id !== courseId),
        demand: d.demand.map((item) =>
          item.course === courseId
            ? { ...item, course: null, status: "considering" as const }
            : item,
        ),
      });
      toast("Course deleted", course.title);
      return true;
    } catch (error) {
      toast("Could not delete the course", messageOf(error, "Try again in a moment."));
      return false;
    }
  }

  async function publishCourse(courseId: string): Promise<void> {
    try {
      const course = await api.publishCourse(courseId);
      applyCourse(course);
      const d = dataRef.current;
      const demand = d.demand.find(
        (item) => item.course === courseId || item.id === course.demand,
      );
      if (demand) {
        commit({
          ...d,
          demand: d.demand.map((item) =>
            item.id === demand.id ? { ...item, status: "live" as const, course: courseId } : item,
          ),
        });
      }
      toast(
        `${course.title} is live`,
        demand
          ? "Waitlist notification stays off until the Kipps outbound API is connected"
          : undefined,
      );
    } catch (error) {
      toast("Could not publish the course", messageOf(error, "Try again in a moment."));
    }
  }

  async function addCourseBatch(courseId: string, input: CourseBatchInput): Promise<boolean> {
    try {
      const batch = await api.addBatch(courseId, input);
      patchCourse(courseId, (course) => ({
        ...course,
        batches: [...course.batches, batch],
        seats: course.seats + batch.capacity,
      }));
      toast("Batch added", "Assign learners from the Learners tab");
      return true;
    } catch (error) {
      toast("Could not add the batch", messageOf(error, "Try again in a moment."));
      return false;
    }
  }

  const mapBatch = (
    courseId: string,
    batchId: string,
    update: (batch: CourseBatch) => CourseBatch,
  ): void => {
    patchCourse(courseId, (course) => ({
      ...course,
      batches: course.batches.map((batch) => (batch.id === batchId ? update(batch) : batch)),
    }));
  };

  /** Persist the batch as it now reads locally, once typing pauses. */
  function queueBatchSave(courseId: string, batchId: string): void {
    saves.schedule(`${courseId}:${batchId}`, async () => {
      const batch = dataRef.current.courses
        .find((course) => course.id === courseId)
        ?.batches.find((item) => item.id === batchId);
      if (!batch) return;
      // A half-typed calendar is not an error yet: save the other fields and
      // pick the schedule up on the next keystroke.
      const schedule = scheduleInput(batch.schedule);
      try {
        const updated = await api.patchBatch(courseId, batchId, {
          name: batch.name.trim() || "Batch",
          capacity: Math.max(0, batch.capacity),
          mentor: batch.mentor,
          status: batch.status,
          schedule: schedule ?? undefined,
        });
        mapBatch(courseId, batchId, () => updated);
      } catch (error) {
        toast("Could not save the batch", messageOf(error, "Try again in a moment."));
        await refreshCourse(courseId); // discard the optimistic edit
      }
    });
  }

  async function updateBatchDetails(
    courseId: string,
    batchId: string,
    patch: Partial<Pick<CourseBatch, "name" | "capacity" | "mentor" | "status">>,
  ): Promise<void> {
    // Optimistic: controlled inputs must not wait for a round trip.
    mapBatch(courseId, batchId, (batch) => ({ ...batch, ...patch }));
    queueBatchSave(courseId, batchId);
  }

  async function updateBatchSchedule(
    courseId: string,
    batchId: string,
    patch: Partial<CourseSchedule>,
  ): Promise<void> {
    mapBatch(courseId, batchId, (batch) => ({
      ...batch,
      schedule: { ...batch.schedule, ...patch },
    }));
    queueBatchSave(courseId, batchId);
  }

  async function addBatchHoliday(
    courseId: string,
    batchId: string,
    date: string,
    label: string,
  ): Promise<void> {
    if (!date) {
      toast("Pick a leave date first");
      return;
    }
    try {
      const batch = await api.addHoliday(courseId, batchId, date, label.trim() || "Holiday");
      patchCourse(courseId, (course) => ({
        ...course,
        batches: course.batches.map((item) => (item.id === batch.id ? batch : item)),
      }));
      toast("Leave date added", `${formatDateShort(date)} is now greyed out`);
    } catch (error) {
      toast("Could not add the leave date", messageOf(error, "Try again in a moment."));
    }
  }

  async function removeBatchHoliday(
    courseId: string,
    batchId: string,
    date: string,
  ): Promise<void> {
    try {
      const batch = await api.removeHoliday(courseId, batchId, date);
      patchCourse(courseId, (course) => ({
        ...course,
        batches: course.batches.map((item) => (item.id === batch.id ? batch : item)),
      }));
      toast("Leave date removed");
    } catch (error) {
      toast("Could not remove the leave date", messageOf(error, "Try again in a moment."));
    }
  }

  const people = useCoursePeopleSlice({ dataRef, toast, applyCourse, patchCourse });
  const content = useCourseContentSlice({ dataRef, toast, patchCourse });

  return {
    createCourse,
    updateCourse,
    uploadBanner,
    removeBanner,
    deleteCourse,
    publishCourse,
    addCourseBatch,
    updateBatchDetails,
    updateBatchSchedule,
    addBatchHoliday,
    removeBatchHoliday,
    refreshCourse,
    ...content,
    ...people,
  };
}
