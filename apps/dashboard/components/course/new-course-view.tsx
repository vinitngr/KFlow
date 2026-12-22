"use client";

import { useState } from "react";
import Link from "next/link";
import { useAuth } from "@/hooks/use-auth";
import { useNewCourseForm } from "@/hooks/use-new-course-form";
import { canManageTeam } from "@/lib/roles";
import { AdminLabel, AdminPanel, panelInputClass, panelTextareaClass } from "@/components/course/course-ui";
import { Button, Lozenge, Toggle } from "@/components/ui/primitives";
import { Icon } from "@/components/ui/icons";
import { ALL_WEEKDAYS } from "@/lib/course-schedule";
import { LaunchRecipientPicker } from "@/components/course/launch-recipient-picker";

const LANGUAGES = ["English", "Hindi", "English + Hindi", "Tamil", "Telugu", "Kannada"];
const LEVELS = ["Beginner", "Intermediate", "Advanced", "All levels"];

export function NewCourseView({ demandId }: { demandId: string | null }) {
  const { user } = useAuth();
  const form = useNewCourseForm(demandId);
  const [assetName, setAssetName] = useState("");
  const [assetKind, setAssetKind] = useState("PDF");

  if (user && !canManageTeam(user.role)) {
    return (
      <div className="px-8 py-12">
        <div className="rounded-xl border border-line bg-card p-6 text-center">
          <h1 className="text-lg font-semibold">Admin access required</h1>
          <p className="mt-1 text-[13px] text-mute">
            Only an Owner or Admin can create new courses. Teachers and members can manage attendance and sessions on existing courses.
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

  return (
    <>
      <header className="px-8 pt-[22px]">
        <div className="flex items-center gap-1.5 text-xs text-mute">
          <Link href="/courses" className="hover:text-ink hover:underline">Courses</Link>
          <span>/</span>
          <span>New course</span>
        </div>
        <div className="mt-1.5 flex flex-wrap items-center gap-2.5">
          <h1 className="text-2xl font-semibold tracking-[-0.02em]">Create course</h1>
          {form.demand ? (
            <Lozenge tone="brand">From demand {form.demand.id} ({form.demand.wait} waiting)</Lozenge>
          ) : null}
        </div>
        <p className="mt-1 text-[13px] text-mute">
          Configure course metadata, language, batches, weekly calendar, syllabus, demo class limits and initial assets.
        </p>
      </header>

      <div className="mx-auto max-w-5xl space-y-4 px-8 pt-5 pb-14">
        <AdminPanel title="1. Course basics" sub="Core catalog details, language, pricing and instructor.">
          <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
            <label className="block sm:col-span-2">
              <AdminLabel>Course title</AdminLabel>
              <input
                value={form.title}
                onChange={(e) => form.setTitle(e.target.value)}
                placeholder="e.g. Applied AI Workflows for Ops Teams"
                className={`${panelInputClass} w-full`}
              />
            </label>
            <label className="block">
              <AdminLabel>Instructor / lead mentor</AdminLabel>
              <input
                value={form.instructor}
                onChange={(e) => form.setInstructor(e.target.value)}
                placeholder="e.g. Aarav Mehta"
                className={`${panelInputClass} w-full`}
              />
            </label>
            <label className="block">
              <AdminLabel>Banner image (optional, PNG/JPEG/WebP up to 2 MB)</AdminLabel>
              <input
                type="file"
                accept="image/png,image/jpeg,image/webp"
                onChange={(e) => form.setBannerFile(e.target.files?.[0] ?? null)}
                className="block w-full text-[12.5px] text-mute file:mr-3 file:rounded-md file:border-0 file:bg-col file:px-3 file:py-1.5 file:text-[12.5px] file:font-medium hover:file:bg-brand-bg"
              />
            </label>
            <label className="block">
              <AdminLabel>Category</AdminLabel>
              <select
                value={form.category}
                onChange={(e) => form.setCategory(e.target.value as "Tech" | "Non-tech")}
                className={`${panelInputClass} w-full`}
              >
                <option value="Tech">Tech</option>
                <option value="Non-tech">Non-tech</option>
              </select>
            </label>
            <label className="block">
              <AdminLabel>Delivery format</AdminLabel>
              <select
                value={form.mode}
                onChange={(e) => form.setMode(e.target.value as "Online" | "Remote live")}
                className={`${panelInputClass} w-full`}
              >
                <option value="Remote live">Live (Google Meet cohorts)</option>
                <option value="Online">Self-paced (Recorded + Q&amp;A)</option>
              </select>
            </label>
            <label className="block">
              <AdminLabel>Language</AdminLabel>
              <select
                value={form.language}
                onChange={(e) => form.setLanguage(e.target.value)}
                className={`${panelInputClass} w-full`}
              >
                {LANGUAGES.map((l) => (
                  <option key={l} value={l}>{l}</option>
                ))}
              </select>
            </label>
            <label className="block">
              <AdminLabel>Level</AdminLabel>
              <select
                value={form.level}
                onChange={(e) => form.setLevel(e.target.value)}
                className={`${panelInputClass} w-full`}
              >
                {LEVELS.map((l) => (
                  <option key={l} value={l}>{l}</option>
                ))}
              </select>
            </label>
            <label className="block">
              <AdminLabel>Price (INR)</AdminLabel>
              <input
                type="number"
                min={0}
                value={form.price}
                onChange={(e) => form.setPrice(Number(e.target.value) || 0)}
                className={`${panelInputClass} w-full`}
              />
            </label>
            <label className="block">
              <AdminLabel>Duration (weeks)</AdminLabel>
              <input
                type="number"
                min={1}
                value={form.durationWeeks}
                onChange={(e) => form.setDurationWeeks(Number(e.target.value) || 1)}
                className={`${panelInputClass} w-full`}
              />
            </label>
          </div>
          <div className="mt-3 grid gap-3 sm:grid-cols-2">
            <label className="block">
              <AdminLabel>Description</AdminLabel>
              <textarea
                value={form.description}
                onChange={(e) => form.setDescription(e.target.value)}
                placeholder="Who this course is for, outcomes and prerequisite skills..."
                className={`${panelTextareaClass} w-full`}
              />
            </label>
            <div className="space-y-3">
              <label className="block">
                <AdminLabel hint="comma-separated">Tags</AdminLabel>
                <input
                  value={form.tagsRaw}
                  onChange={(e) => form.setTagsRaw(e.target.value)}
                  className={`${panelInputClass} w-full`}
                />
              </label>
              <label className="block">
                <AdminLabel>Target seats across course</AdminLabel>
                <input
                  type="number"
                  min={1}
                  value={form.seats}
                  onChange={(e) => form.setSeats(Number(e.target.value) || 1)}
                  className={`${panelInputClass} w-full`}
                />
              </label>
            </div>
          </div>
        </AdminPanel>

        <AdminPanel
          title="2. Batches & class schedule"
          sub="Define one or more time-slot batches, running weekdays (unselected days stay greyed out) and Google Meet links."
          aside={<Button size="sm" onClick={form.addBatch}><Icon name="plus" size={14} />Add batch</Button>}
        >
          <div className="space-y-4">
            {form.batches.map((batch, idx) => (
              <div key={idx} className="rounded-lg border border-line bg-col/40 p-3.5">
                <div className="mb-3 flex items-center justify-between">
                  <span className="text-[12.5px] font-semibold">Batch {idx + 1}</span>
                  {form.batches.length > 1 ? (
                    <Button size="sm" variant="ghost" onClick={() => form.removeBatch(idx)}>
                      <Icon name="trash" size={14} />
                      Remove
                    </Button>
                  ) : null}
                </div>
                <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
                  <label className="block">
                    <AdminLabel>Batch name</AdminLabel>
                    <input
                      value={batch.name}
                      onChange={(e) => form.updateBatch(idx, { name: e.target.value })}
                      className={`${panelInputClass} w-full`}
                    />
                  </label>
                  <label className="block">
                    <AdminLabel>Mentor</AdminLabel>
                    <input
                      value={batch.mentor}
                      onChange={(e) => form.updateBatch(idx, { mentor: e.target.value })}
                      placeholder={form.instructor || "Same as instructor"}
                      className={`${panelInputClass} w-full`}
                    />
                  </label>
                  <label className="block">
                    <AdminLabel>Capacity</AdminLabel>
                    <input
                      type="number"
                      min={1}
                      value={batch.capacity}
                      onChange={(e) => form.updateBatch(idx, { capacity: Number(e.target.value) || 1 })}
                      className={`${panelInputClass} w-full`}
                    />
                  </label>
                  <label className="block">
                    <AdminLabel>Start time</AdminLabel>
                    <input
                      type="time"
                      value={batch.schedule.startTime}
                      onChange={(e) => form.updateBatchSchedule(idx, { startTime: e.target.value })}
                      className={`${panelInputClass} w-full`}
                    />
                  </label>
                  <label className="block">
                    <AdminLabel>Start date</AdminLabel>
                    <input
                      type="date"
                      value={batch.schedule.startDate}
                      onChange={(e) => form.updateBatchSchedule(idx, { startDate: e.target.value })}
                      className={`${panelInputClass} w-full`}
                    />
                  </label>
                  <label className="block">
                    <AdminLabel>End date</AdminLabel>
                    <input
                      type="date"
                      value={batch.schedule.endDate}
                      onChange={(e) => form.updateBatchSchedule(idx, { endDate: e.target.value })}
                      className={`${panelInputClass} w-full`}
                    />
                  </label>
                  <label className="block sm:col-span-2">
                    <AdminLabel>Google Meet URL</AdminLabel>
                    <input
                      value={batch.schedule.meetUrl}
                      onChange={(e) => form.updateBatchSchedule(idx, { meetUrl: e.target.value })}
                      className={`${panelInputClass} w-full`}
                    />
                  </label>
                </div>
                <div className="mt-3">
                  <AdminLabel>Running weekdays</AdminLabel>
                  <div className="flex flex-wrap gap-1.5">
                    {ALL_WEEKDAYS.map((day) => {
                      const active = batch.schedule.days.includes(day.id);
                      return (
                        <button
                          key={day.id}
                          type="button"
                          onClick={() => form.toggleBatchWeekday(idx, day.id)}
                          className={`rounded-md border px-2.5 py-1 text-[11.5px] font-medium ${
                            active ? "border-brand/40 bg-brand-bg text-brand" : "border-line bg-card text-mute"
                          }`}
                        >
                          {day.short}
                        </button>
                      );
                    })}
                  </div>
                </div>
              </div>
            ))}
          </div>
        </AdminPanel>

        <AdminPanel
          title="3. Syllabus modules"
          sub="Outline the modules and session counts."
          aside={<Button size="sm" onClick={form.addModule}>+ Add module</Button>}
        >
          <div className="space-y-3">
            {form.syllabus.map((mod, idx) => (
              <div key={idx} className="grid gap-3 rounded-lg border border-line bg-col/40 p-3 sm:grid-cols-4">
                <label className="block sm:col-span-2">
                  <AdminLabel>Module {idx + 1} title</AdminLabel>
                  <input
                    value={mod.title}
                    onChange={(e) => form.updateModule(idx, { title: e.target.value })}
                    placeholder="Module title"
                    className={`${panelInputClass} w-full`}
                  />
                </label>
                <label className="block">
                  <AdminLabel>Sessions</AdminLabel>
                  <input
                    type="number"
                    min={1}
                    value={mod.sessions}
                    onChange={(e) => form.updateModule(idx, { sessions: Number(e.target.value) || 1 })}
                    className={`${panelInputClass} w-full`}
                  />
                </label>
                <div className="flex items-end justify-between gap-2">
                  <label className="flex-1">
                    <AdminLabel>Status</AdminLabel>
                    <select
                      value={mod.status}
                      onChange={(e) => form.updateModule(idx, { status: e.target.value as "published" | "draft" })}
                      className={`${panelInputClass} w-full`}
                    >
                      <option value="published">Published</option>
                      <option value="draft">Draft</option>
                    </select>
                  </label>
                  {form.syllabus.length > 1 ? (
                    <Button variant="ghost" onClick={() => form.removeModule(idx)}>×</Button>
                  ) : null}
                </div>
                <label className="block sm:col-span-4">
                  <AdminLabel>Summary</AdminLabel>
                  <input
                    value={mod.summary}
                    onChange={(e) => form.updateModule(idx, { summary: e.target.value })}
                    placeholder="Short outline of this module"
                    className={`${panelInputClass} w-full`}
                  />
                </label>
              </div>
            ))}
          </div>
        </AdminPanel>

        <div className="grid gap-4 lg:grid-cols-2">
          <AdminPanel
            title="4. Demo class rules"
            sub="Set the fixed per-learner demo cap used before admitting joiners."
            aside={
              <Toggle
                aria-label="Enable demo class"
                on={form.demo.enabled}
                onClick={() => form.setDemo({ ...form.demo, enabled: !form.demo.enabled })}
              />
            }
          >
            <div className="grid gap-3 sm:grid-cols-2">
              <label className="block">
                <AdminLabel>Max demos per learner</AdminLabel>
                <input
                  type="number"
                  min={1}
                  max={5}
                  value={form.demo.maxPerLearner}
                  onChange={(e) => form.setDemo({ ...form.demo, maxPerLearner: Number(e.target.value) || 1 })}
                  className={`${panelInputClass} w-full`}
                />
              </label>
              <label className="block">
                <AdminLabel>Demo capacity</AdminLabel>
                <input
                  type="number"
                  min={1}
                  value={form.demo.capacity}
                  onChange={(e) => form.setDemo({ ...form.demo, capacity: Number(e.target.value) || 20 })}
                  className={`${panelInputClass} w-full`}
                />
              </label>
              <label className="block">
                <AdminLabel>Next demo session</AdminLabel>
                <input
                  type="datetime-local"
                  value={form.demo.nextSession}
                  onChange={(e) => form.setDemo({ ...form.demo, nextSession: e.target.value })}
                  className={`${panelInputClass} w-full`}
                />
              </label>
              <label className="block">
                <AdminLabel>Demo Meet URL</AdminLabel>
                <input
                  value={form.demo.meetUrl}
                  onChange={(e) => form.setDemo({ ...form.demo, meetUrl: e.target.value })}
                  className={`${panelInputClass} w-full`}
                />
              </label>
            </div>
          </AdminPanel>

          <AdminPanel
            title="5. Initial assets (mock)"
            sub="Files indexed for the Kipps WhatsApp assistant."
          >
            <div className="space-y-2">
              {form.assets.map((a, idx) => (
                <div key={idx} className="flex items-center gap-2 rounded-md border border-line bg-col/40 px-3 py-1.5 text-[12px]">
                  <Lozenge tone="brand">{a.kind}</Lozenge>
                  <span className="flex-1 truncate font-medium">{a.name}</span>
                  <Button size="sm" variant="ghost" onClick={() => form.removeAsset(idx)} aria-label={`Remove ${a.name}`} title="Remove">
                    <Icon name="trash" size={14} />
                  </Button>
                </div>
              ))}
            </div>
            <div className="mt-3 flex flex-wrap items-end gap-2">
              <label className="min-w-[180px] flex-1">
                <AdminLabel>File name</AdminLabel>
                <input
                  value={assetName}
                  onChange={(e) => setAssetName(e.target.value)}
                  placeholder="e.g. Starter-kit.pdf"
                  className={`${panelInputClass} w-full`}
                />
              </label>
              <label>
                <AdminLabel>Kind</AdminLabel>
                <select value={assetKind} onChange={(e) => setAssetKind(e.target.value)} className={panelInputClass}>
                  <option value="PDF">PDF</option>
                  <option value="Slides">Slides</option>
                  <option value="Workbook">Workbook</option>
                </select>
              </label>
              <Button
                onClick={() => {
                  form.addAsset(assetName, assetKind);
                  setAssetName("");
                }}
              >
                + Add
              </Button>
            </div>
          </AdminPanel>
        </div>

        {form.demand ? (
          <AdminPanel
            title="Launch announcement"
            sub="Invite people who asked for this course when you publish it. You can also send later from Demand."
            aside={<Toggle aria-label="Send launch announcement on publish" on={form.notifyOnPublish} onClick={() => form.setNotifyOnPublish(!form.notifyOnPublish)} />}
          >
            {form.notifyOnPublish ? (
              <div className="space-y-4">
                <LaunchRecipientPicker entries={form.demand.entries} selected={form.selectedRecipients} onChange={form.setSelectedRecipients} />
                <div className="grid gap-3 rounded-lg bg-col/50 p-3 sm:grid-cols-[220px_1fr] sm:items-end">
                  <label className="block">
                    <AdminLabel>Early-bird price ends</AdminLabel>
                    <input type="date" value={form.earlyBirdUntil} min={new Date().toISOString().slice(0, 10)} onChange={(event) => form.setEarlyBirdUntil(event.target.value)} className={`${panelInputClass} w-full`} />
                  </label>
                  <p className="text-[12px] leading-relaxed text-mute">The course banner is the image. The template includes each learner’s name and topic, plus the course title and current price.</p>
                </div>
              </div>
            ) : <p className="text-[12px] text-mute">Announcement off. Publishing will only make the course live.</p>}
          </AdminPanel>
        ) : null}

        <div className="flex flex-wrap items-center justify-end gap-2.5 pt-2">
          <Link href="/courses" className="mr-auto text-[13px] text-mute hover:text-ink">
            Cancel
          </Link>
          <Button onClick={() => form.submit(false)} disabled={form.submitting}>
            {form.submitting ? "Saving…" : "Save as draft"}
          </Button>
          <Button variant="pri" onClick={() => form.submit(true)} disabled={form.submitting}>
            {form.submitting ? "Saving…" : "Publish course live"}
          </Button>
        </div>
      </div>
    </>
  );
}
