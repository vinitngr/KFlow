"use client";

import { useState } from "react";
import { useKFlow } from "@/hooks/use-kflow";
import { useConfirm } from "@/hooks/use-confirm";
import type { CourseDetailModel } from "@/hooks/use-course-detail";
import type { SyllabusModule } from "@/lib/types";
import { AdminPanel, EmptyState } from "@/components/course/course-ui";
import { Button, Pill } from "@/components/ui/primitives";
import { AddModuleModal } from "@/components/course/modals/add-module-modal";

export function SyllabusTab({ detail }: { detail: CourseDetailModel }) {
  const { courseActions } = useKFlow();
  const { confirm, dialog } = useConfirm();
  const { course } = detail;
  const [showAdd, setShowAdd] = useState(false);

  if (!course) return null;

  async function handleRemove(mod: SyllabusModule) {
    if (!course) return;
    const ok = await confirm({
      title: `Remove module ${mod.order} "${mod.title}"?`,
      message: "The module and its topic breakdown are removed from the syllabus. This can't be undone.",
      confirmLabel: "Remove module",
      danger: true,
    });
    if (!ok) return;
    await courseActions.removeSyllabusModule(course.id, mod.id);
  }

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div>
          <h2 className="text-[14px] font-semibold">Course syllabus ({course.syllabus.length} modules)</h2>
          <p className="text-[12px] text-mute">Modules, session counts and topic breakdowns.</p>
        </div>
        <Button variant="pri" size="sm" onClick={() => setShowAdd(true)}>
          + Add module
        </Button>
      </div>

      {course.syllabus.length === 0 ? (
        <EmptyState>No modules added yet. Use “Add module” to create the first one.</EmptyState>
      ) : (
        <AdminPanel title="Modules" sub="Ordered as learners see them. Highest drop-off highlights where to improve.">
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
                    onClick={() => void handleRemove(mod)}
                  >
                    Remove
                  </Button>
                </div>
              );
            })}
          </div>
        </AdminPanel>
      )}

      {showAdd ? <AddModuleModal detail={detail} onClose={() => setShowAdd(false)} /> : null}
      {dialog}
    </div>
  );
}
