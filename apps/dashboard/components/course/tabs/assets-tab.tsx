"use client";

import { useState } from "react";
import { useAuth } from "@/hooks/use-auth";
import { useKFlow } from "@/hooks/use-kflow";
import type { CourseDetailModel } from "@/hooks/use-course-detail";
import { canManageTeam } from "@/lib/roles";
import { AdminLabel, AdminPanel, EmptyState, panelInputClass, panelTextareaClass } from "@/components/course/course-ui";
import { Button, Lozenge, Pill } from "@/components/ui/primitives";

const FILE_KINDS = ["PDF", "Slides", "Video", "Workbook", "Recording"];

export function AssetsTab({ detail }: { detail: CourseDetailModel }) {
  const { user } = useAuth();
  const { courseActions } = useKFlow();
  const canManageCourses = canManageTeam(user?.role ?? "");
  const { course } = detail;

  const [fileName, setFileName] = useState("");
  const [fileKind, setFileKind] = useState("PDF");

  const [audience, setAudience] = useState("all");
  const [subject, setSubject] = useState("");
  const [message, setMessage] = useState("");

  const [quickBatchId, setQuickBatchId] = useState(course?.batches[0]?.id ?? "");
  const [quickTime, setQuickTime] = useState(course?.batches[0]?.schedule.startTime ?? "19:30");
  const [quickMeetUrl, setQuickMeetUrl] = useState(course?.batches[0]?.schedule.meetUrl ?? "");

  if (!course) return null;

  const files = course.files ?? [];
  const selectedBatch = course.batches.find((b) => b.id === quickBatchId) ?? course.batches[0];

  return (
    <div className="space-y-4">
      <div className="grid gap-4 lg:grid-cols-2">
        <AdminPanel
          title={`Course assets (${files.length})`}
          sub="Reference PDFs and workbooks indexed for the Kipps AI assistant (mock)."
        >
          {files.length === 0 ? (
            <EmptyState>No assets uploaded yet. Add a syllabus PDF or workbook below.</EmptyState>
          ) : (
            <div className="space-y-2">
              {files.map((file) => (
                <div
                  key={file.id}
                  className="flex items-center gap-2.5 rounded-lg border border-line bg-col/40 px-3 py-2 text-[12.5px]"
                >
                  <Lozenge tone="neutral">{file.kind}</Lozenge>
                  <div className="min-w-0 flex-1">
                    <div className="truncate font-medium text-ink">{file.name}</div>
                    <div className="text-[11px] text-mute">{file.size} · {file.chunks} AI chunks</div>
                  </div>
                  {file.status === "pending" ? <Pill tone="warn">pending</Pill> : null}
                  <Button
                    size="sm"
                    variant="ghost"
                    onClick={() => courseActions.removeCourseFile(course.id, file.id)}
                  >
                    Remove
                  </Button>
                </div>
              ))}
            </div>
          )}

          <div className="mt-4 flex flex-wrap items-end gap-2 border-t border-line pt-3.5">
            <label className="min-w-[180px] flex-1">
              <AdminLabel>Upload / add file (mock)</AdminLabel>
              <input
                value={fileName}
                onChange={(e) => setFileName(e.target.value)}
                placeholder="e.g. Week-2-cheatsheet.pdf"
                className={`${panelInputClass} w-full`}
              />
            </label>
            <label>
              <AdminLabel>Kind</AdminLabel>
              <select
                value={fileKind}
                onChange={(e) => setFileKind(e.target.value)}
                className={panelInputClass}
              >
                {FILE_KINDS.map((k) => (
                  <option key={k} value={k}>{k}</option>
                ))}
              </select>
            </label>
            <Button
              variant="pri"
              onClick={() => {
                courseActions.addCourseFile(course.id, fileName, fileKind);
                setFileName("");
              }}
            >
              + Add asset
            </Button>
          </div>
        </AdminPanel>

        <div className="space-y-4">
          <AdminPanel
            title="Bulk WhatsApp message"
            sub="Send an announcement or link update to everyone in this course or a single batch (mock)."
          >
            <div className="space-y-3">
              <div className="grid gap-3 sm:grid-cols-2">
                <label className="block">
                  <AdminLabel>Audience</AdminLabel>
                  <select
                    value={audience}
                    onChange={(e) => setAudience(e.target.value)}
                    className={`${panelInputClass} w-full`}
                  >
                    <option value="all">All enrolled ({course.learners.length})</option>
                    {course.batches.map((b) => (
                      <option key={b.id} value={b.id}>{b.name}</option>
                    ))}
                  </select>
                </label>
                <label className="block">
                  <AdminLabel>Subject / tag</AdminLabel>
                  <input
                    value={subject}
                    onChange={(e) => setSubject(e.target.value)}
                    placeholder="e.g. Tonight's Meet link"
                    className={`${panelInputClass} w-full`}
                  />
                </label>
              </div>
              <label className="block">
                <AdminLabel>Message</AdminLabel>
                <textarea
                  value={message}
                  onChange={(e) => setMessage(e.target.value)}
                  placeholder="Hi! Quick update for today's live session..."
                  className={`${panelTextareaClass} w-full`}
                />
              </label>
              <div className="flex flex-wrap items-center gap-2">
                <Button
                  variant="pri"
                  disabled={!canManageCourses}
                  onClick={() => {
                    const count = courseActions.sendCourseBroadcast(course.id, audience, subject, message);
                    if (count > 0) {
                      setSubject("");
                      setMessage("");
                    }
                  }}
                >
                  Send bulk WhatsApp (mock)
                </Button>
                <Button onClick={() => courseActions.nudge(course.id)}>
                  Nudge stalled learners
                </Button>
                {!canManageCourses ? (
                  <span className="text-[11.5px] text-mute">Bulk broadcast requires Admin or Owner role.</span>
                ) : null}
              </div>
            </div>
          </AdminPanel>

          {selectedBatch ? (
            <AdminPanel
              title="Quick update timing or Meet URL"
              sub="Update a batch's class start time or Google Meet link without opening the full schedule editor."
            >
              <div className="grid gap-3 sm:grid-cols-2">
                <label className="block">
                  <AdminLabel>Batch</AdminLabel>
                  <select
                    value={selectedBatch.id}
                    onChange={(e) => {
                      const next = course.batches.find((b) => b.id === e.target.value);
                      setQuickBatchId(e.target.value);
                      if (next) {
                        setQuickTime(next.schedule.startTime);
                        setQuickMeetUrl(next.schedule.meetUrl);
                      }
                    }}
                    className={`${panelInputClass} w-full`}
                  >
                    {course.batches.map((b) => (
                      <option key={b.id} value={b.id}>{b.name}</option>
                    ))}
                  </select>
                </label>
                <label className="block">
                  <AdminLabel>Start time</AdminLabel>
                  <input
                    type="time"
                    value={quickTime}
                    onChange={(e) => setQuickTime(e.target.value)}
                    className={`${panelInputClass} w-full`}
                  />
                </label>
              </div>
              <label className="mt-3 block">
                <AdminLabel>Google Meet URL</AdminLabel>
                <input
                  value={quickMeetUrl}
                  onChange={(e) => setQuickMeetUrl(e.target.value)}
                  className={`${panelInputClass} w-full`}
                />
              </label>
              <div className="mt-3">
                <Button
                  size="sm"
                  onClick={() =>
                    courseActions.updateBatchSchedule(course.id, selectedBatch.id, {
                      startTime: quickTime,
                      meetUrl: quickMeetUrl,
                    })
                  }
                >
                  Save timing &amp; URL
                </Button>
              </div>
            </AdminPanel>
          ) : null}
        </div>
      </div>
    </div>
  );
}
