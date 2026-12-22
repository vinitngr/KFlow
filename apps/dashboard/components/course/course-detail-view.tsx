"use client";

import { useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useAuth } from "@/hooks/use-auth";
import { useKFlow } from "@/hooks/use-kflow";
import { useConfirm } from "@/hooks/use-confirm";
import { useCourseDetail } from "@/hooks/use-course-detail";
import { panelInputClass } from "@/components/course/course-ui";
import { formatCourseMode } from "@/lib/course-schedule";
import { Select } from "@/components/ui/select";
import { panelSelectClass } from "./course-ui";
import { canManageTeam } from "@/lib/roles";
import { AssetsTab } from "@/components/course/tabs/assets-tab";
import { BatchesTab } from "@/components/course/tabs/batches-tab";
import { DemoTab } from "@/components/course/tabs/demo-tab";
import { LearnersTab } from "@/components/course/tabs/learners-tab";
import { OverviewTab } from "@/components/course/tabs/overview-tab";
import { SettingsTab } from "@/components/course/tabs/settings-tab";
import { SyllabusTab } from "@/components/course/tabs/syllabus-tab";
import { Button, Lozenge, Pill } from "@/components/ui/primitives";
import { Icon } from "@/components/ui/icons";

type CourseTab = "overview" | "learners" | "batches" | "syllabus" | "assets" | "demo" | "settings";

const TABS: { id: CourseTab; label: string }[] = [
  { id: "overview", label: "Overview" },
  { id: "learners", label: "Learners & Attendance" },
  { id: "batches", label: "Batches & Schedule" },
  { id: "syllabus", label: "Syllabus" },
  { id: "assets", label: "Assets" },
  { id: "demo", label: "Demo Class" },
  { id: "settings", label: "Settings" },
];

const TAB_IDS = TABS.map((t) => t.id);

/** Initial tab from `?tab=` so a tab selection survives copy/paste and reload. */
function initialTab(): CourseTab {
  if (typeof window === "undefined") return "overview";
  const value = new URLSearchParams(window.location.search).get("tab") ?? "";
  return (TAB_IDS as string[]).includes(value) ? (value as CourseTab) : "overview";
}

export function CourseDetailView({ courseId }: { courseId: string }) {
  const router = useRouter();
  const { user } = useAuth();
  const { courseActions } = useKFlow();
  const { confirm, dialog } = useConfirm();
  const canManageCourses = canManageTeam(user?.role ?? "");
  const [tab, setTab] = useState<CourseTab>(initialTab);
  const [batchFilter, setBatchFilter] = useState("all");
  const [chartMode, setChartMode] = useState<"daily" | "weekly">("daily");

  /** Keep `?tab=` in the URL without a navigation so links can be shared. */
  function selectTab(next: CourseTab) {
    setTab(next);
    const params = new URLSearchParams(window.location.search);
    params.set("tab", next);
    router.replace(`${window.location.pathname}?${params.toString()}`, { scroll: false });
  }

  const detail = useCourseDetail(courseId, batchFilter, chartMode);
  const { course } = detail;

  if (!course) {
    return (
      <div className="px-8 py-12">
        <div className="rounded-xl border border-line bg-card p-6 text-center">
          <h1 className="text-lg font-semibold">Course not found</h1>
          <p className="mt-1 text-[13px] text-mute">
            No course matches ID {courseId} in this workspace. It may still be loading, or it was
            deleted.
          </p>
          <div className="mt-4">
            <Link href="/courses" className="text-[13px] font-medium text-brand hover:underline">
              ← Back to courses
            </Link>
          </div>
        </div>
      </div>
    );
  }

  async function handleDelete() {
    if (!course) return;
    const ok = await confirm({
      title: `Delete "${course.title}"?`,
      message: "The course, its batches, syllabus, assets and enrollments are removed. This can't be undone.",
      confirmLabel: "Delete course",
      danger: true,
    });
    if (!ok) return;
    const deleted = await courseActions.deleteCourse(course.id);
    if (deleted) router.push("/courses");
  }

  return (
    <>
      <header className="px-8 pt-[22px]">
        <div className="flex items-center gap-1.5 text-xs text-mute">
          <Link href="/courses" className="hover:text-ink hover:underline">Courses</Link>
          <span>/</span>
          <span className="font-mono">{course.id}</span>
        </div>

        <div className="mt-1.5 flex flex-wrap items-center gap-2.5">
          <h1 className="text-2xl font-semibold tracking-[-0.02em]">{course.title}</h1>
          <Pill tone={course.status === "Live" ? "success" : "warn"}>{course.status}</Pill>
          <Lozenge tone={course.cat === "Tech" ? "brand" : "accent"}>{course.cat}</Lozenge>

        </div>

        <div className="mt-1 flex flex-wrap items-center gap-3 text-[13px] text-mute">
          {formatCourseMode(course.mode)} · {course.language || "English"} · Instructor: {course.instructor || "Unassigned"}
          <span className="flex-1" />
          {course.batches.length > 0 ? (
            <Select
              aria-label="Filter by batch"
              value={batchFilter}
              onChange={setBatchFilter}
              className={`${panelSelectClass} h-8 !w-[180px] shrink-0 border-line-2 text-[12px]`}
              options={[
                { value: "all", label: `All batches (${course.batches.length})` },
                ...course.batches.map((b) => ({ value: b.id, label: b.name })),
              ]}
            />
          ) : null}
          {canManageCourses && course.status === "Draft" ? (
            <Button variant="pri" onClick={() => courseActions.publishCourse(course.id)}>
              Publish course
            </Button>
          ) : null}
          {canManageCourses ? (
            <Button
              variant="ghost"
              size="sm"
              aria-label="Delete course"
              title="Delete course"
              className="border border-danger/35 px-2 text-danger hover:border-danger hover:text-danger"
              onClick={() => void handleDelete()}
            >
              <Icon name="trash" size={15} />
            </Button>
          ) : null}
        </div>

        <nav className="mt-4 flex flex-wrap gap-1 border-b border-line" aria-label="Course sections">
          {TABS.map((t) => {
            const active = tab === t.id;
            const badge =
              t.id === "learners"
                ? course.learners.length
                : t.id === "batches"
                  ? course.batches.length
                  : t.id === "syllabus"
                    ? course.syllabus.length
                    : t.id === "demo"
                      ? course.demoJoiners.filter((j) => j.status === "pending").length
                      : 0;
            return (
              <button
                key={t.id}
                type="button"
                onClick={() => selectTab(t.id)}
                className={`-mb-px inline-flex items-center gap-1.5 border-b-2 px-3 py-2 text-[12.5px] font-medium transition-colors ${
                  active
                    ? "border-brand text-brand"
                    : "border-transparent text-mute hover:text-ink"
                }`}
              >
                {t.label}
                {badge > 0 ? (
                  <span className="rounded-full bg-col px-1.5 py-0.5 font-mono text-[10px] text-ink-2">
                    {badge}
                  </span>
                ) : null}
              </button>
            );
          })}
        </nav>
      </header>

      <div className="px-8 pt-5 pb-12">
        {tab === "overview" ? (
          <OverviewTab detail={detail} chartMode={chartMode} onChartMode={setChartMode} />
        ) : tab === "learners" ? (
          <LearnersTab detail={detail} />
        ) : tab === "batches" ? (
          <BatchesTab detail={detail} />
        ) : tab === "syllabus" ? (
          <SyllabusTab detail={detail} />
        ) : tab === "assets" ? (
          <AssetsTab detail={detail} />
        ) : tab === "demo" ? (
          <DemoTab detail={detail} />
        ) : (
          <SettingsTab detail={detail} />
        )}
      </div>
      {dialog}
    </>
  );
}
