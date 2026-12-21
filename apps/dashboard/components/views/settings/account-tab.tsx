"use client";

import { ContactDetail } from "@/components/ui/contact-detail";
import { useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import { useAuth } from "@/hooks/use-auth";
import { useKFlow } from "@/hooks/use-kflow";
import { useConfirm } from "@/hooks/use-confirm";
import type { AccountSession } from "@/lib/types";
import { apiErrorMessage } from "@/lib/api-error";
import { Avatar, Button, Pill } from "@/components/ui/primitives";
import { Field, SettingRow, SettingsBody, SettingsCard, SettingsHead, settingsInput } from "@/components/ui/settings";
import { cn } from "@/lib/cn";
import { canManageTeam } from "@/lib/roles";
import { PersonalAlertsCard } from "./personal-alerts-card";

const fmtDate = (iso: string | null | undefined) =>
  iso
    ? new Date(iso).toLocaleString(undefined, { dateStyle: "medium", timeStyle: "short" })
    : "—";

export function AccountTab() {
  const router = useRouter();
  const { user, signOut, refresh } = useAuth();
  const { toast } = useKFlow();
  const { confirm, dialog } = useConfirm();

  const [name, setName] = useState(user?.name ?? "");
  const [savingName, setSavingName] = useState(false);
  const [sessions, setSessions] = useState<AccountSession[]>([]);
  const [pw, setPw] = useState({ current: "", next: "", confirm: "" });
  const [pwBusy, setPwBusy] = useState(false);

  useEffect(() => {
    if (!user) return;
    let cancelled = false;
    async function loadSessions() {
      try {
        const response = await fetch("/api/auth/sessions", { cache: "no-store" });
        if (!response.ok) return;
        const body = (await response.json()) as { sessions: AccountSession[] };
        if (!cancelled) setSessions(body.sessions ?? []);
      } catch {
        /* list stays empty */
      }
    }
    void loadSessions();
    return () => {
      cancelled = true;
    };
  }, [user]);

  if (!user) return null;

  async function saveName() {
    setSavingName(true);
    try {
      const response = await fetch("/api/auth/me", {
        method: "PATCH",
        headers: { "content-type": "application/json" },
        body: JSON.stringify({ name: name.trim() }),
      });
      if (!response.ok) {
        toast(await apiErrorMessage(response, "Could not save your name"), undefined);
        return;
      }
      await refresh();
      toast("Profile updated", undefined);
    } catch {
      toast("Could not reach the KFlow API", undefined);
    } finally {
      setSavingName(false);
    }
  }

  async function changePassword() {
    if (pw.next !== pw.confirm) {
      toast("New passwords do not match", undefined);
      return;
    }
    setPwBusy(true);
    try {
      const response = await fetch("/api/auth/change-password", {
        method: "POST",
        headers: { "content-type": "application/json" },
        body: JSON.stringify({ currentPassword: pw.current, newPassword: pw.next }),
      });
      if (!response.ok) {
        toast(await apiErrorMessage(response, "Could not change the password"), undefined);
        return;
      }
      setPw({ current: "", next: "", confirm: "" });
      setSessions([]);
      await refresh();
      toast("Password changed", "Other sessions were signed out");
    } catch {
      toast("Could not reach the KFlow API", undefined);
    } finally {
      setPwBusy(false);
    }
  }

  async function revokeSession(id: string) {
    const ok = await confirm({
      title: "Sign out this session?",
      message: "That browser will need to sign in again.",
      confirmLabel: "Sign out",
      danger: true,
    });
    if (!ok) return;
    try {
      const response = await fetch(`/api/auth/sessions/${id}`, { method: "DELETE" });
      if (!response.ok) {
        toast(await apiErrorMessage(response, "Could not sign out that session"), undefined);
        return;
      }
      setSessions((prev) => prev.filter((s) => s.id !== id));
      toast("Session signed out", undefined);
    } catch {
      toast("Could not reach the KFlow API", undefined);
    }
  }

  async function revokeOthers() {
    const ok = await confirm({
      title: "Sign out other sessions?",
      message: "Every other browser signed in as you is signed out immediately. This one stays signed in.",
      confirmLabel: "Sign out others",
      danger: true,
    });
    if (!ok) return;
    try {
      const response = await fetch("/api/auth/sessions/revoke-others", { method: "POST" });
      if (!response.ok) {
        toast(await apiErrorMessage(response, "Could not sign out other sessions"), undefined);
        return;
      }
      setSessions((prev) => prev.filter((s) => s.current));
      toast("Other sessions signed out", undefined);
    } catch {
      toast("Could not reach the KFlow API", undefined);
    }
  }

  const nameDirty = name.trim() !== user.name && name.trim().length > 0;

  return (
    <>
      <SettingsCard>
        <SettingsHead title="Profile" desc="Your account details." />
        <div className="flex flex-wrap items-center gap-4 px-5 py-5">
          <Avatar name={user.name} hue={user.hue ?? "var(--color-avatar-fallback)"} size="md" />
          <div className="min-w-0">
            <div className="flex items-center gap-2">
              <b className="truncate text-[14px] font-semibold text-ink">{user.name}</b>
              <Pill tone={canManageTeam(user.role) ? "brand" : "neutral"}>{user.role}</Pill>
              <Pill tone={user.isActive === false ? "warn" : "success"}>{user.isActive === false ? "Inactive" : "Active"}</Pill>
            </div>
            <small className="block truncate text-[12px] text-mute"><ContactDetail value={user.email} kind="email" /></small>
          </div>
          <dl className="ml-auto grid grid-cols-2 gap-x-6 gap-y-1 text-[11.5px] sm:text-[12px]">
            <dt className="text-mute">Member since</dt>
            <dd className="text-ink-2">{fmtDate(user.createdAt)}</dd>
            <dt className="text-mute">Last login</dt>
            <dd className="text-ink-2">{fmtDate(user.lastLoginAt)}</dd>
            <dt className="text-mute">Updated</dt>
            <dd className="text-ink-2">{fmtDate(user.updatedAt)}</dd>
          </dl>
        </div>
        <div className="border-t border-line px-5 py-4">
          <div className="flex flex-wrap items-end gap-2">
            <Field label="Display name" className="min-w-[220px] flex-1">
              <input className={settingsInput} value={name} onChange={(e) => setName(e.target.value)} />
            </Field>
            <Button size="sm" variant="pri" disabled={!nameDirty || savingName} onClick={() => void saveName()}>
              {savingName ? "Saving…" : "Save"}
            </Button>
          </div>
        </div>
      </SettingsCard>

      <PersonalAlertsCard />

      <SettingsCard>
        <SettingsHead title="Password" desc="Changing it signs out your other sessions." />
        <div className="grid gap-4 px-5 py-5 sm:grid-cols-3">
          <Field label="Current password">
            <input
              type="password"
              className={settingsInput}
              value={pw.current}
              autoComplete="current-password"
              onChange={(e) => setPw({ ...pw, current: e.target.value })}
            />
          </Field>
          <Field label="New password" hint="At least 8 characters">
            <input
              type="password"
              className={settingsInput}
              value={pw.next}
              autoComplete="new-password"
              onChange={(e) => setPw({ ...pw, next: e.target.value })}
            />
          </Field>
          <Field label="Confirm new password">
            <input
              type="password"
              className={settingsInput}
              value={pw.confirm}
              autoComplete="new-password"
              onChange={(e) => setPw({ ...pw, confirm: e.target.value })}
            />
          </Field>
        </div>
        <div className="flex items-center gap-3 border-t border-line bg-col/40 px-5 py-3.5">
          <span className={cn("text-[12px]", pw.next && pw.next.length < 8 ? "text-warn" : "text-mute")}>
            {pw.next && pw.next.length < 8 ? "New password is too short." : "Only you can see this page."}
          </span>
          <Button
            size="sm"
            variant="pri"
            className="ml-auto"
            disabled={pwBusy || !pw.current || pw.next.length < 8}
            onClick={() => void changePassword()}
          >
            {pwBusy ? "Changing…" : "Change password"}
          </Button>
        </div>
      </SettingsCard>

      <SettingsCard>
        <SettingsHead title="Sessions" desc="Places you are signed in right now." />
        <SettingsBody>
          {sessions.length ? (
            sessions.map((session) => (
              <SettingRow
                key={session.id}
                title={session.current ? "This browser" : "Other session"}
                desc={`Signed in ${fmtDate(session.createdAt)} · expires ${fmtDate(session.expiresAt)}`}
              >
                {session.current ? <Pill tone="success">Current</Pill> : null}
                <Button size="sm" variant="ghost" onClick={() => void revokeSession(session.id)}>
                  Sign out
                </Button>
              </SettingRow>
            ))
          ) : (
            <div className="py-4 text-[12.5px] text-mute">Loading sessions…</div>
          )}
        </SettingsBody>
        <div className="flex flex-wrap items-center gap-3 border-t border-line bg-col/40 px-5 py-3.5">
          <Button size="sm" disabled={sessions.length <= 1} onClick={() => void revokeOthers()}>
            Sign out other sessions
          </Button>
          <Button
            size="sm"
            variant="ghost"
            className="ml-auto"
            onClick={async () => {
              await signOut();
              router.push("/login");
            }}
          >
            Sign out of KFlow
          </Button>
        </div>
      </SettingsCard>
      {dialog}
    </>
  );
}
