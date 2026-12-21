"use client";

import { useState } from "react";
import { ContactDetail } from "@/components/ui/contact-detail";
import { Chip, Lozenge, SearchInput, Toggle } from "@/components/ui/primitives";
import type { DemandEntry } from "@/lib/types";
import { inr } from "@/lib/utils";

interface Props {
  entries: DemandEntry[];
  selected: string[];
  onChange: (ids: string[]) => void;
  statuses?: Record<string, string>;
}

const INTEREST = ["high", "warm", "casual"] as const;
const INTEREST_TONE = { high: "success", warm: "warn", casual: "neutral" } as const;

export function LaunchRecipientPicker({ entries, selected, onChange, statuses = {} }: Props) {
  const [levels, setLevels] = useState<string[]>([]);
  const [tags, setTags] = useState<string[]>([]);
  const [recent, setRecent] = useState(false);
  const [search, setSearch] = useState("");
  const eligible = entries.filter((entry) => entry.contactId && entry.phone && !statuses[entry.id]);
  const availableTags = [...new Set(eligible.flatMap((entry) => entry.tags ?? []))].sort();
  const shown = eligible.filter((entry) => {
    if (levels.length && !levels.includes(entry.interestLevel)) return false;
    if (tags.length && !tags.some((tag) => entry.tags?.includes(tag))) return false;
    if (recent && Date.now() - new Date(entry.updatedAt).getTime() > 30 * 86400000) return false;
    return `${entry.learnerName ?? ""} ${entry.phone} ${entry.askedTopic ?? ""}`.toLowerCase().includes(search.toLowerCase());
  }).sort((a, b) => {
    const priority = { high: 0, warm: 1, casual: 2 };
    return priority[a.interestLevel] - priority[b.interestLevel] || b.updatedAt.localeCompare(a.updatedAt);
  });
  const shownIds = shown.map((entry) => entry.id);
  const matchingSelected = shownIds.filter((id) => selected.includes(id)).length;
  const excluded = entries.length - eligible.length;

  function toggleLevel(level: string) {
    setLevels((current) => current.includes(level) ? current.filter((item) => item !== level) : [...current, level]);
  }

  return (
    <section aria-label="Choose launch recipients" className="overflow-hidden rounded-lg border border-line bg-card">
      <div className="border-b border-line bg-col/50 px-4 py-3.5">
        <div className="flex flex-wrap items-baseline justify-between gap-2">
          <div>
            <h3 className="text-[13px] font-semibold text-ink">Choose recipients</h3>
            <p className="mt-0.5 text-[12px] text-mute">Filter the list, then add matching people to your send list.</p>
          </div>
          <span className="rounded-full bg-brand-bg px-2.5 py-1 text-[12px] font-semibold text-brand">{selected.length} selected</span>
        </div>
        <div className="mt-3 flex flex-wrap items-center gap-2">
          <SearchInput aria-label="Find learner" value={search} onChange={(event) => setSearch(event.target.value)} placeholder="Search name, phone or topic" className="w-full flex-1 sm:min-w-52" />
          <label className="flex items-center gap-2 rounded-md border border-line bg-card px-2.5 py-1.5 text-[12px] text-ink-2">
            <span>Last 30 days</span>
            <Toggle aria-label="Asked in the last 30 days" on={recent} onClick={() => setRecent(!recent)} />
          </label>
        </div>
        <div className="mt-3 flex flex-wrap items-center gap-1.5">
          <span className="mr-1 text-[11px] font-semibold text-mute">Interest</span>
          {INTEREST.map((level) => (
            <Chip key={level} type="button" active={levels.includes(level)} aria-pressed={levels.includes(level)} onClick={() => toggleLevel(level)} className="h-7 capitalize">
              {level} · {eligible.filter((entry) => entry.interestLevel === level).length}
            </Chip>
          ))}
          {levels.length ? <button type="button" onClick={() => setLevels([])} className="px-2 text-[11px] font-medium text-brand hover:underline">All interest</button> : null}
        </div>
        {availableTags.length ? <div className="mt-2.5 flex flex-wrap items-center gap-1.5">
          <span className="mr-1 text-[11px] font-semibold text-mute">Tags</span>
          {availableTags.map((tag) => (
            <Chip key={tag} type="button" active={tags.includes(tag)} aria-pressed={tags.includes(tag)} onClick={() => setTags((current) => current.includes(tag) ? current.filter((item) => item !== tag) : [...current, tag])} className="h-7">
              {tag}
            </Chip>
          ))}
          {tags.length ? <button type="button" onClick={() => setTags([])} className="px-2 text-[11px] font-medium text-brand hover:underline">Clear tags</button> : null}
        </div> : null}
      </div>

      <div className="flex flex-wrap items-center justify-between gap-2 border-b border-line px-4 py-2.5 text-[12px]">
        <span className="text-mute">{shown.length} matching · {matchingSelected} selected here</span>
        <div className="flex items-center gap-3 font-medium">
          <button type="button" disabled={!shown.length} onClick={() => onChange([...new Set([...selected, ...shownIds])])} className="text-brand hover:underline disabled:opacity-40">Select matching</button>
          <button type="button" disabled={!matchingSelected} onClick={() => onChange(selected.filter((id) => !shownIds.includes(id)))} className="text-mute hover:text-ink disabled:opacity-40">Clear matching</button>
        </div>
      </div>

      <div className="max-h-72 divide-y divide-line overflow-y-auto">
        {shown.map((entry) => (
          <label key={entry.id} className={`flex cursor-pointer items-start gap-3 px-4 py-3 transition-colors hover:bg-col/60 ${selected.includes(entry.id) ? "bg-brand-bg/40" : ""}`}>
            <input type="checkbox" checked={selected.includes(entry.id)} onChange={() => onChange(selected.includes(entry.id) ? selected.filter((id) => id !== entry.id) : [...selected, entry.id])} className="mt-1 h-4 w-4 accent-brand" />
            <span className="min-w-0 flex-1">
              <span className="flex flex-wrap items-center gap-x-2 gap-y-1">
                <b className="text-[13px] font-semibold text-ink">{entry.learnerName || "Learner"}</b>
                <Lozenge tone={INTEREST_TONE[entry.interestLevel]}>{entry.interestLevel}</Lozenge>
                {entry.askCount > 1 ? <span className="text-[11px] text-brand">Asked {entry.askCount} times</span> : null}
              </span>
              <span className="mt-0.5 block font-mono text-[11.5px] text-ink-2"><ContactDetail value={entry.phone} kind="phone" /></span>
              <span className="mt-1 block text-[11.5px] text-mute">
                {entry.askedTopic || "Course request"}{entry.format ? ` · ${entry.format}` : ""}{entry.budgetMax != null ? ` · up to ${inr(entry.budgetMax)}` : ""}
              </span>
              {entry.tags?.length ? <span className="mt-1.5 flex flex-wrap gap-1">{entry.tags.map((tag) => <Lozenge key={tag}>{tag}</Lozenge>)}</span> : null}
            </span>
          </label>
        ))}
        {!shown.length ? <p className="px-4 py-8 text-center text-[12px] text-mute">No learners match these filters.</p> : null}
      </div>
      {excluded > 0 ? <p className="border-t border-line px-4 py-2 text-[11px] text-mute">{excluded} unavailable: missing a verified number or already attempted.</p> : null}
    </section>
  );
}
