"use client";

/**
 * Enrollments feed (GET/POST /api/admin/enrollments) + row actions.
 *
 * Payment state is gateway-webhook truth, so the list is polled lightly — a
 * payment that lands while someone watches the board appears without a manual
 * refresh. Errors surface as `Error` for the view to toast verbatim.
 */

import { useCallback, useEffect, useState } from "react";
import { apiErrorMessage } from "@/lib/api-error";
import type {
  EnrollmentCountsInfo,
  EnrollmentOrderInfo,
  EnrollmentRowInfo,
} from "@/lib/types";

const BASE = "/api/admin/enrollments";

function actionPath(rowId: string, action: string): string {
  return `/${encodeURIComponent(rowId)}/${action}`;
}

export interface EnrollmentCreateInput {
  name: string;
  phone: string;
  email?: string | null;
  courseId: string;
  batchId?: string | null;
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await fetch(`${BASE}${path}`, {
    ...init,
    cache: "no-store",
    headers: init?.body ? { "content-type": "application/json" } : undefined,
  });
  if (!response.ok) {
    throw new Error(await apiErrorMessage(response, "The enrollments API rejected the request."));
  }
  return (await response.json()) as T;
}

const EMPTY_COUNTS: EnrollmentCountsInfo = {
  total: 0,
  paid: 0,
  awaiting: 0,
  overdue: 0,
  dropped: 0,
};

export function useEnrollments() {
  const [rows, setRows] = useState<EnrollmentRowInfo[]>([]);
  const [counts, setCounts] = useState<EnrollmentCountsInfo>(EMPTY_COUNTS);
  const [loading, setLoading] = useState(true);
  const [busyId, setBusyId] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  const reload = useCallback(async () => {
    try {
      const body = await request<{ rows: EnrollmentRowInfo[]; counts: EnrollmentCountsInfo }>("");
      setRows(body.rows ?? []);
      setCounts(body.counts ?? EMPTY_COUNTS);
      setError(null);
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : "Could not load enrollments.");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void reload();
  }, [reload]);

  // Payment status arrives via webhooks, not through this tab; poll so the
  // board reflects reality while it is open.
  useEffect(() => {
    const timer = setInterval(() => void reload(), 6000);
    return () => clearInterval(timer);
  }, [reload]);

  const runRow = useCallback(
    async (rowId: string, action: () => Promise<unknown>) => {
      setBusyId(rowId);
      try {
        await action();
        await reload();
      } finally {
        setBusyId(null);
      }
    },
    [reload]
  );

  const create = useCallback(
    async (input: EnrollmentCreateInput): Promise<EnrollmentOrderInfo> => {
      const body = await request<{ order: EnrollmentOrderInfo; enrollmentId: string | null }>("", {
        method: "POST",
        body: JSON.stringify(input),
      });
      await reload();
      return body.order;
    },
    [reload]
  );

  const regenerate = useCallback(
    (row: EnrollmentRowInfo) =>
      runRow(row.id, () => request(actionPath(row.id, "payment-link"), { method: "POST" })),
    [runRow]
  );

  const markPaid = useCallback(
    (row: EnrollmentRowInfo) =>
      runRow(row.id, () => request(actionPath(row.id, "mark-paid"), { method: "POST" })),
    [runRow]
  );

  const drop = useCallback(
    (row: EnrollmentRowInfo) =>
      runRow(row.id, () => request(actionPath(row.id, "drop"), { method: "POST" })),
    [runRow]
  );

  return { rows, counts, loading, error, busyId, reload, create, regenerate, markPaid, drop };
}
