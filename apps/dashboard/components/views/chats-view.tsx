"use client";

import { useState } from "react";
import { useKFlow } from "@/hooks/use-kflow";
import { CHAT_COLS, TAGC } from "@/lib/mock-data";
import type { Chat } from "@/lib/types";
import type { Tone } from "@/components/ui/primitives";
import { Button, Chip, Lozenge, Pill, SearchInput } from "@/components/ui/primitives";
import { Check, Icon } from "@/components/ui/icons";
import { ago, first, mAgo } from "@/lib/utils";
import { SentDot } from "@/components/modals/modal-parts";

function ChatCard({ c }: { c: Chat }) {
  const { me, openModal, slaOf, fresh } = useKFlow();
  const mine = c.status === "ACTIVE" && c.owner === me;
  const other = c.status === "ACTIVE" && !mine;

  let lk: React.ReactNode;
  if (c.status === "AI") {
    lk = <div className="mt-2.5 flex items-center gap-1.5 border-t border-dashed border-line pt-2.5 text-[11.5px] font-medium text-brand-dark"><Icon name="bot" size={12} />AI replying · {c.conf}% sure</div>;
  } else if (c.status === "ESCALATED") {
    const left = c.notified ? slaOf(c) - mAgo(c.notified.at) : null;
    lk = c.notified ? (
      <div className={`mt-2.5 flex items-center gap-1.5 border-t border-dashed border-line pt-2.5 text-[11.5px] font-medium ${left !== null && left <= 0 ? "text-danger" : "text-warn"}`}>
        <Icon name="mail" size={12} />{first(c.notified.to)} emailed · {left !== null && left <= 0 ? "SLA passed" : `${left}m left`}
      </div>
    ) : (
      <div className="mt-2.5 flex items-center gap-1.5 border-t border-dashed border-line pt-2.5 text-[11.5px] font-medium text-danger"><Icon name="mail" size={12} />Nobody available</div>
    );
  } else if (mine) {
    lk = <div className="mt-2.5 flex items-center gap-1.5 border-t border-dashed border-line pt-2.5 text-[11.5px] font-medium text-success"><Icon name="lock" size={12} />You’re handling this</div>;
  } else if (other) {
    lk = <div className="mt-2.5 flex items-center gap-1.5 border-t border-dashed border-line pt-2.5 text-[11.5px] font-medium text-warn"><Icon name="lock" size={12} />{c.owner} is on it · {mAgo(c.lock?.at ?? c.ts)}m</div>;
  } else {
    lk = <div className="mt-2.5 flex items-center gap-1.5 border-t border-dashed border-line pt-2.5 text-[11.5px] font-medium text-success"><Check size={10} />Resolved by {c.resolvedBy || "team"}</div>;
  }

  return (
    <button
      onClick={() => openModal("chat", c.id)}
      className={`relative w-full rounded-lg bg-card px-3 py-3 text-left shadow-card transition hover:-translate-y-px hover:shadow-card-hover ${other ? "bg-hold" : ""} ${c.id === fresh ? "animate-[flash_1.6s_ease-out]" : ""}`}
    >
      <div className="line-clamp-2 text-[13.5px] leading-snug font-medium">{c.title}</div>
      <div className="mt-0.5 text-xs text-mute">{c.name}{c.course !== "None" ? ` · ${c.course}` : ""}</div>
      <div className="mt-1 line-clamp-2 text-xs leading-snug text-mute">{c.summary}</div>
      <div className="mt-2.5 flex flex-wrap items-center gap-1.5">
        {c.tags.slice(0, 2).map((t) => <Lozenge key={t} tone={(TAGC[t] ?? "neutral") as Tone}>{t}</Lozenge>)}
        {c.links.length ? <span className="text-[11px] text-mute" title="Linked requests">🔗 {c.links.length}</span> : null}
      </div>
      <div className="mt-[7px] flex flex-wrap items-center gap-1.5">
        <span className="font-mono text-[11px] font-medium text-mute">{c.id}</span>
        <span className="text-[11px] text-mute">· {ago(c.ts)}</span>
        <SentDot sent={c.sent} />
        {c.priority !== "Normal" ? <Pill tone={c.priority === "Urgent" ? "danger" : "warn"} className="ml-auto">{c.priority}</Pill> : null}
      </div>
      {lk}
    </button>
  );
}

export function ChatsView() {
  const { data, simChat, me } = useKFlow();
  const [query, setQuery] = useState("");
  const [filter, setFilter] = useState<"all" | "wait" | "mine" | "others">("all");

  const wait = data.chats.filter((c) => c.status === "ESCALATED").length;
  const open = data.chats.filter((c) => c.status !== "RESOLVED").length;
  const cnt = {
    all: data.chats.length,
    wait,
    mine: data.chats.filter((c) => c.status === "ACTIVE" && c.owner === me).length,
    others: data.chats.filter((c) => c.status === "ACTIVE" && c.owner !== me).length,
  };
  const q = query.trim().toLowerCase();
  const ok = (c: Chat) => {
    if (filter === "wait" && c.status !== "ESCALATED") return false;
    if (filter === "mine" && !(c.status === "ACTIVE" && c.owner === me)) return false;
    if (filter === "others" && !(c.status === "ACTIVE" && c.owner !== me)) return false;
    return !q || [c.id, c.name, c.title, c.course, c.tags.join(" ")].some((s) => s.toLowerCase().includes(q));
  };

  const filters: [typeof filter, string][] = [
    ["all", "All"], ["wait", "Awaiting owner"], ["mine", "Mine"], ["others", "With others"],
  ];

  return (
    <>
      <header className="px-8 pt-[22px]">
        <div className="text-xs text-mute">Inbox / Conversations</div>
        <h1 className="mt-0.5 mb-1 text-2xl font-semibold tracking-[-0.02em]">Conversations</h1>
        <div className="text-[13px] text-mute">
          <b className="font-semibold text-ink">{open}</b> open · <b className="font-semibold text-ink">{wait}</b> waiting for an owner ·{" "}
          <b className="font-semibold text-ink">{data.chats.filter((c) => c.status === "AI").length}</b> with AI
        </div>
        <div className="mt-[18px] flex flex-wrap items-center gap-2.5">
          <SearchInput placeholder="Search chats, people, tags" value={query} onChange={(e) => setQuery(e.target.value)} />
          <div className="flex flex-wrap gap-1.5">
            {filters.map(([k, l]) => (
              <Chip key={k} active={filter === k} onClick={() => setFilter(k)}>{l} · {cnt[k]}</Chip>
            ))}
          </div>
          <span className="flex-1" />
          <Button onClick={simChat}>+ Simulate WhatsApp chat</Button>
        </div>
      </header>

      <div className="grid grid-cols-2 items-start gap-3.5 px-8 pt-[22px] pb-10 lg:grid-cols-4">
        {CHAT_COLS.map((col) => {
          const list = data.chats.filter((c) => c.status === col.id && ok(c));
          return (
            <section key={col.id} className="min-h-[420px] rounded-[10px] bg-col px-2.5 pt-3 pb-2.5">
              <div className="flex items-center gap-2 px-1.5 pb-3 text-[11.5px] font-semibold tracking-[0.05em] text-ink-2 uppercase">
                {col.t}
                <span className="font-medium text-mute">{list.length}</span>
              </div>
              <div className="grid gap-2">
                {list.length ? list.map((c) => <ChatCard key={c.id} c={c} />) : <div className="py-[22px] text-center text-[12.5px] text-mute">No chats</div>}
              </div>
            </section>
          );
        })}
      </div>
    </>
  );
}
