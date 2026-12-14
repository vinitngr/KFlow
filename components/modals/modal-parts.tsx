import type { ReactNode } from "react";
import { Bang, Check } from "@/components/ui/icons";
import { useKFlow } from "@/hooks/use-kflow";
import { cn } from "@/lib/cn";
import { SENT } from "@/lib/mock-data";
import type { Sentiment } from "@/lib/types";

const statusTone: Record<string, string> = {
  AI_TRIAGE: "bg-brand-bg text-brand-dark",
  AI: "bg-brand-bg text-brand-dark",
  MANUAL_REVIEW: "bg-warn-bg text-warn",
  ESCALATED: "bg-warn-bg text-warn",
  IN_PROCESS: "bg-accent-bg text-accent",
  ACTIVE: "bg-accent-bg text-accent",
  COMPLETED: "bg-success-bg text-success",
  RESOLVED: "bg-success-bg text-success",
};

export function ModalHead({ id, status, label }: { id: string; status: string; label: string }) {
  const { closeModal } = useKFlow();
  return (
    <div className="flex flex-none items-center gap-2.5 border-b border-line px-[22px] py-3.5">
      <span className="font-mono text-xs font-medium text-mute">{id}</span>
      <span className={cn("rounded-[4px] px-2 py-0.5 text-[11px] font-semibold tracking-[0.04em] uppercase", statusTone[status] ?? "bg-col text-ink-2")}>
        {label}
      </span>
      <button
        onClick={closeModal}
        aria-label="Close"
        className="ml-auto grid h-[30px] w-[30px] place-items-center rounded-md text-xl leading-none text-mute hover:bg-col hover:text-ink"
      >
        ×
      </button>
    </div>
  );
}

export function Banner({ tone, icon, children, action }: { tone: "free" | "mine" | "other" | "confirm" | "done"; icon: ReactNode; children: ReactNode; action?: ReactNode }) {
  const tones = {
    free: "bg-brand-bg text-brand-dark",
    mine: "bg-success-bg text-success",
    other: "bg-warn-bg text-warn",
    confirm: "bg-danger-bg text-danger",
    done: "bg-col text-ink-2",
  };
  return (
    <div className={cn("flex flex-none items-center gap-3 border-b border-line px-[22px] py-[11px] text-[12.5px]", tones[tone])}>
      {icon}
      <span>{children}</span>
      {action}
    </div>
  );
}

export function ModalFooter({ children }: { children: ReactNode }) {
  return (
    <div className="sticky bottom-0 flex flex-none flex-wrap items-center justify-end gap-2 border-t border-line bg-card px-[22px] py-3.5">
      {children}
    </div>
  );
}

export function ModalBody({ children, className }: { children: ReactNode; className?: string }) {
  return <div className={cn("px-[22px] pt-5 pb-1.5", className)}>{children}</div>;
}

export function SentDot({ sent }: { sent: Sentiment }) {
  const [label, color] = SENT[sent];
  return (
    <span className="inline-flex items-center gap-[5px] text-[11px] text-mute">
      <i className="h-[7px] w-[7px] rounded-full" style={{ background: color }} />
      {label}
    </span>
  );
}

export function SignatureList({ items }: { items: [string, number?][] }) {
  return (
    <ul className="mb-2.5 grid list-none gap-[7px] p-0">
      {items.map(([text, warn], i) => (
        <li key={i} className="flex gap-[9px] text-[13px] leading-snug text-ink-2">
          <i
            className={cn(
              "mt-px grid h-4 w-4 flex-none place-items-center rounded-full",
              warn ? "bg-warn-bg text-warn" : "bg-success-bg text-success"
            )}
          >
            {warn ? <Bang /> : <Check />}
          </i>
          {text}
        </li>
      ))}
    </ul>
  );
}
