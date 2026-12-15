import { cn } from "@/lib/cn";

/** Shared compact admin form styles used by every course tab and the creation wizard. */
export const panelInputClass =
  "h-[34px] rounded-md border border-line-2 bg-card px-2.5 text-[12.5px] text-ink outline-none transition-colors placeholder:text-mute focus:border-brand focus:ring-2 focus:ring-brand-bg";

export const panelSelectSmClass =
  "h-7 rounded-md border border-line-2 bg-card px-2 text-[12px] text-ink outline-none transition-colors focus:border-brand";

export const panelTextareaClass =
  "min-h-[60px] resize-y rounded-md border border-line-2 bg-card px-2.5 py-1.5 text-[12.5px] leading-relaxed text-ink outline-none transition-colors placeholder:text-mute focus:border-brand focus:ring-2 focus:ring-brand-bg";

export function AdminPanel({
  title,
  sub,
  aside,
  children,
  className,
}: {
  title: React.ReactNode;
  sub?: React.ReactNode;
  aside?: React.ReactNode;
  children: React.ReactNode;
  className?: string;
}) {
  return (
    <section className={cn("rounded-lg border border-line bg-card", className)}>
      <div className="flex flex-wrap items-center gap-3 border-b border-line px-4 py-3">
        <div className="min-w-0">
          <h3 className="text-[13px] font-semibold tracking-[-0.01em] text-ink">{title}</h3>
          {sub ? <div className="mt-0.5 text-[11.5px] text-mute">{sub}</div> : null}
        </div>
        {aside ? <div className="ml-auto flex flex-wrap items-center gap-2">{aside}</div> : null}
      </div>
      <div className="px-4 py-3.5">{children}</div>
    </section>
  );
}

export function AdminLabel({ children, hint }: { children: React.ReactNode; hint?: React.ReactNode }) {
  return (
    <span className="mb-1 block text-[11.5px] font-semibold text-ink-2">
      {children}
      {hint ? <span className="ml-1 font-normal text-mute">{hint}</span> : null}
    </span>
  );
}

export function EmptyState({ children }: { children: React.ReactNode }) {
  return (
    <div className="rounded-lg border border-dashed border-line-2 px-4 py-6 text-center text-[12.5px] text-mute">
      {children}
    </div>
  );
}
