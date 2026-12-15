"use client";

import { useRouter } from "next/navigation";
import type { CourseDetailModel } from "@/hooks/use-course-detail";
import { Button, Kpi, Lozenge, Pill, Track } from "@/components/ui/primitives";
import { CourseActivityChart } from "@/components/course/course-activity-chart";
import { activitySummary } from "@/lib/course-analytics";
import { formatCourseMode, formatDateShort, formatDateLong, scheduleLabel } from "@/lib/course-schedule";
import { inr } from "@/lib/utils";

const STATUS_TONE = {
  enrolling: "brand",
  active: "success",
  paused: "warn",
  completed: "neutral",
} as const;

export function OverviewTab({
  detail,
  chartMode,
  onChartMode,
}: {
  detail: CourseDetailModel;
  chartMode: "daily" | "weekly";
  onChartMode: (mode: "daily" | "weekly") => void;
}) {
  const router = useRouter();
  const { course, batches, chartPoints, learnerStats, learners, batchFilter } = detail;
  if (!course) return null;

  const scopedBatches =
    batchFilter === "all" ? batches : batches.filter((b) => b.batch.id === batchFilter);
  const scopedStats = learners
    .map((l) => learnerStats[l.id])
    .filter((s): s is NonNullable<typeof s> => Boolean(s && s.total > 0));
  const avgAttendance = scopedStats.length
    ? Math.round(scopedStats.reduce((sum, s) => sum + (s.rate ?? 0), 0) / scopedStats.length)
    : 0;
  const totalCapacity = scopedBatches.reduce((n, b) => n + b.batch.capacity, 0);
  const activeLearners = learners.filter((l) => l.status === "active").length;
  const stalled = learners.filter((l) => l.status === "stalled").length;
  const enrolledCount = batchFilter === "all" ? course.enrolled : learners.length;
  const avgProgress = learners.length
    ? Math.round(learners.reduce((sum, l) => sum + l.progress, 0) / learners.length)
    : course.prog;
  const activity = activitySummary(chartPoints);
  const nextSession = scopedBatches
    .map((b) => detail.nextSessions[b.batch.id])
    .filter((d): d is string => Boolean(d))
    .sort()[0];

  const buckets = [
    { label: "0–25%", count: learners.filter((l) => l.progress < 25).length, tone: "bg-amber" },
    { label: "25–50%", count: learners.filter((l) => l.progress >= 25 && l.progress < 50).length, tone: "bg-brand" },
    { label: "50–75%", count: learners.filter((l) => l.progress >= 50 && l.progress < 75).length, tone: "bg-brand" },
    { label: "75–100%", count: learners.filter((l) => l.progress >= 75).length, tone: "bg-success" },
  ];
  const bucketTotal = Math.max(1, learners.length);

  return (
    <div className="space-y-4">
      <div className="grid grid-cols-2 gap-3 lg:grid-cols-4">
        <Kpi label="Enrolled learners" value={enrolledCount} detail={`${activeLearners} active · ${stalled} stalled`} />
        <Kpi label={batchFilter === "all" ? "Batches" : "Selected batch"} value={scopedBatches.length} detail={`${totalCapacity} seats`} />
        <Kpi
          label="Attendance"
          value={learners.length ? `${avgAttendance}%` : "—"}
          detail="from session attendance"
        />
        <Kpi
          label="Avg progress"
          value={enrolledCount ? `${avgProgress}%` : "—"}
          detail={course.durationWeeks ? `${course.durationWeeks} weeks` : "Duration not set"}
        />
      </div>

      <div className="grid gap-4 lg:grid-cols-[minmax(0,1.55fr)_minmax(0,1fr)]">
        <CourseActivityChart
          points={chartPoints}
          mode={chartMode}
          onModeChange={onChartMode}
          title="Learner activity"
          sub="Daily activity across the course calendar. Off days and leave dates stay greyed."
          averages={{ avg: activity.avg, peak: activity.peak, offDays: activity.offDays }}
        />

        <section className="rounded-lg border border-line bg-card px-4 py-3.5">
          <h3 className="text-[13px] font-semibold tracking-[-0.01em]">Course details</h3>
          <p className="mt-2 text-[12.5px] leading-relaxed text-ink-2">
            {course.description || "No description added yet."}
          </p>
          <dl className="mt-3 grid grid-cols-2 gap-x-4 gap-y-2.5 text-[12px]">
            <div><dt className="text-mute">Category</dt><dd className="font-medium">{course.cat}</dd></div>
            <div><dt className="text-mute">Format</dt><dd className="font-medium">{formatCourseMode(course.mode)}</dd></div>
            <div><dt className="text-mute">Price</dt><dd className="font-medium tabular-nums">{inr(course.price)}</dd></div>
            <div><dt className="text-mute">Level</dt><dd className="font-medium">{course.level || "—"}</dd></div>
            <div><dt className="text-mute">Language</dt><dd className="font-medium">{course.language || "—"}</dd></div>
            <div><dt className="text-mute">Instructor</dt><dd className="font-medium">{course.instructor || "—"}</dd></div>
            <div><dt className="text-mute">Modules</dt><dd className="font-medium">{course.syllabus.length || course.modules}</dd></div>
            <div><dt className="text-mute">Rating</dt><dd className="font-medium">{course.enrolled ? `★ ${course.rating.toFixed(1)}` : "—"}</dd></div>
          </dl>
          {course.tags.length ? (
            <div className="mt-3 flex flex-wrap gap-1.5">
              {course.tags.map((tag) => (
                <Lozenge key={tag} tone="neutral">{tag}</Lozenge>
              ))}
            </div>
          ) : null}
          {course.demand ? (
            <Button size="sm" className="mt-3 w-full" onClick={() => router.push("/demand")}>
              Opened from demand signal {course.demand}
            </Button>
          ) : null}
        </section>
      </div>

      <div className="grid gap-4 lg:grid-cols-[minmax(0,1.55fr)_minmax(0,1fr)]">
        <section className="rounded-xl border border-line bg-card px-[18px] py-4">
          <div className="flex items-start gap-3">
            <div>
              <h3 className="text-[13.5px] font-semibold tracking-[-0.01em]">Batches at a glance</h3>
              <div className="mt-0.5 text-xs text-mute">
                {nextSession ? `Next session: ${formatDateLong(nextSession)}` : "No upcoming session scheduled"}
              </div>
            </div>
            <Pill tone="neutral" className="ml-auto">{scopedBatches.length} shown</Pill>
          </div>
          <div className="mt-3 space-y-2.5">
            {scopedBatches.length ? (
              scopedBatches.map((summary) => {
                const batch = summary.batch;
                const next = detail.nextSessions[batch.id];
                return (
                  <div key={batch.id} className="rounded-lg border border-line px-3 py-2.5">
                    <div className="flex flex-wrap items-center gap-2">
                      <b className="text-[12.5px] font-semibold">{batch.name}</b>
                      <Pill tone={STATUS_TONE[batch.status]}>{batch.status}</Pill>
                      <span className="ml-auto font-mono text-[11px] text-mute">
                        {summary.learners}/{batch.capacity} seats
                      </span>
                    </div>
                    <div className="mt-1 flex flex-wrap items-center gap-x-3 gap-y-1 text-[11.5px] text-mute">
                      <span>{scheduleLabel(batch.schedule)}</span>
                      <span>Mentor: {batch.mentor || "Unassigned"}</span>
                      <span>{next ? `Next session ${formatDateShort(next)}` : "No upcoming session"}</span>
                    </div>
                    <div className="mt-2 flex items-center gap-2.5">
                      <Track value={summary.fill} tone={summary.fill > 90 ? "warn" : "brand"} className="flex-1" />
                      <span className="w-20 text-right font-mono text-[10.5px] text-mute">
                        {summary.sessionsDone}/{summary.sessionsTotal} sessions
                      </span>
                    </div>
                  </div>
                );
              })
            ) : (
              <div className="rounded-lg border border-dashed border-line-2 px-4 py-5 text-center text-[12.5px] text-mute">
                No batches yet. Create one in Schedule &amp; batches.
              </div>
            )}
          </div>
        </section>

        <div className="space-y-4">
          <section className="rounded-xl border border-line bg-card px-[18px] py-4">
            <h3 className="text-[13.5px] font-semibold tracking-[-0.01em]">Progress spread</h3>
            <div className="mt-3 space-y-2.5">
              {buckets.map((bucket) => (
                <div key={bucket.label}>
                  <div className="flex justify-between text-[11.5px]">
                    <span className="text-ink-2">{bucket.label}</span>
                    <span className="font-mono text-mute">{bucket.count}</span>
                  </div>
                  <div className="mt-1 h-2 overflow-hidden rounded bg-col">
                    <i className={`block h-full rounded ${bucket.tone}`} style={{ width: `${(bucket.count / bucketTotal) * 100}%` }} />
                  </div>
                </div>
              ))}
            </div>
            {!course.learners.length ? <div className="mt-2 text-[12px] text-mute">No learners enrolled yet.</div> : null}
          </section>

          <section className="rounded-xl border border-line bg-card px-[18px] py-4">
            <h3 className="text-[13.5px] font-semibold tracking-[-0.01em]">Demo class</h3>
            <div className="mt-2 flex items-center gap-2">
              <Pill tone={course.demo.enabled ? "success" : "neutral"}>{course.demo.enabled ? "Enabled" : "Off"}</Pill>
              <span className="text-[12px] text-mute">limit {course.demo.maxPerLearner} per learner</span>
            </div>
            <div className="mt-2 text-[12.5px] text-ink-2">
              {course.demoJoiners.filter((j) => j.status === "pending").length} pending ·{" "}
              {course.demoJoiners.filter((j) => j.status === "approved").length} approved ·{" "}
              {course.demoJoiners.filter((j) => j.status === "waitlisted").length} waitlisted
            </div>
            <div className="mt-2 text-[11.5px] text-mute">
              Seats assigned: {course.demo.assigned}/{course.demo.capacity}
            </div>
          </section>
        </div>
      </div>

      <div className="flex items-center gap-2 text-[11.4167px] text-mute">
        <span>Learner rows rendered for this view:</span>
        <b className="font-mono text-ink-2">{learners.length}</b>
        <span>· all course data is mock-only until the course admin API ships.</span>
      </div>
    </div>
  );
}
