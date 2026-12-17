"use client";

import { useState } from "react";
import { useRouter } from "next/navigation";
import { useAuth } from "@/hooks/use-auth";
import { useKFlow } from "@/hooks/use-kflow";
import { useConfirm } from "@/hooks/use-confirm";
import { CourseHero } from "@/components/course/course-hero";
import { Button, Chip, Kpi } from "@/components/ui/primitives";
import { formatCourseMode } from "@/lib/course-schedule";
import { canManageTeam } from "@/lib/roles";
import { sum } from "@/lib/utils";
import type { Course } from "@/lib/types";

export function CoursesView() {
  const router = useRouter();
  const { user } = useAuth();
  const { data, courseActions } = useKFlow();
  const { confirm, dialog } = useConfirm();
  const [filter, setFilter] = useState("all");
  const canManageCourses = canManageTeam(user?.role ?? "");

  async function handleDelete(course: Course) {
    const ok = await confirm({
      title: `Delete "${course.title}"?`,
      message: "The course, its batches, syllabus, assets and enrollments are removed. This can't be undone.",
      confirmLabel: "Delete course",
      danger: true,
    });
    if (!ok) return;
    await courseActions.deleteCourse(course.id);
  }

  const lives = data.courses.filter((c) => c.status === "Live");
  const enr = sum(lives.map((c) => c.enrolled)) || 1;
  // Surface the courses that are "green" right now: live cohorts with an
  // active batch first, then open-for-enrollment, then other live courses,
  // with drafts last. Within a tier, more learners and more progress win.
  const rank = (c: Course) => {
    if (c.status !== "Live") return 3;
    if (c.batches.some((b) => b.status === "active")) return 0;
    if (c.batches.some((b) => b.status === "enrolling")) return 1;
    return 2;
  };
  const list = data.courses
    .filter(
      (c) =>
        filter === "all" ||
        c.cat === filter ||
        c.mode === filter ||
        (filter === "Draft" && c.status === "Draft") ||
        (filter === "Active" && c.status === "Live" && c.batches.some((b) => b.status === "active")) ||
        (filter === "Enrolling" && c.status === "Live" && c.batches.some((b) => b.status === "enrolling")),
    )
    .sort((a, b) => rank(a) - rank(b) || b.enrolled - a.enrolled || b.prog - a.prog);

  const filters = ["all", "Active", "Enrolling", "Tech", "Non-tech", "Online", "Remote live", "Draft"];

  return (
    <>
      <header className="px-8 pt-[22px]">
        <div className="text-xs text-mute">Growth / Courses</div>
        <h1 className="mt-0.5 mb-1 text-2xl font-semibold tracking-[-0.02em]">Courses</h1>
        <div className="text-[13px] text-mute">Catalog, batches, learner progress and where people drop off.</div>
      </header>

      <div className="px-8 pt-5 pb-11">
        <div className="grid grid-cols-2 gap-3 lg:grid-cols-4">
          <Kpi label="Live courses" value={lives.length} detail={`${data.courses.length - lives.length} in draft`} />
          <Kpi label="Active learners" value={sum(lives.map((c) => c.enrolled)).toLocaleString("en-IN")} detail="across all courses" />
          <Kpi label="Avg completion" value={`${Math.round(sum(lives.map((c) => c.comp * c.enrolled)) / enr)}%`} detail="weighted by learners" />
          <Kpi label="Avg rating" value={(sum(lives.map((c) => c.rating * c.enrolled)) / enr).toFixed(1)} detail="out of 5" />
        </div>

        <div className="mt-[18px] flex flex-wrap items-center gap-2.5">
          <div className="flex flex-wrap gap-1.5">
            {filters.map((k) => (
              <Chip key={k} active={filter === k} onClick={() => setFilter(k)}>
                {k === "all" ? "All" : k === "Draft" ? "Drafts" : formatCourseMode(k)}
              </Chip>
            ))}
          </div>
          <span className="flex-1" />
          {canManageCourses ? (
            <Button variant="pri" onClick={() => router.push("/courses/new")}>+ New course</Button>
          ) : null}
        </div>

        <div className="mt-4 grid gap-3">
          {list.map((c) => (
            <CourseHero
              key={c.id}
              course={c}
              canManage={canManageCourses}
              onOpen={() => router.push(`/courses/${c.id}`)}
              onDelete={canManageCourses ? () => void handleDelete(c) : undefined}
            />
          ))}
          {list.length === 0 ? (
            <div className="rounded-lg border border-line bg-card py-[22px] text-center text-[12.5px] text-mute">
              No courses
            </div>
          ) : null}
        </div>
      </div>
      {dialog}
    </>
  );
}
