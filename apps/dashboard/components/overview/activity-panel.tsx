import Link from "next/link";
import type { ActivityEvent } from "@/lib/activity";
import { Panel } from "@/components/ui/primitives";

const DOT: Record<string, string> = {
  auth: "bg-accent",
  team: "bg-brand",
  settings: "bg-line-2",
  courses: "bg-success",
  enrollments: "bg-success",
  payments: "bg-brand",
  refunds: "bg-amber",
  demand: "bg-accent",
  tools: "bg-danger",
};

function relative(value: string): string {
  const iso = /[Zz]|[+-]\d\d:\d\d$/.test(value) ? value : `${value}Z`;
  const minutes = Math.max(0, Math.floor((Date.now() - new Date(iso).getTime()) / 60000));
  if (minutes < 1) return "just now";
  if (minutes < 60) return `${minutes}m ago`;
  if (minutes < 1440) return `${Math.floor(minutes / 60)}h ago`;
  return `${Math.floor(minutes / 1440)}d ago`;
}

export function ActivityPanel({
  events,
  loading,
}: {
  events: ActivityEvent[];
  loading: boolean;
}) {
  return (
    <Panel className="flex w-full flex-col">
      <div className="flex items-start justify-between gap-3">
        <div>
          <h3 className="text-[13.5px] font-semibold tracking-[-0.01em]">Recent activity</h3>
          <div className="mt-0.5 text-xs text-mute">Latest changes across the workspace</div>
        </div>
        <Link href="/admin/activity" className="text-[11.5px] font-medium text-brand hover:underline">
          View all
        </Link>
      </div>

      {loading ? (
        <div className="grid flex-1 place-items-center py-8 text-[12.5px] text-mute">Loading activity…</div>
      ) : events.length ? (
        <div className="mt-2 flex-1 divide-y divide-line">
          {events.slice(0, 5).map((event) => (
            <div key={event.id} className="flex items-center gap-2.5 py-2">
              <span className={`h-2 w-2 flex-none rounded-full ${DOT[event.category] ?? "bg-line-2"}`} />
              <div className="min-w-0 flex-1">
                <div className="truncate text-[12.5px] font-medium" title={event.summary}>
                  {event.summary}
                </div>
                <div className="mt-px truncate text-[10.5px] text-mute">
                  {event.actor.name || "System"} · {relative(event.lastAt)}
                  {event.count > 1 ? ` · ${event.count}×` : ""}
                </div>
              </div>
            </div>
          ))}
        </div>
      ) : (
        <div className="grid flex-1 place-items-center py-8 text-[12.5px] text-mute">No activity recorded yet.</div>
      )}
    </Panel>
  );
}
