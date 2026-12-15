"use client";

/**
 * Course content actions (assets, syllabus) plus the broadcast and nudge
 * stubs. Split from `use-course-slice.ts` to keep each hook under the file
 * ceiling; the composition happens in `use-course-slice.ts`.
 */

import { messageOf } from "@/lib/course-api";
import * as api from "@/lib/course-api";
import type { Course } from "@/lib/types";
import type { Data as MockData } from "@/lib/mock-data";

type DataRef = { current: MockData };

export interface ContentActions {
  /** Kipps outbound is not connected yet: this never sends anything. */
  nudge: (id: string) => void;
  addCourseFile: (courseId: string, name: string, kind: string, description: string) => Promise<boolean>;
  removeCourseFile: (courseId: string, fileId: string) => Promise<void>;
  addSyllabusModule: (
    courseId: string,
    input: { title: string; summary: string; topics: string[]; sessions: number; status: "published" | "draft" },
  ) => Promise<boolean>;
  removeSyllabusModule: (courseId: string, moduleId: string) => Promise<void>;
  /** Demo-only: real sending waits for the Kipps outbound contract. */
  sendCourseBroadcast: (courseId: string, audience: string, subject: string, message: string) => number;
}

interface ContentDeps {
  dataRef: DataRef;
  toast: (msg: string, sub?: string) => void;
  patchCourse: (courseId: string, update: (course: Course) => Course) => Course | null;
}

export function useCourseContentSlice({ dataRef, toast, patchCourse }: ContentDeps): ContentActions {
  async function addCourseFile(
    courseId: string,
    name: string,
    kind: string,
    description: string,
  ): Promise<boolean> {
    const trimmed = name.trim();
    if (!trimmed) {
      toast("Pick a file name first");
      return false;
    }
    try {
      const file = await api.addFile(courseId, trimmed, kind, description);
      patchCourse(courseId, (course) => ({ ...course, files: [...(course.files ?? []), file] }));
      toast(`${file.name} added`, "Content indexing arrives with the knowledge base");
      return true;
    } catch (error) {
      toast("Could not add the file", messageOf(error, "Try again in a moment."));
      return false;
    }
  }

  async function removeCourseFile(courseId: string, fileId: string): Promise<void> {
    const course = dataRef.current.courses.find((item) => item.id === courseId);
    const file = course?.files?.find((item) => item.id === fileId);
    try {
      await api.deleteFile(courseId, fileId);
      patchCourse(courseId, (item) => ({
        ...item,
        files: (item.files ?? []).filter((current) => current.id !== fileId),
      }));
      toast(`${file?.name ?? "File"} removed`);
    } catch (error) {
      toast("Could not remove the file", messageOf(error, "Try again in a moment."));
    }
  }

  async function addSyllabusModule(
    courseId: string,
    input: { title: string; summary: string; topics: string[]; sessions: number; status: "published" | "draft" },
  ): Promise<boolean> {
    if (!input.title.trim()) {
      toast("Give the module a title");
      return false;
    }
    try {
      const syllabus = await api.appendModule(courseId, input);
      patchCourse(courseId, (course) => ({
        ...course,
        syllabus,
        modules: syllabus.length,
      }));
      toast("Module added", input.title.trim());
      return true;
    } catch (error) {
      toast("Could not add the module", messageOf(error, "Try again in a moment."));
      return false;
    }
  }

  async function removeSyllabusModule(courseId: string, moduleId: string): Promise<void> {
    try {
      const syllabus = await api.deleteModule(courseId, moduleId);
      patchCourse(courseId, (course) => ({
        ...course,
        syllabus,
        modules: syllabus.length,
      }));
      toast("Module removed");
    } catch (error) {
      toast("Could not remove the module", messageOf(error, "Try again in a moment."));
    }
  }

  function nudge(courseId: string): void {
    const course = dataRef.current.courses.find((item) => item.id === courseId);
    if (!course) return;
    const stalled =
      course.learners.filter((learner) => learner.status === "stalled").length || course.stalled;
    toast(
      "Nudge is not connected yet",
      `${stalled} stalled learners would be messaged once Kipps outbound is available — nothing was sent.`,
    );
  }

  function audienceCount(course: Course, audience: string): number {
    if (audience === "stalled") {
      return course.learners.filter((learner) => learner.status === "stalled").length;
    }
    if (audience === "active") {
      return course.learners.filter((learner) => learner.status === "active").length;
    }
    if (audience === "demo") {
      return course.demoJoiners.filter((joiner) => joiner.status === "pending").length;
    }
    if (audience.startsWith("batch:")) {
      const batchId = audience.slice("batch:".length);
      return course.learners.filter((learner) => learner.batchId === batchId).length;
    }
    return course.learners.length;
  }

  function sendCourseBroadcast(
    courseId: string,
    audience: string,
    subject: string,
    message: string,
  ): number {
    const course = dataRef.current.courses.find((item) => item.id === courseId);
    if (!course) return 0;
    if (!message.trim()) {
      toast("Write the message first");
      return 0;
    }
    // Sending needs the Kipps outbound contract, which is still TBD. Keep the
    // draft in the form (return 0) instead of pretending it was queued.
    const count = audienceCount(course, audience);
    toast(
      "WhatsApp sending is not connected yet",
      `${count} recipients would get "${subject.trim() || `${course.title} update`}" once Kipps outbound exists — nothing was sent.`,
    );
    return 0;
  }

  return {
    nudge,
    addCourseFile,
    removeCourseFile,
    addSyllabusModule,
    removeSyllabusModule,
    sendCourseBroadcast,
  };
}
