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

const FILE_KINDS = ["PDF", "Slides", "Video", "Doc", "Link"];

/** Register a course asset from a popup instead of the inline row. */
export function AddAssetModal({ detail, onClose }: { detail: CourseDetailModel; onClose: () => void }) {
  const { courseActions } = useKFlow();
  const { course } = detail;
  const [fileName, setFileName] = useState("");
  const [description, setDescription] = useState("");
  const [fileKind, setFileKind] = useState("PDF");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  if (!course) return null;

  async function submit() {
    if (busy || !course) return;
    if (!fileName.trim()) {
      setError("Give the file a name.");
      return;
    }
    setBusy(true);
    setError(null);
    const ok = await courseActions.addCourseFile(course.id, fileName, fileKind, description);
    setBusy(false);
    if (ok) onClose();
  }

  return (
    <CourseModal
      label="Assets"
      title="Add course asset"
      sub="Registering a file makes it visible to admins; content indexing arrives with the knowledge base."
      onClose={onClose}
    >
      <>
        <div className="grid gap-3 px-[22px]">
          <div className="grid gap-[5px]">
            <label className={modalLabelCls}>File name</label>
            <input value={fileName} onChange={(e) => setFileName(e.target.value)} placeholder="e.g. Week-2-cheatsheet.pdf" className={modalInputCls} />
          </div>
          <div className="grid gap-[5px]">
            <label className={modalLabelCls}>What is it for?</label>
            <textarea
              value={description}
              onChange={(e) => setDescription(e.target.value)}
              placeholder='e.g. "Week 2 practice worksheet on joins — hand out after the live lab"'
              className={modalTextareaCls}
            />
          </div>
          <div className="grid gap-[5px]">
            <label className={modalLabelCls}>Kind</label>
            <select value={fileKind} onChange={(e) => setFileKind(e.target.value)} className={modalInputCls}>
              {FILE_KINDS.map((k) => (
                <option key={k} value={k}>{k}</option>
              ))}
            </select>
          </div>
        </div>
        {error ? <div className="mx-[22px] mt-3 rounded-lg border border-danger bg-danger-bg px-3 py-2 text-[12.5px] text-danger">{error}</div> : null}
        <div className="sticky bottom-0 mt-4 flex flex-none items-center justify-end gap-2 border-t border-line bg-card px-[22px] py-3.5">
          <Button onClick={onClose}>Cancel</Button>
          <Button variant="pri" disabled={busy} onClick={() => void submit()}>
            {busy ? "Saving…" : "Add asset"}
          </Button>
        </div>
      </>
    </CourseModal>
  );
}
