"use client";

/** Generic overlay for popup forms (new pool, add person, …).
 *  Course sub-forms still use CourseModal; migrate them here when touched next. */
import type { CSSProperties, ReactNode } from "react";
import { cn } from "@/lib/cn";

export function Modal({
  label,
  title,
  sub,
  onClose,
  children,
  footer,
  width = 520,
  style,
}: {
  label: string;
  title: string;
  sub: string;
  onClose: () => void;
  children: ReactNode;
  footer?: ReactNode;
  /** Max dialog width in px. */
  width?: number;
  style?: CSSProperties;
}) {
  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center bg-scrim p-5"
      onClick={(e) => {
        if (e.target === e.currentTarget) onClose();
      }}
    >
      <div
        role="dialog"
        aria-modal="true"
        className="max-h-[92vh] w-full animate-[pop_.15s_ease-out] overflow-auto rounded-xl bg-card shadow-modal"
        style={{ maxWidth: width, ...style }}
      >
        <div className="flex flex-none items-center gap-2.5 border-b border-line px-[22px] py-3.5">
          <span className="rounded-[4px] bg-brand-bg px-2 py-0.5 text-[11px] font-semibold tracking-[0.04em] text-brand-dark uppercase">
            {label}
          </span>
          <button
            onClick={onClose}
            aria-label="Close"
            className="ml-auto grid h-[30px] w-[30px] place-items-center rounded-md text-xl leading-none text-mute hover:bg-col hover:text-ink"
          >
            ×
          </button>
        </div>
        <div className="px-[22px] pt-5 pb-1.5">
          <h2 className="text-lg font-semibold tracking-[-0.01em]">{title}</h2>
          <p className="mt-1 mb-[18px] text-[13px] text-mute">{sub}</p>
        </div>
        {children}
        {footer ? (
          <div className="sticky bottom-0 flex flex-none items-center justify-end gap-2 border-t border-line bg-card px-[22px] py-3.5">
            {footer}
          </div>
        ) : null}
      </div>
    </div>
  );
}

export const modalInputCls = cn(
  "h-9 w-full rounded-lg border border-line-2 bg-card px-3 text-[13px] text-ink outline-none transition-[border-color,box-shadow]",
  "placeholder:text-mute hover:border-mute/50 focus:border-brand focus:ring-2 focus:ring-brand/20 disabled:cursor-not-allowed disabled:opacity-60",
);
export const modalTextareaCls = cn(
  "min-h-[72px] w-full rounded-lg border border-line-2 bg-card px-3 py-2 text-[13px] text-ink outline-none transition-[border-color,box-shadow]",
  "placeholder:text-mute hover:border-mute/50 focus:border-brand focus:ring-2 focus:ring-brand/20 disabled:cursor-not-allowed disabled:opacity-60",
);
export const modalLabelCls = "text-xs font-semibold text-ink-2";
