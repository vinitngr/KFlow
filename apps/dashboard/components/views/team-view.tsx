"use client";

import { ContactDetail } from "@/components/ui/contact-detail";
import { useMemo, useState } from "react";
import { useAuth } from "@/hooks/use-auth";
import { useKFlow } from "@/hooks/use-kflow";
import { useConfirm } from "@/hooks/use-confirm";
import { useTeam } from "@/hooks/use-team";
import type { TeamMember } from "@/lib/types";
import { canManageTeam, isOwner } from "@/lib/roles";
import { Avatar, Button, Chip, Lozenge, Pill, Toggle } from "@/components/ui/primitives";
import { Icon } from "@/components/ui/icons";
import { MemberModal } from "@/components/modals/member-modal";
import { cn } from "@/lib/cn";

type Filter = "all" | "active" | "invited";

const fmtDate = (iso: string | null | undefined) =>
  iso
    ? new Date(iso).toLocaleString(undefined, { dateStyle: "medium", timeStyle: "short" })
    : "—";

/** Deterministic avatar colour for the inviter mini-badge (client-side only). */
const INVITER_HUES = ["#0C66E4", "#6E5DC6", "#1F845A", "#B65C02", "#C9372C", "var(--color-avatar-fallback)"];
function hueForName(name: string): string {
  let hash = 0;
  for (let i = 0; i < name.length; i++) hash = (hash * 31 + name.charCodeAt(i)) % 997;
  return INVITER_HUES[hash % INVITER_HUES.length];
}

const iconBtn =
  "grid h-7 w-7 place-items-center rounded-md border border-transparent text-mute transition-colors hover:border-line-2 hover:bg-col hover:text-ink";

export function TeamView() {
  const { user, refresh } = useAuth();
  const { toast } = useKFlow();
  const { confirm, dialog } = useConfirm();
  const { members, tags, loading, error, invite, update, remove, resend, reload } = useTeam();
  const [filter, setFilter] = useState<Filter>("all");
  const [modalMember, setModalMember] = useState<TeamMember | null | undefined>(undefined); // undefined = closed
  const [busyId, setBusyId] = useState<string | null>(null);

  const canEdit = canManageTeam(user?.role ?? "");
  const myId = user?.id ?? null;
  const selfMember = myId ? members.find((m) => m.id === myId) ?? null : null;

  const counts = useMemo(
    () => ({
      all: members.length,
      active: members.filter((m) => m.status === "active").length,
      invited: members.filter((m) => m.status === "pending").length,
    }),
    [members]
  );
  const list = members.filter((m) =>
    filter === "all" ? true : filter === "active" ? m.status === "active" : m.status === "pending"
  );

  async function toggleStatus(m: TeamMember) {
    const next = m.status === "disabled" ? "active" : "disabled";
    if (next === "disabled") {
      const ok = await confirm({
        title: `Disable ${m.name}?`,
        message: "Their live sessions end immediately and they can't sign in until re-enabled.",
        confirmLabel: "Disable",
        danger: true,
      });
      if (!ok) return;
    }
    setBusyId(m.id);
    try {
      const ok = await update(m.id, { status: next });
      if (ok) {
        toast(
          next === "disabled" ? `${m.name} disabled` : `${m.name} enabled`,
          next === "disabled" ? "Their sessions were ended." : "They can sign in again."
        );
      }
    } finally {
      setBusyId(null);
    }
  }

  async function toggleAvailability(m: TeamMember) {
    const next = !m.available;
    setBusyId(m.id);
    try {
      const ok = await update(m.id, { available: next });
      if (ok) {
        toast(
          next ? "You're available for chats" : "You're away",
          next
            ? "New escalations can be routed to you again."
            : "Auto-routing skips you until you're back. Your inbox and sessions stay."
        );
      }
    } finally {
      setBusyId(null);
    }
  }

  async function doResend(m: TeamMember) {
    setBusyId(m.id);
    try {
      const result = await resend(m.id);
      if (result.emailSent) toast("Invite resent", "A fresh link is on its way.");
      else toast("Invite resent, email failed", result.emailDetail || "Check email delivery settings");
    } finally {
      setBusyId(null);
    }
  }

  async function doRemove(m: TeamMember) {
    const ok = await confirm({
      title: `Remove ${m.name}?`,
      message: "Their account, invite and sessions are deleted. This can't be undone.",
      confirmLabel: "Remove",
      danger: true,
    });
    if (!ok) return;
    setBusyId(m.id);
    try {
      const done = await remove(m.id);
      if (done) toast(`${m.name} removed`, "Their sessions and invite were revoked.");
    } finally {
      setBusyId(null);
    }
  }

  function rowActions(m: TeamMember) {
    if (!canEdit || isOwner(m.role)) return null;
    const busy = busyId === m.id;
    return (
      <div className="flex justify-end gap-1">
        {m.status === "pending" ? (
          <button type="button" className={iconBtn} title="Resend invite email" disabled={busy} onClick={() => void doResend(m)}>
            <Icon name="mail" size={14} />
          </button>
        ) : null}
        <button type="button" className={iconBtn} title="Edit member" onClick={() => setModalMember(m)}>
          <Icon name="edit" size={14} />
        </button>
        <button type="button" className={cn(iconBtn, "hover:text-danger")} title="Remove member" disabled={busy} onClick={() => void doRemove(m)}>
          <Icon name="trash" size={14} />
        </button>
      </div>
    );
  }

  return (
    <>
      <header className="px-8 pt-[22px]">
        <div className="text-xs text-mute">Admin / Team</div>
        <h1 className="mt-0.5 mb-1 text-2xl font-semibold tracking-[-0.02em]">Team</h1>
        <div className="text-[13px] text-mute">
          Roles decide who can change what. Tags describe what each member handles.
        </div>
      </header>

      <div className="px-8 pt-5 pb-11">
        <div className="flex flex-wrap items-center gap-2.5">
          <div className="flex flex-wrap gap-1.5">
            {(
              [
                ["all", `All · ${counts.all}`],
                ["active", `Active · ${counts.active}`],
                ["invited", `Invited · ${counts.invited}`],
              ] as const
            ).map(([key, label]) => (
              <Chip key={key} active={filter === key} onClick={() => setFilter(key)}>
                {label}
              </Chip>
            ))}
          </div>
          <span className="flex-1" />
          {selfMember && selfMember.status === "active" ? (
            <label className="flex items-center gap-2 text-xs font-medium text-ink-2">
              <Toggle
                on={selfMember.available}
                disabled={busyId === selfMember.id}
                title={
                  selfMember.available
                    ? "Available for new chats — click to step away"
                    : "Away — auto-routing skips you. Your inbox stays. Click to come back"
                }
                aria-label={selfMember.available ? "Mark yourself away from chats" : "Mark yourself available for chats"}
                onClick={() => void toggleAvailability(selfMember)}
              />
              <span className="text-xs text-mute">{selfMember.available ? "Available" : "Away"}</span>
            </label>
          ) : null}
          {canEdit ? (
            <Button variant="pri" onClick={() => setModalMember(null)}>
              + Add member
            </Button>
          ) : null}
        </div>

        {error ? (
          <div className="mt-3 rounded-lg border border-danger bg-danger-bg px-3 py-2 text-[13px] text-danger">{error}</div>
        ) : null}

        {loading ? (
          <div className="mt-4 rounded-lg border border-line bg-card px-3.5 py-6 text-center text-[13px] text-mute">Loading the team…</div>
        ) : (
          <table className="mt-4 w-full border-collapse overflow-hidden rounded-lg border border-line">
            <thead>
              <tr>
                {["Member", "Role", "Tags", "Load", "Status", ...(canEdit ? [""] : [])].map((h, i) => (
                  <th key={i} className="bg-col px-3.5 py-2.5 text-left text-[11px] font-semibold tracking-[0.06em] text-mute uppercase">
                    {h}
                  </th>
                ))}
              </tr>
            </thead>
            <tbody>
              {list.map((m) => {
                const self = m.id === myId;
                const statusCell = () => {
                  if (m.status === "pending") {
                    return (
                      <span title={m.invitedByName ? `Invited by ${m.invitedByName}` : undefined} className="inline-flex">
                        <Lozenge tone="warn">Invite pending</Lozenge>
                      </span>
                    );
                  }
                  if (self) {
                    return <Lozenge tone="success">Active</Lozenge>;
                  }
                  if (canEdit && !isOwner(m.role)) {
                    return (
                      <div className="flex items-center gap-2.5">
                        <Toggle
                          on={m.status === "active"}
                          disabled={busyId === m.id}
                          title={m.status === "active" ? "Disable — ends their sessions" : "Enable — lets them sign in again"}
                          aria-label={m.status === "active" ? "Disable member" : "Enable member"}
                          onClick={() => void toggleStatus(m)}
                        />
                        <span className="text-xs text-mute">{m.status === "active" ? "Active" : "Disabled"}</span>
                      </div>
                    );
                  }
                  return (
                    <Lozenge tone={m.status === "active" ? "success" : "neutral"}>
                      {m.status === "active" ? "Active" : "Disabled"}
                    </Lozenge>
                  );
                };
                return (
                  <tr key={m.id} className={cn("border-t border-line", self && "bg-brand-bg/40")}>
                    <td className="px-3.5 py-2.5 align-middle">
                      <div className="flex items-center gap-2.5">
                        <Avatar
                          name={m.name}
                          hue={m.hue ?? "var(--color-avatar-fallback)"}
                          size="sm"
                          className={m.status === "active" ? "" : "opacity-65 grayscale"}
                        />
                        <span>
                          <b className="flex items-center gap-1.5 text-[13px] font-semibold">
                            {m.name}
                            {self ? <Pill tone="neutral">You</Pill> : null}
                          </b>
                          <small className="text-xs text-mute"><ContactDetail value={m.email} kind="email" /></small>
                        </span>
                      </div>
                    </td>
                    <td className="px-3.5 py-2.5 align-middle text-[13px]">{m.role}</td>
                    <td className="max-w-[240px] px-3.5 py-2.5 align-middle">
                      <div className="flex flex-wrap gap-1">
                        {m.tags.length === 0 ? (
                          <span
                            title={
                              m.status === "active"
                                ? "Conversations route by tag, so untagged members are never auto-assigned."
                                : undefined
                            }
                            className="text-xs text-mute"
                          >
                            {m.status === "active" ? "No tags" : "—"}
                          </span>
                        ) : null}
                        {m.tags.slice(0, 3).map((tag) => (
                          <span key={tag} className={cn("rounded-full px-2 py-0.5 text-[11px] font-medium", m.status === "active" ? "bg-brand-bg text-brand-dark" : "bg-hover text-mute")}>
                            {tag}
                          </span>
                        ))}
                        {m.tags.length > 3 ? <span className="text-[11px] font-medium text-mute">+{m.tags.length - 3}</span> : null}
                      </div>
                    </td>
                    <td className="px-3.5 py-2.5 align-middle">
                      <div className="flex items-center gap-2">
                        <span className="text-[13px] tabular-nums">
                          {m.openAssignments}
                          {m.capacity > 0 ? <span className="text-mute"> / {m.capacity}</span> : <span className="text-mute"> open</span>}
                        </span>
                        {!m.available && m.status === "active" ? (
                          <Lozenge tone="warn">Away</Lozenge>
                        ) : null}
                      </div>
                    </td>
                    <td className="px-3.5 py-2.5 align-middle">
                      <div className="flex items-center gap-2">
                        {statusCell()}
                        {m.status === "pending" && m.invitedByName ? (
                          <span
                            title={`Invited by ${m.invitedByName}${m.invitedAt ? ` · ${fmtDate(m.invitedAt)}` : ""}`}
                            className="grid h-[22px] w-[22px] flex-none cursor-default place-items-center rounded-full text-[9.5px] font-semibold text-white"
                            style={{ background: hueForName(m.invitedByName) }}
                          >
                            {m.invitedByName.slice(0, 2).toUpperCase()}
                          </span>
                        ) : null}
                      </div>
                    </td>
                    {canEdit ? <td className="px-3.5 py-2.5 text-right align-middle">{rowActions(m)}</td> : null}
                  </tr>
                );
              })}
              {list.length === 0 ? (
                <tr>
                  <td colSpan={canEdit ? 6 : 5} className="px-3.5 py-8 text-center text-[13px] text-mute">
                    {filter === "invited" ? "No pending invites." : "No members here yet."}
                  </td>
                </tr>
              ) : null}
            </tbody>
          </table>
        )}
      </div>

      {modalMember !== undefined ? (
        <MemberModal
          member={modalMember}
          workspaceTags={tags}
          onClose={() => setModalMember(undefined)}
          onInvited={() => void reload()}
          onSaved={() => {
            toast("Member updated");
            void reload();
            void refresh();
          }}
        />
      ) : null}

      {dialog}
    </>
  );
}
