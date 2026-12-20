"use client";

import { useEffect, useState } from "react";
import { apiErrorMessage } from "@/lib/api-error";
import type {
  ActivityActor,
  ActivityActorListResponse,
  ActivityListResponse,
} from "@/lib/activity";

export function useActivity(
  category: string,
  who: string,
  query: string,
  offset: number,
  revision: number,
) {
  const [result, setResult] = useState<ActivityListResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [actors, setActors] = useState<ActivityActor[]>([]);
  const [actorsError, setActorsError] = useState<string | null>(null);

  useEffect(() => {
    const controller = new AbortController();
    async function loadActors() {
      setActorsError(null);
      try {
        const response = await fetch("/api/admin/activity/actors", {
          cache: "no-store",
          signal: controller.signal,
        });
        if (!response.ok) {
          throw new Error(await apiErrorMessage(response, "Could not load team members."));
        }
        const body = (await response.json()) as ActivityActorListResponse;
        if (!body.ok || !Array.isArray(body.actors)) {
          throw new Error("The team member response was invalid.");
        }
        if (!controller.signal.aborted) {
          // Guard against duplicate actor ids so React keys stay unique.
          const unique = new Map(body.actors.map((actor) => [actor.id, actor]));
          setActors([...unique.values()]);
        }
      } catch (cause) {
        if (!controller.signal.aborted) {
          setActors([]);
          setActorsError(cause instanceof Error ? cause.message : "Could not load team members.");
        }
      }
    }
    void loadActors();
    return () => controller.abort();
  }, []);

  useEffect(() => {
    const controller = new AbortController();
    async function load() {
      setLoading(true);
      setError(null);
      const params = new URLSearchParams({ limit: "50", offset: String(offset) });
      if (category) params.set("category", category);
      if (who) params.set("who", who);
      if (query.trim()) params.set("q", query.trim());
      try {
        const response = await fetch(`/api/admin/activity?${params}`, {
          cache: "no-store", signal: controller.signal,
        });
        if (!response.ok) throw new Error(await apiErrorMessage(response, "Could not load activity."));
        const body = await response.json() as ActivityListResponse;
        if (!controller.signal.aborted) setResult(body);
      } catch (cause) {
        if (!controller.signal.aborted) {
          setResult(null);
          setError(cause instanceof Error ? cause.message : "Could not load activity.");
        }
      } finally {
        if (!controller.signal.aborted) setLoading(false);
      }
    }
    void load();
    return () => controller.abort();
  }, [category, who, query, offset, revision]);

  return { result, loading, error, actors, actorsError };
}
