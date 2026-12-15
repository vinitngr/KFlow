"use client";

import { useState } from "react";
import { useKFlow } from "@/hooks/use-kflow";
import type { CourseDetailModel } from "@/hooks/use-course-detail";
import { AdminLabel, AdminPanel, EmptyState, panelInputClass, panelTextareaClass } from "@/components/course/course-ui";
import { Button, Pill } from "@/components/ui/primitives";

export function SyllabusTab({ detail }: { detail: CourseDetailModel }) {
  const { courseActions } = useKFlow();
  const { course } = detail;
  const [title, setTitle] = useState("");
  const [summary, setSummary] = useState("");
  const [topicsRaw, setTopicsRaw] = useState("");
  const [sessions, setSessions] = useState(2);
  const [status, setStatus] = useState<"published" | "draft">("published");

  if (!course) return null;

  return (
    <div className="space-y-4">
      <AdminPanel
        title={`Course syllabus (${course.syllabus.length} modules)`}
        sub="Modules, session counts and topic breakdowns."
      >
        {course.syllabus.length === 0 ? (
          <EmptyState>No modules added yet. Add the first module below.</EmptyState>
        ) : (
          <div className="space-y-2.5">
            {course.syllabus.map((mod) => {
              const isDrop = course.enrolled > 0 && course.drop.m === mod.order;
              return (
                <div
                  key={mod.id}
                  className="flex flex-wrap items-start gap-3 rounded-lg border border-line bg-col/40 px-3.5 py-3"
                >
                  <span className="flex h-6 w-6 shrink-0 items-center justify-center rounded bg-col font-mono text-[11px] font-semibold text-ink-2">
                    M{mod.order}
                  </span>
                  <div className="min-w-0 flex-1">
                    <div className="flex flex-wrap items-center gap-2">
                      <span className="text-[13px] font-semibold text-ink">{mod.title}</span>
                      <span className="text-[11px] text-mute">{mod.sessions} sessions</span>
                      {mod.status === "draft" ? <Pill tone="warn">Draft</Pill> : null}
                      {isDrop ? <Pill tone="danger">Highest drop-off</Pill> : null}
                    </div>
                    <p className="mt-1 text-[12px] text-ink-2">{mod.summary}</p>
                    {mod.topics.length > 0 ? (
                      <div className="mt-2 flex flex-wrap gap-1.5">
                        {mod.topics.map((topic) => (
                          <span key={topic} className="rounded bg-card px-2 py-0.5 text-[11px] text-mute border border-line">
                            {topic}
                          </span>
                        ))}
                      </div>
                    ) : null}
                  </div>
                  <Button
                    size="sm"
                    variant="ghost"
                    onClick={() => courseActions.removeSyllabusModule(course.id, mod.id)}
                  >
                    Remove
                  </Button>
                </div>
              );
            })}
          </div>
        )}
      </AdminPanel>

      <AdminPanel title="Add syllabus module" sub="Append a new module to the course curriculum.">
        <div className="grid gap-3 sm:grid-cols-3">
          <label className="block sm:col-span-2">
            <AdminLabel>Module title</AdminLabel>
            <input
              value={title}
              onChange={(e) => setTitle(e.target.value)}
              placeholder="e.g. Prompt evaluation & guardrails"
              className={`${panelInputClass} w-full`}
            />
          </label>
          <div className="grid grid-cols-2 gap-2">
            <label className="block">
              <AdminLabel>Sessions</AdminLabel>
              <input
                type="number"
                min={1}
                value={sessions}
                onChange={(e) => setSessions(Number(e.target.value) || 1)}
                className={`${panelInputClass} w-full`}
              />
            </label>
            <label className="block">
              <AdminLabel>Status</AdminLabel>
              <select
                value={status}
                onChange={(e) => setStatus(e.target.value as "published" | "draft")}
                className={`${panelInputClass} w-full`}
              >
                <option value="published">Published</option>
                <option value="draft">Draft</option>
              </select>
            </label>
          </div>
        </div>
        <div className="mt-3 grid gap-3 sm:grid-cols-2">
          <label className="block">
            <AdminLabel>Summary</AdminLabel>
            <textarea
              value={summary}
              onChange={(e) => setSummary(e.target.value)}
              placeholder="What learners will build or master in this module"
              className={`${panelTextareaClass} w-full`}
            />
          </label>
          <label className="block">
            <AdminLabel hint="comma-separated">Topics</AdminLabel>
            <textarea
              value={topicsRaw}
              onChange={(e) => setTopicsRaw(e.target.value)}
              placeholder="Concept walkthrough, Live lab, Quiz"
              className={`${panelTextareaClass} w-full`}
            />
          </label>
        </div>
        <div className="mt-3">
          <Button
            variant="pri"
            size="sm"
            onClick={() => {
              courseActions.addSyllabusModule(course.id, {
                title,
                summary,
                topics: topicsRaw.split(","),
                sessions,
                status,
              });
              setTitle("");
              setSummary("");
              setTopicsRaw("");
            }}
          >
            + Add module
          </Button>
        </div>
      </AdminPanel>
    </div>
  );
}
