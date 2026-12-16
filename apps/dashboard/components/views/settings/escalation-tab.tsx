"use client";

import { useState } from "react";
import { useKFlow } from "@/hooks/use-kflow";
import { useConfirm } from "@/hooks/use-confirm";
import { TAGC } from "@/lib/mock-data";
import type { AdminSettingsDoc, EscalationRuleSetting } from "@/lib/types";
import type { Tone } from "@/components/ui/primitives";
import { Button, Lozenge } from "@/components/ui/primitives";
import { Field, SettingsBody, SettingsCard, SettingsHead, settingsInput } from "@/components/ui/settings";
import { PolicyFields } from "./policy-fields";

/** Small modal for adding an escalation rule. Tags come from the workspace
 * vocabulary (managed in General); here you only pick one and set its
 * pickup time. */
function AddRuleModal({
  available,
  onSave,
  onClose,
}: {
  available: string[];
  onSave: (tag: string, sla: number) => void;
  onClose: () => void;
}) {
  const [tag, setTag] = useState(available[0] ?? "");
  const [sla, setSla] = useState("15");

  return (
    <div
      className="fixed inset-0 z-50 grid place-items-center bg-black/40 px-4"
      onClick={onClose}
      role="presentation"
    >
      <div
        className="w-full max-w-[380px] rounded-xl border border-line bg-card p-5 shadow-modal"
        onClick={(e) => e.stopPropagation()}
        role="dialog"
        aria-label="Add an escalation rule"
      >
        <h3 className="text-[14px] font-semibold text-ink">Add escalation rule</h3>
        <p className="mt-1 text-[12.5px] leading-relaxed text-mute">
          Pick one of the workspace tags and set how fast someone should pick the chat up. New tags are added in General.
        </p>
        <div className="mt-4 grid gap-3">
          <Field label="Tag">
            <select className={settingsInput} value={tag} onChange={(e) => setTag(e.target.value)}>
              {available.map((t) => (
                <option key={t} value={t}>
                  {t}
                </option>
              ))}
            </select>
          </Field>
          <Field label="Pick up within (minutes)">
            <input
              type="number"
              min={1}
              max={600}
              className={settingsInput}
              value={sla}
              onChange={(e) => setSla(e.target.value)}
            />
          </Field>
        </div>
        <div className="mt-5 flex justify-end gap-2">
          <Button size="sm" variant="ghost" onClick={onClose}>
            Cancel
          </Button>
          <Button size="sm" variant="pri" onClick={() => onSave(tag, Math.min(600, Math.max(1, Number(sla) || 15)))}>
            Add rule
          </Button>
        </div>
      </div>
    </div>
  );
}

export function EscalationTab({
  doc,
  canEdit,
  update,
}: {
  doc: AdminSettingsDoc;
  canEdit: boolean;
  update: (value: AdminSettingsDoc["escalation"]) => void;
}) {
  const [adding, setAdding] = useState(false);
  const { confirm, dialog } = useConfirm();
  const escalation = doc.escalation;

  function setRuleSla(tag: string, sla: number) {
    update({ ...escalation, rules: escalation.rules.map((r) => (r.tag === tag ? { ...r, sla } : r)) });
  }

  async function removeRule(tag: string) {
    const ok = await confirm({
      title: `Remove the escalation rule for "${tag}"?`,
      message: "Escalations for this tag will no longer get a pickup target. Changes apply when you save Escalation.",
      confirmLabel: "Remove rule",
      danger: true,
    });
    if (!ok) return;
    update({ ...escalation, rules: escalation.rules.filter((r) => r.tag !== tag) });
  }

  function addRule(tag: string, sla: number) {
    const rule: EscalationRuleSetting = { tag, sla };
    update({ ...escalation, rules: [...escalation.rules, rule] });
    setAdding(false);
  }

  // Tags without a rule yet — rules may only pick from these.
  const covered = new Set(escalation.rules.map((r) => r.tag.toLowerCase()));
  const available = doc.tags.filter((t) => !covered.has(t.toLowerCase()));

  return (
    <>
      <SettingsCard>
        <SettingsHead title="Escalation behaviour" desc="How chats hand over from AI to the team." />
        <SettingsBody>
          <PolicyFields
            fields={doc.fieldSchema.escalation}
            values={escalation as unknown as Record<string, unknown>}
            canEdit={canEdit}
            onChange={(next) => update(next as unknown as AdminSettingsDoc["escalation"])}
          />
        </SettingsBody>
      </SettingsCard>

      <SettingsCard>
        <SettingsHead
          title="Escalation rules"
          desc="Pick a workspace tag and set how long someone has to pick that chat up."
          aside={
            canEdit ? (
              <Button size="sm" variant="pri" disabled={!available.length} title={available.length ? undefined : "Every tag already has a rule"} onClick={() => setAdding(true)}>
                Add rule
              </Button>
            ) : null
          }
        />
        <div className="overflow-x-auto px-5 pt-1 pb-5">
          <table className="w-full border-collapse text-left">
            <thead>
              <tr>
                <th className="bg-col px-3 py-2 text-[11px] font-semibold tracking-[0.06em] text-mute uppercase">Topic / tag</th>
                <th className="bg-col px-3 py-2 text-[11px] font-semibold tracking-[0.06em] text-mute whitespace-nowrap uppercase">Pick up within</th>
                <th className="bg-col px-3 py-2" />
              </tr>
            </thead>
            <tbody>
              {escalation.rules.map((r) => (
                <tr key={r.tag} className="border-t border-line">
                  <td className="px-3 py-2 text-[13px]">
                    <Lozenge tone={(TAGC[r.tag] ?? "neutral") as Tone}>{r.tag}</Lozenge>
                  </td>
                  <td className="px-3 py-2 text-[13px] whitespace-nowrap">
                    <input
                      type="number"
                      min={1}
                      max={600}
                      value={r.sla}
                      disabled={!canEdit}
                      onChange={(e) => setRuleSla(r.tag, Math.min(600, Math.max(1, Number(e.target.value) || 15)))}
                      className="h-[30px] w-16 rounded-md border border-line-2 bg-card px-2 text-[12.5px] outline-none focus:border-brand focus:ring-2 focus:ring-brand-bg"
                    />{" "}
                    min
                  </td>
                  <td className="px-3 py-2 text-right">
                    {canEdit ? (
                      <Button size="sm" variant="ghost" onClick={() => void removeRule(r.tag)}>
                        Remove
                      </Button>
                    ) : null}
                  </td>
                </tr>
              ))}
              {!escalation.rules.length ? (
                <tr>
                  <td colSpan={3} className="px-3 py-6 text-center text-[12.5px] text-mute">
                    No tags yet — add the first one.
                  </td>
                </tr>
              ) : null}
            </tbody>
          </table>
        </div>
      </SettingsCard>

      {adding && available.length ? <AddRuleModal available={available} onSave={addRule} onClose={() => setAdding(false)} /> : null}
      {dialog}
    </>
  );
}
