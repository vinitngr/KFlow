"use client";

import { useMemo } from "react";
import { useKFlow } from "@/hooks/use-kflow";
import {
  attendanceStats,
  batchSummaries,
  buildActivityPoints,
  learnerAttendanceRows,
  nextSessionForBatch,
  type LearnerAttendanceStats,
} from "@/lib/course-analytics";
import { todayISO } from "@/lib/course-schedule";
import type { Course, CourseLearner } from "@/lib/types";

export interface CourseDetailModel {
  course: Course | undefined;
  today: string;
  batchFilter: string;
  learners: CourseLearner[];
  learnerStats: Record<string, LearnerAttendanceStats>;
  batches: ReturnType<typeof batchSummaries>;
  chartPoints: ReturnType<typeof buildActivityPoints>;
  nextSessions: Record<string, string | null>;
  attendanceForLearner: (learner: CourseLearner, limit?: number) => ReturnType<typeof learnerAttendanceRows>;
}

/** Derives every course-admin tab view from mock state. Components stay presentational. */
export function useCourseDetail(
  courseId: string,
  batchFilter: string,
  chartMode: "daily" | "weekly",
): CourseDetailModel {
  const { cById } = useKFlow();
  const course = cById(courseId);
  const today = todayISO();

  return useMemo(() => {
    if (!course) {
      return {
        course: undefined,
        today,
        batchFilter,
        learners: [],
        learnerStats: {},
        batches: [],
        chartPoints: [],
        nextSessions: {},
        attendanceForLearner: () => [],
      };
    }
    const learners =
      batchFilter === "all"
        ? course.learners
        : course.learners.filter((l) => l.batchId === batchFilter);
    const learnerStats = Object.fromEntries(
      course.learners.map((l) => [l.id, attendanceStats(l)]),
    );
    const batches = batchSummaries(course);
    const chartPoints = buildActivityPoints(course, learners, batchFilter, chartMode);
    const nextSessions = Object.fromEntries(
      course.batches.map((b) => [b.id, nextSessionForBatch(b)]),
    );
    const batchById = Object.fromEntries(course.batches.map((b) => [b.id, b]));

    return {
      course,
      today,
      batchFilter,
      learners,
      learnerStats,
      batches,
      chartPoints,
      nextSessions,
      attendanceForLearner: (learner: CourseLearner, limit = 8) =>
        learnerAttendanceRows(learner, learner.batchId ? batchById[learner.batchId] : undefined, today, limit),
    };
  }, [course, batchFilter, chartMode, today]);
}
