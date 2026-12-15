"use client";

import { useState } from "react";
import { useKFlow } from "@/hooks/use-kflow";
import type { CourseDetailModel } from "@/hooks/use-course-detail";
import {
  CourseModal,
  modalInputCls,
  modalLabelCls,
} from "@/components/course/course-modal";
import { Button } from "@/components/ui/primitives";
import { todayISO } from "@/lib/course-schedule";
import type { CourseBatchInput } from "@/lib/types";

/** Create a batch from a popup instead of the inline panel at the page end. */
export function AddBatchModal({ detail, onClose }: { detail: CourseDetailModel; onClose: () => void }) {
  const { courseActions } = useKFlow();
  const { course } = detail;
  const [name, setName] = useState("");
  const [mentor, setMentor] = useState(course?.instructor ?? "");
  const [capacity, setCapacity] = useState(25);
  const [startTime, setStartTime] = useState("19:30");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  if (!course) return null;
  const today = todayISO();

  async function submit() {
    if (busy || !course) return;
    setBusy(true);
    setError(null);
    const input: CourseBatchInput = {
      name: name.trim() || `Batch ${course.batches.length + 1}`,
      mentor: mentor.trim() || course.instructor || "Unassigned",
      capacity: Math.max(1, capacity),
      schedule: {
        startDate: today,
        endDate: course.batches[0]?.schedule.endDate ?? today,
        days: [1, 3, 5],
        startTime,
        durationMinutes: 75,
        timezone: "Asia/Kolkata",
        meetUrl: `https://meet.google.com/${course.id.toLowerCase()}-b${course.batches.length + 1}`,
        holidays: [],
      },
    };
    const ok = await courseActions.addCourseBatch(course.id, input);
    setBusy(false);
    if (ok) onClose();
  }

  return (
    <CourseModal
      label="Batches"
      title="Add a new batch"
      sub="Create another time slot or cohort. You can edit the full calendar after it is created."
      onClose={onClose}
    >
      <>
        <div className="grid grid-cols-2 gap-3 px-[22px]">
          <div className="grid gap-[5px]">
            <label className={modalLabelCls}>Batch name</label>
            <input value={name} onChange={(e) => setName(e.target.value)} placeholder="e.g. Weekend Morning" className={modalInputCls} />
          </div>
          <div className="grid gap-[5px]">
            <label className={modalLabelCls}>Mentor</label>
            <input value={mentor} onChange={(e) => setMentor(e.target.value)} placeholder={course.instructor || "Mentor name"} className={modalInputCls} />
          </div>
          <div className="grid gap-[5px]">
            <label className={modalLabelCls}>Capacity</label>
            <input type="number" min={1} value={capacity} onChange={(e) => setCapacity(Number(e.target.value) || 20)} className={modalInputCls} />
          </div>
          <div className="grid gap-[5px]">
            <label className={modalLabelCls}>Start time</label>
            <input type="time" value={startTime} onChange={(e) => setStartTime(e.target.value)} className={modalInputCls} />
          </div>
        </div>
        {error ? <div className="mx-[22px] mt-3 rounded-lg border border-danger bg-danger-bg px-3 py-2 text-[12.5px] text-danger">{error}</div> : null}
        <div className="sticky bottom-0 mt-4 flex flex-none items-center justify-end gap-2 border-t border-line bg-card px-[22px] py-3.5">
          <Button onClick={onClose}>Cancel</Button>
          <Button variant="pri" disabled={busy} onClick={() => void submit()}>
            {busy ? "Saving…" : "Add batch"}
          </Button>
        </div>
      </>
    </CourseModal>
  );
}
