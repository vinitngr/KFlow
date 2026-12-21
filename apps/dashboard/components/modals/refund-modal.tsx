"use client";
import { ContactDetail } from "@/components/ui/contact-detail";
import { useEffect, useState } from "react";
import { useAuth } from "@/hooks/use-auth";
import { useRefunds } from "@/hooks/use-refunds";
import { useKFlow } from "@/hooks/use-kflow";
import { type RefundCommand } from "@/lib/refunds-api";
import { Button, buttonClass } from "@/components/ui/primitives";
import { Icon } from "@/components/ui/icons";
import { inr } from "@/lib/utils";
import { ModalBody, ModalFooter, ModalHead } from "./modal-parts";

export function RefundModal({ id }: { id: string }) {
  const { refunds, act } = useRefunds();
  const { user } = useAuth();
  const { closeModal } = useKFlow();
  const [note, setNote] = useState("");
  const [orderId, setOrderId] = useState("");
  const [identityVerified, setIdentityVerified] = useState<boolean | null>(null);
  const [proofVerified, setProofVerified] = useState<boolean | null>(null);
  const [amount, setAmount] = useState("");
  const [settlementReference, setSettlementReference] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [kippsInboxTemplate, setKippsInboxTemplate] = useState("");
  const [inboxError, setInboxError] = useState("");
  const row = refunds.find(r => r.id === id);
  const conversationPhone = row?.conversationPhone;
  useEffect(() => {
    let cancelled = false;
    void fetch("/api/admin/settings", { cache: "no-store" })
      .then(async response => {
        if (!response.ok) throw new Error("Could not load the Kipps inbox link.");
        const body = (await response.json()) as { server?: { kippsInboxUrl?: string } };
        if (!body.server?.kippsInboxUrl) throw new Error("Kipps inbox URL is not configured.");
        new URL(body.server.kippsInboxUrl);
        if (!cancelled) setKippsInboxTemplate(body.server.kippsInboxUrl);
      })
      .catch(err => {
        if (!cancelled) setInboxError(err instanceof Error ? err.message : "Could not load the Kipps inbox link.");
      });
    return () => { cancelled = true; };
  }, []);
  let kippsInboxUrl = "";
  if (kippsInboxTemplate && conversationPhone) {
    const url = new URL(kippsInboxTemplate);
    url.searchParams.set("phone", conversationPhone);
      kippsInboxUrl = url.toString();
  }
  if (!row) return null;
  const mine = row.owner?.id === user?.id;
  const admin = user?.role === "Owner" || user?.role === "Admin";
  async function run(action: RefundCommand["action"]) {
    if (!row) return;
    setError(""); setBusy(true);
    try {
      await act(row.id, { action, version: row.version, idempotencyKey: crypto.randomUUID(),
        note: note.trim(), orderId: orderId.trim() || undefined,
        identityVerified: identityVerified ?? row.identityVerified,
        proofVerified: proofVerified ?? row.proofVerified,
        amount: amount.trim() ? Number(amount) : undefined,
        settlementReference: settlementReference.trim() || undefined });
      setNote(""); setOrderId(""); setSettlementReference("");
    } catch (err) { setError(err instanceof Error ? err.message : "Refund action failed"); }
    finally { setBusy(false); }
  }
  return <>
    <ModalHead id={row.id} status={row.status} label={row.status.replaceAll("_", " ")} />
    <ModalBody>
      <div className="flex justify-between gap-3"><h2 className="text-lg font-semibold">{row.courseTitle}</h2><b>{row.amount === null ? "Amount unknown" : inr(row.amount)}</b></div>
      <p className="mt-2 text-sm">{row.reason}</p><p className="text-xs text-mute">{row.reasonCode.replaceAll("_", " ")}</p>
      {kippsInboxUrl ? (
        <a
          href={kippsInboxUrl}
          target="_blank"
          rel="noreferrer"
          className={`${buttonClass("default", "sm")} mt-3`}
          aria-label="Open this learner's chat in the Kipps inbox"
        >
          <Icon name="chat" size={14} />
          Open chat in Kipps
        </a>
      ) : (
        <p role={inboxError ? "alert" : undefined} className={`mt-3 text-xs ${inboxError ? "text-danger" : "text-mute"}`}>
          {inboxError || "Loading Kipps inbox…"}
        </p>
      )}
      <dl className="my-4 grid grid-cols-2 gap-3 rounded-lg bg-col p-3 text-xs">
        <div><dt className="text-mute">Kipps contact</dt><dd>{row.contactName ? `${row.contactName} · ` : ""}<ContactDetail value={row.conversationPhone} kind="phone" /></dd></div>
        <div><dt className="text-mute">Purchase phone</dt><dd><ContactDetail value={row.phone} kind="phone" /></dd></div>
        <div><dt className="text-mute">Order</dt><dd className="break-all">{row.orderId || row.submittedOrder || "Not matched"}</dd></div>
        <div><dt className="text-mute">Course progress</dt><dd>{row.progress === null ? "Unknown" : `${row.progress}%`}</dd></div>
        <div><dt className="text-mute">Kipps contact</dt><dd>{row.contactMatch === "matched" ? "Found; ownership unverified" : row.contactMatch.replaceAll("_", " ")}</dd></div>
        <div><dt className="text-mute">Current owner</dt><dd>{row.owner?.name || "Unclaimed"}</dd></div>
        <div><dt className="text-mute">Reviewed by</dt><dd>{row.reviewedBy?.name || "—"}</dd></div>
        <div><dt className="text-mute">Approved by</dt><dd>{row.approvedBy?.name || "—"}</dd></div>
        <div><dt className="text-mute">Settlement recorded by</dt><dd>{row.paidBy?.name || "—"}</dd></div>
        <div><dt className="text-mute">External settlement ref</dt><dd>{row.settlementReference || "—"}</dd></div>
      </dl>
      {row.proof && <p className="mb-3 text-xs"><b>Submitted proof:</b> {row.proof}</p>}
      <div className="mb-2 text-xs font-semibold">Policy check · {row.assessment.score}% / {row.assessment.threshold}% threshold</div>
      <div className="grid gap-1">{row.assessment.checks.map(c => <div key={c.code} className={`rounded px-2 py-1 text-xs ${c.passed ? "bg-success-bg text-success" : "bg-warn-bg text-warn"}`}>{c.passed ? "✓" : "!"} {c.code}: {c.detail}</div>)}</div>
      <p className="mt-3 text-xs text-mute">Policy exceptions can be approved by an admin with a recorded reason. Claimant ownership must still be verified.</p>
      {mine && row.status !== "COMPLETED" && <div className="mt-4 grid gap-3 border-t border-line pt-4">
        {row.status !== "DECLINED" && <>
          <label className="grid gap-1 text-xs">Matched order ID, if found after intake<input value={orderId} onChange={e => setOrderId(e.target.value)} className="rounded border border-line bg-page p-2" /></label>
          <label className="flex gap-2 text-xs"><input type="checkbox" checked={identityVerified ?? row.identityVerified} onChange={e => setIdentityVerified(e.target.checked)} />I verified the claimant owns the purchase</label>
          <label className="flex gap-2 text-xs"><input type="checkbox" checked={proofVerified ?? row.proofVerified} onChange={e => setProofVerified(e.target.checked)} />I checked the payment proof</label>
          <label className="grid gap-1 text-xs">Refund amount (blank = full order amount)<input type="number" min="1" value={amount} onChange={e => setAmount(e.target.value)} className="rounded border border-line bg-page p-2" /></label>
        </>}
        {row.status === "IN_PROCESS" && <label className="grid gap-1 text-xs">External settlement reference<input value={settlementReference} onChange={e => setSettlementReference(e.target.value)} className="rounded border border-line bg-page p-2" /></label>}
        <label className="grid gap-1 text-xs">Review note / decision reason<textarea value={note} onChange={e => setNote(e.target.value)} maxLength={2000} className="rounded border border-line bg-page p-2" /></label>
      </div>}
      {row.decisionNote && <p className="mt-3 text-xs"><b>Decision:</b> {row.decisionNote}</p>}
      <p className="mt-3 text-xs text-mute">Learner notification: {row.notification.detail}</p>
      <div className="mt-5 border-t border-line pt-3"><h3 className="text-xs font-semibold">Team history</h3>{row.history.map((item, index) => <p key={index} className="mt-2 text-xs"><b>{item.actorName}</b> · {item.action} · {new Date(item.createdAt).toLocaleString()}{item.note && ` · ${item.note}`}</p>)}</div>
      {error && <p role="alert" className="mt-3 text-sm text-danger">{error}</p>}
    </ModalBody>
    <ModalFooter>
      <Button onClick={closeModal}>Close</Button>
      {!row.owner && row.status !== "COMPLETED" && <Button disabled={busy} onClick={() => void run("claim")}>Claim review</Button>}
      {mine && row.status !== "COMPLETED" && <Button disabled={busy} onClick={() => void run("release")}>Release</Button>}
      {mine && ["AI_TRIAGE", "MANUAL_REVIEW"].includes(row.status) && <Button disabled={busy || !note.trim()} onClick={() => void run("verify")}>Record verification</Button>}
      {mine && admin && ["AI_TRIAGE", "MANUAL_REVIEW"].includes(row.status) && <><Button disabled={busy || !row.identityVerified} onClick={() => void run("approve")}>Approve for processing</Button><Button disabled={busy || !note.trim()} onClick={() => void run("reject")}>Decline</Button></>}
      {mine && admin && row.status === "IN_PROCESS" && <><Button disabled={busy || !note.trim()} onClick={() => void run("review")}>Return to review</Button><Button disabled={busy || !note.trim() || !settlementReference.trim()} onClick={() => void run("settle")}>Record settlement</Button></>}
      {mine && admin && row.status === "DECLINED" && <Button disabled={busy || !note.trim()} onClick={() => void run("review")}>Reopen for review</Button>}
    </ModalFooter>
  </>;
}
