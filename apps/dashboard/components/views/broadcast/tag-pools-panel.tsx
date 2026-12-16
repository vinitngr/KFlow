"use client";

import Link from "next/link";
import { cn } from "@/lib/cn";
import { Panel, PanelTitle, Pill } from "@/components/ui/primitives";
import { MODE_HINT, type MergeMode, type TagPool } from "./broadcast-data";
import type { Tone } from "@/components/ui/primitives";

const TAG_TYPE_LABELS: Record<string, string> = {
  manual: "Manual",
  enrollment: "Enrollment",
  kipps: "Kipps",
  refund: "Refund",
  wishlist: "Wishlist",
  waitlist: "Waitlist",
  campaign: "Campaign",
  system: "System",
};

const TAG_TYPE_TONES: Record<string, Tone> = {
  manual: "brand",
  enrollment: "accent",
  kipps: "accent",
  refund: "danger",
  wishlist: "warn",
  waitlist: "warn",
  campaign: "success",
  system: "neutral",
};

const th = "bg-col px-3 py-2.5 text-left text-[11px] font-semibold tracking-[0.06em] text-mute uppercase";

function Segmented({ value, onChange }: { value: MergeMode; onChange: (mode: MergeMode) => void }) {
  return (
    <div className="inline-flex flex-none rounded-lg border border-line-2 bg-col p-[3px]">
      {(["union", "intersect"] as MergeMode[]).map((m) => (
        <button
          key={m}
          type="button"
          onClick={() => onChange(m)}
          className={cn(
            "h-[26px] rounded-[6px] px-3 text-[12px] font-medium transition-colors",
            value === m ? "bg-card text-ink shadow-sm" : "text-mute hover:text-ink"
          )}
        >
          {m === "union" ? "Union" : "Intersect"}
        </button>
      ))}
    </div>
  );
}

export function TagPoolsPanel({
  pools,
  selectedIds,
  mode,
  recipientCount,
  onModeChange,
  onToggleTag,
  onSetAllTags,
}: {
  pools: TagPool[];
  selectedIds: string[];
  mode: MergeMode;
  recipientCount: number;
  onModeChange: (mode: MergeMode) => void;
  onToggleTag: (tagId: string) => void;
  onSetAllTags: (selected: boolean) => void;
}) {
  const allSelected = pools.length > 0 && pools.every((pool) => selectedIds.includes(pool.tag.id));
  const hint =
    mode === "intersect" && selectedIds.length <= 1
      ? "Pick 2+ tags — intersect keeps only contacts present in every picked tag."
      : MODE_HINT[mode];

  return (
    <Panel>
      <div className="flex items-start justify-between gap-3">
        <PanelTitle
          title="Tag pools"
          sub="Every tag is a pool built from real contacts. Highest-count tags are on top; pick one or more."
        />
        <Link href="/admin/tags" className="flex-none text-xs font-medium text-brand hover:underline">
          Manage tags
        </Link>
      </div>

      <div className="mb-2.5 flex flex-wrap items-center gap-2.5 rounded-lg bg-col/60 px-2.5 py-2">
        <Segmented value={mode} onChange={onModeChange} />
        <span className="min-w-0 text-[11.5px] text-mute">{hint}</span>
        <span className="ml-auto flex-none font-mono text-[11.5px] font-semibold text-ink-2">
          {recipientCount} matched
        </span>
      </div>

      {pools.length === 0 ? (
        <div className="rounded-lg border border-dashed border-line-2 px-3 py-6 text-center text-xs text-mute">
          No tags yet.{" "}
          <Link href="/admin/tags" className="font-medium text-brand hover:underline">
            Create tags and assign them to contacts
          </Link>{" "}
          first.
        </div>
      ) : (
        <div className="max-h-[440px] overflow-auto rounded-lg border border-line">
          <table className="w-full border-collapse">
            <thead className="sticky top-0 z-10">
              <tr>
                <th className={cn(th, "w-9 pr-0")}>
                  <input
                    type="checkbox"
                    className="h-[15px] w-[15px] accent-brand"
                    checked={allSelected}
                    onChange={(event) => onSetAllTags(event.target.checked)}
                    aria-label="Select all tags"
                  />
                </th>
                <th className={th}>Tag pool</th>
                <th className={th}>Type</th>
                <th className={cn(th, "text-right")}>Contacts</th>
              </tr>
            </thead>
            <tbody>
              {pools.map((pool) => {
                const selected = selectedIds.includes(pool.tag.id);
                return (
                  <tr
                    key={pool.tag.id}
                    onClick={() => onToggleTag(pool.tag.id)}
                    className={cn(
                      "cursor-pointer border-t border-line transition-colors",
                      selected ? "bg-brand-bg/40" : "hover:bg-col/60"
                    )}
                  >
                    <td className="px-3 py-2.5" onClick={(event) => event.stopPropagation()}>
                      <input
                        type="checkbox"
                        className="h-[15px] w-[15px] accent-brand"
                        checked={selected}
                        onChange={() => onToggleTag(pool.tag.id)}
                        aria-label={`Select ${pool.tag.name}`}
                      />
                    </td>
                    <td className="px-3 py-2.5 align-top">
                      <b className="text-[13px] font-semibold">{pool.tag.name}</b>
                      <div className="mt-0.5 font-mono text-[11px] text-mute">{pool.tag.slug}</div>
                    </td>
                    <td className="px-3 py-2.5 align-top">
                      <Pill tone={TAG_TYPE_TONES[pool.tag.type] ?? "neutral"}>
                        {TAG_TYPE_LABELS[pool.tag.type] ?? pool.tag.type}
                      </Pill>
                    </td>
                    <td className="px-3 py-2.5 text-right align-top">
                      <span className="text-[15px] font-semibold tabular-nums">{pool.count.toLocaleString("en-IN")}</span>
                      <div className="text-[11px] text-mute">contact{pool.count === 1 ? "" : "s"}</div>
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      )}
    </Panel>
  );
}
