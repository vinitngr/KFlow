"use client";

import Link from "next/link";
import { ContactDetail } from "@/components/ui/contact-detail";
import { Button, buttonClass, Pill } from "@/components/ui/primitives";
import { Modal } from "@/components/ui/modal";
import { inr, parseTs } from "@/lib/utils";
import type { EnrollmentRowInfo } from "@/lib/types";

const when = (value: string | null) => value ? new Date(parseTs(value)).toLocaleString("en-IN", {
  day: "numeric", month: "short", year: "numeric", hour: "numeric", minute: "2-digit",
}) : "—";

export function EnrollmentDetailModal({
  row, busy, linkedRefundOrderId, onClose, onRegenerate, onMarkPaid, onDrop,
}: {
  row: EnrollmentRowInfo;
  busy: boolean;
  linkedRefundOrderId?: string;
  onClose: () => void;
  onRegenerate: () => void;
  onMarkPaid: () => void;
  onDrop: () => void;
}) {
  const order = row.order;
  return (
    <Modal label={row.kind === "enrollment" ? "Enrollment" : "Order"} title={row.name}
      sub={`${row.courseTitle} · ${row.id}`} onClose={onClose} width={620}
      footer={<>
        <Link href={`/courses/${encodeURIComponent(row.courseId)}?tab=learners`} className={buttonClass("default")}>View course</Link>
        {order?.paymentUrl && row.actions.hasPaymentLink && <a href={order.paymentUrl} target="_blank" rel="noreferrer" className={buttonClass("default")}>Pay link</a>}
        {row.actions.canRegenerateLink && <Button disabled={busy} onClick={onRegenerate}>New link</Button>}
        {row.actions.canMarkPaid && <Button disabled={busy} onClick={onMarkPaid}>Mark paid</Button>}
        {row.actions.canDrop && <Button variant="danger" disabled={busy} onClick={onDrop}>Drop learner</Button>}
        <Button onClick={onClose}>Close</Button>
      </>}
    >
      <div className="px-[22px] pb-5">
        <div className="flex flex-wrap items-center gap-2 text-xs">
          <Pill tone={row.status === "active" ? "success" : row.status === "dropped" ? "danger" : "neutral"}>{row.status}</Pill>
          <Pill tone={order?.status === "paid" ? "success" : order?.status === "refunded" ? "warn" : "neutral"}>{order ? `Payment: ${order.status.replaceAll("_", " ")}` : "No order"}</Pill>
        </div>
        <dl className="mt-4 grid grid-cols-2 gap-3 rounded-lg bg-col p-3 text-xs">
          <div><dt className="text-mute">Phone</dt><dd><ContactDetail value={row.phone} kind="phone" /></dd></div>
          <div><dt className="text-mute">Email</dt><dd>{row.email ? <ContactDetail value={row.email} kind="email" /> : "—"}</dd></div>
          <div><dt className="text-mute">Batch</dt><dd>{row.batchName ?? "Unassigned"}</dd></div>
          <div><dt className="text-mute">Source</dt><dd>{row.source}</dd></div>
          <div><dt className="text-mute">Enrolled</dt><dd>{when(row.enrolledAt)}</dd></div>
          <div><dt className="text-mute">Course progress</dt><dd>{row.progress}%</dd></div>
          <div><dt className="text-mute">Course price</dt><dd>{inr(row.price)}</dd></div>
          <div><dt className="text-mute">Class access</dt><dd>{row.kind === "enrollment" && row.status === "dropped" ? "Dropped" : row.classAccess ? "Allowed" : "Pending payment"}</dd></div>
          {order && <>
            <div><dt className="text-mute">Order</dt><dd className="break-all">{order.id}</dd></div>
            <div><dt className="text-mute">Order amount</dt><dd>{inr(order.amount)}</dd></div>
            <div><dt className="text-mute">Paid amount</dt><dd>{order.paidAmount === null ? "—" : inr(order.paidAmount)}</dd></div>
            <div><dt className="text-mute">Paid on</dt><dd>{when(order.paidAt)}</dd></div>
            {order.linkExpiresAt && <div><dt className="text-mute">Payment link expires</dt><dd>{when(order.linkExpiresAt)}</dd></div>}
          </>}
        </dl>
        {linkedRefundOrderId && <p className="mt-3 rounded-lg bg-col p-3 text-xs text-ink-2">Linked refund order: <span className="font-mono">{linkedRefundOrderId}</span>{order?.id !== linkedRefundOrderId && " · The order shown above is different. Check both payments before dropping this enrollment."}</p>}
        {order && ["refunded", "partially_refunded"].includes(order.status) && row.status !== "dropped" &&
          <p className="mt-3 rounded-lg bg-warn-bg p-3 text-xs text-warn">A refund was recorded on this order. Check whether another payment covers the enrollment before dropping the learner.</p>}
      </div>
    </Modal>
  );
}
