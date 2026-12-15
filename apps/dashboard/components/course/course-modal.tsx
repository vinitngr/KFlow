"use client";

/** Shared overlay for course sub-forms (add batch, module, asset…). */
import type { ReactNode } from "react";
import { cn } from "@/lib/cn";

export function CourseModal({
  label,
  title,
  sub,
  onClose,
  children,
}: {
  label: string;
  title: string;
  sub: string;
  onClose: () => void;
  children: ReactNode;
}) {
  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center bg-[rgba(9,30,66,.5)] p-5"
      onClick={(e) => {
        if (e.target === e.currentTarget) onClose();
      }}
    >
      <div
        role="dialog"
        aria-modal="true"
        className="max-h-[92vh] w-full max-w-[600px] animate-[pop_.15s_ease-out] overflow-auto rounded-xl bg-card shadow-modal"
      >
        <div className="flex flex-none items-center gap-2.5 border-b border-line px-[22px] py-3.5">
          <span className="rounded-[4px] bg-brand-bg px-2 py-0.5 text-[11px] font-semibold uppercase tracking-[0.04em] text-brand-dark">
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
      </div>
    </div>
  );
}

/** Field styling shared by the course modals (matches member-modal). */
export const modalInputCls =
  "h-9 rounded-md border border-line-2 px-2.5 text-[13px] outline-none focus:border-brand focus:ring-2 focus:ring-brand-bg";
export const modalTextareaCls = cn(
  "min-h-[64px] rounded-md border border-line-2 px-2.5 py-2 text-[13px] outline-none",
  "focus:border-brand focus:ring-2 focus:ring-brand-bg",
);
export const modalLabelCls = "text-xs font-semibold text-ink-2";
