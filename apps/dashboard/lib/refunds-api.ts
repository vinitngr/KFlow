import { apiErrorMessage } from "@/lib/api-error";

export const STAGES = ["AI_TRIAGE", "MANUAL_REVIEW", "IN_PROCESS", "COMPLETED"] as const;
export type RefundStage = typeof STAGES[number];
export type RefundStatus = RefundStage | "DECLINED";
export const REASONS = ["not_as_described", "schedule_conflict", "access_issue", "duplicate_charge", "financial", "other"] as const;
export type RefundReason = typeof REASONS[number];
type Actor = { id: string; name: string } | null;
export interface RefundRecord {
  id: string; phone: string; conversationPhone: string; contactId: string | null; contactName: string | null;
  kippsContactId: string | null; contactMatch: string; orderId: string | null; enrollmentId: string | null;
  orderPaidAt: string | null; refundWindowEndsAt: string | null;
  outsideRefundWindow: boolean; processingDueAt: string | null; processingOverdue: boolean;
  progressLimit: number; progressOverLimit: boolean;
  submittedOrder: string | null; courseId: string | null; courseTitle: string;
  reasonCode: RefundReason; reason: string; proof: string; amount: number | null;
  progress: number | null; status: RefundStatus; version: number; owner: Actor;
  createdBy: Actor; reviewedBy: Actor; approvedBy: Actor; paidBy: Actor;
  claimedAt: string | null; reviewedAt: string | null; approvedAt: string | null; paidAt: string | null;
  identityVerified: boolean; proofVerified: boolean; settlementReference: string | null;
  decisionNote: string;
  assessment: { score: number; threshold: number; checks: { code: string; passed: boolean; detail: string }[]; policy: Record<string, number | boolean> };
  notification: { status: string; template: string | null; detail: string };
  history: { action: string; actorId: string | null; actorName: string; note: string; createdAt: string }[];
  createdAt: string; updatedAt: string;
}
export interface RefundInput {
  phone: string; refundPhone?: string; courseTitle?: string; courseId?: string;
  orderId?: string; reasonCode: RefundReason; reason: string; proof?: string; idempotencyKey: string;
}
export interface RefundOptions {
  contactId: string | null; contactName: string | null; phone: string;
  orders: { id: string; courseId: string; courseTitle: string; amount: number; paidAt: string | null; progress: number | null }[];
  courses: { id: string; title: string; progress: number | null }[];
}
export interface RefundCommand {
  action: "claim" | "release" | "verify" | "approve" | "reject" | "settle" | "review";
  version: number; idempotencyKey: string; note?: string; orderId?: string;
  identityVerified?: boolean; proofVerified?: boolean; amount?: number; settlementReference?: string;
}
async function request<T>(path: string, body?: unknown): Promise<T> {
  const response = await fetch(`/api/admin/refunds${path}`, {
    cache: "no-store", ...(body ? { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify(body) } : {}),
  });
  if (!response.ok) throw new Error(await apiErrorMessage(response, "Unable to load or update refunds."));
  return response.json() as Promise<T>;
}
export const listRefunds = () => request<{ refunds: RefundRecord[] }>("");
export const createRefund = (payload: RefundInput) => request<RefundRecord>("", payload);
export const getRefundOptions = (phone: string) => request<RefundOptions>(`/options?phone=${encodeURIComponent(phone)}`);
export const actOnRefund = (id: string, payload: RefundCommand) => request<RefundRecord>(`/${id}/actions`, payload);
