"use client";

import { useState } from "react";
import { useTeam } from "@/hooks/use-team";
import type { TeamInviteInput, TeamInviteResult, TeamMember, TeamRole } from "@/lib/types";
import { ASSIGNABLE_ROLES } from "@/lib/roles";
import { apiErrorMessage } from "@/lib/api-error";
import { Button, Toggle } from "@/components/ui/primitives";
import { Select } from "@/components/ui/select";
import { modalInputCls, modalLabelCls } from "@/components/ui/modal";
import { cn } from "@/lib/cn";

const inputCls = modalInputCls;
const labelCls = modalLabelCls;

/** Add/edit a team member against the real API. Rendered by the team view
 * (not the mock modal host) with its own overlay and local state. */
export function MemberModal({
  member,
  workspaceTags,
  onClose,
  onInvited,
  onSaved,
}: {
  member: TeamMember | null; // null = invite a new member
  workspaceTags: string[];
  onClose: () => void;
  onInvited: () => void;
  onSaved: () => void;
}) {
  const { invite, update } = useTeam();
  const [name, setName] = useState(member?.name ?? "");
  const [email, setEmail] = useState(member?.email ?? "");
  const [role, setRole] = useState<TeamRole>(member?.role ?? "Mentor");
  const [tags, setTags] = useState<string[]>(member?.tags ?? []);
  const [available, setAvailable] = useState(member?.available ?? true);
  const [capacity, setCapacity] = useState(member?.capacity ?? 0);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [result, setResult] = useState<TeamInviteResult | null>(null);

  const isNew = member === null;

  function toggleTag(tag: string) {
    setTags((prev) => (prev.includes(tag) ? prev.filter((t) => t !== tag) : [...prev, tag]));
  }

  async function submit() {
    setError(null);
    setBusy(true);
    try {
      if (isNew) {
        const input: TeamInviteInput = {
          email: email.trim(),
          name: name.trim(),
          role,
          tags,
          available,
          capacity,
        };
        if (!input.name || !/^\S+@\S+\.\S+$/.test(input.email)) {
          setError("Add a name and a valid email.");
          return;
        }
        const outcome = await invite(input);
        if (!outcome.ok) {
          setError(outcome.emailDetail);
          return;
        }
        setResult(outcome);
        onInvited();
      } else if (member) {
        const trimmedName = name.trim();
        if (!trimmedName) {
          setError("Name is required.");
          return;
        }
        const ok = await update(member.id, { name: trimmedName, role, tags, available, capacity });
        if (!ok) return; // update() already stored the error
        onSaved();
        onClose();
      }
    } finally {
      setBusy(false);
    }
  }

  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center bg-scrim p-5"
      onClick={(e) => {
        if (e.target === e.currentTarget && !busy) onClose();
      }}
    >
      <div role="dialog" aria-modal="true" className="max-h-[92vh] w-full max-w-[600px] animate-[pop_.15s_ease-out] overflow-auto rounded-xl bg-card shadow-modal">
        <div className="flex flex-none items-center gap-2.5 border-b border-line px-[22px] py-3.5">
          <span className={cn("rounded-[4px] px-2 py-0.5 text-[11px] font-semibold tracking-[0.04em] uppercase", "bg-brand-bg text-brand-dark")}>
            {isNew ? "Add member" : "Edit member"}
          </span>
          <button onClick={onClose} aria-label="Close" className="ml-auto grid h-[30px] w-[30px] place-items-center rounded-md text-xl leading-none text-mute hover:bg-col hover:text-ink">
            ×
          </button>
        </div>

        {result ? (
          <InviteDone result={result} onClose={onClose} />
        ) : (
          <>
            <div className="px-[22px] pt-5 pb-1.5">
              <h2 className="text-lg font-semibold tracking-[-0.01em]">{isNew ? "Add team member" : member?.name || "Edit member"}</h2>
              <p className="mt-1 mb-[18px] text-[13px] text-mute">
                {isNew
                  ? "They get an invite email with a link to set their password."
                  : "Role and tags describe what this member handles."}
              </p>

              <div className="grid grid-cols-2 gap-3">
                <div className="grid gap-[5px]">
                  <label className={labelCls}>Name</label>
                  <input value={name} onChange={(e) => setName(e.target.value)} placeholder="Full name" className={inputCls} />
                </div>
                <div className="grid gap-[5px]">
                  <label className={labelCls}>Email</label>
                  {isNew ? (
                    <input type="email" value={email} onChange={(e) => setEmail(e.target.value)} placeholder="name@company.com" className={inputCls} />
                  ) : (
                    <input value={email} disabled className={cn(inputCls, "cursor-not-allowed opacity-55")} />
                  )}
                </div>
                <div className="grid gap-[5px]">
                  <label className={labelCls}>Role</label>
                  <Select
                    value={role}
                    onChange={(value) => setRole(value as TeamRole)}
                    className={inputCls}
                    aria-label="Role"
                    options={ASSIGNABLE_ROLES.map((r) => ({ value: r, label: r }))}
                  />
                  {/* Spacer matching the capacity hint's height so the next row aligns across columns. */}
                  <span className="text-[11px] text-mute select-none" aria-hidden="true">&nbsp;</span>
                </div>
                <div className="grid gap-[5px]">
                  <label className={labelCls}>Chat capacity</label>
                  <input
                    type="number"
                    min="0"
                    max="100"
                    value={capacity}
                    onChange={(event) => setCapacity(Math.max(0, Math.min(100, Number(event.target.value) || 0)))}
                    className={inputCls}
                  />
                  <span className="text-[11px] text-mute">Open chats they can hold at once. 0 = unlimited.</span>
                </div>
                <div className="grid gap-[5px]">
                  <label className={labelCls}>Availability</label>
                  <div className="flex h-9 items-center gap-2.5">
                    <Toggle
                      on={available}
                      title={available ? "Available for chats — click to step away" : "Away — auto-routing skips this member"}
                      aria-label={available ? "Mark member away from chats" : "Mark member available for chats"}
                      onClick={() => setAvailable((value) => !value)}
                    />
                    <span className="text-[13px] font-medium">{available ? "Available for chats" : "Away"}</span>
                  </div>
                  <span className="text-[11px] text-mute">Away members are skipped by auto-routing.</span>
                </div>
              </div>

              <div className="mt-3.5 grid gap-[5px]">
                <label className={labelCls}>Tags they handle</label>
                <div className="flex flex-wrap gap-1.5">
                  {workspaceTags.map((tag) => (
                    <button
                      key={tag}
                      onClick={() => toggleTag(tag)}
                      className={cn(
                        "h-7 rounded-full border px-[11px] text-[12.5px] font-medium",
                        tags.includes(tag) ? "border-brand bg-brand-bg text-brand-dark" : "border-line-2 bg-card text-ink-2"
                      )}
                    >
                      {tag}
                    </button>
                  ))}
                </div>
                {workspaceTags.length === 0 ? (
                  <span className="text-[11.5px] text-mute">No tags in the workspace vocabulary yet — add some in Settings → General.</span>
                ) : null}
              </div>

              {error ? <div className="mt-3 rounded-lg border border-danger bg-danger-bg px-3 py-2 text-[12.5px] text-danger">{error}</div> : null}
            </div>

            <div className="sticky bottom-0 flex flex-none items-center justify-end gap-2 border-t border-line bg-card px-[22px] py-3.5">
              <Button onClick={onClose}>Cancel</Button>
              <Button variant="pri" disabled={busy} onClick={() => void submit()}>
                {busy ? "Working…" : isNew ? "Add and send invite" : "Save"}
              </Button>
            </div>
          </>
        )}
      </div>
    </div>
  );
}

function InviteDone({ result, onClose }: { result: TeamInviteResult; onClose: () => void }) {
  return (
    <>
      <div className="px-[22px] pt-5 pb-1.5">
        <h2 className="text-lg font-semibold tracking-[-0.01em]">Invite created</h2>
        {result.emailSent ? (
          <p className="mt-1.5 mb-[18px] text-[13px] text-mute">The invite email is on its way.</p>
        ) : (
          <p className="mt-1.5 mb-2.5 text-[13px] text-warn">
            The invite was created but the email could not be sent: {result.emailDetail || "email delivery is not configured"}
          </p>
        )}
        {result.setupUrl ? (
          <div className="mb-3 rounded-lg border border-line bg-col/40 p-3">
            <div className="mb-1.5 text-xs font-semibold text-ink-2">Setup link (dev only)</div>
            <code className="block break-all text-[12px] text-mute">{result.setupUrl}</code>
          </div>
        ) : null}
      </div>
      <div className="sticky bottom-0 flex flex-none items-center justify-end gap-2 border-t border-line bg-card px-[22px] py-3.5">
        <Button variant="pri" onClick={onClose}>
          Done
        </Button>
      </div>
    </>
  );
}
