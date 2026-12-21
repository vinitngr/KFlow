/**
 * Demand radar API client (GET/PATCH/DELETE /api/admin/demand).
 *
 * Wire shapes match `apps/api/src/kflow_api/schemas/demand.py`. The UI keeps
 * a few short alias fields (`cat`, `mode`, `wait`, `price`, `trend`) so the
 * existing demand widgets and the overview radar stay unchanged.
 */

import { apiErrorMessage } from "./api-error";
import type { Demand, DemandDay, DemandEntry, DemandStatus } from "./types";

const BASE = "/api/admin/demand";

interface ApiEntry {
  id: string;
  contactId: string | null;
  learnerName: string | null;
  phone: string | null;
  email: string | null;
  format: string | null;
  level: string | null;
  budgetMin: number | null;
  budgetMax: number | null;
  notes: string | null;
  askedTopic: string | null;
  source: string | null;
  conversationId: string | null;
  askCount: number;
  interestLevel: "casual" | "warm" | "high";
  tags?: string[];
  createdAt: string;
  updatedAt: string;
}

interface ApiDemand {
  id: string;
  topic: string;
  normalizedKey: string;
  keywords: string[];
  category: string;
  format: string | null;
  level: string | null;
  budgetMin: number | null;
  budgetMax: number | null;
  suggestedPrice: number;
  currency: string;
  status: DemandStatus;
  asks: number;
  waitlistCount: number;
  potentialRevenue: number;
  trendPct: number;
  spark: number[];
  linkedCourseId: string | null;
  waitlist: ApiEntry[];
  createdAt: string;
  updatedAt: string;
}

interface ApiSummary {
  totalTopics: number;
  totalAsks: number;
  totalWaitlist: number;
  potentialRevenue: number;
  byStatus: Record<string, number>;
  daily: DemandDay[];
}

export interface DemandFeed {
  demand: Demand[];
  summary: ApiSummary;
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await fetch(`${BASE}${path}`, {
    ...init,
    cache: "no-store",
    headers: init?.body ? { "content-type": "application/json" } : undefined,
  });
  if (!response.ok) {
    throw new Error(await apiErrorMessage(response, "The demand API rejected the request."));
  }
  return (await response.json()) as T;
}

function toEntry(entry: ApiEntry): DemandEntry {
  return { ...entry };
}

function toDemand(row: ApiDemand): Demand {
  const entries = (row.waitlist ?? []).map(toEntry);
  const quotes = entries
    .map((entry) => entry.askedTopic || entry.notes || "")
    .filter((text): text is string => Boolean(text));
  return {
    id: row.id,
    topic: row.topic,
    normalizedKey: row.normalizedKey,
    keywords: row.keywords ?? [],
    category: row.category,
    format: row.format,
    level: row.level,
    budgetMin: row.budgetMin,
    budgetMax: row.budgetMax,
    suggestedPrice: row.suggestedPrice,
    currency: row.currency,
    status: row.status,
    asks: row.asks,
    waitlistCount: row.waitlistCount,
    potentialRevenue: row.potentialRevenue,
    trendPct: row.trendPct,
    spark: row.spark ?? [],
    linkedCourseId: row.linkedCourseId,
    entries,
    createdAt: row.createdAt,
    updatedAt: row.updatedAt,
    // Short aliases used by the existing demand widgets.
    cat: row.category,
    mode: row.format ?? "Any",
    wait: row.waitlistCount,
    price: row.suggestedPrice,
    trend: row.trendPct,
    course: row.linkedCourseId,
    quotes,
    ai: `First asked ${row.createdAt.slice(0, 10)} · last activity ${row.updatedAt.slice(0, 10)}`,
  };
}

export async function listDemand(): Promise<DemandFeed> {
  const body = await request<{ demand: ApiDemand[]; summary: ApiSummary }>("");
  return {
    demand: (body.demand ?? []).map(toDemand),
    summary: body.summary,
  };
}

export async function updateDemandStatus(id: string, status: DemandStatus): Promise<Demand> {
  const body = await request<ApiDemand>(`/${id}`, {
    method: "PATCH",
    body: JSON.stringify({ status }),
  });
  return toDemand(body);
}

export async function deleteDemand(id: string): Promise<void> {
  await request<{ removedId: string }>(`/${id}`, { method: "DELETE" });
}

export interface LaunchResult {
  idempotencyKey: string;
  accepted: number;
  alreadySent: number;
  uncertain: number;
  recipients: { entryId: string; status: string }[];
}

async function courseLaunchRequest<T>(courseId: string, init?: RequestInit): Promise<T> {
  const response = await fetch(`/api/admin/courses/${encodeURIComponent(courseId)}/launch`, {
    ...init,
    cache: "no-store",
    headers: init?.body ? { "content-type": "application/json" } : undefined,
  });
  if (!response.ok) throw new Error(await apiErrorMessage(response, "Could not reach the course launch API."));
  return (await response.json()) as T;
}

export async function launchStatus(courseId: string): Promise<Record<string, string>> {
  const body = await courseLaunchRequest<{ recipients: { entryId: string; status: string }[] }>(courseId);
  return Object.fromEntries(body.recipients.map((row) => [row.entryId, row.status]));
}

export async function sendCourseLaunch(
  courseId: string, entryIds: string[], earlyBirdUntil: string,
): Promise<LaunchResult> {
  return courseLaunchRequest<LaunchResult>(courseId, {
    method: "POST",
    body: JSON.stringify({ idempotencyKey: crypto.randomUUID(), entryIds, earlyBirdUntil }),
  });
}
