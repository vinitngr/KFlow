"use client";

import { useCallback, useEffect, useState } from "react";
import { apiErrorMessage } from "@/lib/api-error";
import { ESCALATIONS_CHANGED_EVENT } from "@/lib/events";
import type { TeamInviteInput, TeamInviteResult, TeamMember, TeamPatchInput } from "@/lib/types";

interface TeamResponse {
  ok: boolean;
  members: TeamMember[];
  tags: string[];
  viewerRole: string;
}

/** Data hook for the real team API. Permissions are enforced server-side;
 * this only relays them (viewerRole) so the UI can hide admin-only controls. */
export function useTeam() {
  const [members, setMembers] = useState<TeamMember[]>([]);
  const [tags, setTags] = useState<string[]>([]);
  const [viewerRole, setViewerRole] = useState("");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(async () => {
    try {
      const response = await fetch("/api/admin/team", { cache: "no-store" });
      if (!response.ok) {
        setError(await apiErrorMessage(response, "Could not load the team."));
        setMembers([]);
        return;
      }
      const body = (await response.json()) as TeamResponse;
      setMembers(body.members ?? []);
      setTags(body.tags ?? []);
      setViewerRole(body.viewerRole ?? "");
      setError(null);
    } catch {
      setError("Could not reach the KFlow API. Make sure the API server is running.");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void load();
  }, [load]);

  // Keep presence fresh for everyone looking at the page: refetch when the
  // tab regains focus and on a slow poll while visible. Background loads are
  // silent (no loading flash) — the initial fetch owns the loading state.
  useEffect(() => {
    const refetch = () => {
      if (document.visibilityState === "visible") void load();
    };
    window.addEventListener("focus", refetch);
    document.addEventListener("visibilitychange", refetch);
    window.addEventListener(ESCALATIONS_CHANGED_EVENT, refetch);
    const timer = window.setInterval(refetch, 5000);
    return () => {
      window.removeEventListener("focus", refetch);
      document.removeEventListener("visibilitychange", refetch);
      window.removeEventListener(ESCALATIONS_CHANGED_EVENT, refetch);
      window.clearInterval(timer);
    };
  }, [load]);

  const invite = useCallback(
    async (input: TeamInviteInput): Promise<TeamInviteResult> => {
      const response = await fetch("/api/admin/team", {
        method: "POST",
        headers: { "content-type": "application/json" },
        body: JSON.stringify(input),
      });
      if (!response.ok) {
        return {
          ok: false,
          setupUrl: null,
          emailSent: false,
          emailDetail: await apiErrorMessage(response, "Could not send the invite."),
        };
      }
      const body = (await response.json()) as {
        member: TeamMember;
        setupUrl: string | null;
        emailSent: boolean;
        emailDetail: string;
      };
      setMembers((prev) => [...prev, body.member]);
      return { ok: true, setupUrl: body.setupUrl, emailSent: body.emailSent, emailDetail: body.emailDetail };
    },
    []
  );

  const update = useCallback(async (id: string, patch: TeamPatchInput): Promise<boolean> => {
    const response = await fetch(`/api/admin/team/${id}`, {
      method: "PATCH",
      headers: { "content-type": "application/json" },
      body: JSON.stringify(patch),
    });
    if (!response.ok) {
      setError(await apiErrorMessage(response, "Could not save the member."));
      return false;
    }
    const body = (await response.json()) as { member: TeamMember };
    setMembers((prev) => prev.map((m) => (m.id === id ? body.member : m)));
    return true;
  }, []);

  const remove = useCallback(async (id: string): Promise<boolean> => {
    const response = await fetch(`/api/admin/team/${id}`, { method: "DELETE" });
    if (!response.ok) {
      setError(await apiErrorMessage(response, "Could not remove the member."));
      return false;
    }
    setMembers((prev) => prev.filter((m) => m.id !== id));
    return true;
  }, []);

  const resend = useCallback(async (id: string): Promise<TeamInviteResult> => {
    const response = await fetch(`/api/admin/team/${id}/resend-invite`, { method: "POST" });
    if (!response.ok) {
      return {
        ok: false,
        setupUrl: null,
        emailSent: false,
        emailDetail: await apiErrorMessage(response, "Could not resend the invite."),
      };
    }
    const body = (await response.json()) as {
      emailSent: boolean;
      emailDetail: string;
      setupUrl: string | null;
    };
    await load(); // invitedAt may change
    return { ok: true, setupUrl: body.setupUrl, emailSent: body.emailSent, emailDetail: body.emailDetail };
  }, [load]);

  return { members, tags, viewerRole, loading, error, reload: load, invite, update, remove, resend };
}
