import {
  addDays,
  formatDateShort,
  parseISODate,
  pastSessionDates,
  todayISO,
} from "./course-schedule";
import type {
  AttendanceMark,
  Course,
  CourseBatch,
  CourseDemoSettings,
  CourseFile,
  CourseLearner,
  CourseSchedule,
  DemoJoiner,
  LearnerStatus,
  SyllabusModule,
  Weekday,
} from "./types";

/** Deterministic PRNG so mock data is stable across SSR and re-seeds. */
function rng(seed: string) {
  let s = 0;
  for (const ch of seed) s = (s * 31 + ch.charCodeAt(0)) >>> 0;
  return () => {
    s = (s * 1664525 + 1013904223) >>> 0;
    return s / 4294967296;
  };
}

const FIRST_NAMES = [
  "Aarav", "Isha", "Rohit", "Neha", "Farhan", "Tara", "Dev", "Pooja", "Kabir", "Meera",
  "Rahul", "Sana", "Aditi", "Vikram", "Lata", "Sameer", "Ira", "Nikhil", "Diya", "Arnav",
  "Rhea", "Yash", "Kiara", "Om", "Ritu", "Manav", "Zoya", "Karan",
];
const LAST_NAMES = ["P.", "T.", "B.", "G.", "Q.", "L.", "K.", "M.", "S.", "R.", "V.", "N.", "J.", "A."];

const mkFiles = (items: [string, string, string, number][]): CourseFile[] =>
  items.map(([name, kind, size, chunks], i) => ({
    id: `f${i + 1}-${name.replace(/\W/g, "").slice(0, 6)}`,
    name,
    kind,
    description: "",
    size,
    chunks,
    status: "indexed" as const,
  }));

interface BatchSpec {
  name: string;
  days: Weekday[];
  startTime: string;
  durationMinutes: number;
  capacity: number;
  mentor: string;
  status: CourseBatch["status"];
  startOffsetDays: number;
  holiday?: string;
}

interface CourseSeed {
  id: string;
  title: string;
  cat: string;
  mode: string;
  price: number;
  status: "Live" | "Draft";
  prog: number;
  comp: number;
  rating: number;
  modules: number;
  drop: { m: number; name: string };
  dist: number[];
  demand?: string | null;
  description: string;
  level: string;
  language: string;
  tags: string[];
  instructor: string;
  durationWeeks: number;
  learnerCount: number;
  batchSpecs: BatchSpec[];
  files: CourseFile[];
  moduleTitles: string[];
  demoEnabled?: boolean;
}

function makeSchedule(
  spec: BatchSpec,
  today: string,
  durationWeeks: number,
  meetSlug: string,
): CourseSchedule {
  const start = addDays(today, spec.startOffsetDays);
  const end = addDays(start, durationWeeks * 7);
  const holidays: CourseSchedule["holidays"] = [];
  if (spec.holiday) {
    let cursor = addDays(today, 4);
    for (let i = 0; i < 14; i += 1) {
      const weekday = parseISODate(cursor).getDay() as Weekday;
      if (spec.days.includes(weekday) && cursor >= start && cursor <= end) {
        holidays.push({ date: cursor, label: spec.holiday });
        break;
      }
      cursor = addDays(cursor, 1);
    }
  }
  return {
    startDate: start,
    endDate: end,
    days: spec.days,
    startTime: spec.startTime,
    durationMinutes: spec.durationMinutes,
    timezone: "Asia/Kolkata",
    meetUrl: `https://meet.google.com/${meetSlug}`,
    holidays,
  };
}

function makeBatches(seed: CourseSeed, today: string): CourseBatch[] {
  return seed.batchSpecs.map((spec, i) => ({
    id: `${seed.id}-B${i + 1}`,
    name: spec.name,
    schedule: makeSchedule(spec, today, seed.durationWeeks, `${seed.id.toLowerCase()}-${String.fromCharCode(97 + i)}${Math.abs(hash(seed.id + i)) % 900 + 100}`),
    capacity: spec.capacity,
    mentor: spec.mentor,
    status: spec.status,
  }));
}

function hash(text: string): number {
  let h = 0;
  for (const ch of text) h = (h * 31 + ch.charCodeAt(0)) | 0;
  return h;
}

function buildLearners(
  seed: CourseSeed,
  batches: CourseBatch[],
  today: string,
): CourseLearner[] {
  const r = rng(seed.id + "learners");
  return Array.from({ length: seed.learnerCount }, (_, i) => {
    const first = FIRST_NAMES[(i * 5 + 3 + Math.floor(r() * 4)) % FIRST_NAMES.length];
    const last = LAST_NAMES[(i * 3 + Math.floor(r() * 4)) % LAST_NAMES.length];
    const name = `${first} ${last}`;
    const batch = batches[i % batches.length];
    const drift = Math.round((r() - 0.5) * 64);
    const progress = Math.max(4, Math.min(100, Math.round(seed.prog + drift)));
    let status: LearnerStatus = "active";
    if (progress >= 100) status = "completed";
    else if (r() < 0.08) status = "dropped";
    else if (r() < 0.22) status = "stalled";
    const lastActiveAt =
      status === "completed"
        ? addDays(today, -Math.floor(2 + r() * 18))
        : status === "stalled"
          ? addDays(today, -Math.floor(8 + r() * 20))
          : status === "dropped"
            ? addDays(today, -Math.floor(15 + r() * 30))
            : addDays(today, -Math.floor(r() * 4));
    const attendance: Record<string, AttendanceMark> = {};
    const past = batch ? pastSessionDates(batch.schedule, today, 12) : [];
    const baseRate = status === "completed" ? 0.92 : status === "active" ? 0.78 : status === "stalled" ? 0.42 : 0.2;
    past.forEach((date, idx) => {
      const roll = r();
      if (roll < baseRate) attendance[date] = "present";
      else attendance[date] = (idx + i) % 11 === 0 ? "excused" : "absent";
    });
      const source: CourseLearner["source"] =
        i === seed.learnerCount - 1 ? "demo" : i === seed.learnerCount - 2 ? "manual" : "order";
      const paymentStatus: CourseLearner["paymentStatus"] =
        source === "manual" ? "none" : i % 4 === 0 ? "unpaid" : "paid";
      return {
      id: `${seed.id}-L${i + 1}`,
      name,
      email: `${first.toLowerCase()}.${last.replace(".", "").toLowerCase()}${i + 1}@example.com`,
      phone: `+91 9${Math.floor(r() * 9)}•• ••${String(1000 + Math.floor(r() * 8999)).slice(0, 4)}`,
      enrolledAt: addDays(today, -Math.floor(18 + r() * 40)),
      progress,
      currentModule: Math.max(1, Math.min(seed.modules, Math.ceil((progress / 100) * seed.modules))),
      lastActiveAt,
      status,
      source,
      paymentStatus,
      batchId: batch?.id ?? null,
      attendance,
    };
  }).sort((a, b) => (a.status === b.status ? b.progress - a.progress : a.status === "stalled" ? -1 : 1));
}

function buildSyllabus(seed: CourseSeed): SyllabusModule[] {
  const phase = ["Concept walkthrough", "Hands-on exercise", "Weekly assignment"];
  return Array.from({ length: seed.modules }, (_, i) => {
    const title = seed.moduleTitles[i] ?? `Deep dive ${i + 1}`;
    return {
      id: `${seed.id}-M${i + 1}`,
      order: i + 1,
      title,
      summary: `Covers ${title.toLowerCase()} with a guided walkthrough, practice task and checkpoint review.`,
      topics: [phase[i % phase.length], phase[(i + 1) % phase.length], phase[(i + 2) % phase.length]],
      sessions: 2 + (i % 2),
      status: seed.status === "Live" || i < Math.ceil(seed.modules * 0.65) ? "published" : "draft",
    };
  });
}

function buildDemoJoiners(
  seed: CourseSeed,
  batches: CourseBatch[],
  today: string,
  now: number,
  demo: CourseDemoSettings,
): DemoJoiner[] {
  if (!seed.demoEnabled || !batches.length) return [];
  const r = rng(seed.id + "demo");
  const demoDate = addDays(today, 1);
  const sources = ["WhatsApp demo class", "Demo class register", "WhatsApp · waitlist", "Instagram → WhatsApp"];
  const statuses: DemoJoiner["status"][] = ["pending", "pending", "waitlisted", "approved"];
  const histories = [1, demo.maxPerLearner, 0, 1];
  const notes = [
    "Asked about weekend timings and EMI options.",
    `Attended ${demo.maxPerLearner} demo classes — reached the demo limit, needs a decision.`,
    "No demo attended yet. Seat held for the next session.",
    "Approved after the demo class. Joining the weekday batch.",
  ];
  return Array.from({ length: 4 }, (_, i) => {
    const first = FIRST_NAMES[(i * 7 + 5 + Math.floor(r() * 3)) % FIRST_NAMES.length];
    const last = LAST_NAMES[(i * 2 + 6) % LAST_NAMES.length];
    const used = histories[i];
    const history = Array.from({ length: used }, (_, h) => ({
      date: addDays(today, -(used - h) * 7),
      attended: true,
    }));
    const batch = batches[i % batches.length];
    return {
      id: `${seed.id}-D${i + 1}`,
      name: `${first} ${last}`,
      phone: `+91 9${Math.floor(r() * 9)}•• ••${String(1000 + Math.floor(r() * 8999)).slice(0, 4)}`,
      email: `${first.toLowerCase()}.${last.replace(".", "").toLowerCase()}.demo@example.com`,
      requestedAt: new Date(now - (i + 1) * 3_600_000).toISOString(),
      source: sources[i % sources.length],
      note: notes[i],
      assignedSeat: i === 2 ? null : `Demo · ${formatDateShort(demoDate)} · 7:00 PM`,
      preferredBatchId: batch?.id ?? null,
      history,
      status: statuses[i],
    };
  });
}

function buildCourse(seed: CourseSeed, today: string, now: number): Course {
  const batches = makeBatches(seed, today);
  const learners = buildLearners(seed, batches, today);
  const demoNext = parseISODate(addDays(today, 1));
  demoNext.setHours(19, 0, 0, 0);
  const demo: CourseDemoSettings = {
    enabled: Boolean(seed.demoEnabled),
    maxPerLearner: 2,
    capacity: 12,
    meetUrl: `https://meet.google.com/demo-${seed.id.toLowerCase()}`,
    nextSession: demoNext.toISOString(),
    assigned: 0,
  };
  const demoJoiners = buildDemoJoiners(seed, batches, today, now, demo);
  demo.assigned = demoJoiners.filter((j) => j.status === "pending" || j.status === "approved").length;
  const syllabus = buildSyllabus(seed);
  return {
    id: seed.id,
    title: seed.title,
    cat: seed.cat,
    mode: seed.mode,
    price: seed.price,
    status: seed.status,
    enrolled: learners.length,
    prog: seed.prog,
    comp: seed.comp,
    rating: seed.rating,
    modules: seed.modules,
    drop: seed.drop,
    dist: seed.dist,
    stalled: learners.filter((l) => l.status === "stalled").length,
    demand: seed.demand ?? null,
    files: seed.files,
    description: seed.description,
    level: seed.level,
    language: seed.language,
    tags: seed.tags,
    instructor: seed.instructor,
    durationWeeks: seed.durationWeeks,
    seats: batches.reduce((n, b) => n + b.capacity, 0),
    batches,
    syllabus,
    learners,
    demo,
    demoJoiners,
    lastMeetSyncAt: null,
  };
}

const SEEDS: CourseSeed[] = [
  {
    id: "CRS-01",
    title: "Rust Fundamentals",
    cat: "Tech",
    mode: "Online",
    price: 4999,
    status: "Draft",
    prog: 54,
    comp: 31,
    rating: 4.7,
    modules: 12,
    drop: { m: 4, name: "Ownership & borrowing" },
    dist: [28, 26, 15, 31],
    description: "Systems programming with Rust: ownership, borrowing, error handling, concurrency and a capstone CLI project.",
    level: "Beginner → Intermediate",
    language: "English + Hindi support",
    tags: ["rust", "systems", "backend", "programming"],
    instructor: "Aarav Menon",
    durationWeeks: 8,
    learnerCount: 26,
    batchSpecs: [
      { name: "Weekday evening · Batch A", days: [1, 3, 5], startTime: "19:00", durationMinutes: 75, capacity: 30, mentor: "Aarav Menon", status: "active", startOffsetDays: -14, holiday: "Institute holiday (mock)" },
      { name: "Weekend · Batch B", days: [6, 0], startTime: "11:00", durationMinutes: 90, capacity: 25, mentor: "Nikhil Rao", status: "active", startOffsetDays: -7 },
      { name: "Next cohort · Batch C", days: [2, 4], startTime: "20:00", durationMinutes: 75, capacity: 30, mentor: "Aarav Menon", status: "enrolling", startOffsetDays: 10 },
    ],
    files: mkFiles([["rust-syllabus-v2.pdf", "Syllabus", "412 KB", 38], ["ownership-deep-dive.pdf", "Notes", "1.2 MB", 64], ["pricing-and-refund-faq.pdf", "FAQ", "88 KB", 12]]),
    moduleTitles: ["Why Rust & tooling", "Variables, types & ownership", "Structs & enums", "Ownership & borrowing", "Lifetimes in practice", "Error handling with Result", "Traits & generics", "Iterators & closures", "Smart pointers", "Concurrency basics", "Async Rust intro", "Capstone CLI project"],
    demoEnabled: true,
  },
  {
    id: "CRS-02",
    title: "Go for Backend",
    cat: "Tech",
    mode: "Remote live",
    price: 6499,
    status: "Draft",
    prog: 0,
    comp: 0,
    rating: 0,
    modules: 10,
    drop: { m: 1, name: "" },
    dist: [0, 0, 0, 0],
    description: "Build production HTTP services in Go: concurrency, databases, testing, observability and gRPC.",
    level: "Intermediate",
    language: "English",
    tags: ["golang", "backend", "api", "grpc"],
    instructor: "Nikhil Rao",
    durationWeeks: 7,
    learnerCount: 0,
    batchSpecs: [
      { name: "Weekend live · Batch A", days: [6], startTime: "18:00", durationMinutes: 120, capacity: 24, mentor: "Nikhil Rao", status: "enrolling", startOffsetDays: 7 },
    ],
    files: [],
    moduleTitles: ["Go modules & tooling", "Interfaces & errors", "Concurrency patterns", "HTTP services", "Databases with SQL", "Testing & benchmarks", "gRPC services", "Middleware & auth", "Observability", "Deploying Go services"],
    demoEnabled: false,
  },
  {
    id: "CRS-07",
    title: "Advanced Rust: async & systems",
    cat: "Tech",
    mode: "Remote live",
    price: 7999,
    status: "Draft",
    prog: 0,
    comp: 0,
    rating: 0,
    modules: 9,
    drop: { m: 1, name: "" },
    dist: [0, 0, 0, 0],
    demand: "DM-04",
    description: "Draft from the Advanced Rust demand signal: async runtime internals, tokio, networking and performance profiling.",
    level: "Advanced",
    language: "English",
    tags: ["rust", "async", "tokio", "systems"],
    instructor: "Aarav Menon",
    durationWeeks: 7,
    learnerCount: 0,
    batchSpecs: [
      { name: "Launch cohort · Batch A", days: [2, 4], startTime: "20:00", durationMinutes: 90, capacity: 24, mentor: "Aarav Menon", status: "enrolling", startOffsetDays: 7 },
    ],
    files: [],
    moduleTitles: ["Async mental models", "Futures & executors", "Tokio runtime", "Tasks & channels", "Async networking", "Streams & backpressure", "Tracing & profiling", "Cancellation safety", "Systems capstone"],
    demoEnabled: false,
  },
];

/** Courses are generated relative to `now` so calendars always show past and upcoming sessions. */
export function createMockCourses(now: number): Course[] {
  const today = todayISO(now);
  return SEEDS.map((seed) => buildCourse(seed, today, now));
}
