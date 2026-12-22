"use client";

import { ContactDetail } from "@/components/ui/contact-detail";
import { useEffect, useMemo, useState } from "react";
import Link from "next/link";
import { useKFlow } from "@/hooks/use-kflow";
import { useConfirm } from "@/hooks/use-confirm";
import { useEnrollments } from "@/hooks/use-enrollments";
import { messageOf } from "@/lib/course-api";
import { EnrollmentModal } from "@/components/modals/enrollment-modal";
import { EnrollmentDetailModal } from "@/components/modals/enrollment-detail-modal";
import { Button, Chip, Kpi, Pill } from "@/components/ui/primitives";
import { Icon } from "@/components/ui/icons";
import { formatDateShort } from "@/lib/course-schedule";
import { inr } from "@/lib/utils";
import type { EnrollmentRowInfo } from "@/lib/types";

/**
 * Workspace-wide enrollment pipeline, backed by GET /api/admin/enrollments.
 *
 * Rows are enrollment + order truth from the API: payment state is gateway
 * (webhook) truth, not derived. Order-only rows (seat hold off) appear while a
 * payment is outstanding; the list refreshes on a light poll so a webhook
 * payment shows up without a manual reload.
 */

type Pipeline = "all" | "paid" | "awaiting" | "overdue" | "demo" | "dropped";

const PIPELINES: { id: Pipeline; label: string }[] = [
  { id: "all", label: "All" },
  { id: "paid", label: "Paid" },
  { id: "awaiting", label: "Awaiting payment" },
  { id: "overdue", label: "Overdue" },
  { id: "demo", label: "Demo pending" },
  { id: "dropped", label: "Dropped" },
];

function statusTone(status: string): Parameters<typeof Pill>[0]["tone"] {
  if (status === "active") return "success";
  if (status === "dropped") return "danger";
  if (status === "completed") return "brand";
  if (status === "stalled") return "warn";
  return "neutral";
}

function paymentPill(row: EnrollmentRowInfo) {
  const order = row.order;
  if (!order) return <Pill tone="neutral">No order</Pill>;
  if (order.status === "paid") return <Pill tone="success">Paid</Pill>;
  if (order.status === "failed") return <Pill tone="danger">Failed</Pill>;
  if (order.status === "cancelled") return <Pill tone="neutral">Cancelled</Pill>;
  if (order.overdue) return <Pill tone="danger">Overdue</Pill>;
  return <Pill tone="warn">Awaiting</Pill>;
}

export function EnrollmentsView({ focusEnrollmentId, focusOrderId }: { focusEnrollmentId?: string; focusOrderId?: string }) {
  const { toast } = useKFlow();
  const { data } = useKFlow();
  const { confirm, dialog } = useConfirm();
  const { rows, counts, loading, error, busyId, reload, create, regenerate, markPaid, drop } =
    useEnrollments();
  const [filter, setFilter] = useState<Pipeline>("all");
  const [modalOpen, setModalOpen] = useState(false);
  const [selectedRowId, setSelectedRowId] = useState<string | null>(focusEnrollmentId ?? focusOrderId ?? null);

  useEffect(() => {
    setSelectedRowId(focusEnrollmentId ?? focusOrderId ?? null);
  }, [focusEnrollmentId, focusOrderId]);
  const selectedRow = rows.find(row => row.id === selectedRowId || row.order?.id === selectedRowId);

  const liveCourses = useMemo(() => data.courses.filter((course) => course.status === "Live"), [data.courses]);

  const filtered = rows.filter((row) => {
    const order = row.order;
    if (filter === "all") return true;
    if (filter === "dropped") return row.status === "dropped";
    if (filter === "paid") return order?.status === "paid";
    if (filter === "overdue") return order?.overdue === true;
    if (filter === "awaiting")
      return (order?.status === "pending" || order?.status === "failed") && !order.overdue;
    return false; // "demo" is rendered from the separate panel below
  });

  async function runAction(row: EnrollmentRowInfo, action: (row: EnrollmentRowInfo) => Promise<void>, done: string) {
    try {
      await action(row);
      toast(done, undefined);
    } catch (caught) {
      toast(messageOf(caught, "Try again in a moment."), undefined);
    }
  }

  async function handleDrop(row: EnrollmentRowInfo) {
    const ok = await confirm({
      title: `Drop ${row.name} from ${row.courseTitle}?`,
      message: "The seat is released and any pending order is closed. This can't be undone.",
      confirmLabel: "Drop learner",
      danger: true,
    });
    if (!ok) return;
    await runAction(row, drop, "Learner dropped and the seat was released");
  }

  const actionBusy = (row: EnrollmentRowInfo) => busyId === row.id;

  return (
    <>
      <header className="px-8 pt-[22px]">
        <div className="text-xs text-mute">Growth / Enrollments</div>
        <h1 className="mt-0.5 mb-1 text-2xl font-semibold tracking-[-0.02em]">Enrollments</h1>
        <div className="text-[13px] text-mute">
          Every learner across courses, with where their seat and payment stand.
        </div>
      </header>

      <div className="px-8 pt-5 pb-11">
        <div className="grid grid-cols-2 gap-3 lg:grid-cols-5">
          <Kpi label="Enrollments" value={counts.total} detail={`${counts.total - counts.dropped} not dropped`} />
          <Kpi label="Paid" value={counts.paid} detail="confirmed by the gateway" />
          <Kpi label="Awaiting payment" value={counts.awaiting} detail="seat held, order pending" />
          <Kpi label="Overdue" value={counts.overdue} detail="past the workspace grace period" />
          <Kpi label="Dropped" value={counts.dropped} detail="seats released" />
        </div>

        <div className="mt-[18px] flex flex-wrap items-center justify-between gap-2.5">
          <div className="flex flex-wrap gap-1.5">
            {PIPELINES.map((p) => (
              <Chip key={p.id} active={filter === p.id} onClick={() => setFilter(p.id)}>
                {p.id === "all" ? `All (${rows.length})` : p.label}
              </Chip>
            ))}
          </div>
          <div className="flex items-center gap-2">
            <Button size="sm" variant="ghost" onClick={() => void reload()} aria-label="Refresh enrollments" title="Refresh">
              <Icon name="refresh" size={14} />
            </Button>
            <Button size="sm" variant="pri" onClick={() => setModalOpen(true)}>
              <Icon name="plus" size={14} />
              New enrollment
            </Button>
          </div>
        </div>

        {error ? (
          <div className="mt-4 rounded-xl border border-line bg-card p-6 text-center text-[13px] text-danger">{error}</div>
        ) : null}
        {selectedRowId && !selectedRow && !loading && !error &&
          <p className="mt-4 rounded-lg border border-line bg-col p-3 text-xs text-mute">The linked enrollment is not in this list. Check that its order and course still exist.</p>}

        {selectedRow && <EnrollmentDetailModal row={selectedRow} busy={actionBusy(selectedRow)}
          linkedRefundOrderId={focusEnrollmentId && selectedRow.id === focusEnrollmentId ? focusOrderId : undefined}
          onClose={() => setSelectedRowId(null)}
          onRegenerate={() => void runAction(selectedRow, regenerate, "A fresh payment link was generated")}
          onMarkPaid={() => void runAction(selectedRow, markPaid, "Order marked paid")}
          onDrop={() => void handleDrop(selectedRow)} />}

        {modalOpen ? (
          <EnrollmentModal
            courses={liveCourses}
            onClose={() => setModalOpen(false)}
            onCreate={async (input) => {
              const order = await create(input);
              toast(
                "Enrollment created",
                order.paymentUrl ? `Payment link ready: ${order.id}` : `Order ${order.id} is pending`,
              );
              return order;
            }}
          />
        ) : null}

        {loading ? (
          <div className="mt-4 rounded-xl border border-line bg-card p-6 text-center text-[13px] text-mute">
            Loading enrollments…
          </div>
        ) : filter === "demo" ? (
          <DemoPendingPanel />
        ) : filtered.length === 0 ? (
          <div className="mt-4 rounded-xl border border-line bg-card p-6 text-center text-[13px] text-mute">
            No enrollments match this filter yet.
          </div>
        ) : (
          <table className="mt-4 w-full border-collapse overflow-hidden rounded-lg border border-line">
            <thead>
              <tr>
                {["Learner", "Course", "Batch", "Source", "Enrolled", "Payment", "Status", "Actions"].map((h) => (
                  <th key={h} className="border-b border-line bg-col px-3 py-2 text-left text-[11px] font-semibold uppercase tracking-[0.05em] text-mute">
                    {h}
                  </th>
                ))}
              </tr>
            </thead>
            <tbody>
              {filtered.map((row) => (
                <tr key={`${row.kind}:${row.id}`} className="border-t border-line hover:bg-col/40">
                  <td className="px-3 py-2.5">
                    <div className="text-[12.5px] font-semibold text-ink">{row.name}</div>
                    <div className="text-[11px] text-mute">
                      <ContactDetail value={row.phone} kind="phone" />
                      {row.email ? <> · <ContactDetail value={row.email} kind="email" /></> : ""}
                    </div>
                    <div className="mt-0.5 font-mono text-[10px] text-mute/70">{row.id}</div>
                  </td>
                  <td className="px-3 py-2.5">
                    <div className="text-[12.5px] text-ink">{row.courseTitle}</div>
                    <div className="text-[11px] text-mute">{inr(row.price)}</div>
                  </td>
                  <td className="px-3 py-2.5 text-[12.5px] text-ink-2">{row.batchName ?? "Unassigned"}</td>
                  <td className="px-3 py-2.5">
                    <Pill tone={row.source === "order" ? "brand" : row.source === "demo" ? "accent" : "neutral"}>
                      {row.source}
                    </Pill>
                  </td>
                  <td className="px-3 py-2.5 text-[12.5px] text-ink-2">
                    {row.enrolledAt ? formatDateShort(row.enrolledAt) : "—"}
                    {row.kind === "enrollment" ? <span className="ml-1 text-mute">· {row.progress}%</span> : null}
                  </td>
                  <td className="px-3 py-2.5">{paymentPill(row)}</td>
                  <td className="px-3 py-2.5">
                    {row.kind === "order" ? (
                      <Pill tone="neutral">order only</Pill>
                    ) : (
                      <Pill tone={statusTone(row.status)}>{row.status}</Pill>
                    )}
                  </td>
                  <td className="px-3 py-2.5">
                    <div className="flex flex-wrap items-center justify-end gap-1.5 text-[12px] font-medium">
                      {row.order?.paymentUrl && row.actions.hasPaymentLink ? (
                        <a
                          href={row.order.paymentUrl}
                          target="_blank"
                          rel="noreferrer"
                          className="inline-flex h-7 items-center rounded-md px-2 text-brand transition-colors hover:bg-brand-bg hover:no-underline"
                        >
                          Pay link
                        </a>
                      ) : null}
                      {row.actions.canRegenerateLink ? (
                        <button
                          disabled={actionBusy(row)}
                          className="inline-flex h-7 items-center rounded-md px-2 text-brand transition-colors hover:bg-brand-bg disabled:opacity-50"
                          onClick={() =>
                            void runAction(row, regenerate, "A fresh payment link was generated")
                          }
                        >
                          New link
                        </button>
                      ) : null}
                      {row.actions.canMarkPaid ? (
                        <button
                          disabled={actionBusy(row)}
                          className="inline-flex h-7 items-center rounded-md px-2 text-ink-2 transition-colors hover:bg-col hover:text-ink disabled:opacity-50"
                          onClick={() => void runAction(row, markPaid, "Order marked paid")}
                        >
                          Mark paid
                        </button>
                      ) : null}
                      {row.actions.canDrop ? (
                        <button
                          disabled={actionBusy(row)}
                          className="inline-flex h-7 items-center rounded-md px-2 text-danger transition-colors hover:bg-danger-bg disabled:opacity-50"
                          onClick={() => void handleDrop(row)}
                        >
                          Drop
                        </button>
                      ) : null}
                      {row.kind === "enrollment" ? (
                        <Link
                          href={`/courses/${row.courseId}?tab=learners`}
                          className="inline-flex h-7 items-center rounded-md px-2 text-ink-2 transition-colors hover:bg-col hover:text-ink hover:no-underline"
                        >
                          Course
                        </Link>
                      ) : null}
                      <button
                        className="inline-flex h-7 items-center rounded-md border border-line bg-card px-2.5 text-ink transition-colors hover:bg-col"
                        onClick={() => setSelectedRowId(row.id)}
                      >
                        Details
                      </button>
                    </div>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        )}

        <div className="mt-4 rounded-lg border border-line bg-col/40 px-3.5 py-2.5 text-[12px] text-mute">
          Payment state is confirmed by the gateway webhook; the board refreshes itself every few seconds.
        </div>
      </div>
      {dialog}
    </>
  );
}

function DemoPendingPanel() {
  const { data } = useKFlow();
  const pending = data.courses.flatMap((course) =>
    course.demoJoiners
      .filter((joiner) => joiner.status === "pending")
      .map((joiner) => ({
        id: joiner.id,
        name: joiner.name,
        phone: joiner.phone,
        email: joiner.email,
        courseTitle: course.title,
        requestedAt: joiner.requestedAt.slice(0, 10),
        preferredBatchName: joiner.preferredBatchId
          ? (course.batches.find((b) => b.id === joiner.preferredBatchId)?.name ?? "—")
          : null,
        href: `/courses/${course.id}?tab=demo`,
      })),
  );

  if (pending.length === 0) {
    return (
      <div className="mt-4 rounded-xl border border-line bg-card p-6 text-center text-[13px] text-mute">
        No demo joiners waiting for approval.
      </div>
    );
  }

  return (
    <table className="mt-4 w-full border-collapse overflow-hidden rounded-lg border border-line">
      <thead>
        <tr>
          {["Prospect", "Course", "Requested", "Preferred batch", "Action"].map((h) => (
            <th key={h} className="border-b border-line bg-col px-3 py-2 text-left text-[11px] font-semibold uppercase tracking-[0.05em] text-mute">
              {h}
            </th>
          ))}
        </tr>
      </thead>
      <tbody>
        {pending.map((item) => (
          <tr key={item.id} className="border-t border-line hover:bg-col/40">
            <td className="px-3 py-2.5">
              <div className="text-[12.5px] font-semibold text-ink">{item.name}</div>
              <div className="text-[11px] text-mute">
                <ContactDetail value={item.phone} kind="phone" />
                {item.email ? <> · <ContactDetail value={item.email} kind="email" /></> : ""}
              </div>
            </td>
            <td className="px-3 py-2.5 text-[12.5px] text-ink-2">{item.courseTitle}</td>
            <td className="px-3 py-2.5 text-[12.5px] text-ink-2">{formatDateShort(item.requestedAt)}</td>
            <td className="px-3 py-2.5 text-[12.5px] text-ink-2">{item.preferredBatchName ?? "—"}</td>
            <td className="px-3 py-2.5 text-right">
              <Link
                href={item.href}
                className="inline-flex h-7 items-center rounded-md border border-line bg-card px-2.5 text-[12px] font-medium text-ink transition-colors hover:bg-col hover:no-underline"
              >
                Review
              </Link>
            </td>
          </tr>
        ))}
      </tbody>
    </table>
  );
}
