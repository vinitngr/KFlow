"use client";

import { useState } from "react";
import { useKFlow } from "@/hooks/use-kflow";
import { RCOLS, RLOZ } from "@/lib/mock-data";
import type { Refund } from "@/lib/types";
import type { Tone } from "@/components/ui/primitives";
import { Button, Chip, Lozenge, SearchInput } from "@/components/ui/primitives";
import { Bang, Check, Icon } from "@/components/ui/icons";
import { ago, inr, mAgo, sum } from "@/lib/utils";

function RefundCard({ t }: { t: Refund }) {
  const { rLock, openModal, fresh, data } = useKFlow();
  const ls = rLock(t);
  const low = t.conf < data.settings.auto;

  return (
    <button
      onClick={() => openModal("refund", t.id)}
      className={`relative w-full rounded-lg bg-card px-3 py-3 text-left shadow-card transition hover:-translate-y-px hover:shadow-card-hover ${ls === "other" ? "bg-hold" : ""} ${t.id === fresh ? "animate-[flash_1.6s_ease-out]" : ""}`}
    >
      <div className="line-clamp-2 text-[13.5px] leading-snug font-medium">{t.title}</div>
      <div className="mt-0.5 text-xs text-mute">{t.name}</div>
      <div className="mt-1 line-clamp-2 text-xs leading-snug text-mute">{t.sig[0]?.[0] ?? t.order}</div>
      <div className="mt-2.5 flex flex-wrap items-center gap-1.5">
        <Lozenge tone={(RLOZ[t.cat] ?? "neutral") as Tone}>{t.cat}</Lozenge>
        <span className={`inline-flex items-center gap-[3px] font-mono text-[11px] font-medium ${low ? "text-warn" : "text-success"}`}>
          {low ? <Bang /> : <Check />}{t.conf}%
        </span>
        <span className="ml-auto text-sm font-semibold tabular-nums">{inr(t.amt)}</span>
      </div>
      <div className="mt-1.5 flex flex-wrap items-center gap-1.5">
        <span className="font-mono text-[11px] font-medium text-mute">{t.id}</span>
        <span className="text-[11px] text-mute">· {ago(t.ts)}</span>
        {t.chat ? <span className="text-[11px] text-mute">· from {t.chat}</span> : null}
      </div>
      {ls === "free" ? null : (
        <div className={`mt-2.5 flex items-center gap-1.5 border-t border-dashed border-line pt-2.5 text-[11.5px] font-medium ${ls === "mine" ? "text-success" : "text-warn"}`}>
          <Icon name="lock" size={12} />
          {ls === "mine" ? "You're reviewing this" : `${t.lock?.by} is reviewing · ${mAgo(t.lock?.at ?? t.ts)}m`}
        </div>
      )}
    </button>
  );
}

export function RefundsView() {
  const { data, me, rLock, simRefund } = useKFlow();
  const [query, setQuery] = useState("");
  const [filter, setFilter] = useState<"all" | "free" | "mine" | "other">("all");

  const open = data.tickets.filter((t) => t.st !== "COMPLETED");
  const need = data.tickets.filter((t) => t.st === "MANUAL_REVIEW").length;
  const cnt = {
    all: data.tickets.length,
    free: data.tickets.filter((t) => !t.lock && t.st !== "COMPLETED").length,
    mine: data.tickets.filter((t) => t.lock?.by === me).length,
    other: data.tickets.filter((t) => t.lock && t.lock.by !== me).length,
  };
  const q = query.trim().toLowerCase();
  const ok = (t: Refund) => {
    if (filter === "free" && (t.lock || t.st === "COMPLETED")) return false;
    if (filter === "mine" && !(t.lock && t.lock.by === me)) return false;
    if (filter === "other" && !(t.lock && t.lock.by !== me)) return false;
    return !q || [t.id, t.order, t.name, t.title, t.cat].some((s) => s.toLowerCase().includes(q));
  };

  const filters: [typeof filter, string][] = [
    ["all", "All"], ["free", "Unclaimed"], ["mine", "Mine"], ["other", "Locked by others"],
  ];

  return (
    <>
      <header className="px-8 pt-[22px]">
        <div className="text-xs text-mute">Inbox / Refunds</div>
        <h1 className="mt-0.5 mb-1 text-2xl font-semibold tracking-[-0.02em]">Refund board</h1>
        <div className="text-[13px] text-mute">
          <b className="font-semibold text-ink">{inr(sum(open.map((t) => t.amt)))}</b> open across {open.length} claims ·{" "}
          <b className="font-semibold text-ink">{need}</b> need a person
        </div>
        <div className="mt-[18px] flex flex-wrap items-center gap-2.5">
          <SearchInput placeholder="Search claims" value={query} onChange={(e) => setQuery(e.target.value)} />
          <div className="flex flex-wrap gap-1.5">
            {filters.map(([k, l]) => (
              <Chip key={k} active={filter === k} onClick={() => setFilter(k)}>{l} · {cnt[k]}</Chip>
            ))}
          </div>
          <span className="flex-1" />
          <Button onClick={simRefund}>+ Add test claim</Button>
        </div>
      </header>

      <div className="grid grid-cols-2 items-start gap-3.5 px-8 pt-[22px] pb-10 lg:grid-cols-4">
        {RCOLS.map((col) => {
          const list = data.tickets.filter((t) => t.st === col.id && ok(t));
          return (
            <section key={col.id} className="min-h-[420px] rounded-[10px] bg-col px-2.5 pt-3 pb-2.5">
              <div className="flex items-center gap-2 px-1.5 pb-3 text-[11.5px] font-semibold tracking-[0.05em] text-ink-2 uppercase">
                {col.t}
                <span className="font-medium text-mute">{list.length}</span>
                <span className="ml-auto font-mono text-[11.5px] font-normal tracking-normal normal-case text-mute">
                  {list.length ? inr(sum(list.map((t) => t.amt))) : ""}
                </span>
              </div>
              <div className="grid gap-2">
                {list.length ? list.map((t) => <RefundCard key={t.id} t={t} />) : <div className="py-[22px] text-center text-[12.5px] text-mute">No claims</div>}
              </div>
            </section>
          );
        })}
      </div>
    </>
  );
}
