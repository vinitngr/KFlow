import type { GroupKind } from "@/lib/types";
import type { Tone } from "@/components/ui/primitives";
import { resolveVariableTokens, type VariableDef } from "@/components/ui/variable-input";

export type MergeMode = "union" | "intersect";

export interface TemplateSlot {
  /** Placeholder key inside `{{token}}` in the template body. */
  token: string;
  label: string;
  example: string;
  /** Variable pre-inserted into the field; empty means the operator types a value or picks one with `/`. */
  defaultVariable?: string;
}

export interface BroadcastTemplate {
  id: string;
  name: string;
  body: string;
  slots: TemplateSlot[];
  /** Template carries an image attachment (mock upload until Kipps lands). */
  image?: boolean;
  desc: string;
}

/** Contact-shaped data used to resolve per-recipient variables in the preview. */
export interface PreviewRecipient {
  name: string;
  phone: string;
  email?: string;
  source: string;
  poolName: string;
  poolKind: string;
}

export const SAMPLE_RECIPIENT: PreviewRecipient = {
  name: "Aarav P.",
  phone: "+91 98•• ••1245",
  email: "aarav.p@example.com",
  source: "waitlist",
  poolName: "Sample pool",
  poolKind: "Manual",
};

/** Variables available to every input in the broadcast composer (via `/`). */
export const BROADCAST_VARIABLES: VariableDef[] = [
  // Per-recipient: each contact gets their own value when the message is sent.
  { path: "contact.name", label: "Contact name", scope: "recipient", hint: "Each recipient's own name", example: "Aarav P." },
  { path: "contact.phone", label: "Contact phone", scope: "recipient", hint: "Their WhatsApp number", example: "+91 98•• ••1245" },
  { path: "contact.email", label: "Contact email", scope: "recipient", hint: "From their contact card", example: "aarav.p@example.com" },
  { path: "contact.source", label: "Contact source", scope: "recipient", hint: "How they joined the pool", example: "waitlist" },
  { path: "pool.name", label: "Pool name", scope: "recipient", hint: "The pool they came from", example: "Kubernetes waitlist" },
  { path: "pool.kind", label: "Pool kind", scope: "recipient", hint: "Waitlist, cohort, segment…", example: "Waitlist" },
  // Shared: same value for everyone in this broadcast.
  { path: "course.title", label: "Course title", scope: "shared", hint: "The course this broadcast is about", example: "Python for Class 9" },
  { path: "course.startDate", label: "Course start date", scope: "shared", hint: "Next batch start", example: "12 Jan" },
  { path: "batch.startTime", label: "Next class time", scope: "shared", hint: "For demo and class reminders", example: "7:00 PM" },
  { path: "batch.meetLink", label: "Meet link", scope: "shared", hint: "Google Meet join link", example: "https://meet.google.com/abc-defg-hij" },
  { path: "fee.dueDate", label: "Fee due date", scope: "shared", hint: "Payment deadline", example: "20 Jan" },
  { path: "payment.link", label: "Payment link", scope: "shared", hint: "Checkout link for the order", example: "https://pay.kflow.app/ord-8842" },
  { path: "resource.type", label: "Resource type", scope: "shared", hint: "Worksheet, notes, recording…", example: "worksheet" },
  { path: "workspace.name", label: "Workspace name", scope: "shared", hint: "Your KFlow workspace", example: "KFlow" },
];

/** Mock catalogue — real templates arrive with the Kipps broadcast contract (TBD). */
export const BROADCAST_TEMPLATES: BroadcastTemplate[] = [
  {
    id: "t1",
    name: "Course live",
    desc: "Kick-off announcement for a cohort",
    body: "Hi {{name}}, {{course}} is live starting {{date}}.",
    slots: [
      { token: "name", label: "Name", example: "Aarav", defaultVariable: "contact.name" },
      { token: "course", label: "Course", example: "Python for Class 9", defaultVariable: "course.title" },
      { token: "date", label: "Start date", example: "12 Jan", defaultVariable: "course.startDate" },
    ],
  },
  {
    id: "t2",
    name: "Fee reminder",
    desc: "Nudge for pending payments",
    body: "Hi {{name}}, the fee for {{course}} is due {{date}}. Pay here: {{link}}",
    slots: [
      { token: "name", label: "Name", example: "Aarav", defaultVariable: "contact.name" },
      { token: "course", label: "Course", example: "Python for Class 9", defaultVariable: "course.title" },
      { token: "date", label: "Due date", example: "20 Jan", defaultVariable: "fee.dueDate" },
      { token: "link", label: "Payment link", example: "https://pay.kflow.app/…", defaultVariable: "payment.link" },
    ],
  },
  {
    id: "t3",
    name: "Demo tomorrow",
    desc: "Reminder with the Meet link",
    body: "Hi {{name}}, your demo for {{course}} is tomorrow at {{time}}. Join: {{meet}}",
    slots: [
      { token: "name", label: "Name", example: "Aarav", defaultVariable: "contact.name" },
      { token: "course", label: "Course", example: "Python for Class 9", defaultVariable: "course.title" },
      { token: "time", label: "Time", example: "7:00 PM", defaultVariable: "batch.startTime" },
      { token: "meet", label: "Meet link", example: "https://meet.google.com/…", defaultVariable: "batch.meetLink" },
    ],
  },
  {
    id: "t4",
    name: "New resource",
    desc: "Announcement with an image attachment",
    body: "Hi {{name}}, a new {{type}} for {{course}} is ready.",
    image: true,
    slots: [
      { token: "name", label: "Name", example: "Aarav", defaultVariable: "contact.name" },
      { token: "type", label: "Resource type", example: "worksheet", defaultVariable: "resource.type" },
      { token: "course", label: "Course", example: "Python for Class 9", defaultVariable: "course.title" },
    ],
  },
];

/** Initial field values for a template: each slot prefilled with its default variable token. */
export function defaultSlotValues(t: BroadcastTemplate): Record<string, string> {
  const out: Record<string, string> = {};
  for (const s of t.slots) out[s.token] = s.defaultVariable ? `{{${s.defaultVariable}}}` : "";
  return out;
}

/** Resolve one variable path for the preview (or keep the token when there is no recipient to preview for). */
export function resolveBroadcastVariable(path: string, recipient: PreviewRecipient | null): string {
  const def = BROADCAST_VARIABLES.find((v) => v.path === path);
  if (!def) return `{{${path}}}`;
  if (def.scope === "shared") return def.example;
  if (!recipient) return `{{${path}}}`;
  switch (path) {
    case "contact.name":
      return recipient.name;
    case "contact.phone":
      return recipient.phone;
    case "contact.email":
      return recipient.email || def.example;
    case "contact.source":
      return recipient.source;
    case "pool.name":
      return recipient.poolName;
    case "pool.kind":
      return recipient.poolKind;
    default:
      return def.example;
  }
}

/** Fill a template body: slot values replace `{{token}}`, and any variables inside them resolve. */
export function composeTemplateBody(
  template: BroadcastTemplate,
  values: Record<string, string>,
  recipient: PreviewRecipient | null,
): string {
  return template.body.replace(/{{(\w+)}}/g, (match, token: string) => {
    const raw = values[token]?.trim();
    if (!raw) return match;
    return resolveVariableTokens(raw, (path) => resolveBroadcastVariable(path, recipient));
  });
}

/** True when a field is empty or still references a variable that does not exist. */
export function slotIsUnfilled(value: string): boolean {
  const raw = value.trim();
  if (!raw) return true;
  const paths = Array.from(raw.matchAll(/{{([\w.]+)}}/g), (m) => m[1]);
  return paths.some((p) => !BROADCAST_VARIABLES.some((v) => v.path === p));
}

/** Scope of the variables referenced by a field value (per-recipient wins over shared). */
export function variableScope(value: string): "recipient" | "shared" | null {
  const paths = Array.from(value.matchAll(/{{([\w.]+)}}/g), (m) => m[1]);
  const defs = paths
    .map((p) => BROADCAST_VARIABLES.find((v) => v.path === p))
    .filter((d): d is VariableDef => Boolean(d));
  if (!defs.length) return null;
  return defs.some((d) => d.scope === "recipient") ? "recipient" : "shared";
}

export const GROUP_KINDS: GroupKind[] = ["manual", "waitlist", "cohort", "refund", "segment"];

export const KIND_LABEL: Record<GroupKind, string> = {
  waitlist: "Waitlist",
  cohort: "Cohort",
  refund: "Refund",
  segment: "Segment",
  manual: "Manual",
};

export const KIND_TONE: Record<GroupKind, Tone> = {
  waitlist: "brand",
  cohort: "accent",
  refund: "danger",
  segment: "warn",
  manual: "neutral",
};
