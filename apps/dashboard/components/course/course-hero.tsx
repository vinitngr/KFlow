"use client";

import { useState } from "react";
import type { Course } from "@/lib/types";
import { cn } from "@/lib/cn";
import { Button, Pill, Track } from "@/components/ui/primitives";
import { formatCourseMode } from "@/lib/course-schedule";

/** Compact course card for the courses list: banner on the left, info on the
 * right, and a batch dropdown with per-batch seat progress below. */
export function CourseHero({
  course,
  canManage = false,
  onOpen,
  onDelete,
  onBanner,
}: {
  course: Course;
  canManage?: boolean;
  onOpen?: () => void;
  onDelete?: () => void;
  onBanner?: (file: File) => void;
}) {
  const [activeBatchId, setActiveBatchId] = useState<string | null>(
    course.batches.length > 1 ? course.batches[0]?.id ?? null : null,
  );

  const activeBatch =
    course.batches.find((b) => b.id === activeBatchId) ?? course.batches[0] ?? null;

  return (
    <section
      onClick={onOpen}
      className={cn("rounded-xl border border-line bg-card shadow-sm", onOpen && "cursor-pointer")}
    >
      <div className="flex flex-col gap-3 p-4 sm:flex-row sm:items-stretch">
        <div className="relative h-[120px] w-full flex-none overflow-hidden rounded-lg border border-line bg-gradient-to-br from-brand-bg via-col/50 to-col sm:w-[300px]">
          {course.bannerUrl ? (
            <img src={course.bannerUrl} alt="" className="h-full w-full object-cover" />
          ) : (
            <div className="grid h-full place-items-center text-[11px] font-semibold tracking-[0.14em] text-ink-2 uppercase">
              {course.cat}
            </div>
          )}
          {canManage && onBanner ? (
            <label
              className="absolute right-2 bottom-2 cursor-pointer rounded-md bg-card/90 px-2 py-0.5 text-[11px] font-medium text-ink shadow-sm hover:bg-card"
              onClick={(e) => e.stopPropagation()}
            >
              Change
              <input
                type="file"
                accept="image/png,image/jpeg,image/webp"
                className="hidden"
                onClick={(e) => e.stopPropagation()}
                onChange={(e) => {
                  const file = e.target.files?.[0];
                  if (file) onBanner(file);
                  e.target.value = "";
                }}
              />
            </label>
          ) : null}
        </div>

        <div className="min-w-0 flex-1">
          <div className="flex items-center gap-2">
            <h2 className="min-w-0 flex-1 truncate text-[15px] font-semibold tracking-[-0.01em]">
              {course.title}
            </h2>
            {onDelete ? (
              <Button
                size="sm"
                variant="ghost"
                onClick={(e) => {
                  e.stopPropagation();
                  onDelete();
                }}
              >
                Delete
              </Button>
            ) : null}
            <Pill tone={course.status === "Live" ? "success" : "warn"}>{course.status}</Pill>
          </div>

          <p className="mt-1 line-clamp-2 text-[12.5px] text-mute">
            {course.description || "No description yet."}
          </p>

          <div className="mt-2 flex flex-wrap gap-x-4 gap-y-1 text-[12px] text-mute">
            <span className="font-semibold text-ink">₹{course.price.toLocaleString("en-IN")}</span>
            <span>{formatCourseMode(course.mode)}</span>
            {course.durationWeeks ? <span>{course.durationWeeks} weeks</span> : null}
            <span>{course.language || "English"}</span>
            <span>Instructor: {course.instructor || "Unassigned"}</span>
            <span>{course.enrolled} enrolled</span>
          </div>

          <div className="mt-2.5 flex items-center gap-2.5 text-[12px]">
            <span className="text-mute">Avg progress</span>
            <Track value={course.prog} tone={course.prog >= 60 ? "success" : "brand"} className="w-24" />
            <em className="w-9 text-right font-mono text-[11px] font-medium not-italic text-mute">{course.prog}%</em>
            <span className="ml-3 text-mute">Completion</span>
            <em className="w-9 text-right font-mono text-[11px] font-medium not-italic text-mute">{course.comp}%</em>
          </div>
        </div>
      </div>

      <div
        className="flex flex-wrap items-center gap-3 border-t border-line px-4 py-2.5 text-[12.5px]"
        onClick={(e) => e.stopPropagation()}
      >
        {course.batches.length > 1 ? (
          <select
            aria-label="Batch"
            value={activeBatchId ?? ""}
            onChange={(e) => setActiveBatchId(e.target.value)}
            className="h-8 rounded-md border border-line-2 bg-card px-2 text-[12.5px] outline-none focus:border-brand"
          >
            {course.batches.map((b) => (
              <option key={b.id} value={b.id}>
                {b.name}
              </option>
            ))}
          </select>
        ) : null}

        {activeBatch ? (
          <>
            <Pill tone={activeBatch.status === "active" ? "success" : activeBatch.status === "paused" ? "warn" : "brand"}>
              {activeBatch.status}
            </Pill>
            <Track
              value={
                activeBatch.capacity > 0
                  ? Math.min(100, Math.round(((activeBatch.enrolled ?? 0) / activeBatch.capacity) * 100))
                  : 0
              }
              tone={activeBatch.capacity > 0 && (activeBatch.enrolled ?? 0) / activeBatch.capacity >= 0.9 ? "warn" : "brand"}
              className="w-40"
            />
            <span className="tabular-nums text-mute">
              {activeBatch.enrolled ?? 0}/{activeBatch.capacity || "∞"} seats
            </span>
          </>
        ) : (
          <span className="text-mute">No batches yet — add one in Batches &amp; Schedule.</span>
        )}
        <span className="ml-auto font-mono text-[10px] text-mute/70">{course.id}</span>
      </div>
    </section>
  );
}
