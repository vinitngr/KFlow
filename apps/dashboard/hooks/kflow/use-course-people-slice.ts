"use client";

/**
 * Learner, attendance and demo-class actions against the real course API.
 *
 * Split from `use-course-slice.ts` to keep each hook small: this file owns the
 * people side, the sibling owns the course, batch, content and publish side.
 * Both write into the one course list in the KFlow provider.
 */

import { useState } from "react";
import type { Data as MockData } from "@/lib/mock-data";
import { messageOf } from "@/lib/course-api";
import * as api from "@/lib/course-api";
import { SaveQueue } from "@/lib/save-queue";
import type { AttendanceMark, Course, CourseLearner, DemoJoiner } from "@/lib/types";

type DataRef = { current: MockData };

export interface PeopleActions {
  assignLearnerToBatch: (courseId: string, learnerId: string, batchId: string | null) => Promise<void>;
  setLearnerAttendance: (
    courseId: string,
    learnerId: string,
    date: string,
    mark: AttendanceMark,
  ) => Promise<void>;
  toggleLearnerAttendance: (courseId: string, learnerId: string, date: string) => Promise<void>;
  syncMeetAttendance: (courseId: string, batchId: string) => Promise<void>;
  approveDemoJoiner: (courseId: string, joinerId: string, batchId?: string | null) => Promise<void>;
  waitlistDemoJoiner: (courseId: string, joinerId: string) => Promise<void>;
  rejectDemoJoiner: (courseId: string, joinerId: string) => Promise<void>;
  markDemoAttended: (courseId: string, joinerId: string) => Promise<boolean>;
  updateDemoSettings: (
    courseId: string,
    patch: api.DemoPatch,
  ) => Promise<void>;
}

interface PeopleDeps {
  dataRef: DataRef;
  toast: (msg: string, sub?: string) => void;
  applyCourse: (course: Course) => void;
  patchCourse: (courseId: string, update: (course: Course) => Course) => Course | null;
}

const MARKS: AttendanceMark[] = ["present", "absent", "excused"];

function withLearner(course: Course, learner: CourseLearner): Course {
  return {
    ...course,
    learners: course.learners.map((item) => (item.id === learner.id ? learner : item)),
  };
}

function withJoiner(course: Course, joiner: DemoJoiner): Course {
  const demoJoiners = course.demoJoiners.map((item) => (item.id === joiner.id ? joiner : item));
  // A demo seat is held by pending and approved prospects; mirrors the server.
  const assigned = demoJoiners.filter(
    (item) => item.status === "pending" || item.status === "approved",
  ).length;
  return { ...course, demoJoiners, demo: { ...course.demo, assigned } };
}

export function useCoursePeopleSlice({ dataRef, toast, applyCourse, patchCourse }: PeopleDeps): PeopleActions {
  // Demo settings are controlled inputs too; coalesce their PATCHes.
  const [saves] = useState(() => new SaveQueue());

  function find(courseId: string, learnerId: string): CourseLearner | undefined {
    return dataRef.current.courses
      .find((course) => course.id === courseId)
      ?.learners.find((learner) => learner.id === learnerId);
  }

  async function assignLearnerToBatch(
    courseId: string,
    learnerId: string,
    batchId: string | null,
  ): Promise<void> {
    try {
      const learner = await api.assignBatch(courseId, learnerId, batchId);
      patchCourse(courseId, (course) => withLearner(course, learner));
      const batch = dataRef.current.courses
        .find((course) => course.id === courseId)
        ?.batches.find((item) => item.id === batchId);
      toast("Batch assignment updated", batch ? batch.name : "Learner is unassigned");
    } catch (error) {
      toast("Could not change the batch", messageOf(error, "Try again in a moment."));
    }
  }

  async function setLearnerAttendance(
    courseId: string,
    learnerId: string,
    date: string,
    mark: AttendanceMark,
  ): Promise<void> {
    const learner = find(courseId, learnerId);
    if (!learner) return;
    if (!learner.batchId) {
      // The API rejects attendance for a learner outside the batch: attendance
      // is a session record, and a session belongs to a cohort.
      toast("Assign the learner to a batch first", "Attendance is tracked per batch session");
      return;
    }
    try {
      const updated = await api.markAttendance(courseId, learner.batchId, learnerId, date, mark);
      patchCourse(courseId, (course) => withLearner(course, updated));
    } catch (error) {
      toast("Could not save attendance", messageOf(error, "Try again in a moment."));
    }
  }

  async function toggleLearnerAttendance(
    courseId: string,
    learnerId: string,
    date: string,
  ): Promise<void> {
    const learner = find(courseId, learnerId);
    if (!learner) return;
    const current = learner.attendance[date];
    const next = current ? MARKS[(MARKS.indexOf(current) + 1) % MARKS.length] : "present";
    await setLearnerAttendance(courseId, learnerId, date, next);
  }

  async function syncMeetAttendance(courseId: string, batchId: string): Promise<void> {
    try {
      const result = await api.syncAttendance(courseId, batchId);
      applyCourse(result.course);
      // The endpoint is honest: it records the attempt and marks nobody. Show
      // the server's wording instead of inventing a "synced" toast.
      toast("Attendance import is not configured", result.detail);
    } catch (error) {
      toast("Could not reach the attendance import", messageOf(error, "Try again in a moment."));
    }
  }

  async function approveDemoJoiner(
    courseId: string,
    joinerId: string,
    batchId?: string | null,
  ): Promise<void> {
    const course = dataRef.current.courses.find((item) => item.id === courseId);
    const joiner = course?.demoJoiners.find((item) => item.id === joinerId);
    if (!course || !joiner) return;
    if (joiner.status === "approved") {
      toast("Already approved");
      return;
    }
    const targetBatchId = batchId ?? joiner.preferredBatchId ?? course.batches[0]?.id ?? null;
    try {
      const approved = await api.decideJoiner(courseId, joinerId, "approve", targetBatchId);
      patchCourse(courseId, (item) => withJoiner(item, approved));
      // Approving admits the prospect to the demo; enrolling them is a separate
      // API call, composed here so the panel shows the same outcome as before.
      // One enrollment per contact per course, so skip when they are already in.
      const enrolled = course.learners.some((learner) => learner.phone === joiner.phone);
      if (!enrolled) {
        await api.enrollLearner(courseId, {
          name: joiner.name,
          phone: joiner.phone,
          email: joiner.email || null,
          batchId: targetBatchId,
          source: "demo",
        });
      }
      applyCourse(await api.getCourse(courseId));
      const batch = course.batches.find((item) => item.id === targetBatchId);
      toast(
        `${joiner.name} approved`,
        enrolled ? "Already enrolled — demo status updated" : `Enrolled in ${batch ? batch.name : "the course"}`,
      );
    } catch (error) {
      toast("Could not approve the joiner", messageOf(error, "Try again in a moment."));
    }
  }

  async function waitlistDemoJoiner(courseId: string, joinerId: string): Promise<void> {
    try {
      const joiner = await api.decideJoiner(courseId, joinerId, "waitlist");
      patchCourse(courseId, (course) => withJoiner(course, joiner));
      toast("Moved to waitlist", "They will be notified when the next batch opens");
    } catch (error) {
      toast("Could not waitlist the joiner", messageOf(error, "Try again in a moment."));
    }
  }

  async function rejectDemoJoiner(courseId: string, joinerId: string): Promise<void> {
    try {
      const joiner = await api.decideJoiner(courseId, joinerId, "reject");
      patchCourse(courseId, (course) => withJoiner(course, joiner));
      toast("Demo joiner rejected");
    } catch (error) {
      toast("Could not reject the joiner", messageOf(error, "Try again in a moment."));
    }
  }

  async function markDemoAttended(courseId: string, joinerId: string): Promise<boolean> {
    try {
      const joiner = await api.decideJoiner(courseId, joinerId, "mark_attended");
      patchCourse(courseId, (course) => withJoiner(course, joiner));
      toast(
        `${joiner.name} marked attended`,
        `Demo class ${joiner.history.length} of the per-learner allowance`,
      );
      return true;
    } catch (error) {
      // The cap and the disabled-demo rule both surface as typed API messages.
      toast("Could not mark the demo class", messageOf(error, "Try again in a moment."));
      return false;
    }
  }

  async function updateDemoSettings(courseId: string, patch: api.DemoPatch): Promise<void> {
    const announce = patch.enabled !== undefined;
    // Optimistic: the toggle and number inputs must respond immediately.
    patchCourse(courseId, (course) => ({ ...course, demo: { ...course.demo, ...patch } }));
    saves.schedule(courseId, async () => {
      const demo = dataRef.current.courses.find((course) => course.id === courseId)?.demo;
      if (!demo) return;
      try {
        const saved = await api.patchDemo(courseId, {
          enabled: demo.enabled,
          maxPerLearner: demo.maxPerLearner,
          capacity: demo.capacity,
          meetUrl: demo.meetUrl,
          nextSession: demo.nextSession,
        });
        patchCourse(courseId, (course) => ({ ...course, demo: saved }));
        if (announce) toast("Demo class settings saved");
      } catch (error) {
        toast("Could not save demo settings", messageOf(error, "Try again in a moment."));
        await refreshFromServer(courseId);
      }
    });
  }

  async function refreshFromServer(courseId: string): Promise<void> {
    try {
      applyCourse(await api.getCourse(courseId));
    } catch {
      // A failed refresh leaves the optimistic value; the toast already ran.
    }
  }

  return {
    assignLearnerToBatch,
    setLearnerAttendance,
    toggleLearnerAttendance,
    syncMeetAttendance,
    approveDemoJoiner,
    waitlistDemoJoiner,
    rejectDemoJoiner,
    markDemoAttended,
    updateDemoSettings,
  };
}
