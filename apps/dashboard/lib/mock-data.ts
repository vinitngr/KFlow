import type {
  AudienceGroup,
  AudienceMember,
  Course,
  Demand,
  LogEntry,
  Refund,
  Settings,
} from "./types";
import { MIN } from "./utils";

/** The signed-in user takes the seeded admin slot so lock ownership reads as
    "yours". Before a real session is known, this seed persona stands in. */
export interface SeedPersona {
  name: string;
  email: string;
}

export const FALLBACK_PERSONA: SeedPersona = { name: "Vinit N.", email: "vinit@kflow.app" };

export const RCOLS: { id: Refund["st"]; t: string }[] = [
  { id: "AI_TRIAGE", t: "To triage" },
  { id: "MANUAL_REVIEW", t: "Needs review" },
  { id: "IN_PROCESS", t: "Processing" },
  { id: "COMPLETED", t: "Settled" },
];

export const RLOZ: Record<string, string> = {
  "Not as described": "danger",
  "Duplicate charge": "accent",
  "Cohort change": "brand",
  "Access issue": "warn",
};

export const STEPS = [
  "Order and payment verified",
  "Progress and policy window checked",
  "Refund amount approved",
];

export const mk = (n: number) => STEPS.map((t, i) => ({ t, done: i < n }));

export const DSTEPS = [
  "Detected by AI",
  "Reviewed by team",
  "Course created",
  "Published",
  "Waitlist notified",
];

export const DSTATE: Record<string, [string, string, number]> = {
  detected: ["New signal", "brand", 1],
  considering: ["Under review", "warn", 2],
  building: ["Course drafted", "accent", 3],
  live: ["Launched", "success", 5],
};

export const RQUEUE = [
  {
    order: "#ORD-8860",
    title: "Payment failed but money deducted for Python for Data",
    name: "Liam Dsouza",
    email: "liam@cloudpulse.io",
    date: "Dec 02",
    pay: "Mastercard ··5102",
    cat: "Duplicate charge",
    amt: 5499,
    prog: 0,
    conf: 96,
    sig: [
      ["Debit confirmed by bank, order not created"],
      ["Duplicate charges always qualify"],
    ] as [string, number?][],
  },
  {
    order: "#ORD-8867",
    title: "Enterprise team plan refund requested on day 6",
    name: "Nandini Verma",
    email: "nandini@finops.co",
    date: "Nov 26",
    pay: "Amex ·•4401",
    cat: "Not as described",
    amt: 24995,
    prog: 9,
    conf: 68,
    st: "MANUAL_REVIEW" as const,
    sig: [
      ["Day 6 of the 7-day window"],
      ["Over the ₹10,000 limit, so a person decides", 1],
    ] as [string, number?][],
  },
  {
    order: "#ORD-8872",
    title: "Spoken English batch timing clashes with work",
    name: "Aditi Rao",
    email: "aditi@brewcraft.in",
    date: "Dec 02",
    pay: "Visa ·•7710",
    cat: "Cohort change",
    amt: 2999,
    prog: 4,
    conf: 90,
    sig: [
      ["Progress 4%, day 1 of 7"],
      ["Offer: move to next batch instead"],
    ] as [string, number?][],
  },
];

export interface Data {
  tickets: Refund[];
  demand: Demand[];
  courses: Course[];
  groups: AudienceGroup[];
  log: LogEntry[];
  settings: Settings;
}

export function createEmptyData(): Data {
  return {
    tickets: [],
    demand: [],
    courses: [],
    groups: [],
    log: [],
    settings: {
      workspace: "Kipps.ai",
      supportEmail: "support@example.com",
      theme: "dark",
      kipps: "https://app.kipps.ai/whatsapp-logs?phone=number",
      webhook: "https://api.kflow.app/hooks/whatsapp",
      apiKey: "",
      smtp: { host: "", port: 587, user: "", pass: "", from: "", secure: true },
      voice: { enabled: true, agentVoice: "Aarav · EN-IN (Indian English)", callerId: "", ringTimeout: 25, fallback: true },
      auto: 85,
      high: 10000,
      windowDays: 7,
      progressLimit: 20,
    },
  };
}

/* Fixed clock used for the prerendered preview snapshot. The provider
   refreshes every timestamp with the real clock right after mount. */
export const PREVIEW_NOW = 1764686400000;

const FIRST_NAMES = ["Aarav", "Isha", "Rohit", "Neha", "Farhan", "Tara", "Dev", "Pooja", "Kabir", "Meera", "Rahul", "Sana", "Aditi", "Vikram", "Lata", "Sameer", "Ira", "Nikhil", "Diya", "Arnav", "Rhea", "Yash", "Kiara", "Om"];
const LAST_NAMES = ["P.", "T.", "B.", "G.", "Q.", "L.", "K.", "M.", "S.", "R.", "V.", "N."];

function rng(seed: string) {
  let s = 0;
  for (const ch of seed) s = (s * 31 + ch.charCodeAt(0)) >>> 0;
  return () => {
    s = (s * 1664525 + 1013904223) >>> 0;
    return s / 4294967296;
  };
}

function genMembers(seed: string, n: number, source: string, offset = 0): AudienceMember[] {
  const r = rng(seed);
  return Array.from({ length: n }, (_, i) => {
    const f = FIRST_NAMES[(i * 7 + offset + Math.floor(r() * 3)) % FIRST_NAMES.length];
    const l = LAST_NAMES[(i * 3 + offset + Math.floor(r() * 5)) % LAST_NAMES.length];
    return {
      id: `${seed}-m${i + 1}`,
      name: `${f} ${l}`,
      phone: `+91 9${Math.floor(r() * 9)}•• ••${String(1000 + Math.floor(r() * 8999)).slice(0, 4)}`,
      email: `${f.toLowerCase()}.${l.replace(".", "").toLowerCase()}@example.com`,
      source,
    };
  });
}

export function createInitialData(now: number = PREVIEW_NOW, persona: SeedPersona = FALLBACK_PERSONA): Data {
  const me = persona.name;

  const tickets: Refund[] = [
    {
      id: "RFD-1042", order: "#ORD-8821", title: "Go for Backend: gRPC module missing from syllabus",
      name: "Rohan Kulkarni", email: "rohan.k@studioarch.in", date: "Nov 29", pay: "Visa ··4821",
      cat: "Not as described", amt: 6499, prog: 18, st: "AI_TRIAGE", conf: 91, ts: now - 12 * MIN, lock: null,
      sig: [["Course progress 18%, under the 20% limit"], ["Purchased 3 days ago (day 3 of 7)"], ["Syllabus mismatch confirmed by learner"]], chk: mk(0),
    },
    {
      id: "RFD-1043", order: "#ORD-8839", title: "Charged twice on Rust Fundamentals cohort",
      name: "Ananya Sharma", email: "ananya@scalegrid.io", date: "Dec 01", pay: "Mastercard ··9014",
      cat: "Duplicate charge", amt: 4999, prog: 6, st: "AI_TRIAGE", conf: 98, ts: now - 31 * MIN, lock: null,
      sig: [["Two identical charges settled 14 seconds apart"], ["Cause: client retry (ch_391A, ch_391B)"], ["Duplicate charges always qualify"]], chk: mk(0),
    },
    {
      id: "RFD-1038", order: "#ORD-8790", title: "Remote live cohort cancelled by us, 3 seats paid",
      name: "Imran Sheikh", email: "imran@northstar.dev", date: "Nov 30", pay: "Amex ··1008",
      cat: "Cohort change", amt: 14997, prog: 0, st: "MANUAL_REVIEW", conf: 64, ts: now - 180 * MIN, lock: { by: "Priya S.", at: now - 4 * MIN },
      sig: [["Cohort cancelled by KFlow, full refund applies"], ["No sessions attended"], ["Over the ₹10,000 limit, so a person decides", 1]], chk: mk(1),
    },
    {
      id: "RFD-1039", order: "#ORD-8804", title: "Bought Online plan but needs Remote live access",
      name: "Tanvi Bose", email: "tanvi@designcraft.co", date: "Nov 27", pay: "Apple Pay ··7732",
      cat: "Access issue", amt: 7499, prog: 22, st: "MANUAL_REVIEW", conf: 71, ts: now - 300 * MIN, lock: null,
      sig: [["Plan on order: Online, customer wanted Remote live"], ["Progress 22%, just over the 20% limit", 1], ["Option: switch plans instead of refunding", 1]], chk: mk(2),
    },
    {
      id: "RFD-1034", order: "#ORD-8742", title: "Webinar bundle never unlocked after payment",
      name: "Kabir Mehta", email: "kabir@finledger.in", date: "Nov 24", pay: "Visa ··6120",
      cat: "Access issue", amt: 1499, prog: 0, st: "IN_PROCESS", conf: 95, ts: now - 60 * MIN, lock: null,
      sig: [["Payment captured, entitlement missing"], [`Verified by ${me}`]], chk: mk(3),
    },
    {
      id: "RFD-1035", order: "#ORD-8751", title: "Unused mentoring hours on Digital Marketing add-on",
      name: "Elena Rostova", email: "elena@vectordb.ai", date: "Nov 28", pay: "Mastercard ··3319",
      cat: "Not as described", amt: 2500, prog: 12, st: "IN_PROCESS", conf: 94, ts: now - 120 * MIN, lock: null,
      sig: [["0 mentoring hours used from the pack"], ["Approved by Priya S.; bank reversal queued"]], chk: mk(3),
    },
    {
      id: "RFD-1029", order: "#ORD-8699", title: "Enrolment cancelled before cohort start (Public Speaking)",
      name: "Siddharth Rao", email: "sid.rao@minimal.in", date: "Nov 25", pay: "Visa ··2290",
      cat: "Cohort change", amt: 3999, prog: 0, st: "COMPLETED", conf: 99, ts: now - 1440 * MIN, lock: null,
      sig: [["Cancelled before the first session"], ["Full refund settled to card ending 2290"]], chk: mk(3),
    },
  ];

  // Demand and courses are server-owned: `use-kflow.tsx` hydrates them from
  // `/api/admin/demand` and `/api/admin/courses`.
  const demand: Demand[] = [];
  const courses: Course[] = [];

  const groups: AudienceGroup[] = [
    {
      id: "GR-01", name: "Kubernetes waitlist", desc: "Asked for a Kubernetes course, will be notified at launch",
      kind: "waitlist", auto: true, source: "AI · Demand DM-01", members: genMembers("k8s", 23, "waitlist"), ts: now - 6 * 1440 * MIN,
    },
    {
      id: "GR-02", name: "Spoken English live batch", desc: "Waitlist for the live interview-English batch",
      kind: "waitlist", auto: true, source: "AI · Demand DM-02", members: genMembers("spoken", 31, "waitlist", 11), ts: now - 4 * 1440 * MIN,
    },
    {
      id: "GR-03", name: "Refund requesters", desc: "Everyone with a refund claim in the last 30 days",
      kind: "refund", auto: true, source: "System · Refund board",
      members: [
        ...tickets.map((t, i) => ({ id: `ref-m${i + 1}`, name: t.name, phone: `+91 9${(i + 2) % 10}•• ••${t.pay.slice(-4)}`, email: t.email, source: t.cat })),
        ...genMembers("refx", 6, "resolved refund", 3),
      ],
      ts: now - 2 * 1440 * MIN,
    },
    {
      id: "GR-04", name: "Go for Backend · Dec cohort", desc: "Learners enrolled in the December remote live batch",
      kind: "cohort", auto: false, source: "Course CRS-02", members: genMembers("gob", 40, "cohort", 5), ts: now - 9 * 1440 * MIN,
    },
    {
      id: "GR-05", name: "Stalled learners", desc: "No progress in 7+ days across live courses",
      kind: "segment", auto: true, source: "System · Progress check", members: genMembers("stall", 12, "stalled", 2), ts: now - 1 * 1440 * MIN,
    },
    {
      id: "GR-06", name: "Beta testers", desc: "Hand-picked learners who try new features first",
      kind: "manual", auto: false, source: "Manual", members: genMembers("beta", 5, "manual", 8), ts: now - 12 * 1440 * MIN,
    },
  ];

  const log: LogEntry[] = [
    { type: "broadcast", to: "46 waitlisted learners", subj: "Freelancing Starter is live", msg: "New course live: Freelancing Starter. Enrol today at the launch price.", ts: now - 3 * 1440 * MIN, ref: "DM-00" },
  ];

  const settings: Settings = {
    workspace: "KFlow",
    supportEmail: "support@example.com",
    theme: "dark",
    kipps: "https://app.kipps.ai/whatsapp-logs?phone=number",
    webhook: "https://api.kflow.app/hooks/whatsapp",
    apiKey: "cd_live_8f3k •••• 2m91",
    smtp: { host: "smtp.kflow.app", port: 587, user: "team@kflow.app", pass: "••••••••", from: "team@kflow.app", secure: true },
    voice: { enabled: true, agentVoice: "Aarav · EN-IN (Indian English)", callerId: "+91 80•• ••1000", ringTimeout: 25, fallback: true },
    auto: 85,
    high: 10000,
    windowDays: 7,
    progressLimit: 20,
  };

  return { tickets, demand, courses, groups, log, settings };
}
