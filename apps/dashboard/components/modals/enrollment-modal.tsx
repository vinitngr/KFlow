"use client";

import { useState } from "react";
import type { EnrollmentCreateInput } from "@/hooks/use-enrollments";
import type { Course, EnrollmentOrderInfo } from "@/lib/types";
import { Button } from "@/components/ui/primitives";
import { cn } from "@/lib/cn";

const inputCls =
  "h-9 rounded-md border border-line-2 px-2.5 text-[13px] outline-none focus:border-brand focus:ring-2 focus:ring-brand-bg";
const labelCls = "text-xs font-semibold text-ink-2";

/** New enrollment + payment link, rendered as its own overlay modal. */
export function EnrollmentModal({
  courses,
  onCreate,
  onClose,
}: {
  courses: Course[];
  /** The view's create() so the shared feed state reloads after success. */
  onCreate: (input: EnrollmentCreateInput) => Promise<EnrollmentOrderInfo>;
  onClose: () => void;
}) {
  const [name, setName] = useState("");
  const [phone, setPhone] = useState("");
  const [email, setEmail] = useState("");
  const [courseId, setCourseId] = useState(courses[0]?.id ?? "");
  const [batchId, setBatchId] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [created, setCreated] = useState<EnrollmentOrderInfo | null>(null);

  const batches = courses
    .find((course) => course.id === courseId)
    ?.batches.filter((batch) => batch.status === "enrolling");

  async function submit() {
    if (!name.trim() || !phone.trim() || !courseId) {
      setError("Add a name, phone and course.");
      return;
    }
    setError(null);
    setBusy(true);
    try {
      const input: EnrollmentCreateInput = {
        name: name.trim(),
        phone: phone.trim(),
        email: email.trim() || null,
        courseId,
        batchId: batchId || null,
      };
      setCreated(await onCreate(input));
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : "The enrollment was not created.");
    } finally {
      setBusy(false);
    }
  }

  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center bg-[rgba(9,30,66,.5)] p-5"
      onClick={(e) => {
        if (e.target === e.currentTarget && !busy) onClose();
      }}
    >
      <div
        role="dialog"
        aria-modal="true"
        className="max-h-[92vh] w-full max-w-[560px] animate-[pop_.15s_ease-out] overflow-auto rounded-xl bg-card shadow-modal"
      >
        <div className="flex flex-none items-center gap-2.5 border-b border-line px-[22px] py-3.5">
          <span className="rounded-[4px] bg-brand-bg px-2 py-0.5 text-[11px] font-semibold tracking-[0.04em] text-brand-dark uppercase">
            New enrollment
          </span>
          <button
            onClick={onClose}
            aria-label="Close"
            className="ml-auto grid h-[30px] w-[30px] place-items-center rounded-md text-xl leading-none text-mute hover:bg-col hover:text-ink"
          >
            ×
          </button>
        </div>

        {created ? (
          <LinkReady order={created} onClose={onClose} />
        ) : (
          <>
            <div className="px-[22px] pt-5 pb-1.5">
              <h2 className="text-lg font-semibold tracking-[-0.01em]">Enroll a learner</h2>
              <p className="mt-1 mb-[18px] text-[13px] text-mute">
                Creates the enrollment and a Razorpay payment link. Re-running for the same
                learner reuses the pending order instead of duplicating it.
              </p>

              <div className="grid grid-cols-2 gap-3">
                <div className="grid gap-[5px]">
                  <label className={labelCls}>Name</label>
                  <input value={name} onChange={(e) => setName(e.target.value)} placeholder="Full name" className={inputCls} autoFocus />
                </div>
                <div className="grid gap-[5px]">
                  <label className={labelCls}>Phone</label>
                  <input value={phone} onChange={(e) => setPhone(e.target.value)} placeholder="+91…" className={inputCls} />
                </div>
                <div className="col-span-2 grid gap-[5px]">
                  <label className={labelCls}>Email (optional)</label>
                  <input type="email" value={email} onChange={(e) => setEmail(e.target.value)} placeholder="learner@example.com" className={inputCls} />
                </div>
                <div className="grid gap-[5px]">
                  <label className={labelCls}>Course</label>
                  <select
                    value={courseId}
                    onChange={(e) => {
                      setCourseId(e.target.value);
                      setBatchId("");
                    }}
                    className={cn(inputCls, "bg-card")}
                  >
                    {courses.map((course) => (
                      <option key={course.id} value={course.id}>
                        {course.title}
                      </option>
                    ))}
                  </select>
                </div>
                <div className="grid gap-[5px]">
                  <label className={labelCls}>Batch</label>
                  <select value={batchId} onChange={(e) => setBatchId(e.target.value)} className={cn(inputCls, "bg-card")}>
                    <option value="">Auto-assign / policy</option>
                    {(batches ?? []).map((batch) => (
                      <option key={batch.id} value={batch.id}>
                        {batch.name}
                      </option>
                    ))}
                  </select>
                </div>
              </div>

              {courses.length === 0 ? (
                <div className="mt-3 rounded-lg border border-warn bg-warn-bg px-3 py-2 text-[12.5px] text-warn">
                  No live courses yet — publish a course first.
                </div>
              ) : null}
              {error ? (
                <div className="mt-3 rounded-lg border border-danger bg-danger-bg px-3 py-2 text-[12.5px] text-danger">{error}</div>
              ) : null}
            </div>

            <div className="sticky bottom-0 flex flex-none items-center justify-end gap-2 border-t border-line bg-card px-[22px] py-3.5">
              <Button onClick={onClose}>Cancel</Button>
              <Button variant="pri" disabled={busy || courses.length === 0} onClick={() => void submit()}>
                {busy ? "Creating…" : "Create + payment link"}
              </Button>
            </div>
          </>
        )}
      </div>
    </div>
  );
}

function LinkReady({ order, onClose }: { order: EnrollmentOrderInfo; onClose: () => void }) {
  return (
    <>
      <div className="px-[22px] pt-5 pb-1.5">
        <h2 className="text-lg font-semibold tracking-[-0.01em]">Enrollment created</h2>
        {order.paymentUrl ? (
          <>
            <p className="mt-1.5 text-[13px] text-mute">
              Share this payment link with the learner — it is also on their row in the board.
            </p>
            <div className="mt-3 rounded-lg border border-line bg-col/40 p-3">
              <div className="mb-1.5 text-xs font-semibold text-ink-2">Payment link · order {order.id}</div>
              <code className="block break-all text-[12px] text-mute">{order.paymentUrl}</code>
              <div className="mt-2 flex items-center gap-2">
                <a href={order.paymentUrl} target="_blank" rel="noreferrer">
                  <Button size="sm" variant="pri">
                    Open link
                  </Button>
                </a>
                <Button size="sm" onClick={() => void navigator.clipboard?.writeText(order.paymentUrl ?? "")}>
                  Copy
                </Button>
              </div>
            </div>
          </>
        ) : (
          <p className="mt-1.5 text-[13px] text-warn">
            The order {order.id} was created but has no payment link — check the gateway configuration.
          </p>
        )}
      </div>
      <div className="sticky bottom-0 flex flex-none items-center justify-end gap-2 border-t border-line bg-card px-[22px] py-3.5">
        <Button variant="pri" onClick={onClose}>
          Done
        </Button>
      </div>
    </>
  );
}
