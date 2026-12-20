import Link from "next/link";
import { Panel, PanelTitle, Pill } from "@/components/ui/primitives";
import type { EnrollmentCountsInfo } from "@/lib/types";
import { inr, sum } from "@/lib/utils";

const LABEL = "text-[10.5px] font-semibold tracking-[0.07em] text-mute uppercase";

export function MoneyPanel({
  openRefCount,
  refVal,
  review,
  counts,
  loading,
}: {
  openRefCount: number;
  refVal: number;
  review: number;
  counts: EnrollmentCountsInfo;
  loading: boolean;
}) {
  const { awaiting, overdue } = counts;
  const base = [
    { key: "paid", label: "Paid", value: counts.paid, bar: "bg-success", dot: "bg-success" },
    { key: "awaiting", label: "Awaiting", value: counts.awaiting, bar: "bg-brand", dot: "bg-brand" },
    { key: "overdue", label: "Overdue", value: counts.overdue, bar: "bg-amber", dot: "bg-amber" },
    { key: "dropped", label: "Dropped", value: counts.dropped, bar: "bg-danger", dot: "bg-danger" },
  ];
  const other = Math.max(0, counts.total - sum(base.map((segment) => segment.value)));
  const segments = other > 0 ? [...base, { key: "other", label: "No order", value: other, bar: "bg-line-2", dot: "bg-line-2" }] : base;
  const total = Math.max(1, counts.total);

  return (
    <Panel className="flex h-full w-full flex-col">
      <div className="flex items-start justify-between gap-3">
        <PanelTitle title="Money" sub="Refunds and enrollment payments" />
        <Link href="/enrollments" className="text-[11.5px] font-medium text-brand hover:underline">
          Open payments
        </Link>
      </div>

      <div className="flex flex-wrap items-end justify-between gap-x-3 gap-y-2">
        <div>
          <div className={LABEL}>Open refund value</div>
          <div className="mt-1 text-[30px] leading-none font-bold tracking-[-0.03em]">{inr(refVal)}</div>
        </div>
        <Pill tone={review > 0 ? "warn" : "neutral"}>
          {openRefCount} claim{openRefCount === 1 ? "" : "s"} open · {review} to review
        </Pill>
      </div>

      <hr className="my-3.5 border-line" />

      <div className="flex flex-wrap items-center justify-between gap-x-3 gap-y-2">
        <div>
          <div className={LABEL}>Payments awaiting</div>
          <b className="mt-1 block text-[26px] leading-none font-bold tracking-[-0.03em]">
            {loading ? "—" : awaiting + overdue}
          </b>
        </div>
        {loading ? (
          <Pill tone="neutral">Loading payments…</Pill>
        ) : overdue > 0 ? (
          <Pill tone="danger">{overdue} overdue</Pill>
        ) : (
          <Pill tone="success">No overdue payments</Pill>
        )}
      </div>

      {loading ? (
        <div className="mt-4 grid flex-1 place-items-center rounded-lg bg-col py-6 text-[12px] text-mute">
          Loading payment mix…
        </div>
      ) : counts.total === 0 ? (
        <div className="mt-4 grid flex-1 place-items-center rounded-lg bg-col py-6 text-[12px] text-mute">
          No enrollments recorded yet.
        </div>
      ) : (
        <>
          <div className="mt-3.5 flex h-2.5 gap-[3px] overflow-hidden rounded-full" role="img" aria-label="Enrollment payment mix">
            {segments.map((segment) =>
              segment.value > 0 ? (
                <span
                  key={segment.key}
                  className={`block h-full ${segment.bar}`}
                  style={{ width: `${(segment.value / total) * 100}%` }}
                  title={`${segment.label}: ${segment.value}`}
                />
              ) : null,
            )}
          </div>

          <div className="mt-2.5 grid grid-cols-2 gap-x-4 gap-y-1.5">
            {segments.map((segment) => (
              <div key={segment.key} className="flex items-center gap-1.5 text-[11.5px]">
                <i className={`h-2 w-2 flex-none rounded-full ${segment.dot}`} />
                <span className="min-w-0 truncate text-ink-2">{segment.label}</span>
                <span className="ml-auto font-mono text-[10.5px] whitespace-nowrap text-mute">
                  {segment.value} · {Math.round((segment.value / counts.total) * 100)}%
                </span>
              </div>
            ))}
          </div>
        </>
      )}

      <div className="mt-auto flex flex-wrap items-center justify-between gap-x-3 gap-y-1 border-t border-line pt-2.5 text-[11px] text-mute">
        <span>{loading ? "Loading…" : `${counts.total} record${counts.total === 1 ? "" : "s"}`}</span>
        <span>
          {loading
            ? ""
            : `${awaiting + overdue} unpaid · ${overdue ? `${overdue} overdue` : "no overdue payments"}`}
        </span>
      </div>
    </Panel>
  );
}
