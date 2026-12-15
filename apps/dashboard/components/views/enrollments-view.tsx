"use client";

import { useMemo, useState } from "react";
import Link from "next/link";
import { useKFlow } from "@/hooks/use-kflow";
import { Chip, Kpi, Pill } from "@/components/ui/primitives";
import { formatDateShort, todayISO } from "@/lib/course-schedule";
import { inr, sum } from "@/lib/utils";
import { MOCK_DEMO_PENDING, MOCK_ENROLLMENTS } from "@/lib/enrollment-mock";

/**
 * Workspace-wide enrollment pipeline.
 *
 * Rows are aggregated from the real course API (course learners + demo
 * joiners). Only the payment column is simulated: the orders module does not
 * exist yet, so `paid` is derived from the enrollment source until a real
 * order can say otherwise. When `POST /api/admin/orders` lands, this view
 * swaps to that feed without changing its layout.
 */

type Pipeline = "all" | "paid" | "awaiting" | "overdue" | "demo" | "dropped";

/** Days an order may stay unpaid before the team should act (grace policy). */
const GRACE_DAYS = 7;

interface Row {
  key: string;
  learnerId: string;
  name: string;
  phone: string;
  email: string;
  courseId: string;
  courseTitle: string;
  price: number;
  batchName: string;
  enrolledAt: string;
  progress: number;
  status: string;
  source: string;
  /** Simulated until the orders module exists. */
  payment: "paid" | "awaiting";
}

const PIPELINES: { id: Pipeline; label: string }[] = [
  { id: "all", label: "All" },
  { id: "paid", label: "Paid" },
  { id: "awaiting", label: "Awaiting payment" },
  { id: "overdue", label: "Overdue" },
  { id: "demo", label: "Demo pending" },
  { id: "dropped", label: "Dropped" },
];

/** Days an order has been unpaid; negative before enrolment day. */
function unpaidDays(enrolledAt: string, today: string): number {
  return Math.floor((Date.parse(today) - Date.parse(enrolledAt)) / 86_400_000);
}

export function EnrollmentsView() {
  const { data } = useKFlow();
  const [filter, setFilter] = useState<Pipeline>("all");
  const today = todayISO();

  const rows = useMemo<Row[]>(() => {
    const list: Row[] = MOCK_ENROLLMENTS.map((sample) => ({ ...sample, key: sample.id, learnerId: sample.id }));
    for (const course of data.courses) {
      const batchName = new Map(course.batches.map((b) => [b.id, b.name]));
      for (const learner of course.learners) {
        list.push({
          key: `${course.id}:${learner.id}`,
          learnerId: learner.id,
          name: learner.name,
          phone: learner.phone,
          email: learner.email,
          courseId: course.id,
          courseTitle: course.title,
          price: course.price,
          batchName: learner.batchId ? (batchName.get(learner.batchId) ?? "—") : "Unassigned",
          enrolledAt: learner.enrolledAt,
          progress: learner.progress,
          status: learner.status,
          source: learner.source,
          // Simulated: paid orders came through the WhatsApp order flow;
          // demo/manual enrollments wait for an order to exist.
          payment: learner.source === "order" ? "paid" : "awaiting",
        });
      }
    }
    return list.sort((a, b) => b.enrolledAt.localeCompare(a.enrolledAt));
  }, [data.courses]);

  const demoPending = MOCK_DEMO_PENDING.length + sum(
    data.courses.map((course) => course.demoJoiners.filter((j) => j.status === "pending").length),
  );

  const filtered = rows.filter((row) => {
    const overdue =
      row.payment === "awaiting" && unpaidDays(row.enrolledAt, today) > GRACE_DAYS;
    if (filter === "all") return true;
    if (filter === "dropped") return row.status === "dropped";
    if (filter === "overdue") return overdue;
    if (filter === "paid") return row.payment === "paid" && row.status !== "dropped";
    if (filter === "awaiting") return row.payment === "awaiting" && !overdue;
    return false; // "demo" is rendered from the separate panel below
  });

  const active = rows.filter((r) => r.status !== "dropped");
  const paidCount = active.filter((r) => r.payment === "paid").length;
  const overdueCount = active.filter(
    (r) => r.payment === "awaiting" && unpaidDays(r.enrolledAt, today) > GRACE_DAYS,
  ).length;
  const awaitingCount = active.length - paidCount - overdueCount;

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
        <div className="grid grid-cols-2 gap-3 lg:grid-cols-4">
          <Kpi label="Enrollments" value={rows.length} detail={`${rows.filter((r) => r.status === "active").length} active right now`} />
          <Kpi label="Paid" value={paidCount} detail="confirmed by order (simulated)" />
          <Kpi label="Awaiting payment" value={awaitingCount} detail="seat held, order pending" />
          <Kpi label="Overdue" value={overdueCount} detail={`unpaid past ${GRACE_DAYS}-day grace`} />
          <Kpi label="Demo pending" value={demoPending} detail="waiting for admin approval" />
        </div>

        <div className="mt-[18px] flex flex-wrap items-center gap-2.5">
          <div className="flex flex-wrap gap-1.5">
            {PIPELINES.map((p) => (
              <Chip key={p.id} active={filter === p.id} onClick={() => setFilter(p.id)}>
                {p.id === "all" ? `All (${rows.length})` : p.label}
              </Chip>
            ))}
          </div>
        </div>

        {filter === "demo" ? (
          <DemoPendingPanel />
        ) : filtered.length === 0 ? (
          <div className="mt-4 rounded-xl border border-line bg-card p-6 text-center text-[13px] text-mute">
            No enrollments match this filter yet.
          </div>
        ) : (
          <table className="mt-4 w-full border-collapse overflow-hidden rounded-lg border border-line">
            <thead>
              <tr>
                {["Learner", "Course", "Batch", "Source", "Enrolled", "Progress", "Payment", "Status", ""].map((h) => (
                  <th key={h} className="border-b border-line bg-col px-3 py-2 text-left text-[11px] font-semibold uppercase tracking-[0.05em] text-mute">
                    {h}
                  </th>
                ))}
              </tr>
            </thead>
            <tbody>
              {filtered.map((row) => (
                <tr key={row.key} className="border-t border-line hover:bg-col/40">
                  <td className="px-3 py-2.5">
                    <div className="text-[12.5px] font-semibold text-ink">{row.name}</div>
                    <div className="text-[11px] text-mute">{row.phone} · {row.email}</div>
                  </td>
                  <td className="px-3 py-2.5">
                    <div className="text-[12.5px] text-ink">{row.courseTitle}</div>
                    <div className="text-[11px] text-mute">{row.courseId} · {inr(row.price)}</div>
                  </td>
                  <td className="px-3 py-2.5 text-[12.5px] text-ink-2">{row.batchName}</td>
                  <td className="px-3 py-2.5"><Pill tone={row.source === "order" ? "brand" : row.source === "demo" ? "accent" : "neutral"}>{row.source}</Pill></td>
                  <td className="px-3 py-2.5 text-[12.5px] text-ink-2">{formatDateShort(row.enrolledAt)}</td>
                  <td className="px-3 py-2.5 text-[12.5px] text-ink-2">{row.progress}%</td>
                  <td className="px-3 py-2.5">
                    {row.payment === "paid" ? (
                      <Pill tone="success">Paid</Pill>
                    ) : unpaidDays(row.enrolledAt, today) > GRACE_DAYS ? (
                      <Pill tone="danger">{`Overdue · ${unpaidDays(row.enrolledAt, today)}d`}</Pill>
                    ) : (
                      <Pill tone="warn">Awaiting</Pill>
                    )}
                  </td>
                  <td className="px-3 py-2.5"><Pill tone={row.status === "active" ? "success" : row.status === "dropped" ? "danger" : row.status === "completed" ? "brand" : "warn"}>{row.status}</Pill></td>
                  <td className="px-3 py-2.5 text-right">
                    <Link href={`/courses/${row.courseId}?tab=learners`} className="text-[12px] font-medium text-brand hover:underline">
                      Open
                    </Link>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        )}

        <div className="mt-4 rounded-lg border border-line bg-col/40 px-3.5 py-2.5 text-[12px] text-mute">
          Rows include <b className="text-ink-2">sample data</b> so the pipeline is visible before
          the orders backend exists. Payment is derived (order → paid, demo/manual → awaiting);
          an unpaid order past the {GRACE_DAYS}-day grace shows <b className="text-ink-2">Overdue</b> for
          the team to act — reminder, cash/manual mark-paid, or drop. Real states arrive with the
          orders module and this table swaps to that feed.
        </div>
      </div>
    </>
  );
}

function DemoPendingPanel() {
  const { data } = useKFlow();
  const pending = [
    ...MOCK_DEMO_PENDING.map((sample) => ({
      id: sample.id,
      name: sample.name,
      phone: sample.phone,
      email: sample.email,
      courseTitle: sample.courseTitle,
      requestedAt: sample.requestedAt,
      preferredBatchName: sample.preferredBatchName,
      href: "/courses",
    })),
    ...data.courses.flatMap((course) =>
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
    ),
  ];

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
              <div className="text-[11px] text-mute">{item.phone} · {item.email}</div>
            </td>
            <td className="px-3 py-2.5 text-[12.5px] text-ink-2">{item.courseTitle}</td>
            <td className="px-3 py-2.5 text-[12.5px] text-ink-2">{formatDateShort(item.requestedAt)}</td>
            <td className="px-3 py-2.5 text-[12.5px] text-ink-2">{item.preferredBatchName ?? "—"}</td>
            <td className="px-3 py-2.5 text-right">
              <Link href={item.href} className="text-[12px] font-medium text-brand hover:underline">
                Review
              </Link>
            </td>
          </tr>
        ))}
      </tbody>
    </table>
  );
}
