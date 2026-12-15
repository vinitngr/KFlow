import type { ReactNode } from "react";
import { Pill } from "@/components/ui/primitives";

/** Small visible marker for data or actions that only exist in the local mock store yet. */
export function MockBadge({ className = "" }: { className?: string }) {
  return <Pill tone="warn" className={`uppercase tracking-[0.04em] ${className}`}>Mock data</Pill>;
}

export function MockNotice({ children, className = "" }: { children: ReactNode; className?: string }) {
  return (
    <div className={`rounded-lg border border-dashed border-warn/40 bg-warn-bg px-3.5 py-2.5 text-[12px] leading-relaxed text-ink-2 ${className}`}>
      <b className="mr-1.5 font-semibold text-warn">Mock only</b>
      {children}
    </div>
  );
}
