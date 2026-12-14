"use client";

import { useKFlow } from "@/hooks/use-kflow";
import { SKILLS } from "@/lib/mock-data";
import { Button } from "@/components/ui/primitives";
import { ModalBody, ModalFooter, ModalHead } from "./modal-parts";

export function MemberModal({ id }: { id: string }) {
  const { form, fset, ftoggle, saveMember, removeMember, closeModal, data, me } = useKFlow();
  if (!form || form.k !== "member") return null;

  const d = form.draft;
  const isNew = form.id === "new";
  const editingSelf = isNew || data.team.find((m) => m.id === form.id)?.name === me;
  const allTags = Array.from(new Set([...SKILLS, ...data.rules.map((r) => r.tag)]));

  return (
    <>
      <ModalHead id={isNew ? "NEW" : id} status="AI_TRIAGE" label={isNew ? "Add member" : "Edit member"} />
      <ModalBody>
        <h2 className="text-lg font-semibold tracking-[-0.01em]">{isNew ? "Add team member" : d.name || "Edit member"}</h2>
        <p className="mt-1 mb-[18px] text-[13px] text-mute">
          Escalation emails go to this address. Skills decide which chats they get.
        </p>

        <div className="grid grid-cols-2 gap-3">
          <div className="grid gap-[5px]">
            <label className="text-xs font-semibold text-ink-2">Name</label>
            <input value={d.name} onChange={(e) => fset("name", e.target.value)} placeholder="Full name" className="h-9 rounded-md border border-line-2 px-2.5 text-[13px] outline-none focus:border-brand focus:ring-2 focus:ring-brand-bg" />
          </div>
          <div className="grid gap-[5px]">
            <label className="text-xs font-semibold text-ink-2">Email</label>
            <input type="email" value={d.email} onChange={(e) => fset("email", e.target.value)} placeholder="name@company.com" className="h-9 rounded-md border border-line-2 px-2.5 text-[13px] outline-none focus:border-brand focus:ring-2 focus:ring-brand-bg" />
          </div>
          <div className="grid gap-[5px]">
            <label className="text-xs font-semibold text-ink-2">Role</label>
            <select value={d.role} onChange={(e) => fset("role", e.target.value)} className="h-9 rounded-md border border-line-2 bg-card px-2.5 text-[13px] outline-none focus:border-brand focus:ring-2 focus:ring-brand-bg">
              {["Admin", "Support", "Sales", "Billing", "Success"].map((o) => <option key={o}>{o}</option>)}
            </select>
          </div>
          <div className="grid gap-[5px]">
            <label className="text-xs font-semibold text-ink-2">Max chats at once</label>
            <input type="number" min="1" max="30" value={d.cap} onChange={(e) => fset("cap", e.target.value)} className="h-9 rounded-md border border-line-2 px-2.5 text-[13px] outline-none focus:border-brand focus:ring-2 focus:ring-brand-bg" />
          </div>
        </div>

        <div className="mt-3.5 grid gap-[5px]">
          <label className="text-xs font-semibold text-ink-2">What they handle</label>
          <div className="flex flex-wrap gap-1.5">
            {allTags.map((s) => (
              <button
                key={s}
                onClick={() => ftoggle(s)}
                className={`h-7 rounded-full border px-[11px] text-[12.5px] font-medium ${d.skills.includes(s) ? "border-brand bg-brand-bg text-brand-dark" : "border-line-2 bg-card text-ink-2"}`}
              >
                {s}
              </button>
            ))}
          </div>
        </div>

        <div className="mt-3.5 grid grid-cols-2 gap-3">
          <div className="grid gap-[5px]">
            <label className="text-xs font-semibold text-ink-2">Status</label>
            <select
              value={d.status}
              disabled={!editingSelf}
              onChange={(e) => {
                fset("status", e.target.value);
              }}
              className="h-9 rounded-md border border-line-2 bg-card px-2.5 text-[13px] outline-none focus:border-brand focus:ring-2 focus:ring-brand-bg disabled:cursor-not-allowed disabled:opacity-55"
            >
              <option value="active">Active, receives chats</option>
              <option value="inactive">Inactive, skipped</option>
            </select>
            {!editingSelf ? <span className="text-[11.5px] text-mute">Only they can flip their own availability</span> : null}
          </div>
          {d.status !== "active" ? (
            <div className="grid gap-[5px]">
              <label className="text-xs font-semibold text-ink-2">Note (leave, off shift…)</label>
              <input value={d.away} disabled={!editingSelf} onChange={(e) => fset("away", e.target.value)} placeholder="On leave until Dec 5" className="h-9 rounded-md border border-line-2 px-2.5 text-[13px] outline-none focus:border-brand focus:ring-2 focus:ring-brand-bg disabled:cursor-not-allowed disabled:opacity-55" />
            </div>
          ) : <div />}
        </div>
      </ModalBody>

      <ModalFooter>
        {isNew ? null : <Button variant="ghost" onClick={() => removeMember(form.id)}>Remove</Button>}
        <span className="mr-auto" />
        <Button onClick={closeModal}>Cancel</Button>
        <Button variant="pri" onClick={saveMember}>{isNew ? "Add and send invite" : "Save"}</Button>
      </ModalFooter>
    </>
  );
}
