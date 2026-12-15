"use client";

import {
  formatDateShort,
  latestSessionOnOrBefore,
  toISODate,
  todayISO,
} from "@/lib/course-schedule";
import type {
  Course,
  CourseBatch,
  CourseBatchInput,
  CourseCreatePayload,
  CourseDemoSettings,
  CourseFile,
  CourseLearner,
  CourseSchedule,
} from "@/lib/types";
import type { Data as MockData } from "@/lib/mock-data";

type DataRef = { current: MockData };

export interface CourseActions {
  createCourse: (payload: CourseCreatePayload, publish: boolean) => Course;
  deleteCourse: (courseId: string) => void;
  publishCourse: (id: string) => void;
  nudge: (id: string) => void;
  addCourseFile: (courseId: string, name: string, kind: string) => void;
  removeCourseFile: (courseId: string, fileId: string) => void;
  addCourseBatch: (courseId: string, input: CourseBatchInput) => void;
  updateBatchDetails: (
    courseId: string,
    batchId: string,
    patch: Partial<Pick<CourseBatch, "name" | "capacity" | "mentor" | "status">>,
  ) => void;
  updateBatchSchedule: (courseId: string, batchId: string, patch: Partial<CourseSchedule>) => void;
  addBatchHoliday: (courseId: string, batchId: string, date: string, label: string) => void;
  removeBatchHoliday: (courseId: string, batchId: string, date: string) => void;
  addSyllabusModule: (
    courseId: string,
    input: { title: string; summary: string; topics: string[]; sessions: number; status: "published" | "draft" },
  ) => void;
  removeSyllabusModule: (courseId: string, moduleId: string) => void;
  assignLearnerToBatch: (courseId: string, learnerId: string, batchId: string | null) => void;
  setLearnerAttendance: (courseId: string, learnerId: string, date: string, mark: "present" | "absent" | "excused") => void;
  toggleLearnerAttendance: (courseId: string, learnerId: string, date: string) => void;
  syncMeetAttendance: (courseId: string, batchId: string) => void;
  sendCourseBroadcast: (courseId: string, audience: string, subject: string, message: string) => number;
  approveDemoJoiner: (courseId: string, joinerId: string, batchId?: string | null) => void;
  waitlistDemoJoiner: (courseId: string, joinerId: string) => void;
  rejectDemoJoiner: (courseId: string, joinerId: string) => void;
  markDemoAttended: (courseId: string, joinerId: string) => boolean;
  updateDemoSettings: (
    courseId: string,
    patch: Partial<Pick<CourseDemoSettings, "enabled" | "maxPerLearner" | "capacity" | "meetUrl" | "nextSession">>,
  ) => void;
}

interface SliceDeps {
  dataRef: DataRef;
  commit: (next: MockData) => void;
  toast: (msg: string, sub?: string) => void;
  me: string;
}

function replaceCourse(list: Course[], course: Course): Course[] {
  return list.map((c) => (c.id === course.id ? course : c));
}

function mapCourse(
  data: MockData,
  courseId: string,
  update: (course: Course) => Course,
): { data: MockData; course: Course } | null {
  const course = data.courses.find((c) => c.id === courseId);
  if (!course) return null;
  const next = update(course);
  return { data: { ...data, courses: replaceCourse(data.courses, next) }, course: next };
}

function mapBatch(
  course: Course,
  batchId: string,
  update: (batch: CourseBatch) => CourseBatch,
): Course | null {
  const batch = course.batches.find((b) => b.id === batchId);
  if (!batch) return null;
  return { ...course, batches: course.batches.map((b) => (b.id === batchId ? update(batch) : b)) };
}

export function useCourseSlice({ dataRef, commit, toast }: SliceDeps): CourseActions {
  const read = () => dataRef.current;

  function createCourse(payload: CourseCreatePayload, publish: boolean): Course {
    const d = read();
    const numeric = d.courses
      .map((c) => Number(c.id.replace(/\D/g, "")))
      .filter((n) => Number.isFinite(n));
    const nextNumber = (numeric.length ? Math.max(...numeric) : 0) + 1;
    const id = `CRS-${String(nextNumber).padStart(2, "0")}`;
    const batches: CourseBatch[] = payload.batches.map((batch, i) => ({
      id: `${id}-B${i + 1}`,
      name: batch.name.trim() || `Batch ${i + 1}`,
      schedule: batch.schedule,
      capacity: Math.max(1, Number(batch.capacity) || 20),
      mentor: batch.mentor.trim() || payload.instructor.trim() || "Unassigned",
      status: publish && i === 0 ? "active" : "enrolling",
    }));
    const files: CourseFile[] = payload.assets.map((asset, i) => ({
      id: `f${Date.now() % 100000}-${i + 1}`,
      name: asset.name.includes(".") ? asset.name : `${asset.name}.pdf`,
      kind: asset.kind,
      size: `${180 + i * 73} KB`,
      chunks: 8 + ((i * 17) % 40),
      status: "indexed",
    }));
    const syllabus = payload.syllabus.map((mod, i) => ({
      id: `${id}-M${i + 1}`,
      order: i + 1,
      title: mod.title.trim() || `Module ${i + 1}`,
      summary: mod.summary.trim() || "Module outline will be added soon.",
      topics: mod.topics.filter((t) => t.trim()),
      sessions: Math.max(1, Number(mod.sessions) || 2),
      status: mod.status,
    }));
    const course: Course = {
      id,
      title: payload.title.trim(),
      cat: payload.category,
      mode: payload.mode,
      price: Math.max(0, Number(payload.price) || 0),
      status: publish ? "Live" : "Draft",
      enrolled: 0,
      prog: 0,
      comp: 0,
      rating: 0,
      modules: syllabus.length || 1,
      drop: { m: 1, name: "" },
      dist: [0, 0, 0, 0],
      stalled: 0,
      demand: payload.demandId ?? null,
      files,
      description: payload.description.trim(),
      level: payload.level,
      language: payload.language,
      tags: payload.tags.filter((t) => t.trim()),
      instructor: payload.instructor.trim(),
      durationWeeks: Math.max(1, Number(payload.durationWeeks) || 4),
      seats: payload.seats || batches.reduce((n, b) => n + b.capacity, 0),
      batches,
      syllabus,
      learners: [],
      demo: {
        enabled: payload.demo.enabled,
        maxPerLearner: Math.max(1, Number(payload.demo.maxPerLearner) || 2),
        capacity: Math.max(1, Number(payload.demo.capacity) || 12),
        meetUrl: payload.demo.meetUrl.trim(),
        nextSession: payload.demo.nextSession,
        assigned: 0,
      },
      demoJoiners: [],
      lastMeetSyncAt: null,
    };

    let demand = d.demand;
    let log = d.log;
    if (payload.demandId) {
      const linked = d.demand.find((x) => x.id === payload.demandId);
      if (linked) {
        demand = d.demand.map((x) =>
          x.id === linked.id
            ? { ...x, status: publish ? ("live" as const) : ("building" as const), course: id }
            : x,
        );
        if (publish) {
          log = [
            {
              type: "broadcast",
              to: `${linked.wait} waitlisted learners`,
              subj: `${course.title} is live`,
              msg: `New ${course.mode.toLowerCase()} course live: ${course.title} at ₹${course.price.toLocaleString("en-IN")}. Tap to enrol. WhatsApp + email queued.`,
              ts: Date.now(),
              ref: linked.id,
            },
            ...log,
          ];
        }
      }
    }
    commit({ ...d, courses: [...d.courses, course], demand, log });
    toast(
      publish ? `${course.title} published` : `Draft created: ${course.title}`,
      publish ? "Course is live in the catalog" : "Publish it when content is ready",
    );
    return course;
  }

  function deleteCourse(courseId: string): void {
    const d = read();
    const course = d.courses.find((c) => c.id === courseId);
    if (!course) return;
    const demand = d.demand.map((x) =>
      x.course === courseId ? { ...x, course: null, status: "considering" as const } : x,
    );
    commit({
      ...d,
      courses: d.courses.filter((c) => c.id !== courseId),
      demand,
    });
    toast("Course deleted", course.title);
  }

  function publishCourse(courseId: string): void {
    const d = read();
    const course = d.courses.find((c) => c.id === courseId);
    if (!course) return;
    const demand = d.demand.find((x) => x.course === courseId || x.id === course.demand);
    let log = d.log;
    if (demand) {
      log = [
        {
          type: "broadcast",
          to: `${demand.wait} waitlisted learners`,
          subj: `${course.title} is live`,
          msg: `New ${course.mode.toLowerCase()} course live: ${course.title} at ₹${course.price.toLocaleString("en-IN")}. Tap to enrol. WhatsApp + email queued.`,
          ts: Date.now(),
          ref: demand.id,
        },
        ...log,
      ];
    }
    commit({
      ...d,
      courses: replaceCourse(d.courses, { ...course, status: "Live" }),
      demand: demand ? d.demand.map((x) => (x.id === demand.id ? { ...x, status: "live" as const, course: courseId } : x)) : d.demand,
      log,
    });
    toast(`${course.title} is live`, demand ? `Notifying ${demand.wait} people on the waitlist` : undefined);
  }

  function nudge(courseId: string): void {
    const d = read();
    const course = d.courses.find((c) => c.id === courseId);
    if (!course) return;
    const stalled = course.learners.filter((l) => l.status === "stalled").length || course.stalled;
    commit({
      ...d,
      log: [
        {
          type: "broadcast",
          to: `${stalled} stalled learners`,
          subj: `Nudge: ${course.title}`,
          msg: `Hi, you're ${Math.round(course.prog)}% through ${course.title}. Pick up where you left off. Your next module is waiting.`,
          ts: Date.now(),
          ref: course.id,
        },
        ...d.log,
      ],
    });
    toast(`Nudge queued for ${stalled} learners`, "WhatsApp reminder, no spam within 7 days");
  }

  function addCourseFile(courseId: string, name: string, kind: string): void {
    const d = read();
    const course = d.courses.find((c) => c.id === courseId);
    const trimmed = name.trim();
    if (!course || !trimmed) {
      toast("Pick a file name first");
      return;
    }
    const file: CourseFile = {
      id: `f${Date.now() % 100000}`,
      name: trimmed.includes(".") ? trimmed : `${trimmed}.pdf`,
      kind,
      size: `${(120 + Math.floor(Math.random() * 2200)).toLocaleString("en-IN")} KB`,
      chunks: 0,
      status: "pending",
    };
    commit({
      ...d,
      courses: replaceCourse(d.courses, { ...course, files: [...(course.files ?? []), file] }),
    });
    toast(`${file.name} queued for indexing`, "Mock upload — chunks will be searchable by the AI in a moment");
    setTimeout(() => {
      const res = mapCourse(read(), courseId, (cur) => ({
        ...cur,
        files: (cur.files ?? []).map((f) =>
          f.id === file.id ? { ...f, status: "indexed", chunks: 8 + Math.floor(Math.random() * 90) } : f,
        ),
      }));
      if (res) commit(res.data);
    }, 1200);
  }

  function removeCourseFile(courseId: string, fileId: string): void {
    const res = mapCourse(read(), courseId, (course) => {
      const file = (course.files ?? []).find((f) => f.id === fileId);
      if (file) toast(`${file.name} removed`, "Its chunks are no longer used for answers");
      return { ...course, files: (course.files ?? []).filter((f) => f.id !== fileId) };
    });
    if (res) commit(res.data);
  }

  function addCourseBatch(courseId: string, input: CourseBatchInput): void {
    const res = mapCourse(read(), courseId, (course) => {
      const batch: CourseBatch = {
        id: `${courseId}-B${Date.now() % 100000}`,
        name: input.name.trim() || `Batch ${course.batches.length + 1}`,
        schedule: input.schedule,
        capacity: Math.max(1, Number(input.capacity) || 20),
        mentor: input.mentor.trim() || course.instructor,
        status: "enrolling",
      };
      return { ...course, batches: [...course.batches, batch], seats: course.seats + batch.capacity };
    });
    if (!res) return;
    commit(res.data);
    toast("Batch added", "Assign learners from Progress → select a learner");
  }

  function updateBatchDetails(
    courseId: string,
    batchId: string,
    patch: Partial<Pick<CourseBatch, "name" | "capacity" | "mentor" | "status">>,
  ): void {
    const res = mapCourse(read(), courseId, (course) => {
      const next = mapBatch(course, batchId, (batch) => ({
        ...batch,
        ...patch,
        name: patch.name !== undefined ? patch.name.trim() || batch.name : batch.name,
        mentor: patch.mentor !== undefined ? patch.mentor.trim() || batch.mentor : batch.mentor,
        capacity: patch.capacity !== undefined ? Math.max(1, patch.capacity) : batch.capacity,
      }));
      return next ?? course;
    });
    if (!res) return;
    commit(res.data);
    toast("Batch updated");
  }

  function updateBatchSchedule(courseId: string, batchId: string, patch: Partial<CourseSchedule>): void {
    const res = mapCourse(read(), courseId, (course) => {
      const next = mapBatch(course, batchId, (batch) => ({
        ...batch,
        schedule: { ...batch.schedule, ...patch },
      }));
      return next ?? course;
    });
    if (!res) return;
    commit(res.data);
    if (patch.meetUrl !== undefined) toast("Meeting link updated", "Mock save — learners will get the new link once wired");
    else toast("Schedule updated", "Weekly off days are greyed out automatically");
  }

  function addBatchHoliday(courseId: string, batchId: string, date: string, label: string): void {
    if (!date) {
      toast("Pick a leave date first");
      return;
    }
    const res = mapCourse(read(), courseId, (course) => {
      const next = mapBatch(course, batchId, (batch) => {
        if (batch.schedule.holidays.some((h) => h.date === date)) return batch;
        return {
          ...batch,
          schedule: {
            ...batch.schedule,
            holidays: [...batch.schedule.holidays, { date, label: label.trim() || "Holiday" }].sort((a, b) =>
              a.date.localeCompare(b.date),
            ),
          },
        };
      });
      return next ?? course;
    });
    if (!res) return;
    commit(res.data);
    toast("Leave date added", `${formatDateShort(date)} is now greyed out`);
  }

  function removeBatchHoliday(courseId: string, batchId: string, date: string): void {
    const res = mapCourse(read(), courseId, (course) => {
      const next = mapBatch(course, batchId, (batch) => ({
        ...batch,
        schedule: {
          ...batch.schedule,
          holidays: batch.schedule.holidays.filter((h) => h.date !== date),
        },
      }));
      return next ?? course;
    });
    if (!res) return;
    commit(res.data);
    toast("Leave date removed");
  }

  function addSyllabusModule(
    courseId: string,
    input: { title: string; summary: string; topics: string[]; sessions: number; status: "published" | "draft" },
  ): void {
    if (!input.title.trim()) {
      toast("Give the module a title");
      return;
    }
    const res = mapCourse(read(), courseId, (course) => {
      const order = course.syllabus.length ? Math.max(...course.syllabus.map((m) => m.order)) + 1 : 1;
      const mod = {
        id: `${courseId}-M${Date.now() % 100000}`,
        order,
        title: input.title.trim(),
        summary: input.summary.trim() || "Module outline will be added soon.",
        topics: input.topics.map((t) => t.trim()).filter(Boolean),
        sessions: Math.max(1, Number(input.sessions) || 2),
        status: input.status,
      };
      return {
        ...course,
        modules: course.syllabus.length + 1,
        syllabus: [...course.syllabus, mod],
      };
    });
    if (!res) return;
    commit(res.data);
    toast("Module added", input.title.trim());
  }

  function removeSyllabusModule(courseId: string, moduleId: string): void {
    const res = mapCourse(read(), courseId, (course) => {
      const syllabus = course.syllabus
        .filter((m) => m.id !== moduleId)
        .map((m, i) => ({ ...m, order: i + 1 }));
      return { ...course, syllabus, modules: syllabus.length };
    });
    if (!res) return;
    commit(res.data);
    toast("Module removed");
  }

  function assignLearnerToBatch(courseId: string, learnerId: string, batchId: string | null): void {
    const res = mapCourse(read(), courseId, (course) => {
      const learner = course.learners.find((l) => l.id === learnerId);
      if (!learner) return course;
      return {
        ...course,
        learners: course.learners.map((l) => (l.id === learnerId ? { ...l, batchId } : l)),
      };
    });
    if (!res) return;
    commit(res.data);
    const batch = res.course.batches.find((b) => b.id === batchId);
    toast("Batch assignment updated", batch ? `${batch.name}` : "Learner is unassigned");
  }

  function setLearnerAttendance(
    courseId: string,
    learnerId: string,
    date: string,
    mark: "present" | "absent" | "excused",
  ): void {
    const res = mapCourse(read(), courseId, (course) => ({
      ...course,
      learners: course.learners.map((l) =>
        l.id === learnerId ? { ...l, attendance: { ...l.attendance, [date]: mark } } : l,
      ),
    }));
    if (!res) return;
    commit(res.data);
  }

  function toggleLearnerAttendance(courseId: string, learnerId: string, date: string): void {
    const order = ["present", "absent", "excused"] as const;
    const res = mapCourse(read(), courseId, (course) => ({
      ...course,
      learners: course.learners.map((l) => {
        if (l.id !== learnerId) return l;
        const current = l.attendance[date];
        const next = current ? order[(order.indexOf(current) + 1) % order.length] : "present";
        return { ...l, attendance: { ...l.attendance, [date]: next } };
      }),
    }));
    if (!res) return;
    commit(res.data);
  }

  function syncMeetAttendance(courseId: string, batchId: string): void {
    const d = read();
    const course = d.courses.find((c) => c.id === courseId);
    const batch = course?.batches.find((b) => b.id === batchId);
    if (!course || !batch) return;
    const today = todayISO();
    const date = latestSessionOnOrBefore(batch.schedule, today);
    if (!date) {
      toast("No session has run yet for this batch", "Schedule starts in the future");
      return;
    }
    const members = course.learners.filter((l) => l.batchId === batchId && l.status !== "dropped");
    if (!members.length) {
      toast("No learners in this batch yet", "Assign learners before syncing Meet attendance");
      return;
    }
    const res = mapCourse(d, courseId, (cur) => ({
      ...cur,
      learners: cur.learners.map((l) =>
        l.batchId === batchId && l.status !== "dropped"
          ? { ...l, attendance: { ...l.attendance, [date]: "present" as const }, lastActiveAt: today }
          : l,
      ),
      lastMeetSyncAt: new Date().toISOString(),
    }));
    if (!res) return;
    commit(res.data);
    toast(
      `Meet attendance synced · ${members.length} learners`,
      `${batch.name} · marked present for ${formatDateShort(date)} (mock Google Meet import)`,
    );
  }

  function resolveAudience(course: Course, audience: string): { count: number; label: string } {
    if (audience === "stalled") {
      return { count: course.learners.filter((l) => l.status === "stalled").length, label: "stalled learners" };
    }
    if (audience === "active") {
      return { count: course.learners.filter((l) => l.status === "active").length, label: "active learners" };
    }
    if (audience === "demo") {
      return {
        count: course.demoJoiners.filter((j) => j.status === "pending").length,
        label: "pending demo joiners",
      };
    }
    if (audience.startsWith("batch:")) {
      const batchId = audience.slice("batch:".length);
      const batch = course.batches.find((b) => b.id === batchId);
      return {
        count: course.learners.filter((l) => l.batchId === batchId).length,
        label: batch ? `${batch.name} learners` : "batch learners",
      };
    }
    return { count: course.learners.length, label: "all learners" };
  }

  function sendCourseBroadcast(courseId: string, audience: string, subject: string, message: string): number {
    const d = read();
    const course = d.courses.find((c) => c.id === courseId);
    if (!course) return 0;
    if (!message.trim()) {
      toast("Write the message first");
      return 0;
    }
    const { count, label } = resolveAudience(course, audience);
    if (!count) {
      toast("Nobody in that audience yet", "Pick a different group");
      return 0;
    }
    commit({
      ...d,
      log: [
        {
          type: "broadcast",
          to: `${count} ${label} · ${course.title}`,
          subj: subject.trim() || `${course.title} update`,
          msg: message.trim(),
          ts: Date.now(),
          ref: course.id,
        },
        ...d.log,
      ],
    });
    toast(`Broadcast queued to ${count} ${label}`, `${course.title} · WhatsApp + email (mock)`);
    return count;
  }

  function approveDemoJoiner(courseId: string, joinerId: string, batchId?: string | null): void {
    const d = read();
    const course = d.courses.find((c) => c.id === courseId);
    const joiner = course?.demoJoiners.find((j) => j.id === joinerId);
    if (!course || !joiner) return;
    if (joiner.status === "approved") {
      toast("Already approved");
      return;
    }
    const targetBatchId = batchId === undefined ? joiner.preferredBatchId ?? course.batches[0]?.id ?? null : batchId;
    const batch = course.batches.find((b) => b.id === targetBatchId);
    const today = todayISO();
    const exists = course.learners.some((l) => l.email === joiner.email);
    const newLearner: CourseLearner = {
      id: `${course.id}-L${Date.now() % 100000}`,
      name: joiner.name,
      email: joiner.email,
      phone: joiner.phone,
      enrolledAt: today,
      progress: 0,
      currentModule: 1,
      lastActiveAt: today,
      status: "active",
      source: "demo",
      batchId: targetBatchId,
      attendance: {},
    };
    const res = mapCourse(d, courseId, (cur) => ({
      ...cur,
      enrolled: exists ? cur.enrolled : cur.enrolled + 1,
      learners: exists ? cur.learners : [...cur.learners, newLearner],
      demoJoiners: cur.demoJoiners.map((j) => (j.id === joinerId ? { ...j, status: "approved", preferredBatchId: targetBatchId } : j)),
      demo: { ...cur.demo, assigned: Math.min(cur.demo.capacity, cur.demo.assigned) },
    }));
    if (!res) return;
    commit(res.data);
    toast(
      `${joiner.name} approved`,
      exists ? "Already enrolled — demo status updated" : `Enrolled in ${batch ? batch.name : "the course"}`,
    );
  }

  function waitlistDemoJoiner(courseId: string, joinerId: string): void {
    const res = mapCourse(read(), courseId, (course) => {
      const joiner = course.demoJoiners.find((j) => j.id === joinerId);
      if (!joiner) return course;
      return {
        ...course,
        demoJoiners: course.demoJoiners.map((j) => (j.id === joinerId ? { ...j, status: "waitlisted" } : j)),
      };
    });
    if (!res) return;
    commit(res.data);
    toast("Moved to waitlist", "They will be notified when the next batch opens");
  }

  function rejectDemoJoiner(courseId: string, joinerId: string): void {
    const res = mapCourse(read(), courseId, (course) => {
      const joiner = course.demoJoiners.find((j) => j.id === joinerId);
      if (!joiner) return course;
      return {
        ...course,
        demoJoiners: course.demoJoiners.map((j) => (j.id === joinerId ? { ...j, status: "rejected" } : j)),
      };
    });
    if (!res) return;
    commit(res.data);
    toast("Demo joiner rejected");
  }

  function markDemoAttended(courseId: string, joinerId: string): boolean {
    const d = read();
    const course = d.courses.find((c) => c.id === courseId);
    const joiner = course?.demoJoiners.find((j) => j.id === joinerId);
    if (!course || !joiner) return false;
    if (!course.demo.enabled) {
      toast("Demo classes are switched off", "Enable them in the Demo class tab settings");
      return false;
    }
    if (joiner.history.length >= course.demo.maxPerLearner) {
      toast(
        "Demo class limit reached",
        `${joiner.name} already used ${joiner.history.length}/${course.demo.maxPerLearner} demo classes — approve or waitlist them instead.`,
      );
      return false;
    }
    const date = toISODate(new Date(course.demo.nextSession));
    const nextHistory = [...joiner.history, { date, attended: true }];
    const res = mapCourse(d, courseId, (cur) => ({
      ...cur,
      demoJoiners: cur.demoJoiners.map((j) => (j.id === joinerId ? { ...j, history: nextHistory } : j)),
    }));
    if (!res) return false;
    commit(res.data);
    toast(
      `${joiner.name} marked attended`,
      `Demo class ${nextHistory.length}/${course.demo.maxPerLearner} · simulated Google Meet join`,
    );
    return true;
  }

  function updateDemoSettings(
    courseId: string,
    patch: Partial<Pick<CourseDemoSettings, "enabled" | "maxPerLearner" | "capacity" | "meetUrl" | "nextSession">>,
  ): void {
    const res = mapCourse(read(), courseId, (course) => ({
      ...course,
      demo: {
        ...course.demo,
        ...patch,
        maxPerLearner: patch.maxPerLearner !== undefined ? Math.max(1, patch.maxPerLearner) : course.demo.maxPerLearner,
        capacity: patch.capacity !== undefined ? Math.max(1, patch.capacity) : course.demo.capacity,
        meetUrl: patch.meetUrl !== undefined ? patch.meetUrl.trim() : course.demo.meetUrl,
      },
    }));
    if (!res) return;
    commit(res.data);
    toast("Demo class settings saved", "Mock save — Google Meet sync will arrive with the API");
  }

  return {
    createCourse,
    deleteCourse,
    publishCourse,
    nudge,
    addCourseFile,
    removeCourseFile,
    addCourseBatch,
    updateBatchDetails,
    updateBatchSchedule,
    addBatchHoliday,
    removeBatchHoliday,
    addSyllabusModule,
    removeSyllabusModule,
    assignLearnerToBatch,
    setLearnerAttendance,
    toggleLearnerAttendance,
    syncMeetAttendance,
    sendCourseBroadcast,
    approveDemoJoiner,
    waitlistDemoJoiner,
    rejectDemoJoiner,
    markDemoAttended,
    updateDemoSettings,
  };
}
