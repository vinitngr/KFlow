"use client";

import { useState } from "react";
import { useKFlow } from "@/hooks/use-kflow";
import type { CourseDetailModel } from "@/hooks/use-course-detail";
import {
  CourseModal,
  modalInputCls,
  modalLabelCls,
  modalTextareaCls,
} from "@/components/course/course-modal";
import { Button } from "@/components/ui/primitives";

/** Append a syllabus module from a popup instead of the inline panel. */
export function AddModuleModal({ detail, onClose }: { detail: CourseDetailModel; onClose: () => void }) {
  const { courseActions } = useKFlow();
  const { course } = detail;
  const [title, setTitle] = useState("");
  const [summary, setSummary] = useState("");
  const [topicsRaw, setTopicsRaw] = useState("");
  const [sessions, setSessions] = useState(2);
  const [status, setStatus] = useState<"published" | "draft">("published");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  if (!course) return null;

  async function submit() {
    if (busy || !course) return;
    if (!title.trim()) {
      setError("Give the module a title.");
      return;
    }
    setBusy(true);
    setError(null);
    const ok = await courseActions.addSyllabusModule(course.id, {
      title,
      summary,
      topics: topicsRaw.split(","),
      sessions,
      status,
    });
    setBusy(false);
    if (ok) onClose();
  }

  return (
    <CourseModal
      label="Syllabus"
      title="Add syllabus module"
      sub="Append a new module to the course curriculum."
      onClose={onClose}
    >
      <>
        <div className="grid gap-3 px-[22px]">
          <div className="grid gap-[5px]">
            <label className={modalLabelCls}>Module title</label>
            <input value={title} onChange={(e) => setTitle(e.target.value)} placeholder="e.g. Prompt evaluation & guardrails" className={modalInputCls} />
          </div>
          <div className="grid grid-cols-2 gap-3">
            <div className="grid gap-[5px]">
              <label className={modalLabelCls}>Sessions</label>
              <input type="number" min={1} value={sessions} onChange={(e) => setSessions(Number(e.target.value) || 1)} className={modalInputCls} />
            </div>
            <div className="grid gap-[5px]">
              <label className={modalLabelCls}>Status</label>
              <select value={status} onChange={(e) => setStatus(e.target.value as "published" | "draft")} className={modalInputCls}>
                <option value="published">Published</option>
                <option value="draft">Draft</option>
              </select>
            </div>
          </div>
          <div className="grid gap-[5px]">
            <label className={modalLabelCls}>Summary</label>
            <textarea value={summary} onChange={(e) => setSummary(e.target.value)} placeholder="What learners will build or master in this module" className={modalTextareaCls} />
          </div>
          <div className="grid gap-[5px]">
            <label className={modalLabelCls}>Topics (comma-separated)</label>
            <textarea value={topicsRaw} onChange={(e) => setTopicsRaw(e.target.value)} placeholder="Concept walkthrough, Live lab, Quiz" className={modalTextareaCls} />
          </div>
        </div>
        {error ? <div className="mx-[22px] mt-3 rounded-lg border border-danger bg-danger-bg px-3 py-2 text-[12.5px] text-danger">{error}</div> : null}
        <div className="sticky bottom-0 mt-4 flex flex-none items-center justify-end gap-2 border-t border-line bg-card px-[22px] py-3.5">
          <Button onClick={onClose}>Cancel</Button>
          <Button variant="pri" disabled={busy} onClick={() => void submit()}>
            {busy ? "Saving…" : "Add module"}
          </Button>
        </div>
      </>
    </CourseModal>
  );
}
