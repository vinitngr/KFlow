"use client";

import type { SettingFieldSpec } from "@/lib/types";
import { Toggle } from "@/components/ui/primitives";
import { Select } from "@/components/ui/select";
import { SettingRow, settingsInput } from "@/components/ui/settings";
import { cn } from "@/lib/cn";

/**
 * Renders settings controls from backend-provided field metadata.
 * A new field added to a backend policy model appears here automatically —
 * booleans become toggles, numbers get bounded inputs, and time/select fields
 * pick the matching native control.
 */
export function PolicyFields({
  fields,
  values,
  canEdit,
  onChange,
}: {
  fields: SettingFieldSpec[];
  values: Record<string, unknown>;
  canEdit: boolean;
  onChange: (next: Record<string, unknown>) => void;
}) {
  function setField(key: string, value: unknown) {
    onChange({ ...values, [key]: value });
  }

  return (
    <>
      {fields.map((field) => {
        const value = values[field.key];

        if (field.kind === "boolean") {
          return (
            <SettingRow key={field.key} title={field.label} desc={field.description}>
              <Toggle
                on={Boolean(value)}
                disabled={!canEdit}
                onClick={() => setField(field.key, !Boolean(value))}
              />
            </SettingRow>
          );
        }

        if (field.kind === "number") {
          const min = field.min ?? 0;
          const max = field.max ?? Number.MAX_SAFE_INTEGER;
          return (
            <SettingRow key={field.key} title={field.label} desc={field.description}>
              <div className="flex h-9 w-28 items-center overflow-hidden rounded-lg border border-line-2 bg-card transition-colors focus-within:border-brand focus-within:ring-2 focus-within:ring-brand-bg">
                <input
                  type="number"
                  min={min}
                  max={field.max ?? undefined}
                  value={typeof value === "number" ? value : Number(value ?? 0)}
                  disabled={!canEdit}
                  onChange={(e) => {
                    const next = Number(e.target.value);
                    if (!Number.isNaN(next)) setField(field.key, Math.min(max, Math.max(min, next)));
                  }}
                  className="h-full min-w-0 w-full rounded-none border-0 bg-transparent px-2.5 text-[13px] text-ink shadow-none outline-none focus:border-0 focus:shadow-none"
                />
                {field.unit ? <span className="pr-2.5 text-[12px] font-medium text-mute">{field.unit}</span> : null}
              </div>
            </SettingRow>
          );
        }

        if (field.kind === "select") {
          return (
            <SettingRow key={field.key} title={field.label} desc={field.description}>
              <Select
                value={String(value ?? "")}
                disabled={!canEdit}
                aria-label={field.label}
                onChange={(next) => setField(field.key, next)}
                className={cn(settingsInput, "min-w-[140px]")}
                options={(field.options ?? []).map((option) => ({ value: option, label: option }))}
              />
            </SettingRow>
          );
        }

        if (field.kind === "time") {
          return (
            <SettingRow key={field.key} title={field.label} desc={field.description}>
              <input
                type="time"
                value={String(value ?? "")}
                disabled={!canEdit}
                onChange={(e) => setField(field.key, e.target.value)}
                className={cn(settingsInput, "max-w-[140px]")}
              />
            </SettingRow>
          );
        }

        return (
          <SettingRow key={field.key} title={field.label} desc={field.description}>
            <input
              type="text"
              value={String(value ?? "")}
              disabled={!canEdit}
              onChange={(e) => setField(field.key, e.target.value)}
              className={cn(settingsInput, "max-w-[220px]")}
            />
          </SettingRow>
        );
      })}
    </>
  );
}
