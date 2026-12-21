"use client";

import { useState } from "react";
import { useRouter } from "next/navigation";
import { useKFlow } from "@/hooks/use-kflow";
import { sendCourseLaunch } from "@/lib/demand-api";
import { addWeeks, todayISO } from "@/lib/course-schedule";
import type {
  CourseBatchInput,
  CourseCreatePayload,
  CourseDemoInput,
  SyllabusModuleInput,
  Weekday,
} from "@/lib/types";

function makeDefaultBatch(today: string, durationWeeks: number, index: number): CourseBatchInput {
  return {
    name: index === 0 ? "Evening Cohort" : `Batch ${index + 1}`,
    capacity: 30,
    mentor: "",
    schedule: {
      startDate: today,
      endDate: addWeeks(today, durationWeeks),
      days: [1, 3, 5],
      startTime: index === 0 ? "19:30" : "10:00",
      durationMinutes: 75,
      timezone: "Asia/Kolkata",
      meetUrl: `https://meet.google.com/kflow-b${index + 1}`,
      holidays: [],
    },
  };
}

export function useNewCourseForm(demandId: string | null) {
  const router = useRouter();
  const { dById, courseActions, toast } = useKFlow();
  const demand = demandId ? dById(demandId) : undefined;
  const today = todayISO();

  const [title, setTitle] = useState(demand?.topic ?? "");
  const [bannerFile, setBannerFile] = useState<File | null>(null);
  const [category, setCategory] = useState<"Tech" | "Non-tech">(
    demand?.cat === "Non-tech" ? "Non-tech" : "Tech",
  );
  const [mode, setMode] = useState<"Online" | "Remote live">(
    demand?.mode === "Online" ? "Online" : "Remote live",
  );
  const [level, setLevel] = useState("Intermediate");
  const [language, setLanguage] = useState("English + Hindi");
  const [instructor, setInstructor] = useState("");
  const [price, setPrice] = useState(demand?.price ?? 2999);
  const [seats, setSeats] = useState(30);
  const [durationWeeks, setDurationWeeks] = useState(6);
  const [description, setDescription] = useState(demand?.ai ?? "");
  const [tagsRaw, setTagsRaw] = useState("Live cohort, WhatsApp support");

  const [batches, setBatches] = useState<CourseBatchInput[]>(() => [makeDefaultBatch(today, 6, 0)]);
  const [syllabus, setSyllabus] = useState<SyllabusModuleInput[]>([
    { title: "Foundations & setup", summary: "Core concepts and environment walkthrough.", topics: ["Orientation", "First exercise"], sessions: 2, status: "published" },
    { title: "Guided build", summary: "Hands-on project with mentor review.", topics: ["Live build", "Q&A"], sessions: 3, status: "published" },
  ]);
  const [demo, setDemo] = useState<CourseDemoInput>({
    enabled: true,
    maxPerLearner: 1,
    capacity: 25,
    meetUrl: "https://meet.google.com/kflow-demo",
    nextSession: `${today}T18:00`,
  });
  const [assets, setAssets] = useState<{ name: string; kind: string }[]>([
    { name: "Course-syllabus.pdf", kind: "PDF" },
  ]);
  const [submitting, setSubmitting] = useState(false);
  const [notifyOnPublish, setNotifyOnPublish] = useState(false);
  const [selectedRecipients, setSelectedRecipients] = useState<string[]>([]);
  const [earlyBirdUntil, setEarlyBirdUntil] = useState("");

  function addBatch() {
    setBatches((prev) => [...prev, makeDefaultBatch(today, durationWeeks, prev.length)]);
  }

  function removeBatch(idx: number) {
    setBatches((prev) => (prev.length > 1 ? prev.filter((_, i) => i !== idx) : prev));
  }

  function updateBatch(idx: number, patch: Partial<CourseBatchInput>) {
    setBatches((prev) => prev.map((b, i) => (i === idx ? { ...b, ...patch } : b)));
  }

  function toggleBatchWeekday(idx: number, day: Weekday) {
    setBatches((prev) =>
      prev.map((b, i) => {
        if (i !== idx) return b;
        const exists = b.schedule.days.includes(day);
        const days = exists
          ? b.schedule.days.filter((d) => d !== day)
          : [...b.schedule.days, day].sort((a, c) => a - c);
        if (days.length === 0) return b;
        return { ...b, schedule: { ...b.schedule, days } };
      }),
    );
  }

  function updateBatchSchedule(idx: number, patch: Partial<CourseBatchInput["schedule"]>) {
    setBatches((prev) =>
      prev.map((b, i) => (i === idx ? { ...b, schedule: { ...b.schedule, ...patch } } : b)),
    );
  }

  function addModule() {
    setSyllabus((prev) => [
      ...prev,
      { title: "", summary: "", topics: [], sessions: 2, status: "draft" },
    ]);
  }

  function removeModule(idx: number) {
    setSyllabus((prev) => (prev.length > 1 ? prev.filter((_, i) => i !== idx) : prev));
  }

  function updateModule(idx: number, patch: Partial<SyllabusModuleInput>) {
    setSyllabus((prev) => prev.map((m, i) => (i === idx ? { ...m, ...patch } : m)));
  }

  function addAsset(name: string, kind: string) {
    if (!name.trim()) return;
    setAssets((prev) => [...prev, { name: name.trim(), kind }]);
  }

  function removeAsset(idx: number) {
    setAssets((prev) => prev.filter((_, i) => i !== idx));
  }

  async function submit(publish: boolean) {
    if (submitting) return;
    if (publish && notifyOnPublish && (!bannerFile || !earlyBirdUntil || selectedRecipients.length === 0)) {
      toast("Complete launch details", "Choose learners, a banner image and an early-bird end date.");
      return;
    }
    const payload: CourseCreatePayload = {
      title: title.trim() || "Untitled course",
      category,
      mode,
      level,
      language,
      instructor: instructor.trim() || "Lead Instructor",
      description: description.trim(),
      tags: tagsRaw.split(",").map((t) => t.trim()).filter(Boolean),
      price: Math.max(0, Number(price) || 0),
      seats: Math.max(1, Number(seats) || 30),
      durationWeeks: Math.max(1, Number(durationWeeks) || 6),
      batches,
      syllabus: syllabus.filter((m) => m.title.trim()),
      demo,
      assets,
      demandId: demand?.id ?? null,
    };
    setSubmitting(true);
    try {
      const created = await courseActions.createCourse(payload, publish);
      // The form stays on screen when the API rejects the payload; the toast
      // carries the server's message.
      if (created) {
        // A failed banner upload must not lose the course — the toast from
        // the slice explains it and the banner can be re-uploaded later.
        if (bannerFile) {
          try {
            await courseActions.uploadBanner(created.id, bannerFile);
          } catch {
            // uploadBanner already surfaced the error.
          }
        }
        if (publish && demand && notifyOnPublish && selectedRecipients.length) {
          try {
            const result = await sendCourseLaunch(created.id, selectedRecipients, earlyBirdUntil);
            toast("Course launch sent", `${result.accepted} accepted · ${result.uncertain} need review`);
          } catch (error) {
            toast("Course published; notifications need attention", error instanceof Error ? error.message : "Open its demand topic to send later.");
          }
        }
        router.push(`/courses/${created.id}`);
      }
    } finally {
      setSubmitting(false);
    }
  }

  return {
    demand,
    submitting,
    notifyOnPublish, setNotifyOnPublish,
    selectedRecipients, setSelectedRecipients,
    earlyBirdUntil, setEarlyBirdUntil,
    title, setTitle,
    bannerFile, setBannerFile,
    category, setCategory,
    mode, setMode,
    level, setLevel,
    language, setLanguage,
    instructor, setInstructor,
    price, setPrice,
    seats, setSeats,
    durationWeeks, setDurationWeeks,
    description, setDescription,
    tagsRaw, setTagsRaw,
    batches, addBatch, removeBatch, updateBatch, toggleBatchWeekday, updateBatchSchedule,
    syllabus, addModule, removeModule, updateModule,
    demo, setDemo,
    assets, addAsset, removeAsset,
    submit,
  };
}
