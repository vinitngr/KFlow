"use client";
import { ContactDetail } from "@/components/ui/contact-detail";
import { useEffect, useRef, useState, type FormEvent } from "react";
import { useAuth } from "@/hooks/use-auth";
import { useRefunds } from "@/hooks/use-refunds";
import { useKFlow } from "@/hooks/use-kflow";
import { getRefundOptions, REASONS, STAGES, type RefundOptions, type RefundReason } from "@/lib/refunds-api";
import { Button, Chip, SearchInput, Track } from "@/components/ui/primitives";
import { inr } from "@/lib/utils";

const label = (value: string) => value.replaceAll("_", " ").toLowerCase().replace(/^./, c => c.toUpperCase());

function NewRefund({ done, cancel }: { done: (id: string) => void; cancel: () => void }) {
  const { create } = useRefunds();
  const key = useRef(crypto.randomUUID());
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const [phone, setPhone] = useState("");
  const [purchasePhone, setPurchasePhone] = useState("");
  const [options, setOptions] = useState<RefundOptions | null>(null);
  const [lookupLoading, setLookupLoading] = useState(false);
  const [lookupError, setLookupError] = useState("");
  const [selectedChoice, setSelectedChoice] = useState("");
  const lookupPhone = purchasePhone.trim() || phone.trim();
  useEffect(() => {
    setOptions(null); setSelectedChoice(""); setLookupError("");
    if (lookupPhone.replace(/\D/g, "").length < 8) { setLookupLoading(false); return; }
    let cancelled = false;
    setLookupLoading(true);
    const timer = setTimeout(() => {
      void getRefundOptions(lookupPhone).then(result => { if (!cancelled) setOptions(result); })
        .catch(err => { if (!cancelled) setLookupError(err instanceof Error ? err.message : "Could not find contact"); })
        .finally(() => { if (!cancelled) setLookupLoading(false); });
    }, 300);
    return () => { cancelled = true; clearTimeout(timer); };
  }, [lookupPhone]);
  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault(); setBusy(true); setError("");
    const form = new FormData(event.currentTarget);
    const get = (name: string) => String(form.get(name) || "").trim();
    try {
      const selectedOrder = options?.orders.find(order => `order:${order.id}` === selectedChoice);
      const selectedCourse = options?.courses.find(course => `course:${course.id}` === selectedChoice);
      const row = await create({ phone: get("phone"), refundPhone: get("refundPhone") || undefined,
        courseId: selectedOrder?.courseId || selectedCourse?.id,
        courseTitle: selectedOrder?.courseTitle || selectedCourse?.title || get("courseTitle") || undefined,
        orderId: selectedOrder?.id,
        reasonCode: get("reasonCode") as RefundReason, reason: get("reason"), proof: get("proof"),
        idempotencyKey: key.current });
      done(row.id);
    } catch (err) { setError(err instanceof Error ? err.message : "Unable to record request"); }
    finally { setBusy(false); }
  }
  return <div className="fixed inset-0 z-50 flex items-center justify-center bg-scrim p-5" onClick={e => { if (e.target === e.currentTarget) cancel(); }}>
    <form onSubmit={submit} role="dialog" aria-modal="true" aria-labelledby="new-refund-title" className="max-h-[92vh] w-full max-w-[600px] overflow-auto rounded-xl bg-card p-5 shadow-modal">
    <h2 id="new-refund-title" className="font-semibold">Record a refund request</h2>
    <p className="text-xs text-mute">A matching contact or order is evidence for review; it does not verify the claimant.</p>
    <div className="grid gap-3 md:grid-cols-2">
      <label className="grid gap-1 text-xs">Requester phone<input name="phone" value={phone} onChange={e => setPhone(e.target.value)} required maxLength={40} className="rounded border border-line bg-page p-2 text-sm" /></label>
      <label className="grid gap-1 text-xs">Purchase phone, if different<input name="refundPhone" value={purchasePhone} onChange={e => setPurchasePhone(e.target.value)} maxLength={40} className="rounded border border-line bg-page p-2 text-sm" /></label>
    </div>
    {lookupPhone && <div className="rounded-md bg-col px-3 py-2 text-xs" aria-live="polite">
      {lookupLoading ? <span className="text-mute">Looking up contact and paid orders…</span> : lookupError ? <span className="text-danger">{lookupError}</span> : options?.contactName ? <><b>{options.contactName}</b> · <ContactDetail value={options.phone} kind="phone" /><span className="ml-1 text-mute">Saved contact found; confirm identity during review.</span></> : options ? <span className="text-mute">No saved contact found for this number.</span> : null}
    </div>}
    {(options?.orders.length || options?.courses.length) ? <label className="mt-3 grid gap-1 text-xs">Paid order or saved course<select value={selectedChoice} onChange={e => setSelectedChoice(e.target.value)} className="rounded border border-line bg-page p-2 text-sm"><option value="">Choose a matched order or course</option>{options.orders.length > 0 && <optgroup label="Paid orders">{options.orders.map(order => <option key={order.id} value={`order:${order.id}`}>{order.courseTitle} · {order.id} · {inr(order.amount)}{order.progress === null ? "" : ` · ${order.progress}% complete`}</option>)}</optgroup>}{options.courses.filter(course => !options.orders.some(order => order.courseId === course.id)).length > 0 && <optgroup label="Courses on this contact">{options.courses.filter(course => !options.orders.some(order => order.courseId === course.id)).map(course => <option key={course.id} value={`course:${course.id}`}>{course.title}{course.progress === null ? "" : ` · ${course.progress}% complete`}</option>)}</optgroup>}</select></label> : null}
    {options && options.orders.length === 0 && <p className="text-xs text-mute">No paid order matched this number. You can still log the claim with a course name for manual verification.</p>}
    {!selectedChoice && <label className="grid gap-1 text-xs">Course name, if no saved course is listed<input name="courseTitle" maxLength={200} className="rounded border border-line bg-page p-2 text-sm" /></label>}
    <label className="grid gap-1 text-xs">Reason category<select name="reasonCode" className="rounded border border-line bg-page p-2 text-sm">{REASONS.map(code => <option key={code} value={code}>{label(code)}</option>)}</select></label>
    <label className="grid gap-1 text-xs">Learner’s reason<textarea name="reason" required minLength={3} maxLength={2000} className="rounded border border-line bg-page p-2 text-sm" /></label>
    <label className="grid gap-1 text-xs">Proof or transaction details<textarea name="proof" maxLength={2000} className="rounded border border-line bg-page p-2 text-sm" /></label>
    {error && <p role="alert" className="text-sm text-danger">{error}</p>}
    <div className="flex gap-2"><Button type="submit" disabled={busy}>{busy ? "Saving…" : "Record request"}</Button><Button type="button" onClick={cancel}>Cancel</Button></div>
    </form>
  </div>;
}

export function RefundsView() {
  const { refunds, loading, error, refresh } = useRefunds();
  const { user } = useAuth();
  const { openModal } = useKFlow();
  const [tab, setTab] = useState<"board" | "insights">("board");
  const [query, setQuery] = useState("");
  const [filter, setFilter] = useState("all");
  const [creating, setCreating] = useState(false);
  const open = refunds.filter(r => !["COMPLETED", "DECLINED"].includes(r.status));
  const visible = refunds.filter(r => {
    if (filter === "mine" && r.owner?.id !== user?.id) return false;
    if (filter === "free" && (r.owner || ["COMPLETED", "DECLINED"].includes(r.status))) return false;
    if (filter === "other" && (!r.owner || r.owner.id === user?.id)) return false;
    if (filter === "declined" && r.status !== "DECLINED") return false;
    return [r.id, r.phone, r.courseTitle, r.reason, r.orderId || "", r.submittedOrder || ""].some(v => v.toLowerCase().includes(query.toLowerCase().trim()));
  });
  const inStage = (r: (typeof refunds)[number], stage: string) => stage === "COMPLETED"
    ? r.status === "COMPLETED" || r.status === "DECLINED"
    : r.status === stage;
  return <div className="px-8 py-6">
    <div className="text-xs text-mute">Inbox / Refunds</div><h1 className="my-1 text-2xl font-semibold">Refunds</h1>
    <p className="text-sm text-mute">{open.length} open · {inr(open.reduce((n, r) => n + (r.amount || 0), 0))} matched value · {open.filter(r => r.amount === null).length} amounts unverified</p>
    <div className="my-5 flex flex-wrap gap-2"><Chip active={tab === "board"} onClick={() => setTab("board")}>Board</Chip><Chip active={tab === "insights"} onClick={() => setTab("insights")}>Insights</Chip><span className="flex-1" /><Button onClick={() => void refresh()}>Refresh</Button><Button onClick={() => setCreating(true)}>New request</Button></div>
    {creating && <NewRefund cancel={() => setCreating(false)} done={id => { setCreating(false); openModal("refund", id); }} />}
    {error && <p role="alert" className="mb-4 text-danger">{error}. Displayed records may be old.</p>}
    {loading ? <p>Loading refunds…</p> : tab === "insights" ? <section className="max-w-2xl rounded-xl border border-line bg-card p-5"><h2 className="mb-2 font-semibold">Current stage totals</h2><p className="mb-5 text-xs text-mute">Four workflow stages; declined claims are included in completed.</p>{STAGES.map(stage => { const count = refunds.filter(r => inStage(r, stage)).length; return <div key={stage} className="my-4 grid grid-cols-[115px_1fr_35px] items-center gap-4 text-sm"><span>{label(stage)}</span><Track value={refunds.length ? count / refunds.length * 100 : 0} tone="brand" /><span>{count}</span></div>; })}</section> : <>
      <div className="mb-5 flex flex-wrap gap-2"><SearchInput value={query} onChange={e => setQuery(e.target.value)} placeholder="Search phone, order, course or claim" />{[["all", "All"], ["free", "Unclaimed"], ["mine", "Mine"], ["other", "Owned by others"], ["declined", `Declined · ${refunds.filter(r => r.status === "DECLINED").length}`]].map(([key, text]) => <Chip key={key} active={filter === key} onClick={() => setFilter(key)}>{text}</Chip>)}</div>
      <div className="grid items-start gap-3 md:grid-cols-2 xl:grid-cols-4">{STAGES.map(stage => { const rows = visible.filter(r => inStage(r, stage)); return <section key={stage} className="min-h-52 rounded-xl bg-col p-3"><h2 className="mb-3 text-sm font-semibold">{label(stage)} <span className="text-mute">{rows.length}</span></h2><div className="grid gap-3">{rows.map(row => <button key={row.id} onClick={() => openModal("refund", row.id)} className="rounded-lg bg-card p-3 text-left shadow-card hover:shadow-card-hover"><div className="flex justify-between gap-2"><div className="text-sm font-semibold">{row.courseTitle}</div>{row.status === "DECLINED" && <span className="text-[10px] font-semibold text-danger">DECLINED</span>}</div><div className="mt-1 text-xs text-mute">{row.contactName ? `${row.contactName} · ` : ""}<ContactDetail value={row.phone} kind="phone" /></div><p className="my-2 line-clamp-2 text-xs">{row.reason}</p><div className="flex justify-between text-xs"><span>{row.assessment.score}% checks</span><b>{row.amount === null ? "Amount unknown" : inr(row.amount)}</b></div><div className="mt-2 text-xs text-warn">{row.contactMatch === "matched" ? "Kipps contact found · verify ownership" : `Contact: ${row.contactMatch.replaceAll("_", " ")}`}</div><div className="mt-2 border-t border-line pt-2 text-xs text-mute">{row.owner ? `${row.owner.name} reviewing` : "Unclaimed"}</div><div className="mt-1 break-all font-mono text-[10px] text-mute">{row.id}</div></button>)}</div>{!rows.length && <p className="py-6 text-center text-xs text-mute">No claims</p>}</section>; })}</div>
    </>}
  </div>;
}
