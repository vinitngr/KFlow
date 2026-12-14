"use client";

import type { AdminSettingsDoc } from "@/lib/types";
import { SettingsBody, SettingRow, SettingsCard, SettingsHead } from "@/components/ui/settings";
import { cn } from "@/lib/cn";

function PolicyNumber({
  value,
  min,
  max,
  suffix,
  canEdit,
  onChange,
}: {
  value: number;
  min: number;
  max?: number;
  suffix: string;
  canEdit: boolean;
  onChange: (value: number) => void;
}) {
  return (
    <div
      className={cn(
        "flex h-9 items-center overflow-hidden rounded-lg border border-line-2 bg-card transition-colors focus-within:border-brand focus-within:ring-2 focus-within:ring-brand-bg",
        "w-28"
      )}
    >
      <input
        type="number"
        min={min}
        max={max}
        value={value}
        disabled={!canEdit}
        onChange={(e) => {
          const next = Number(e.target.value);
          if (!Number.isNaN(next)) onChange(Math.min(max ?? Number.MAX_SAFE_INTEGER, Math.max(min, next)));
        }}
        className="h-full w-full bg-transparent px-2.5 text-[13px] text-ink outline-none"
      />
      <span className="pr-2.5 text-[12px] font-medium text-mute">{suffix}</span>
    </div>
  );
}

export function RefundPolicyTab({
  doc,
  canEdit,
  update,
}: {
  doc: AdminSettingsDoc;
  canEdit: boolean;
  update: (value: AdminSettingsDoc["refundPolicy"]) => void;
}) {
  const policy = doc.refundPolicy;

  return (
    <SettingsCard>
      <SettingsHead title="Refund policy" desc="Used by the automated check on the Refunds board." />
      <SettingsBody>
        <SettingRow title="Auto-check threshold" desc="Claims at or above this score are pre-verified and wait for one-click approval.">
          <PolicyNumber
            value={policy.autoThreshold}
            min={50}
            max={100}
            suffix="%"
            canEdit={canEdit}
            onChange={(autoThreshold) => update({ ...policy, autoThreshold })}
          />
        </SettingRow>
        <SettingRow title="High-value gate" desc="Refunds above this amount, or with no proof, go to Needs review.">
          <PolicyNumber
            value={policy.highValue}
            min={0}
            suffix="₹"
            canEdit={canEdit}
            onChange={(highValue) => update({ ...policy, highValue })}
          />
        </SettingRow>
        <SettingRow title="Refund window" desc="Days from purchase inside which a refund can be raised.">
          <PolicyNumber
            value={policy.windowDays}
            min={1}
            max={90}
            suffix="days"
            canEdit={canEdit}
            onChange={(windowDays) => update({ ...policy, windowDays })}
          />
        </SettingRow>
        <SettingRow title="Progress limit" desc="Learners past this course progress are not auto-approved.">
          <PolicyNumber
            value={policy.progressLimit}
            min={0}
            max={100}
            suffix="%"
            canEdit={canEdit}
            onChange={(progressLimit) => update({ ...policy, progressLimit })}
          />
        </SettingRow>
      </SettingsBody>
    </SettingsCard>
  );
}
