"use client";

import { useCallback, useEffect, useState } from "react";
import { apiErrorMessage } from "@/lib/api-error";
import type { ActivityEvent, ActivityListResponse } from "@/lib/activity";
import { listTeamRequests, type TeamRequest } from "@/lib/requests-api";
import type { EnrollmentCountsInfo } from "@/lib/types";

export interface OverviewSnapshot {
  requests: TeamRequest[];
  enrollmentCounts: EnrollmentCountsInfo;
  activity: ActivityEvent[];
  activityAvailable: boolean;
  loading: boolean;
  error: string | null;
}

const EMPTY_COUNTS: EnrollmentCountsInfo = {
  total: 0,
  paid: 0,
  awaiting: 0,
  overdue: 0,
  dropped: 0,
};

const INITIAL: OverviewSnapshot = {
  requests: [],
  enrollmentCounts: EMPTY_COUNTS,
  activity: [],
  activityAvailable: false,
  loading: true,
  error: null,
};

async function getJson<T>(url: string, signal: AbortSignal): Promise<T> {
  const response = await fetch(url, { cache: "no-store", signal });
  if (!response.ok) {
    throw new Error(await apiErrorMessage(response, "Could not load overview data."));
  }
  return (await response.json()) as T;
}

/** Lightweight summary feed for the overview. Requests, enrollment counts and
 * (admins only) recent activity refresh together so the page reads as one
 * snapshot instead of several independently flashing widgets. */
export function useOverviewData(includeActivity: boolean) {
  const [snapshot, setSnapshot] = useState<OverviewSnapshot>(INITIAL);
  const [revision, setRevision] = useState(0);
  const refresh = useCallback(() => setRevision((value) => value + 1), []);

  useEffect(() => {
    let active = true;
    const controller = new AbortController();

    async function load() {
      const [requests, enrollments, activity] = await Promise.allSettled([
        listTeamRequests(),
        getJson<{ counts: EnrollmentCountsInfo }>("/api/admin/enrollments", controller.signal),
        includeActivity
          ? getJson<ActivityListResponse>("/api/admin/activity?limit=6", controller.signal)
          : Promise.resolve(null),
      ]);
      if (!active) return;

      const failures: string[] = [];
      if (requests.status === "rejected") {
        failures.push(requests.reason instanceof Error ? requests.reason.message : "Could not load requests.");
      }
      if (enrollments.status === "rejected") {
        failures.push(enrollments.reason instanceof Error ? enrollments.reason.message : "Could not load enrollments.");
      }

      setSnapshot({
        requests: requests.status === "fulfilled" ? requests.value : [],
        enrollmentCounts: enrollments.status === "fulfilled" ? enrollments.value.counts : EMPTY_COUNTS,
        activity: activity.status === "fulfilled" ? activity.value?.events ?? [] : [],
        activityAvailable: includeActivity && activity.status === "fulfilled",
        loading: false,
        error: failures[0] ?? null,
      });
    }

    void load();
    const timer = window.setInterval(() => {
      if (!document.hidden) void load();
    }, 30000);
    const onFocus = () => void load();
    window.addEventListener("focus", onFocus);
    return () => {
      active = false;
      controller.abort();
      window.clearInterval(timer);
      window.removeEventListener("focus", onFocus);
    };
  }, [includeActivity, revision]);

  return { ...snapshot, refresh };
}
