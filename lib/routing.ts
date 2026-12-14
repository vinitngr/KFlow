import type { Chat, Member } from "./types";

export function load(m: Member, chats: Chat[]) {
  return chats.filter(
    (c) =>
      (c.status === "ACTIVE" && c.owner === m.name) ||
      (c.status === "ESCALATED" && c.notified?.to === m.name)
  ).length;
}

export interface Ranked {
  m: Member;
  hit: string[];
  l: number;
  score: number;
  ex: string | null;
}

export function rank(c: Chat, team: Member[], chats: Chat[], tried: string[] = []): Ranked[] {
  const need = c.tags.filter((t) => SKILLS.includes(t));
  return team
    .map((m) => {
      const l = load(m, chats);
      const hit = need.filter((s) => m.skills.includes(s));
      const match = need.length ? hit.length / need.length : 0.4;
      const free = Math.max(0, 1 - l / m.cap);
      let score = Math.round(55 * match + 25 * free + 20 * Math.min(1, Math.max(0, m.rating - 4)));
      if (!hit.length && m.role === "Admin") score += 12;
      let ex: string | null = null;
      if (m.status !== "active") ex = m.away || "Inactive";
      else if (tried.includes(m.name)) ex = "Already tried";
      else if (l >= m.cap) ex = "At capacity";
      return { m, hit, l, score, ex };
    })
    .sort((a, b) => (a.ex ? 1 : 0) - (b.ex ? 1 : 0) || b.score - a.score);
}

export const SKILLS = [
  "Refund",
  "Billing",
  "Sales",
  "Enrollment",
  "Course support",
  "Technical issue",
  "Certificate",
  "Feedback",
  "Corporate",
];
