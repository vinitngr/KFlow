import type {
  AudienceGroup,
  AudienceMember,
  Chat,
  Course,
  CourseFile,
  Demand,
  LogEntry,
  Member,
  Refund,
  Rule,
  Settings,
} from "./types";
import { MIN, first } from "./utils";

/** The team member the mock data treats as "you". Before a real session is
    known, the seed persona stands in for it. */
export interface SeedPersona {
  name: string;
  email: string;
}

export const FALLBACK_PERSONA: SeedPersona = { name: "Vinit N.", email: "vinit@kflow.app" };

export { SKILLS } from "./routing";

export const TAGC: Record<string, string> = {
  Refund: "danger",
  Billing: "accent",
  Sales: "brand",
  Enrollment: "brand",
  Corporate: "accent",
  "Course support": "warn",
  "Technical issue": "warn",
  Certificate: "warn",
  Feedback: "success",
  Demand: "success",
};

export const SENT: Record<string, [string, string]> = {
  neg: ["Frustrated", "#C9372C"],
  neu: ["Neutral", "#6B778C"],
  pos: ["Happy", "#1F845A"],
};

export const CHAT_COLS: { id: Chat["status"]; t: string }[] = [
  { id: "AI", t: "AI handling" },
  { id: "ESCALATED", t: "Awaiting owner" },
  { id: "ACTIVE", t: "With team" },
  { id: "RESOLVED", t: "Resolved" },
];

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

export const DS: Record<
  number,
  {
    lbl: string;
    labels: string[];
    ai: number[];
    esc: number[];
    csat: number[];
    pick: string;
    topics: Record<string, number>;
  }
> = {
  7: {
    lbl: "last 7 days",
    labels: ["Thu", "Fri", "Sat", "Sun", "Mon", "Tue", "Wed"],
    ai: [64, 71, 38, 29, 77, 83, 52],
    esc: [18, 21, 9, 7, 24, 26, 17],
    csat: [4.4, 4.4, 4.5, 4.5, 4.5, 4.6, 4.5],
    pick: "3m 40s",
    topics: {
      Refund: 142,
      "Course support": 118,
      Enrollment: 96,
      Sales: 74,
      Billing: 61,
      "Technical issue": 49,
      Certificate: 33,
      Feedback: 27,
    },
  },
  30: {
    lbl: "last 30 days",
    labels: ["Nov 3", "Nov 10", "Nov 17", "Nov 24", "Dec 1"],
    ai: [310, 342, 361, 398, 246],
    esc: [88, 94, 102, 110, 69],
    csat: [4.3, 4.4, 4.4, 4.5, 4.5],
    pick: "4m 12s",
    topics: {
      Refund: 588,
      "Course support": 502,
      Enrollment: 410,
      Sales: 318,
      Billing: 259,
      "Technical issue": 204,
      Certificate: 141,
      Feedback: 118,
    },
  },
};

export const DIST = [
  [5, 68],
  [4, 21],
  [3, 7],
  [2, 3],
  [1, 1],
];

export const NAMES = [
  "Aarav P.",
  "Isha T.",
  "Rohit B.",
  "Neha G.",
  "Farhan Q.",
  "Tara L.",
  "Dev K.",
  "Pooja M.",
];

function rng(seed: string) {
  let s = 0;
  for (const ch of seed) s = (s * 31 + ch.charCodeAt(0)) >>> 0;
  return () => {
    s = (s * 1664525 + 1013904223) >>> 0;
    return s / 4294967296;
  };
}

export function learnersOf(c: Course) {
  const r = rng(c.id);
  return NAMES.map((n) => ({
    n,
    p: Math.max(4, Math.min(100, Math.round(c.prog + (r() - 0.5) * 70))),
    d: Math.floor(r() * 14),
  })).sort((a, b) => b.d - a.d);
}

export function funnel(c: Course) {
  const m = c.modules;
  const inc: number[] = Array.from({ length: m }, (_, i) => (i === 0 ? 0 : i === c.drop.m - 1 ? 4 : 1));
  const tot = inc.reduce((x, y) => x + y, 0) || 1;
  let cum = 0;
  return inc.map((x) => {
    cum += x;
    return Math.round(100 - ((100 - c.comp) * cum) / tot);
  });
}

export interface ChatTemplate {
  title: string;
  summary: string;
  tags: string[];
  intent: string;
  sent: Chat["sent"];
  priority: Chat["priority"];
  name: string;
  phone: string;
  course: string;
  order: string;
  esc: boolean;
  refund?: number;
  demand?: string;
  sig: [string, number?][];
  tr: [Chat["tr"][number][0], string][];
}

export const CTPL: ChatTemplate[] = [
  {
    title: "Payment failed but money was deducted",
    summary:
      "Liam paid ₹5,499 for Python for Data. The bank debited the amount but no order was created. AI found no matching order and raised a refund claim for the debit.",
    tags: ["Billing", "Refund"],
    intent: "Payment issue",
    sent: "neg",
    priority: "High",
    name: "Liam Dsouza",
    phone: "+91 90•• ••5102",
    course: "Python for Data",
    order: "#ORD-8860",
    esc: true,
    refund: 0,
    sig: [
      ["Debit confirmed, order not created", 1],
      ["Refund claim raised automatically"],
    ],
    tr: [
      ["cu", "Money got deducted but I did not get access to Python for Data."],
      ["ai", "I can see the debit but no order. I raised a refund claim and asked a billing owner to confirm."],
    ],
  },
  {
    title: "Group discount for 12 people, remote live Spoken English",
    summary:
      "A coaching institute wants 12 seats in the next remote live Spoken English batch and asks about group pricing and a trial class.",
    tags: ["Sales", "Corporate"],
    intent: "Bulk purchase",
    sent: "pos",
    priority: "Normal",
    name: "Pallavi Sethi",
    phone: "+91 89•• ••3302",
    course: "Spoken English",
    order: "No order yet",
    esc: true,
    sig: [
      ["Seats: 12, remote live"],
      ["Estimated deal value around ₹30,000"],
    ],
    tr: [
      ["cu", "We run a coaching institute and want 12 seats for Spoken English live."],
      ["ai", "Great, I am bringing in a teammate who handles group plans."],
    ],
  },
  {
    title: "Cannot log in, OTP is not arriving",
    summary:
      "The learner cannot log in to the portal because the OTP SMS does not arrive. Live session starts in 40 minutes.",
    tags: ["Technical issue", "Course support"],
    intent: "Login problem",
    sent: "neg",
    priority: "Urgent",
    name: "Mohit Arora",
    phone: "+91 88•• ••8841",
    course: "Go for Backend",
    order: "#ORD-8801",
    esc: true,
    sig: [
      ["Live session in 40 minutes", 1],
      ["OTP provider shows delivery failure"],
    ],
    tr: [
      ["cu", "OTP is not coming and my class starts soon!"],
      ["ai", "I understand the urgency. Connecting you with someone now."],
    ],
  },
  {
    title: "Asks for a UI/UX design basics course",
    summary:
      "The learner is a developer who wants a beginner UI/UX course in Figma, online and self-paced. AI told them none exists yet and added them to the waitlist.",
    tags: ["Demand", "Enrollment"],
    intent: "Course request",
    sent: "pos",
    priority: "Normal",
    name: "Shreya Kapoor",
    phone: "+91 87•• ••6107",
    course: "None",
    order: "No order yet",
    esc: false,
    demand: "UI/UX design basics",
    sig: [
      ["Topic: UI/UX with Figma, online"],
      ["New demand signal created"],
    ],
    tr: [
      ["cu", "Do you have a UI/UX course for beginners?"],
      ["ai", "Not yet. I added you to the waitlist and logged your request."],
    ],
  },
];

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
    chat: "__sim",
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
    chat: null,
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
    chat: null,
    sig: [
      ["Progress 4%, day 1 of 7"],
      ["Offer: move to next batch instead"],
    ] as [string, number?][],
  },
];

export interface Data {
  team: Member[];
  chats: Chat[];
  tickets: Refund[];
  demand: Demand[];
  courses: Course[];
  log: LogEntry[];
  rules: Rule[];
  settings: Settings;
}

export function createEmptyData(): Data {
  return {
    team: [],
    chats: [],
    tickets: [],
    demand: [],
    courses: [],
    groups: [],
    log: [],
    rules: [],
    settings: {
      workspace: "Kipps.ai",
      supportEmail: "support@example.com",
      theme: "dark",
      kipps: "https://app.kipps.ai/inbox",
      webhook: "https://api.kflow.app/hooks/whatsapp",
      apiKey: "",
      smtp: { host: "", port: 587, user: "", pass: "", from: "", secure: true },
      voice: { enabled: true, agentVoice: "Aarav · EN-IN (Indian English)", callerId: "", ringTimeout: 25, fallback: true },
      auto: 85,
      high: 10000,
      windowDays: 7,
      progressLimit: 20,
      reroute: true,
      welcome: true,
    },
  };
}

export interface Data {
  team: Member[];
  chats: Chat[];
  tickets: Refund[];
  demand: Demand[];
  courses: Course[];
  groups: AudienceGroup[];
  log: LogEntry[];
  rules: Rule[];
  settings: Settings;
}

/* Fixed clock used for the prerendered preview snapshot. The provider
   refreshes every timestamp with the real clock right after mount. */
export const PREVIEW_NOW = 1764686400000;

const FIRST_NAMES = ["Aarav", "Isha", "Rohit", "Neha", "Farhan", "Tara", "Dev", "Pooja", "Kabir", "Meera", "Rahul", "Sana", "Aditi", "Vikram", "Lata", "Sameer", "Ira", "Nikhil", "Diya", "Arnav", "Rhea", "Yash", "Kiara", "Om"];
const LAST_NAMES = ["P.", "T.", "B.", "G.", "Q.", "L.", "K.", "M.", "S.", "R.", "V.", "N."];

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
  // The signed-in user takes the seeded admin slot so lock/ownership data
  // reads as "yours" without any demo identity switching.
  const me = persona.name;
  const team: Member[] = [
    { id: "M1", name: me, email: persona.email, role: "Admin", skills: ["Refund", "Billing", "Corporate"], status: "active", away: "", cap: 6, rating: 4.8, resp: "1m 50s", done: 41, hue: "#0C66E4" },
    { id: "M2", name: "Priya S.", email: "priya@kflow.app", role: "Sales", skills: ["Sales", "Enrollment", "Corporate"], status: "active", away: "", cap: 6, rating: 4.7, resp: "2m 05s", done: 37, hue: "#6E5DC6" },
    { id: "M3", name: "Arjun M.", email: "arjun@kflow.app", role: "Support", skills: ["Course support", "Technical issue", "Certificate"], status: "active", away: "", cap: 8, rating: 4.5, resp: "3m 20s", done: 58, hue: "#1F845A" },
    { id: "M4", name: "Kavya R.", email: "kavya@kflow.app", role: "Success", skills: ["Course support", "Enrollment", "Feedback"], status: "active", away: "", cap: 6, rating: 4.9, resp: "2m 40s", done: 44, hue: "#B65C02" },
    { id: "M5", name: "Rahul D.", email: "rahul@kflow.app", role: "Billing", skills: ["Refund", "Billing"], status: "inactive", away: "On leave until Dec 5", cap: 6, rating: 4.6, resp: "2m 55s", done: 29, hue: "#C9372C" },
    { id: "M6", name: "Sana K.", email: "sana@kflow.app", role: "Sales", skills: ["Sales", "Corporate"], status: "active", away: "", cap: 5, rating: 4.4, resp: "4m 10s", done: 33, hue: "#42526E" },
  ];

  const chats: Chat[] = [
    {
      id: "CH-2101", name: "Rohan Kulkarni", phone: "+91 98•• ••4821",
      title: "Wants refund, Go syllabus is missing the gRPC module",
      summary: "Rohan bought Go for Backend 3 days ago. The syllabus lists gRPC services but that module is not published yet. He has finished 2 of 10 modules and asks for a full refund. AI raised refund RFD-1042 and asked a refund owner to take over.",
      tags: ["Refund", "Course support"], intent: "Refund request", sent: "neg", priority: "High", status: "ESCALATED", conf: 93,
      course: "Go for Backend", order: "#ORD-8821", lang: "English", ts: now - 14 * MIN, owner: null, lock: null, notified: { to: me, at: now - 12 * MIN }, tried: [me],
      sig: [["Course progress 18%, inside the 7-day window"], ["Syllabus mismatch confirmed: gRPC module is unpublished", 1], ["Refund RFD-1042 already raised and linked"]],
      links: [{ k: "refund", id: "RFD-1042" }],
      tr: [["cu", "I bought Go for Backend 3 days ago. The syllabus said gRPC services but module 7 is missing."], ["ai", "Sorry about that. The gRPC module is scheduled for the January cohort. I can raise a refund request for you."], ["cu", "Yes please. I have only finished two modules."], ["ai", "Done. I raised RFD-1042 and asked a teammate who handles refunds to take over."]],
    },
    {
      id: "CH-2102", name: "Ananya Sharma", phone: "+91 99•• ••9014",
      title: "Charged twice for Rust Fundamentals cohort",
      summary: "Two identical payments of ₹4,999 settled 14 seconds apart. Ananya shared both payment IDs. AI matched them to a client retry and created refund RFD-1043. Waiting for payment confirmation before it replies.",
      tags: ["Billing", "Refund"], intent: "Duplicate charge", sent: "neu", priority: "Normal", status: "AI", conf: 97,
      course: "Rust Fundamentals", order: "#ORD-8839", lang: "English", ts: now - 6 * MIN, owner: null, lock: null, notified: null,
      sig: [["Two charges 14 seconds apart on the same order"], ["Cause: client retry (ch_391A, ch_391B)"], ["Duplicate charges always qualify for a refund"]],
      links: [{ k: "refund", id: "RFD-1043" }],
      tr: [["cu", "I was charged twice for Rust Fundamentals! Payment IDs ch_391A and ch_391B."], ["ai", "Thanks for the IDs. I can see both charges. I am raising a refund for the duplicate one now."]],
    },
    {
      id: "CH-2103", name: "Marcus Vance", phone: "+91 97•• ••1008",
      title: "Bulk pricing for 25 seats, remote live Python cohort",
      summary: "Marcus leads L&D at a 120-person company and wants 25 seats for a remote live Python for Data cohort starting in January. Asks for a quote, invoice with GST, and a trial session. Estimated deal value about ₹1.2 lakh.",
      tags: ["Sales", "Corporate"], intent: "Bulk purchase", sent: "pos", priority: "High", status: "ESCALATED", conf: 95,
      course: "Python for Data", order: "No order yet", lang: "English", ts: now - 9 * MIN, owner: null, lock: null, notified: { to: "Priya S.", at: now - 8 * MIN }, tried: ["Priya S."],
      sig: [["Seats: 25, remote live format preferred"], ["Needs GST invoice and a trial session"], ["Estimated deal value around ₹1,20,000", 1]],
      links: [],
      tr: [["cu", "Hi, we want 25 seats for the remote Python cohort in January. Do you do company pricing?"], ["ai", "Yes, we do. I can bring in a teammate who handles company plans so they can share a quote."], ["cu", "Great. We also need a GST invoice."]],
    },
    {
      id: "CH-2104", name: "Meera Nair", phone: "+91 96•• ••7732",
      title: "Certificate missing after completing 100% of the course",
      summary: "Meera finished Digital Marketing Essentials but the certificate button never appeared. AI checked: module 11 quiz shows as unsubmitted due to a sync gap. Arjun is fixing it manually.",
      tags: ["Certificate", "Technical issue"], intent: "Certificate issue", sent: "neu", priority: "Normal", status: "ACTIVE", conf: 88,
      course: "Digital Marketing Essentials", order: "#ORD-8804", lang: "English", ts: now - 31 * MIN, owner: "Arjun M.", lock: { at: now - 4 * MIN }, notified: null,
      sig: [["Progress shows 100% but quiz 11 is unsubmitted", 1], ["Same sync gap seen on 3 other chats this week"]],
      links: [],
      tr: [["cu", "I completed everything but there is no certificate."], ["ai", "I see the last quiz did not sync. Let me hand you to a teammate to fix it."], ["tm", "Hi Meera, this is Arjun. I am fixing it now and will send the certificate here."]],
    },
    {
      id: "CH-2105", name: "Kabir Mehta", phone: "+91 95•• ••6120",
      title: "Asks if there is a Kubernetes course",
      summary: "Kabir is a backend developer and wants a Kubernetes course, online and self-paced. AI told him none exists yet, added him to the waitlist and logged a demand signal.",
      tags: ["Demand", "Enrollment"], intent: "Course request", sent: "pos", priority: "Normal", status: "AI", conf: 96,
      course: "None", order: "No order yet", lang: "English", ts: now - 3 * MIN, owner: null, lock: null, notified: null,
      sig: [["Topic: Kubernetes, online self-paced"], ["Added to waitlist for DM-01"], ["23rd ask for this topic this month"]],
      links: [{ k: "demand", id: "DM-01" }],
      tr: [["cu", "Do you have a Kubernetes course?"], ["ai", "Not yet, but many learners have asked. I added you to the waitlist and we will message you as soon as it opens."]],
    },
    {
      id: "CH-2106", name: "Elena Rostova", phone: "+91 94•• ••3319",
      title: "Loved the Spoken English course",
      summary: "Elena finished Spoken English and left a 5-star rating. She says mock interviews got her a job offer and asks about the advanced batch.",
      tags: ["Feedback"], intent: "Praise", sent: "pos", priority: "Normal", status: "RESOLVED", conf: 99,
      course: "Spoken English", order: "#ORD-8751", lang: "English", ts: now - 95 * MIN, owner: null, lock: null, notified: null, resolvedBy: "AI",
      sig: [["Rating given: 5 of 5"], ["Interested in the advanced batch (logged to demand)"]],
      links: [],
      tr: [["cu", "The mock interviews were so good, I got an offer!"], ["ai", "That is wonderful news, congratulations! I noted your interest in an advanced batch."]],
    },
    {
      id: "CH-2107", name: "Siddharth Rao", phone: "+91 93•• ••2290",
      title: "Switch from Online to Remote live cohort",
      summary: "Siddharth is on the Online plan for Freelancing Starter and wants to move to the remote live cohort that starts Monday. Price difference is ₹1,500.",
      tags: ["Enrollment", "Course support"], intent: "Plan change", sent: "neu", priority: "Normal", status: "ACTIVE", conf: 91,
      course: "Freelancing Starter", order: "#ORD-8699", lang: "English", ts: now - 22 * MIN, owner: "Kavya R.", lock: { at: now - 6 * MIN }, notified: null,
      sig: [["Seats left in Monday's cohort: 4"], ["Upgrade cost: ₹1,500"]],
      links: [],
      tr: [["cu", "Can I switch to the remote live cohort?"], ["ai", "Yes, there are seats left. A teammate will confirm the upgrade."], ["tm", "Hi Siddharth, I have reserved a seat. Sending you the payment link."]],
    },
    {
      id: "CH-2108", name: "Devika Joshi", phone: "+91 92•• ••7710",
      title: "Zoom link not working for tomorrow's session",
      summary: "Devika says the Zoom link for tomorrow's Freelancing live session shows \u201cmeeting not found\u201d. AI is regenerating the link and re-sending it.",
      tags: ["Technical issue", "Course support"], intent: "Access problem", sent: "neu", priority: "Urgent", status: "AI", conf: 84,
      course: "Freelancing Starter", order: "#ORD-8854", lang: "English", ts: now - 2 * MIN, owner: null, lock: null, notified: null,
      sig: [["Link shows expired for cohort FS-12", 1], ["New link generated, awaiting delivery"]],
      links: [],
      tr: [["cu", "The zoom link says meeting not found"], ["ai", "Sorry about that. I am generating a fresh link for you now."]],
    },
    {
      id: "CH-2109", name: "Nandini Verma", phone: "+91 91•• ••4401",
      title: "Needs GST invoice for team of 8",
      summary: `Nandini needed a GST invoice for 8 Digital Marketing seats. ${first(me)} generated and shared the invoice. Customer confirmed it works for her accounts team.`,
      tags: ["Billing", "Corporate"], intent: "Invoice request", sent: "pos", priority: "Normal", status: "RESOLVED", conf: 90,
      course: "Digital Marketing Essentials", order: "#ORD-8867", lang: "English", ts: now - 210 * MIN, owner: me, lock: null, notified: null, resolvedBy: me,
      sig: [["GST invoice sent"], ["Customer confirmed"]],
      links: [],
      tr: [["cu", "Need a GST invoice for 8 seats."], ["tm", "Sent. Please check your email."], ["cu", "Perfect, thanks."]],
    },
  ];

  const tickets: Refund[] = [
    {
      id: "RFD-1042", order: "#ORD-8821", title: "Go for Backend: gRPC module missing from syllabus",
      name: "Rohan Kulkarni", email: "rohan.k@studioarch.in", date: "Nov 29", pay: "Visa ··4821",
      cat: "Not as described", amt: 6499, prog: 18, st: "AI_TRIAGE", conf: 91, ts: now - 12 * MIN, lock: null, chat: "CH-2101",
      sig: [["Course progress 18%, under the 20% limit"], ["Purchased 3 days ago (day 3 of 7)"], ["Syllabus mismatch confirmed by AI chat summary"]], chk: mk(0),
    },
    {
      id: "RFD-1043", order: "#ORD-8839", title: "Charged twice on Rust Fundamentals cohort",
      name: "Ananya Sharma", email: "ananya@scalegrid.io", date: "Dec 01", pay: "Mastercard ··9014",
      cat: "Duplicate charge", amt: 4999, prog: 6, st: "AI_TRIAGE", conf: 98, ts: now - 31 * MIN, lock: null, chat: "CH-2102",
      sig: [["Two identical charges settled 14 seconds apart"], ["Cause: client retry (ch_391A, ch_391B)"], ["Duplicate charges always qualify"]], chk: mk(0),
    },
    {
      id: "RFD-1038", order: "#ORD-8790", title: "Remote live cohort cancelled by us, 3 seats paid",
      name: "Imran Sheikh", email: "imran@northstar.dev", date: "Nov 30", pay: "Amex ··1008",
      cat: "Cohort change", amt: 14997, prog: 0, st: "MANUAL_REVIEW", conf: 64, ts: now - 180 * MIN, lock: { by: "Priya S.", at: now - 4 * MIN }, chat: null,
      sig: [["Cohort cancelled by KFlow, full refund applies"], ["No sessions attended"], ["Over the ₹10,000 limit, so a person decides", 1]], chk: mk(1),
    },
    {
      id: "RFD-1039", order: "#ORD-8804", title: "Bought Online plan but needs Remote live access",
      name: "Tanvi Bose", email: "tanvi@designcraft.co", date: "Nov 27", pay: "Apple Pay ··7732",
      cat: "Access issue", amt: 7499, prog: 22, st: "MANUAL_REVIEW", conf: 71, ts: now - 300 * MIN, lock: null, chat: null,
      sig: [["Plan on order: Online, customer wanted Remote live"], ["Progress 22%, just over the 20% limit", 1], ["Option: switch plans instead of refunding", 1]], chk: mk(2),
    },
    {
      id: "RFD-1034", order: "#ORD-8742", title: "Webinar bundle never unlocked after payment",
      name: "Kabir Mehta", email: "kabir@finledger.in", date: "Nov 24", pay: "Visa ··6120",
      cat: "Access issue", amt: 1499, prog: 0, st: "IN_PROCESS", conf: 95, ts: now - 60 * MIN, lock: null, chat: null,
      sig: [["Payment captured, entitlement missing"], [`Verified by ${me}`]], chk: mk(3),
    },
    {
      id: "RFD-1035", order: "#ORD-8751", title: "Unused mentoring hours on Digital Marketing add-on",
      name: "Elena Rostova", email: "elena@vectordb.ai", date: "Nov 28", pay: "Mastercard ··3319",
      cat: "Not as described", amt: 2500, prog: 12, st: "IN_PROCESS", conf: 94, ts: now - 120 * MIN, lock: null, chat: null,
      sig: [["0 mentoring hours used from the pack"], ["Approved by Priya S.; bank reversal queued"]], chk: mk(3),
    },
    {
      id: "RFD-1029", order: "#ORD-8699", title: "Enrolment cancelled before cohort start (Public Speaking)",
      name: "Siddharth Rao", email: "sid.rao@minimal.in", date: "Nov 25", pay: "Visa ··2290",
      cat: "Cohort change", amt: 3999, prog: 0, st: "COMPLETED", conf: 99, ts: now - 1440 * MIN, lock: null, chat: null,
      sig: [["Cancelled before the first session"], ["Full refund settled to card ending 2290"]], chk: mk(3),
    },
  ];

  const demand: Demand[] = [
    { id: "DM-01", topic: "Kubernetes for developers", cat: "Tech", mode: "Online", asks: 23, trend: 41, wait: 23, price: 5999, status: "detected", spark: [1, 2, 2, 3, 5, 4, 6], course: null, quotes: ["Do you have a Kubernetes course?", "Looking for Kubernetes after the Go course", "Anything on k8s for backend devs?"], ai: "Mostly backend developers who finished Go for Backend. 70% prefer self-paced." },
    { id: "DM-02", topic: "Spoken English for interviews (live batch)", cat: "Non-tech", mode: "Remote live", asks: 31, trend: 18, wait: 31, price: 2999, status: "considering", spark: [3, 4, 4, 5, 4, 6, 5], course: null, quotes: ["Is there a weekend batch for interview English?", "Need speaking practice with a coach, not videos", "Can we get a live version of Spoken English?"], ai: "Learners finish the self-paced Spoken English and ask for live practice. High completion makes this a strong upsell." },
    { id: "DM-03", topic: "Excel & Power BI for finance teams", cat: "Non-tech", mode: "Online", asks: 17, trend: 9, wait: 17, price: 3499, status: "detected", spark: [2, 2, 3, 2, 3, 3, 3], course: null, quotes: ["Any Excel course for accountants?", "Need Power BI dashboards for work"], ai: "Mostly working professionals and corporate buyers. Several asked for GST-ready invoices, so likely company-paid." },
    { id: "DM-04", topic: "Advanced Rust: async & systems", cat: "Tech", mode: "Remote live", asks: 14, trend: 33, wait: 14, price: 7999, status: "building", spark: [1, 1, 2, 2, 3, 3, 4], course: "CRS-07", quotes: ["What after Rust Fundamentals?", "Want async Rust and tokio"], ai: "Comes from the 31% who completed Rust Fundamentals. Draft course already exists." },
    { id: "DM-05", topic: "Public speaking & storytelling", cat: "Non-tech", mode: "Remote live", asks: 12, trend: 6, wait: 12, price: 3999, status: "detected", spark: [1, 2, 1, 2, 2, 2, 2], course: null, quotes: ["Any course on presentations?", "I freeze when I have to speak at work"], ai: "Overlaps with Spoken English learners. Could be bundled as a second module." },
    { id: "DM-06", topic: "Video editing for creators", cat: "Non-tech", mode: "Online", asks: 9, trend: 22, wait: 9, price: 2499, status: "detected", spark: [0, 1, 1, 1, 2, 2, 3], course: null, quotes: ["Teach video editing for reels?"], ai: "Fast growing but small. Worth watching another two weeks." },
    { id: "DM-00", topic: "Freelancing starter", cat: "Non-tech", mode: "Online", asks: 46, trend: 0, wait: 46, price: 1999, status: "live", spark: [4, 5, 6, 7, 8, 8, 8], course: "CRS-06", quotes: ["How do I find clients?"], ai: "Launched last month. 46 waitlisted learners were notified, 31 enrolled." },
  ];

const mkFiles = (items: [string, string, string, number][]): CourseFile[] =>
  items.map(([name, kind, size, chunks], i) => ({ id: `f${i + 1}-${name.replace(/\W/g, "").slice(0, 6)}`, name, kind, size, chunks, status: "indexed" as const }));

const courses: Course[] = [
  { id: "CRS-01", title: "Rust Fundamentals", cat: "Tech", mode: "Online", price: 4999, status: "Live", enrolled: 312, prog: 54, comp: 31, rating: 4.7, modules: 12, drop: { m: 4, name: "Ownership & borrowing" }, dist: [28, 26, 15, 31], stalled: 41, files: mkFiles([["rust-syllabus-v2.pdf", "Syllabus", "412 KB", 38], ["ownership-deep-dive.pdf", "Notes", "1.2 MB", 64], ["pricing-and-refund-faq.pdf", "FAQ", "88 KB", 12]]) },
  { id: "CRS-02", title: "Go for Backend", cat: "Tech", mode: "Remote live", price: 6499, status: "Live", enrolled: 184, prog: 41, comp: 22, rating: 4.1, modules: 10, drop: { m: 7, name: "gRPC services" }, dist: [34, 30, 14, 22], stalled: 38, files: mkFiles([["go-syllabus-v1.pdf", "Syllabus", "396 KB", 34], ["grpc-module-draft.pdf", "Notes", "620 KB", 21]]) },
  { id: "CRS-03", title: "Python for Data", cat: "Tech", mode: "Online", price: 5499, status: "Live", enrolled: 421, prog: 63, comp: 44, rating: 4.6, modules: 14, drop: { m: 6, name: "Pandas joins" }, dist: [18, 20, 18, 44], stalled: 52, files: mkFiles([["python-syllabus.pdf", "Syllabus", "402 KB", 36], ["pandas-cookbook.pdf", "Notes", "2.1 MB", 96]]) },
  { id: "CRS-04", title: "Spoken English", cat: "Non-tech", mode: "Remote live", price: 2999, status: "Live", enrolled: 538, prog: 68, comp: 52, rating: 4.8, modules: 16, drop: { m: 12, name: "Mock interviews" }, dist: [12, 18, 18, 52], stalled: 27, files: mkFiles([["spoken-english-syllabus.pdf", "Syllabus", "355 KB", 30], ["interview-question-pack.pdf", "Notes", "940 KB", 48]]) },
  { id: "CRS-05", title: "Digital Marketing Essentials", cat: "Non-tech", mode: "Online", price: 3499, status: "Live", enrolled: 267, prog: 49, comp: 29, rating: 4.4, modules: 11, drop: { m: 8, name: "Paid ads" }, dist: [26, 28, 17, 29], stalled: 47 },
  { id: "CRS-06", title: "Freelancing Starter", cat: "Non-tech", mode: "Online", price: 1999, status: "Live", enrolled: 143, prog: 72, comp: 58, rating: 4.7, modules: 8, drop: { m: 5, name: "Pricing your work" }, dist: [10, 14, 18, 58], stalled: 9 },
  { id: "CRS-07", title: "Advanced Rust: async & systems", cat: "Tech", mode: "Remote live", price: 7999, status: "Draft", enrolled: 0, prog: 0, comp: 0, rating: 0, modules: 9, drop: { m: 1, name: "" }, dist: [0, 0, 0, 0], stalled: 0, demand: "DM-04" },
];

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
    { type: "escalation", to: "Priya S.", subj: "[High] Bulk purchase · Marcus Vance (CH-2103)", msg: "25 seats for a remote live Python cohort, GST invoice and trial requested. Awaiting pickup.", ts: now - 8 * MIN, ref: "CH-2103", sla: 10, state: "waiting" },
    { type: "escalation", to: "Kavya R.", subj: "", msg: "Picked up after escalation · 6 min after the email. SLA 30 min.", ts: now - 6 * MIN, ref: "CH-2107", sla: 30, state: "picked" },
    { type: "escalation", to: me, subj: "[High] Refund request · Rohan Kulkarni (CH-2101)", msg: "Go syllabus missing the gRPC module, full refund requested. Awaiting pickup.", ts: now - 12 * MIN, ref: "CH-2101", sla: 15, state: "waiting" },
    { type: "escalation", to: "Arjun M.", subj: "", msg: "Picked up after escalation · 4 min after the email. SLA 15 min.", ts: now - 26 * MIN, ref: "CH-2104", sla: 15, state: "picked" },
    { type: "voice", to: "Rohan Kulkarni", subj: "", msg: "Voice call via Kipps Voice · agreed on a partial refund, written confirmation to follow on WhatsApp.", ts: now - 35 * MIN, ref: "CH-2101", dur: "3m 12s" },
    { type: "whatsapp", to: "Elena Rostova", subj: "", msg: "Hi Elena, your refund of ₹2,500 for #ORD-8751 is verified and processing. Expect an update in 2–4 hours.", ts: now - 120 * MIN, ref: "RFD-1035" },
    { type: "whatsapp", to: "Kabir Mehta", subj: "", msg: "Hi Kabir, your refund of ₹1,499 for #ORD-8742 is verified and processing. Expect an update in 2–4 hours.", ts: now - 60 * MIN, ref: "RFD-1034" },
    { type: "broadcast", to: "46 waitlisted learners", subj: "Freelancing Starter is live", msg: "New course live: Freelancing Starter. Enrol today at the launch price.", ts: now - 3 * 1440 * MIN, ref: "DM-00" },
  ];

  const rules: Rule[] = [
    { tag: "Refund", sla: 15 },
    { tag: "Billing", sla: 20 },
    { tag: "Sales", sla: 10 },
    { tag: "Corporate", sla: 10 },
    { tag: "Enrollment", sla: 30 },
    { tag: "Course support", sla: 30 },
    { tag: "Technical issue", sla: 15 },
    { tag: "Certificate", sla: 60 },
    { tag: "Feedback", sla: 120 },
  ];

  const settings: Settings = {
    workspace: "KFlow",
    supportEmail: "support@example.com",
    theme: "dark",
    kipps: "https://app.kipps.ai/inbox",
    webhook: "https://api.kflow.app/hooks/whatsapp",
    apiKey: "cd_live_8f3k •••• 2m91",
    smtp: { host: "smtp.kflow.app", port: 587, user: "team@kflow.app", pass: "••••••••", from: "team@kflow.app", secure: true },
    voice: { enabled: true, agentVoice: "Aarav · EN-IN (Indian English)", callerId: "+91 80•• ••1000", ringTimeout: 25, fallback: true },
    auto: 85,
    high: 10000,
    windowDays: 7,
    progressLimit: 20,
    reroute: true,
    welcome: true,
  };

  return { team, chats, tickets, demand, courses, groups, log, rules, settings };
}
