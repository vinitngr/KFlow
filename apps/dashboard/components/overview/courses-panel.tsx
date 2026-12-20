import Link from "next/link";
import { Panel, PanelTitle, Track } from "@/components/ui/primitives";
import type { Course } from "@/lib/types";
import { sum } from "@/lib/utils";

export function CoursesPanel({ courses }: { courses: Course[] }) {
  const lives = courses.filter((course) => course.status === "Live");
  const learners = sum(courses.map((course) => course.enrolled));
  const seats = sum(courses.map((course) => course.seats));
  const avgProg = lives.length ? Math.round(sum(lives.map((course) => course.prog)) / lives.length) : 0;
  const topCourses = [...courses]
    .sort((a, b) => (a.status === b.status ? b.enrolled - a.enrolled : a.status === "Live" ? -1 : 1))
    .slice(0, 4);

  return (
    <Panel className="flex h-full w-full flex-col">
      <div className="flex items-start justify-between gap-3">
        <PanelTitle title="Courses" sub="Enrollment and progress at a glance" />
        <Link href="/courses" className="text-[11.5px] font-medium text-brand hover:underline">
          All courses
        </Link>
      </div>

      <div className="hidden grid-cols-[1.6fr_1fr_1.2fr] gap-5 pb-2 text-[10.5px] font-semibold tracking-[0.07em] text-mute uppercase sm:grid">
        <div>Course</div>
        <div>Enrollment</div>
        <div>Avg progress</div>
      </div>

      <div className="flex flex-1 flex-col">
        {topCourses.length ? (
          topCourses.map((course) => {
            const fill = course.seats ? Math.round((course.enrolled / course.seats) * 100) : 0;
            return (
              <Link
                key={course.id}
                href={`/courses/${course.id}`}
                className="grid flex-1 grid-cols-1 items-center gap-x-5 gap-y-2 border-t border-line py-3 transition-colors first:border-t-0 hover:bg-col/50 sm:grid-cols-[1.6fr_1fr_1.2fr]"
              >
                <div className="min-w-0">
                  <b className="block truncate text-[12.5px] font-semibold" title={course.title}>
                    {course.title}
                  </b>
                  <span
                    className={`mt-0.5 block text-[10px] font-semibold tracking-[0.07em] uppercase ${
                      course.status === "Live" ? "text-success" : "text-mute"
                    }`}
                  >
                    ● {course.status}
                  </span>
                </div>

                <div>
                  <div className="mb-1 flex items-baseline justify-between text-[11px] text-mute">
                    <span>
                      <b className="font-semibold text-ink">{course.enrolled}</b>/{course.seats} enrolled
                    </span>
                    <span className="font-mono text-[10px]">{fill}%</span>
                  </div>
                  <Track value={fill} tone="brand" />
                </div>

                <div>
                  <div className="mb-1 flex items-baseline justify-between text-[11px] text-mute">
                    <span className="font-mono">{course.prog}%</span>
                  </div>
                  <Track value={course.prog} tone={course.prog >= 60 ? "success" : "brand"} />
                </div>
              </Link>
            );
          })
        ) : (
          <div className="grid flex-1 place-items-center py-8 text-center text-[12.5px] text-mute">
            No courses yet. Create one to see it here.
          </div>
        )}
      </div>

      <div className="mt-auto flex flex-wrap items-center gap-x-2.5 gap-y-1 border-t border-line pt-2.5 text-[11.5px] text-mute">
        <span>
          <b className="font-medium text-ink">{learners}</b> learners ·{" "}
          <b className="font-medium text-ink">{seats ? Math.round((learners / seats) * 100) : 0}%</b> seats filled ·{" "}
          {avgProg}% avg progress
        </span>
      </div>
    </Panel>
  );
}
