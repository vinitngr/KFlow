"use client";

import { useRef, useState } from "react";
import { useAuth } from "@/hooks/use-auth";
import { useConfirm } from "@/hooks/use-confirm";
import { useKFlow } from "@/hooks/use-kflow";
import type { CourseDetailModel } from "@/hooks/use-course-detail";
import { canManageTeam } from "@/lib/roles";
import {
  AdminLabel,
  AdminPanel,
  panelInputClass,
  panelTextareaClass,
} from "@/components/course/course-ui";
import { Button } from "@/components/ui/primitives";

export function SettingsTab({ detail }: { detail: CourseDetailModel }) {
  const { user } = useAuth();
  const { courseActions } = useKFlow();
  const { confirm, dialog } = useConfirm();
  const { course } = detail;
  const canManage = canManageTeam(user?.role ?? "");
  const fileInputRef = useRef<HTMLInputElement>(null);

  const [title, setTitle] = useState(course?.title ?? "");
  const [category, setCategory] = useState<"Tech" | "Non-tech">(
    course?.cat === "Non-tech" ? "Non-tech" : "Tech",
  );
  const [mode, setMode] = useState<"Online" | "Remote live">(
    course?.mode === "Online" ? "Online" : "Remote live",
  );
  const [level, setLevel] = useState(course?.level ?? "");
  const [language, setLanguage] = useState(course?.language ?? "");
  const [instructor, setInstructor] = useState(course?.instructor ?? "");
  const [price, setPrice] = useState(String(course?.price ?? 0));
  const [seats, setSeats] = useState(String(course?.seats ?? 0));
  const [durationWeeks, setDurationWeeks] = useState(String(course?.durationWeeks ?? 0));
  const [tagsRaw, setTagsRaw] = useState((course?.tags ?? []).join(", "));
  const [description, setDescription] = useState(course?.description ?? "");
  const [uploading, setUploading] = useState(false);
  const [removing, setRemoving] = useState(false);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState<string | null>(null);

  if (!course) return null;

  async function handleUpload(file: File) {
    if (!course || uploading) return;
    setUploading(true);
    setError(null);
    try {
      await courseActions.uploadBanner(course.id, file);
    } finally {
      setUploading(false);
    }
  }

  async function handleRemoveBanner() {
    if (!course || removing) return;
    const ok = await confirm({
      title: "Remove the cover image?",
      message: "The course card and detail page will fall back to the category placeholder. This can't be undone.",
      confirmLabel: "Remove cover image",
      danger: true,
    });
    if (!ok) return;
    setRemoving(true);
    try {
      await courseActions.removeBanner(course.id);
    } finally {
      setRemoving(false);
    }
  }

  async function handleSave() {
    if (!course || saving) return;
    if (!title.trim()) {
      setError("Course title is required.");
      return;
    }
    setSaving(true);
    setError(null);
    try {
      const saved = await courseActions.updateCourse(course.id, {
        title,
        category,
        mode,
        level,
        language,
        instructor,
        description,
        tags: tagsRaw.split(","),
        price: Math.max(0, Number(price) || 0),
        seats: Math.max(0, Number(seats) || 0),
        durationWeeks: Math.max(0, Number(durationWeeks) || 0),
      });
      if (saved) {
        setTagsRaw(
          tagsRaw
            .split(",")
            .map((tag) => tag.trim())
            .filter(Boolean)
            .join(", "),
        );
      }
    } finally {
      setSaving(false);
    }
  }

  const busy = uploading || removing || saving;

  return (
    <div className="space-y-4">
      <AdminPanel
        title="Cover image"
        sub="Shown on the course card and detail page. PNG, JPEG or WebP, up to 2 MB."
      >
        <div className="flex flex-col gap-4 sm:flex-row sm:items-start">
          <div className="relative aspect-[16/7] w-full max-w-[420px] flex-none overflow-hidden rounded-lg border border-line bg-gradient-to-br from-brand-bg via-col/50 to-col">
            {course.bannerUrl ? (
              <img
                key={course.bannerUrl}
                src={course.bannerUrl}
                alt={`${course.title} cover`}
                className="h-full w-full object-cover"
              />
            ) : (
              <div className="grid h-full place-items-center text-[11px] font-semibold tracking-[0.14em] text-ink-2 uppercase">
                {course.cat}
              </div>
            )}
          </div>
          <div className="flex min-w-0 flex-col items-start gap-2">
            <input
              ref={fileInputRef}
              type="file"
              accept="image/png,image/jpeg,image/webp"
              className="hidden"
              disabled={!canManage || busy}
              onChange={(e) => {
                const file = e.target.files?.[0];
                if (file) void handleUpload(file);
                e.target.value = "";
              }}
            />
            <Button
              size="sm"
              variant="pri"
              disabled={!canManage || busy}
              onClick={() => fileInputRef.current?.click()}
            >
              {uploading ? "Uploading…" : course.bannerUrl ? "Change cover image" : "Upload cover image"}
            </Button>
            {course.bannerUrl ? (
              <Button
                size="sm"
                variant="ghost"
                disabled={!canManage || busy}
                onClick={() => void handleRemoveBanner()}
              >
                {removing ? "Removing…" : "Remove cover image"}
              </Button>
            ) : null}
            <p className="max-w-[300px] text-[11.5px] leading-relaxed text-mute">
              Keep the subject near the centre; cards crop the image to a wide banner.
            </p>
            {!canManage ? (
              <p className="text-[11.5px] text-mute">Only Admins and Owners can edit course settings.</p>
            ) : null}
          </div>
        </div>
      </AdminPanel>

      <AdminPanel
        title="Course details"
        sub="Catalog metadata used on the dashboard, storefront and Kipps course lookups."
      >
        <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
          <label className="block sm:col-span-2 lg:col-span-1">
            <AdminLabel>Title</AdminLabel>
            <input
              value={title}
              disabled={!canManage || saving}
              onChange={(e) => setTitle(e.target.value)}
              className={`${panelInputClass} w-full`}
            />
          </label>
          <label className="block">
            <AdminLabel>Category</AdminLabel>
            <select
              value={category}
              disabled={!canManage || saving}
              onChange={(e) => setCategory(e.target.value as "Tech" | "Non-tech")}
              className={`${panelInputClass} w-full`}
            >
              <option value="Tech">Tech</option>
              <option value="Non-tech">Non-tech</option>
            </select>
          </label>
          <label className="block">
            <AdminLabel>Format</AdminLabel>
            <select
              value={mode}
              disabled={!canManage || saving}
              onChange={(e) => setMode(e.target.value as "Online" | "Remote live")}
              className={`${panelInputClass} w-full`}
            >
              <option value="Remote live">Remote live</option>
              <option value="Online">Online</option>
            </select>
          </label>
          <label className="block">
            <AdminLabel>Level</AdminLabel>
            <input
              value={level}
              disabled={!canManage || saving}
              onChange={(e) => setLevel(e.target.value)}
              placeholder="Beginner / Intermediate / Advanced"
              className={`${panelInputClass} w-full`}
            />
          </label>
          <label className="block">
            <AdminLabel>Language</AdminLabel>
            <input
              value={language}
              disabled={!canManage || saving}
              onChange={(e) => setLanguage(e.target.value)}
              placeholder="e.g. English + Hindi"
              className={`${panelInputClass} w-full`}
            />
          </label>
          <label className="block">
            <AdminLabel>Instructor</AdminLabel>
            <input
              value={instructor}
              disabled={!canManage || saving}
              onChange={(e) => setInstructor(e.target.value)}
              placeholder="Instructor name"
              className={`${panelInputClass} w-full`}
            />
          </label>
          <label className="block">
            <AdminLabel hint="INR">Price</AdminLabel>
            <input
              type="number"
              min={0}
              value={price}
              disabled={!canManage || saving}
              onChange={(e) => setPrice(e.target.value)}
              className={`${panelInputClass} w-full`}
            />
          </label>
          <label className="block">
            <AdminLabel>Seats</AdminLabel>
            <input
              type="number"
              min={0}
              value={seats}
              disabled={!canManage || saving}
              onChange={(e) => setSeats(e.target.value)}
              className={`${panelInputClass} w-full`}
            />
          </label>
          <label className="block">
            <AdminLabel>Duration (weeks)</AdminLabel>
            <input
              type="number"
              min={0}
              value={durationWeeks}
              disabled={!canManage || saving}
              onChange={(e) => setDurationWeeks(e.target.value)}
              className={`${panelInputClass} w-full`}
            />
          </label>
          <label className="block sm:col-span-2 lg:col-span-3">
            <AdminLabel hint="comma-separated">Tags</AdminLabel>
            <input
              value={tagsRaw}
              disabled={!canManage || saving}
              onChange={(e) => setTagsRaw(e.target.value)}
              placeholder="Live cohort, WhatsApp support"
              className={`${panelInputClass} w-full`}
            />
          </label>
          <label className="block sm:col-span-2 lg:col-span-3">
            <AdminLabel>Description</AdminLabel>
            <textarea
              rows={5}
              value={description}
              disabled={!canManage || saving}
              onChange={(e) => setDescription(e.target.value)}
              placeholder="What learners will cover, who it is for and what they leave with."
              className={`${panelTextareaClass} w-full`}
            />
          </label>
        </div>

        {error ? (
          <div className="mt-3 rounded-lg border border-danger bg-danger-bg px-3 py-2 text-[12.5px] text-danger">
            {error}
          </div>
        ) : null}

        <div className="mt-4 flex items-center justify-end gap-2 border-t border-line pt-3">
          <Button
            variant="pri"
            disabled={!canManage || busy}
            onClick={() => void handleSave()}
          >
            {saving ? "Saving…" : "Save changes"}
          </Button>
        </div>
      </AdminPanel>
      {dialog}
    </div>
  );
}
