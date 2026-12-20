import Link from "next/link";
import { Avatar, Panel, PanelTitle } from "@/components/ui/primitives";
import type { TeamMember } from "@/lib/types";
import { sum } from "@/lib/utils";

const RADIUS = 26;
const CIRC = 2 * Math.PI * RADIUS;

export function TeamLoadPanel({
  members,
  loading,
  error,
}: {
  members: TeamMember[];
  loading: boolean;
  error: string | null;
}) {
  const active = members.filter((member) => member.status === "active");
  const available = active.filter((member) => member.available);
  const away = active.filter((member) => !member.available);
  const capped = active.filter((member) => member.capacity > 0);
  const openChats = sum(active.map((member) => member.openAssignments));
  const capacity = sum(capped.map((member) => member.capacity));
  const atCapacity = capped.filter((member) => member.openAssignments >= member.capacity).length;
  const busiest = [...active]
    .sort((a, b) => b.openAssignments - a.openAssignments || a.name.localeCompare(b.name))
    .slice(0, 3);
  const loadPct = capacity ? Math.min(100, (openChats / capacity) * 100) : 0;
  const gaugeColor =
    loadPct >= 90 ? "var(--color-danger)" : loadPct >= 70 ? "var(--color-amber)" : "var(--color-brand)";

  return (
    <Panel className="flex w-full flex-col">
      <div className="flex items-start justify-between gap-3">
        <PanelTitle title="Team load" sub="Open chats against active capacity" />
        <Link href="/admin/team" className="text-[11.5px] font-medium text-brand hover:underline">
          Manage
        </Link>
      </div>

      {loading ? (
        <div className="grid flex-1 place-items-center py-8 text-center text-[12.5px] text-mute">Loading team…</div>
      ) : error ? (
        <div className="grid flex-1 place-items-center py-6 text-center text-[12.5px] text-danger">{error}</div>
      ) : (
        <>
          <div className="flex items-center gap-3.5">
            <svg
              viewBox="0 0 64 64"
              className="h-[78px] w-[78px] flex-none"
              role="img"
              aria-label={capacity ? `Team capacity ${Math.round(loadPct)}% used` : "No team capacity caps"}
            >
              <circle cx="32" cy="32" r={RADIUS} fill="none" stroke="var(--color-line)" strokeWidth="6" />
              {loadPct > 0 ? (
                <circle
                  cx="32"
                  cy="32"
                  r={RADIUS}
                  fill="none"
                  stroke={gaugeColor}
                  strokeWidth="6"
                  strokeLinecap="round"
                  strokeDasharray={CIRC}
                  strokeDashoffset={CIRC * (1 - loadPct / 100)}
                  transform="rotate(-90 32 32)"
                />
              ) : null}
              <text x="32" y="32" textAnchor="middle" fontSize="14" fontWeight="700" fill="var(--color-ink)">
                {capacity ? `${Math.round(loadPct)}%` : "–"}
              </text>
              <text x="32" y="42" textAnchor="middle" fontSize="5.5" fill="var(--color-mute)" letterSpacing="0.04em">
                USED
              </text>
            </svg>

            <div className="min-w-0 flex-1">
              <div className="flex items-baseline gap-1.5">
                <b className="text-[24px] leading-none font-semibold">{openChats}</b>
                <span className="text-[12px] text-mute">open chat{openChats === 1 ? "" : "s"}</span>
              </div>
              <div className="mt-1 text-[11px] text-mute">
                {capacity ? `${capacity} capped seats` : "No capacity caps set"}
              </div>
              <div className="mt-2 flex flex-wrap gap-x-3 gap-y-1 text-[10.5px] text-mute">
                <span className="inline-flex items-center gap-1">
                  <i className="h-1.5 w-1.5 rounded-full bg-success" />
                  {available.length} available
                </span>
                <span className="inline-flex items-center gap-1">
                  <i className="h-1.5 w-1.5 rounded-full bg-line-2" />
                  {away.length} away
                </span>
                <span className={atCapacity ? "font-medium text-danger" : undefined}>{atCapacity} at capacity</span>
              </div>
            </div>
          </div>

          <div className="mt-4 flex flex-1 flex-col justify-center border-t border-line pt-3">
            {busiest.length ? (
              <div className="grid gap-2.5">
                {busiest.map((member) => {
                  const pct = member.capacity > 0 ? Math.min(100, (member.openAssignments / member.capacity) * 100) : 0;
                  const tone =
                    member.available && pct >= 90
                      ? "bg-danger"
                      : member.available && pct >= 70
                        ? "bg-amber"
                        : member.available
                          ? "bg-brand"
                          : "bg-line-2";
                  return (
                    <div key={member.id} className="flex items-center gap-2.5">
                      <Avatar name={member.name} hue={member.hue ?? "#0C66E4"} size="sm" />
                      <div className="min-w-0 flex-1">
                        <div className="flex items-baseline justify-between gap-2">
                          <b className="truncate text-[12px] font-medium">
                            {member.name}
                            {!member.available ? <span className="ml-1.5 text-[10px] font-normal text-mute">away</span> : null}
                          </b>
                          <span className="flex-none font-mono text-[10.5px] text-mute">
                            {member.openAssignments}
                            {member.capacity ? `/${member.capacity}` : ""} open
                          </span>
                        </div>
                        <div className="mt-1 h-1.5 overflow-hidden rounded-full bg-col">
                          <span className={`block h-full rounded-full ${tone}`} style={{ width: `${pct}%` }} />
                        </div>
                      </div>
                    </div>
                  );
                })}
              </div>
            ) : (
              <div className="py-4 text-center text-[12px] text-mute">No active members yet.</div>
            )}
          </div>
        </>
      )}
    </Panel>
  );
}
