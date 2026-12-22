import type { ButtonHTMLAttributes, InputHTMLAttributes, ReactNode } from "react";
import { cn } from "@/lib/cn";
import { ini } from "@/lib/utils";

export type Tone = "brand" | "success" | "warn" | "danger" | "accent" | "neutral";

const toneClasses: Record<Tone, string> = {
  brand: "bg-brand-bg text-brand-dark",
  success: "bg-success-bg text-success",
  warn: "bg-warn-bg text-warn",
  danger: "bg-danger-bg text-danger",
  accent: "bg-accent-bg text-accent",
  neutral: "bg-col text-ink-2",
};

export function Lozenge({ tone = "neutral", children, className }: { tone?: Tone; children: ReactNode; className?: string }) {
  return (
    <span className={cn("inline-flex items-center gap-1 rounded-[4px] px-1.5 py-0.5 text-[10.5px] font-semibold uppercase tracking-[0.03em] whitespace-nowrap", toneClasses[tone], className)}>
      {children}
    </span>
  );
}

export function Pill({ tone = "neutral", children, className }: { tone?: Tone; children: ReactNode; className?: string }) {
  return (
    <span className={cn("inline-flex rounded-full px-2 py-0.5 text-[11px] font-semibold whitespace-nowrap", toneClasses[tone], className)}>
      {children}
    </span>
  );
}

export function Avatar({ name, hue, size = "md", className }: { name: string; hue: string; size?: "sm" | "md"; className?: string }) {
  return (
    <span
      className={cn(
        "grid flex-none place-items-center rounded-full font-semibold text-white",
        size === "sm" ? "h-7 w-7 text-[11px]" : "h-[34px] w-[34px] text-[12.5px]",
        className
      )}
      style={{ background: hue }}
    >
      {ini(name)}
    </span>
  );
}

type Variant = "default" | "pri" | "grn" | "ghost" | "danger";
type Size = "md" | "sm";

const variants: Record<Variant, string> = {
  default:
    "border border-line-2 bg-card text-ink shadow-[0_1px_0_rgba(9,30,66,0.04)] hover:bg-col active:bg-hover",
  pri: "bg-brand text-page shadow-sm hover:bg-brand-dark active:brightness-95",
  grn: "bg-success text-page shadow-sm hover:bg-success-strong active:brightness-95",
  ghost: "border border-transparent bg-transparent text-danger hover:bg-danger-bg",
  danger: "bg-danger text-page shadow-sm hover:opacity-90 active:brightness-95",
};

const sizes: Record<Size, string> = {
  md: "h-[34px] px-3.5 text-[13px]",
  sm: "h-7 px-[11px] text-xs",
};

export function buttonClass(variant: Variant = "default", size: Size = "md", className?: string) {
  return cn(
    "inline-flex items-center justify-center gap-[7px] rounded-lg font-medium whitespace-nowrap transition-[background-color,color,box-shadow,border-color,transform] duration-150 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-brand/40 focus-visible:ring-offset-2 focus-visible:ring-offset-page active:scale-[0.98] disabled:pointer-events-none disabled:opacity-40",
    variants[variant],
    sizes[size],
    className
  );
}

export function Button({
  variant = "default",
  size = "md",
  className,
  ...props
}: ButtonHTMLAttributes<HTMLButtonElement> & { variant?: Variant; size?: Size }) {
  return <button className={buttonClass(variant, size, className)} {...props} />;
}

export function Chip({ active, className, ...props }: ButtonHTMLAttributes<HTMLButtonElement> & { active?: boolean }) {
  return (
    <button
      className={cn(
        "h-[30px] rounded-lg border px-3 text-[12.5px] font-medium transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-brand/40",
        active ? "border-ink bg-ink text-page" : "border-transparent bg-col text-ink-2 hover:bg-hover hover:text-ink",
        className
      )}
      {...props}
    />
  );
}

export function Toggle({ on, className, ...props }: ButtonHTMLAttributes<HTMLButtonElement> & { on: boolean }) {
  return (
    <button
      role="switch"
      aria-checked={on}
      className={cn(
        "relative h-5 w-9 flex-none rounded-full transition-colors after:absolute after:top-0.5 after:left-0.5 after:h-4 after:w-4 after:rounded-full after:bg-white after:shadow-[0_1px_2px_rgba(9,30,66,.3)] after:transition-all disabled:cursor-not-allowed disabled:opacity-40",
        on ? "bg-success after:left-[18px]" : "bg-line-2",
        className
      )}
      {...props}
    />
  );
}

export function SearchInput({ className, ...props }: InputHTMLAttributes<HTMLInputElement>) {
  return (
    <div className={cn("relative w-60", className)}>
      <svg className="pointer-events-none absolute top-1/2 left-3 -translate-y-1/2 text-mute" width="14" height="14" viewBox="0 0 16 16" fill="none" stroke="currentColor" strokeWidth="1.6" strokeLinecap="round">
        <circle cx="7" cy="7" r="4.5" />
        <path d="M10.5 10.5L14 14" />
      </svg>
      <input
        className="h-9 w-full rounded-lg border border-line-2 bg-card pr-3 pl-9 text-[13px] text-ink outline-none placeholder:text-mute transition-colors hover:border-line-2 focus:border-brand focus:ring-2 focus:ring-brand/20"
        {...props}
      />
    </div>
  );
}

export function Panel({ children, className }: { children: ReactNode; className?: string }) {
  return <div className={cn("rounded-xl border border-line bg-card px-[18px] py-4", className)}>{children}</div>;
}

export function PanelTitle({ title, sub }: { title: ReactNode; sub?: ReactNode }) {
  return (
    <>
      <h3 className="text-[13.5px] font-semibold tracking-[-0.01em]">{title}</h3>
      {sub ? <div className="mt-px mb-3 text-xs text-mute">{sub}</div> : null}
    </>
  );
}

export function Kpi({ label, value, detail, detailClass }: { label: string; value: ReactNode; detail?: ReactNode; detailClass?: string }) {
  return (
    <div className="rounded-xl border border-line px-4 py-3.5">
      <small className="text-[11.5px] font-medium text-mute">{label}</small>
      <b className="my-px block text-[25px] font-bold tracking-[-0.02em]">{value}</b>
      {detail ? <span className={cn("text-[11.5px] font-semibold text-mute", detailClass)}>{detail}</span> : null}
    </div>
  );
}

export function SectionLabel({ children, right }: { children: ReactNode; right?: ReactNode }) {
  return (
    <div className="mb-2 flex justify-between text-[11px] font-semibold tracking-[0.07em] text-mute uppercase">
      <span>{children}</span>
      {right ? <span className="font-mono tracking-normal normal-case">{right}</span> : null}
    </div>
  );
}

export function Track({ value, tone = "brand", className }: { value: number; tone?: "brand" | "success" | "warn" | "danger"; className?: string }) {
  const bg = { brand: "bg-brand", success: "bg-success", warn: "bg-amber", danger: "bg-danger" }[tone];
  return (
    <span className={cn("block h-2 overflow-hidden rounded bg-col", className)}>
      <i className={cn("block h-full rounded", bg)} style={{ width: `${Math.min(100, Math.max(0, value))}%` }} />
    </span>
  );
}
