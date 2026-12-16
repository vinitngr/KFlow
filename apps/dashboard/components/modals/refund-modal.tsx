"use client";

import { useKFlow } from "@/hooks/use-kflow";
import { useConfirm } from "@/hooks/use-confirm";
import { RCOLS, RLOZ } from "@/lib/mock-data";
import type { Refund } from "@/lib/types";
import type { Tone } from "@/components/ui/primitives";
import { Button, Lozenge } from "@/components/ui/primitives";
import { Icon } from "@/components/ui/icons";
import { first, inr, mAgo } from "@/lib/utils";
import { Banner, ModalBody, ModalFooter, ModalHead, SignatureList } from "./modal-parts";

export function RefundModal({ id }: { id: string }) {
  const {
    tk, chatById, rLock, rclaim, rrelease, rtick, rmove, rreopen, rreject,
    confirm, setConfirm, goAndOpen, data,
  } = useKFlow();
  const { confirm: confirmAction, dialog } = useConfirm();

  const t = tk(id);
  if (!t) return null;

  async function handleReject() {
    if (!t) return;
    const ok = await confirmAction({
      title: `Decline refund ${t.id}?`,
      message: `${first(t.name)}'s claim of ${inr(t.amt)} is closed and they are notified that it was not approved. This can't be undone.`,
      confirmLabel: "Decline refund",
      danger: true,
    });
    if (!ok) return;
    rreject(t.id);
  }

  async function handleReopen() {
    if (!t) return;
    const ok = await confirmAction({
      title: `Reopen ${t.id}?`,
      message: "The settled refund goes back to manual review and locks to you.",
      confirmLabel: "Reopen refund",
    });
    if (!ok) return;
    rreopen(t.id);
  }

  async function handleMove(
    to: Refund["st"],
    options: { title: string; message: string; confirmLabel: string; danger?: boolean },
  ) {
    if (!t) return;
    const ok = await confirmAction(options);
    if (!ok) return;
    rmove(t.id, to);
  }

  const ls = rLock(t);
  const mine = ls === "mine";
  const stage = RCOLS.find((c) => c.id === t.st)?.t ?? t.st;
  const high = t.conf >= data.settings.auto;
  const done = t.chk.filter((c) => c.done).length;

  let banner;
  if (ls === "free") {
    banner = (
      <Banner tone="free" icon={<Icon name="lock" size={12} />} action={<Button size="sm" onClick={() => rclaim(t.id)}>Start review</Button>}>
        <b className="font-semibold">Unclaimed.</b> Start a review to lock it so nobody else acts on it.
      </Banner>
    );
  } else if (mine) {
    banner = (
      <Banner tone="mine" icon={<Icon name="lock" size={12} />} action={<Button size="sm" onClick={() => rrelease(t.id)}>Release</Button>}>
        <b className="font-semibold">You’re reviewing this.</b> Others see it as locked.
      </Banner>
    );
  } else if (confirm) {
    banner = (
      <Banner
        tone="confirm"
        icon={<Icon name="lock" size={12} />}
        action={
          <>
            <Button size="sm" onClick={() => setConfirm(false)}>Cancel</Button>
            <Button size="sm" className="ml-0 bg-danger text-page shadow-none hover:bg-danger-strong" onClick={() => rclaim(t.id)}>Confirm</Button>
          </>
        }
      >
        <b className="font-semibold">Take over from {t.lock?.by}?</b> They’ll lose their lock.
      </Banner>
    );
  } else {
    banner = (
      <Banner tone="other" icon={<Icon name="lock" size={12} />} action={<Button size="sm" onClick={() => rclaim(t.id)}>Take over</Button>}>
        <b className="font-semibold">{t.lock?.by}</b> has been reviewing this for {mAgo(t.lock?.at ?? t.ts)} min. Read-only for you.
      </Banner>
    );
  }

  const text =
    t.st === "AI_TRIAGE" || t.st === "MANUAL_REVIEW"
      ? `Hi ${first(t.name)}, your refund of ${inr(t.amt)} for ${t.order} is verified and processing. Expect an update in 2–4 hours.`
      : t.st === "IN_PROCESS"
        ? `Hi ${first(t.name)}, your refund of ${inr(t.amt)} for ${t.order} is complete and settled to ${t.pay}.`
        : "";

  const next = t.st === "IN_PROCESS" ? (["COMPLETED", "Mark as settled", "grn"] as const) : (["IN_PROCESS", "Verify and start processing", "pri"] as const);

  return (
    <>
      <ModalHead id={t.id} status={t.st} label={stage} />
      {banner}
      <ModalBody>
        <div className="flex items-start justify-between gap-4">
          <h2 className="text-lg leading-snug font-semibold tracking-[-0.01em]">{t.title}</h2>
          <span className="text-2xl font-bold tracking-[-0.02em] whitespace-nowrap">{inr(t.amt)}</span>
        </div>

        <dl className="my-[18px] grid grid-cols-2 gap-x-5 gap-y-3 rounded-lg bg-col px-4 py-3.5">
          <div><dt className="text-[11px] font-medium text-mute">Customer</dt><dd className="text-[13px] font-medium">{t.name}<small className="block font-mono text-[11.5px] font-normal text-mute">{t.email}</small></dd></div>
          <div><dt className="text-[11px] font-medium text-mute">Order</dt><dd className="text-[13px] font-medium">{t.order}<small className="block font-mono text-[11.5px] font-normal text-mute">{t.date}, 2026</small></dd></div>
          <div><dt className="text-[11px] font-medium text-mute">Paid with</dt><dd className="text-[13px] font-medium">{t.pay}</dd></div>
          <div><dt className="text-[11px] font-medium text-mute">Reason</dt><dd><Lozenge tone={(RLOZ[t.cat] ?? "neutral") as Tone}>{t.cat}</Lozenge></dd></div>
          <div><dt className="text-[11px] font-medium text-mute">Course progress</dt><dd className="text-[13px] font-medium">{t.prog}%<small className="block font-mono text-[11.5px] font-normal text-mute">{t.prog < 20 ? "Under the 20% limit" : "Over the 20% limit"}</small></dd></div>
        </dl>

        {t.chat && chatById(t.chat) ? (
          <>
            <div className="mb-2 flex justify-between text-[11px] font-semibold tracking-[0.07em] text-mute uppercase"><span>Source chat</span></div>
            <button onClick={() => goAndOpen("/chats", "chat", t.chat!)} className="mb-3 flex w-full items-center gap-2.5 rounded-lg border border-line px-3 py-2 text-left text-[13px] hover:bg-col">
              <Lozenge tone="brand">Chat</Lozenge>
              {t.chat} · {chatById(t.chat)?.title}
            </button>
            <div className="h-3" />
          </>
        ) : null}

        <div className="mb-2 flex justify-between text-[11px] font-semibold tracking-[0.07em] text-mute uppercase">
          <span>Automated check</span>
          <span className="font-mono tracking-normal">{t.conf}%</span>
        </div>
        <div className="mb-1.5 h-[5px] overflow-hidden rounded bg-line">
          <div className={`h-full rounded ${high ? "bg-success" : "bg-warn"}`} style={{ width: `${t.conf}%` }} />
        </div>
        <p className="mb-5 text-xs text-mute">{high ? `Above the ${data.settings.auto}% line` : `Below the ${data.settings.auto}% line, needs a person`}</p>

        <SignatureList items={t.sig} />

        <div className="mt-[18px] mb-2 flex justify-between text-[11px] font-semibold tracking-[0.07em] text-mute uppercase">
          <span>Reviewer checklist</span>
          <span className="font-mono tracking-normal">{done}/{t.chk.length}</span>
        </div>
        <div className="mb-[18px] grid">
          {t.chk.map((c, i) => (
            <label key={i} className={`flex cursor-pointer items-center gap-2.5 rounded-md px-1.5 py-2 text-[13px] hover:bg-col ${mine ? "" : "cursor-not-allowed opacity-55"}`}>
              <input type="checkbox" checked={c.done} disabled={!mine} onChange={() => rtick(t.id, i)} className="h-[15px] w-[15px] accent-brand" />
              <span className={c.done ? "text-mute line-through" : ""}>{c.t}</span>
            </label>
          ))}
        </div>

        {text ? (
          <div className="mb-[18px] rounded-lg border border-dashed border-line-2 px-3 py-2.5 text-xs text-mute">
            <b className="font-semibold text-ink-2">Next message to {first(t.name)}</b> · WhatsApp + email
            <br />
            {text}
          </div>
        ) : null}
      </ModalBody>

      <ModalFooter>
        {t.st === "COMPLETED" ? (
          <>
            <span className="mr-auto font-medium text-success">Settled, customer notified</span>
            <Button disabled={ls === "other"} onClick={() => void handleReopen()}>Reopen</Button>
          </>
        ) : (
          <>
            <Button variant="ghost" disabled={!mine} onClick={() => void handleReject()}>Decline</Button>
            {mine ? (
              <span className="mr-auto" />
            ) : (
              <span className="mr-auto text-xs text-mute">{ls === "free" ? "Start a review to take action" : `Locked by ${t.lock?.by}`}</span>
            )}
            {t.st !== "MANUAL_REVIEW" ? (
              <Button
                disabled={!mine}
                onClick={() =>
                  void handleMove("MANUAL_REVIEW", {
                    title: `Send ${t.id} back to review?`,
                    message: "The refund leaves its current stage and goes back to manual review.",
                    confirmLabel: "Send to review",
                  })
                }
              >
                {t.st === "IN_PROCESS" ? "Back to review" : "Send to review"}
              </Button>
            ) : null}
            <Button
              variant={next[2]}
              disabled={!mine}
              onClick={() =>
                void handleMove(next[0], {
                  title: next[0] === "COMPLETED" ? `Mark ${t.id} as settled?` : `Start processing ${t.id}?`,
                  message:
                    next[0] === "COMPLETED"
                      ? `The refund of ${inr(t.amt)} is marked complete and ${first(t.name)} is notified.`
                      : `The checklist is completed, the refund of ${inr(t.amt)} starts processing, and ${first(t.name)} is notified.`,
                  confirmLabel: next[0] === "COMPLETED" ? "Mark as settled" : "Verify and process",
                  danger: next[0] === "COMPLETED",
                })
              }
            >
              {next[1]}
            </Button>
          </>
        )}
      </ModalFooter>
      {dialog}
    </>
  );
}
