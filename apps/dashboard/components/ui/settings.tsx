import type { FocusEvent, ReactNode } from "react";
import { cn } from "@/lib/cn";

export const settingsInput =
  "h-9 w-full rounded-lg border border-line-2 bg-card px-3 text-[13px] text-ink outline-none transition-[border-color,box-shadow] placeholder:text-mute hover:border-mute/50 focus:border-brand focus:ring-2 focus:ring-brand/20 disabled:cursor-not-allowed disabled:opacity-60";

export function SettingsCard({ children, className }: { children: ReactNode; className?: string }) {
  return <section className={cn("overflow-hidden rounded-xl border border-line bg-card", className)}>{children}</section>;
}

export function SettingsHead({
  title,
  desc,
  aside,
  className,
}: {
  title: ReactNode;
  desc?: ReactNode;
  aside?: ReactNode;
  className?: string;
}) {
  return (
    <div className={cn("flex items-start gap-4 border-b border-line px-5 py-4", className)}>
      <div className="min-w-0">
        <h2 className="text-[14px] font-semibold tracking-[-0.01em] text-ink">{title}</h2>
        {desc ? <p className="mt-0.5 text-[12.5px] leading-relaxed text-mute">{desc}</p> : null}
      </div>
      {aside ? <div className="ml-auto flex flex-none items-center gap-2 pt-0.5">{aside}</div> : null}
    </div>
  );
}

export function SettingsBody({ children, className }: { children: ReactNode; className?: string }) {
  return <div className={cn("divide-y divide-line/70 px-5", className)}>{children}</div>;
}

export function SettingRow({
  title,
  desc,
  children,
  className,
}: {
  title: ReactNode;
  desc?: ReactNode;
  children?: ReactNode;
  className?: string;
}) {
  return (
    <div className={cn("flex flex-col gap-3 py-4 sm:flex-row sm:items-center sm:justify-between sm:gap-8", className)}>
      <div className="min-w-0">
        <div className="text-[13px] font-semibold text-ink">{title}</div>
        {desc ? <p className="mt-0.5 text-[12.5px] leading-relaxed text-mute">{desc}</p> : null}
      </div>
      {children ? <div className="flex flex-none flex-wrap items-center gap-2.5 sm:justify-end">{children}</div> : null}
    </div>
  );
}

export function Field({
  label,
  hint,
  children,
  className,
}: {
  label: ReactNode;
  hint?: ReactNode;
  children: ReactNode;
  className?: string;
}) {
  return (
    <label className={cn("block", className)}>
      <span className="mb-1.5 block text-[12px] font-semibold text-ink-2">{label}</span>
      {children}
      {hint ? <span className="mt-1 block text-[11.5px] leading-snug text-mute">{hint}</span> : null}
    </label>
  );
}

export function Segmented<T extends string>({
  value,
  options,
  onChange,
  className,
}: {
  value: T;
  options: readonly { value: T; label: string; icon?: ReactNode }[];
  onChange: (value: T) => void;
  className?: string;
}) {
  return (
    <div className={cn("inline-flex rounded-lg border border-line bg-col p-0.5", className)}>
      {options.map((option) => {
        const active = option.value === value;
        return (
          <button
            key={option.value}
            type="button"
            onClick={() => onChange(option.value)}
            aria-pressed={active}
            className={cn(
              "inline-flex h-7 items-center gap-1.5 rounded-[6px] px-2.5 text-[12px] font-medium transition-colors",
              active ? "bg-card text-ink shadow-sm" : "text-mute hover:text-ink"
            )}
          >
            {option.icon}
            {option.label}
          </button>
        );
      })}
    </div>
  );
}

export function NumberBox({
  defaultValue,
  onBlur,
  suffix,
  min,
  max,
  className,
}: {
  defaultValue?: number | string;
  onBlur?: (event: FocusEvent<HTMLInputElement>) => void;
  suffix?: ReactNode;
  min?: number;
  max?: number;
  className?: string;
}) {
  return (
    <div
      className={cn(
        "flex h-9 items-center overflow-hidden rounded-lg border border-line-2 bg-card transition-colors focus-within:border-brand focus-within:ring-2 focus-within:ring-brand-bg",
        className
      )}
    >
      <input
        type="number"
        min={min}
        max={max}
        defaultValue={defaultValue}
        onBlur={onBlur}
        className="h-full min-w-0 w-full rounded-none border-0 bg-transparent px-2.5 text-[13px] text-ink shadow-none outline-none focus:border-0 focus:shadow-none"
      />
      {suffix ? <span className="pr-2.5 text-[12px] font-medium text-mute">{suffix}</span> : null}
    </div>
  );
}
