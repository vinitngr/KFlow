import type { Chat, LogEntry, Refund, Rule } from "./types";

export const MIN = 60_000;
export const LOCK_TTL = 10 * MIN;

export const now = () => Date.now();
export const inr = (n: number) => "₹" + Math.round(n).toLocaleString("en-IN");
export const sum = (a: number[]) => a.reduce((x, y) => x + y, 0);
export const mAgo = (ts: number) => Math.floor((now() - ts) / MIN);
export const ago = (ts: number) => {
  const m = mAgo(ts);
  return m < 1 ? "now" : m < 60 ? `${m}m` : m < 1440 ? `${Math.floor(m / 60)}h` : `${Math.floor(m / 1440)}d`;
};
export const first = (n: string) => n.split(" ")[0];
export const ini = (n: string) => n.split(" ").map((x) => x[0]).join("").replace(".", "");

export function replace<T extends { id: string }>(list: T[], item: T): T[] {
  return list.map((x) => (x.id === item.id ? item : x));
}

export function slaFor(c: Pick<Chat, "tags">, rules: Rule[]) {
  const list = c.tags
    .map((t) => rules.find((r) => r.tag === t)?.sla)
    .filter((x): x is number => Boolean(x));
  return list.length ? Math.min(...list) : 30;
}

export function escalationOf(c: Chat, m: { name: string; email: string }, sla: number, ts?: number): LogEntry {
  return {
    type: "escalation",
    to: m.name,
    subj: `[${c.priority}] ${c.intent} · ${c.name} (${c.id})`,
    msg: `${c.summary} Tags: ${c.tags.join(", ")}. Grab it: kflow.app/c/${c.id}`,
    ts: ts ?? now(),
    ref: c.id,
    sla,
    state: "waiting",
  };
}

export function chatCost(t: Refund) {
  return t.amt;
}
