"use client";

import { useEffect, useRef, useState } from "react";
import { useKFlow } from "@/hooks/use-kflow";
import { CHAT_COLS, TAGC } from "@/lib/mock-data";
import type { Tone } from "@/components/ui/primitives";
import { Button, Lozenge, Pill, buttonClass } from "@/components/ui/primitives";
import { Bang, Check, Icon } from "@/components/ui/icons";
import { ago, first, ini, inr, mAgo } from "@/lib/utils";
import { Banner, ModalFooter, ModalHead, SentDot, SignatureList } from "./modal-parts";

export function ChatModal({ id }: { id: string }) {
  const {
    me, chatById, tk, dById, slaOf, rankFor, grab, escalate, releaseChat, resolveChat,
    reopenChat, assignTo, startCall, replyToChat, confirm, setConfirm, goAndOpen, data,
  } = useKFlow();

  const [reply, setReply] = useState("");
  const feedRef = useRef<HTMLDivElement | null>(null);

  const c = chatById(id);
  const trLen = c?.tr.length ?? 0;
  useEffect(() => {
    const el = feedRef.current;
    if (el) el.scrollTop = el.scrollHeight;
  }, [trLen]);

  if (!c) return null;

  const st = c.status;
  const mine = st === "ACTIVE" && c.owner === me;
  const label = CHAT_COLS.find((x) => x.id === st)?.t ?? st;
  const kl = `${data.settings.kipps.replace(/\/+$/, "")}/chat/${c.id}`;

  let banner;
  if (st === "AI") {
    banner = (
      <Banner tone="free" icon={<Icon name="bot" size={12} />}>
        <b className="font-semibold">AI is handling this chat.</b> Take over any time, or escalate to the best match.
      </Banner>
    );
  } else if (st === "ESCALATED") {
    banner = (
      <Banner tone="other" icon={<Icon name="mail" size={12} />}>
        {c.notified ? (
          <>
            <b className="font-semibold">{c.notified.to}</b> was emailed {ago(c.notified.at)} ago. SLA {slaOf(c)} min. Anyone can grab it.
          </>
        ) : (
          <>
            <b className="font-semibold">Nobody available.</b> Pick someone below. Anyone can grab it.
          </>
        )}
      </Banner>
    );
  } else if (st === "RESOLVED") {
    banner = (
      <Banner tone="done" icon={<Check size={12} />}>
        <b className="font-semibold">Resolved</b> by {c.resolvedBy || "team"}
      </Banner>
    );
  } else if (mine) {
    banner = (
      <Banner tone="mine" icon={<Icon name="lock" size={12} />}>
        <b className="font-semibold">You're handling this.</b> Others see it as locked.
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
            <Button size="sm" className="ml-0 bg-danger text-page shadow-none hover:bg-danger-strong" onClick={() => grab(c.id)}>Confirm</Button>
          </>
        }
      >
        <b className="font-semibold">Take over from {c.owner}?</b> They'll lose the chat.
      </Banner>
    );
  } else {
    banner = (
      <Banner
        tone="other"
        icon={<Icon name="lock" size={12} />}
        action={<Button size="sm" onClick={() => grab(c.id)}>Take over</Button>}
      >
        <b className="font-semibold">{c.owner}</b> has been on this for {mAgo(c.lock?.at ?? c.ts)} min. Read-only for you.
      </Banner>
    );
  }

  const canRoute = st === "AI" || st === "ESCALATED" || mine;
  const cands = canRoute ? rankFor(c, mine ? [me] : c.tried || []).slice(0, 4) : [];
  const best = cands.find((x) => !x.ex)?.m;

  const links = c.links
    .map((l) => {
      if (l.k === "refund") {
        const t = tk(l.id);
        if (!t) return null;
        return (
          <button key={l.id} onClick={() => goAndOpen("/refunds", "refund", t.id)} className="mb-1.5 flex w-full items-center gap-2.5 rounded-lg border border-line px-3 py-2 text-left text-[13px] hover:bg-col">
            <Lozenge tone="danger">Refund</Lozenge>
            {t.id} · {inr(t.amt)}
            <span className="ml-auto">
              <Pill tone={t.st === "COMPLETED" ? "success" : t.st === "MANUAL_REVIEW" ? "warn" : "neutral"}>
                {t.st.replace("_", " ")}
              </Pill>
            </span>
          </button>
        );
      }
      const d = dById(l.id);
      if (!d) return null;
      return (
        <button key={l.id} onClick={() => goAndOpen("/demand", "demand", d.id)} className="mb-1.5 flex w-full items-center gap-2.5 rounded-lg border border-line px-3 py-2 text-left text-[13px] hover:bg-col">
          <Lozenge tone="success">Demand</Lozenge>
          {d.topic}
          <span className="ml-auto">
            <Pill tone={d.status === "live" ? "success" : d.status === "building" ? "accent" : d.status === "considering" ? "warn" : "brand"}>
              {d.status}
            </Pill>
          </span>
        </button>
      );
    })
    .filter(Boolean);

  return (
    <>
      <ModalHead id={c.id} status={st} label={label} />
      {banner}
      <div className="flex min-h-0 flex-1 flex-col overflow-auto md:grid md:grid-cols-[minmax(0,0.94fr)_minmax(0,1.06fr)] md:overflow-hidden">
        {/* left — ticket details */}
        <div className="px-[22px] py-5 md:min-h-0 md:overflow-auto md:border-r md:border-line">
          <div className="flex items-start justify-between gap-4">
            <h2 className="text-lg leading-snug font-semibold tracking-[-0.01em]">{c.title}</h2>
            {c.priority !== "Normal" ? <Pill tone={c.priority === "Urgent" ? "danger" : "warn"}>{c.priority}</Pill> : null}
          </div>

          <dl className="mt-4 mb-[18px] grid grid-cols-2 gap-x-5 gap-y-3 rounded-lg bg-col px-4 py-3.5">
            <div><dt className="text-[11px] font-medium text-mute">Customer</dt><dd className="text-[13px] font-medium">{c.name}<small className="block font-mono text-[11.5px] font-normal text-mute">{c.phone}</small></dd></div>
            <div><dt className="text-[11px] font-medium text-mute">Course</dt><dd className="text-[13px] font-medium">{c.course}<small className="block font-mono text-[11.5px] font-normal text-mute">{c.order}</small></dd></div>
            <div><dt className="text-[11px] font-medium text-mute">Mood</dt><dd><SentDot sent={c.sent} /></dd></div>
            <div><dt className="text-[11px] font-medium text-mute">Intent</dt><dd className="text-[13px] font-medium">{c.intent}<small className="block font-mono text-[11.5px] font-normal text-mute">{c.lang}</small></dd></div>
          </dl>

          <div className="mb-2 flex justify-between text-[11px] font-semibold tracking-[0.07em] text-mute uppercase">
            <span>Extracted details</span>
          </div>
          <SignatureList items={c.sig} />

          {links.length ? (
            <>
              <div className="mt-4 mb-2 flex justify-between text-[11px] font-semibold tracking-[0.07em] text-mute uppercase"><span>Linked requests</span></div>
              {links}
              <div className="h-2.5" />
            </>
          ) : null}

          {canRoute ? (
            <>
              <div className="mt-1.5 mb-2 flex justify-between text-[11px] font-semibold tracking-[0.07em] text-mute uppercase">
                <span>{mine ? "Reassign to" : "Best people for this chat"}</span>
                <span className="tracking-normal normal-case">skills + capacity + rating</span>
              </div>
              {cands.map((x) => (
                <div key={x.m.id} className={`mb-1.5 flex items-center gap-2.5 rounded-lg border px-2.5 py-2 text-[13px] ${x.ex ? "border-line bg-col opacity-55" : x.m.id === best?.id ? "border-match-line bg-match" : "border-line"}`}>
                  <span className="grid h-7 w-7 flex-none place-items-center rounded-full text-[11px] font-semibold text-white" style={{ background: x.m.hue }}>{ini(x.m.name)}</span>
                  <span className="min-w-0 flex-1">
                    <b className="font-semibold">{x.m.name}</b>
                    {x.m.id === best?.id ? <Pill tone="success" className="ml-1">Best match</Pill> : null}
                    <small className="block text-[11.5px] text-mute">
                      {x.ex ? x.ex : `${x.hit.length ? x.hit.join(", ") : "No skill match"} · ${x.l}/${x.m.cap} chats`}
                    </small>
                  </span>
                  <span className="font-mono text-xs text-ink-2">{x.ex ? "–" : x.score}</span>
                  {x.ex ? null : (
                    <Button size="sm" onClick={() => assignTo(c.id, x.m.id)}>
                      {c.notified?.to === x.m.name ? "Re-email" : "Email"}
                    </Button>
                  )}
                </div>
              ))}
            </>
          ) : null}
        </div>

        {/* right — AI summary + conversation */}
        <div className="flex flex-col border-t border-line bg-col md:min-h-0 md:overflow-hidden md:border-t-0">
          <div className="flex-none px-[22px] pt-5 pb-3.5">
            <div className="rounded-xl border border-line bg-card px-4 py-3.5 shadow-[0_1px_2px_rgba(9,30,66,.04)]">
              <div className="mb-1.5 flex items-center justify-between text-[11px] font-semibold tracking-[0.07em] text-mute uppercase">
                <span className="inline-flex items-center gap-1.5"><Icon name="bot" size={11} /> AI summary</span>
                <span className="font-mono tracking-normal normal-case">{c.conf}% confidence</span>
              </div>
              <p className="text-[13px] leading-relaxed text-ink-2">{c.summary}</p>
              {c.tags.length ? (
                <div className="mt-2.5 flex flex-wrap gap-1.5">
                  {c.tags.map((t) => (
                    <Lozenge key={t} tone={(TAGC[t] ?? "neutral") as Tone}>{t}</Lozenge>
                  ))}
                </div>
              ) : null}
            </div>
          </div>

          <div className="flex flex-none items-center justify-between gap-2 border-t border-line px-[22px] py-2.5 text-[11px] font-semibold tracking-[0.07em] text-mute uppercase">
            <span>Conversation · synced from Kipps.ai</span>
            <span className="font-mono tracking-normal normal-case">{c.tr.length} messages</span>
          </div>

          <div ref={feedRef} className="grid content-start gap-2 px-[22px] pt-4 pb-5 md:min-h-0 md:flex-1 md:overflow-auto">
            {c.tr.map((m, i) => (
              <div key={i} className={`max-w-[88%] rounded-[10px] px-2.5 py-2 text-[12.5px] leading-relaxed ${m[0] === "cu" ? "justify-self-start bg-card shadow-[0_1px_2px_rgba(9,30,66,.05)]" : m[0] === "ai" ? "justify-self-end bg-brand-bg text-brand-dark" : "justify-self-end bg-success-bg text-success"}`}>
                <small className="mb-0.5 block text-[10px] font-semibold tracking-[0.05em] uppercase opacity-70">
                  {m[0] === "cu" ? first(c.name) : m[0] === "ai" ? "AI" : "Team"}
                </small>
                {m[1]}
              </div>
            ))}
          </div>

          {st !== "RESOLVED" ? (
            <div className="flex flex-none items-center gap-2 border-t border-line bg-card px-[22px] py-3">
              <input
                value={reply}
                onChange={(e) => setReply(e.target.value)}
                onKeyDown={(e) => {
                  if (e.key === "Enter" && reply.trim()) {
                    replyToChat(c.id, reply);
                    setReply("");
                  }
                }}
                placeholder="Reply on WhatsApp via Kipps.ai…"
                className="h-9 min-w-0 flex-1 rounded-md border border-line-2 px-3 text-[13px] outline-none focus:border-brand focus:ring-2 focus:ring-brand-bg"
              />
              <Button
                variant="pri"
                size="sm"
                disabled={!reply.trim()}
                onClick={() => {
                  replyToChat(c.id, reply);
                  setReply("");
                }}
              >
                Send
              </Button>
            </div>
          ) : null}
        </div>
      </div>

      <ModalFooter>
        <a className={buttonClass()} href={kl} target="_blank" rel="noopener noreferrer">Open in Kipps.ai inbox ↗</a>
        <span className="mr-auto" />
        {st !== "RESOLVED" && data.settings.voice.enabled ? (
          <Button onClick={() => startCall(c.id)}>
            <Icon name="call" size={12} />
            Call via Kipps Voice
          </Button>
        ) : null}
        {st === "AI" ? (
          <>
            <Button onClick={() => escalate(c.id)}>Escalate to best match</Button>
            <Button variant="pri" onClick={() => grab(c.id)}>Take over</Button>
          </>
        ) : st === "ESCALATED" ? (
          <Button variant="pri" onClick={() => grab(c.id)}>Grab this chat</Button>
        ) : mine ? (
          <>
            <Button variant="ghost" onClick={() => releaseChat(c.id)}>Release</Button>
            <Button variant="grn" onClick={() => resolveChat(c.id)}>Mark resolved</Button>
          </>
        ) : st === "ACTIVE" ? (
          <span className="mr-0 text-xs text-mute">Locked by {c.owner}</span>
        ) : (
          <Button onClick={() => reopenChat(c.id)}>Reopen</Button>
        )}
      </ModalFooter>
    </>
  );
}
