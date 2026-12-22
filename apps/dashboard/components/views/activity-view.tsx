"use client";

import { useEffect, useState } from "react";
import { ContactDetail } from "@/components/ui/contact-detail";
import { useSearchParams } from "next/navigation";
import { useActivity } from "@/hooks/use-activity";
import { Avatar, Chip, Lozenge, Pill } from "@/components/ui/primitives";
import { Select } from "@/components/ui/select";
import { panelSelectClass } from "@/components/course/course-ui";
import { Icon } from "@/components/ui/icons";

const CATEGORIES = [
  ["", "All"], ["auth", "Sign-ins"], ["team", "Team"], ["settings", "Settings"],
  ["courses", "Courses & batches"], ["enrollments", "Enrollments"],
  ["payments", "Payments"], ["refunds", "Refunds"], ["demand", "Demand"], ["tools", "Tool issues"],
];

const CATEGORY_LABELS: Record<string, string> = Object.fromEntries(CATEGORIES.map(([key, label]) => [key, label]));
const CATEGORY_TONES: Record<string, "brand" | "success" | "warn" | "danger" | "accent" | "neutral"> = {
  auth: "accent", team: "brand", settings: "neutral", courses: "success", enrollments: "success",
  payments: "brand", refunds: "warn", demand: "accent", tools: "danger",
};

function typeLabel(value: string) {
  return value.split(".").map((part) => part.replace(/_/g, " ")).join(" · ");
}

function displayTime(value: string) {
  // The API stores UTC; accept older responses without an explicit offset too.
  return new Date(/[Zz]|[+-]\d\d:\d\d$/.test(value) ? value : `${value}Z`).toLocaleString();
}

function updateActivityUrl(updates: Record<string, string>) {
  const params = new URLSearchParams(window.location.search);
  for (const [key, value] of Object.entries(updates)) {
    if (value) params.set(key, value);
    else params.delete(key);
  }
  const query = params.toString();
  const nextUrl = `${window.location.pathname}${query ? `?${query}` : ""}${window.location.hash}`;
  const currentUrl = `${window.location.pathname}${window.location.search}${window.location.hash}`;
  if (nextUrl !== currentUrl) window.history.pushState(null, "", nextUrl);
}

export function ActivityView() {
  const searchParams = useSearchParams();
  const category = searchParams.get("category") ?? "";
  const who = searchParams.get("who") ?? "";
  const query = searchParams.get("q") ?? "";
  const [searchDraft, setSearchDraft] = useState({ query, value: query });
  const search = searchDraft.query === query ? searchDraft.value : query;
  const [offset, setOffset] = useState(0);
  const [revision, setRevision] = useState(0);
  const { result, loading, error, actors, actorsError } = useActivity(
    category,
    who,
    query,
    offset,
    revision,
  );

  useEffect(() => {
    const resetOffset = () => setOffset(0);
    window.addEventListener("popstate", resetOffset);
    return () => window.removeEventListener("popstate", resetOffset);
  }, []);

  return (
    <>
      <header className="px-8 pt-[22px]">
        <div className="text-xs text-mute">Admin / Activity</div>
        <h1 className="mt-0.5 mb-1 text-2xl font-semibold tracking-[-0.02em]">Activity</h1>
        <p className="text-[13px] text-mute">Workspace changes, team actions, and operational events. Repeated edits are grouped.</p>
      </header>
      <div className="px-8 pt-5 pb-11">
        <div className="mb-3.5 flex flex-wrap gap-1.5">
          {CATEGORIES.map(([key, label]) => (
            <Chip key={key} active={category === key} onClick={() => {
              setOffset(0);
              updateActivityUrl({ category: key });
            }}>{label}</Chip>
          ))}
        </div>
        <div className="mb-4 flex flex-wrap items-center gap-2">
          <form className="flex gap-2" onSubmit={(event) => {
            event.preventDefault();
            setOffset(0);
            updateActivityUrl({ q: search.trim() });
          }}>
            <input aria-label="Search activity" placeholder="Search activity…" maxLength={120} value={search}
              onChange={(event) => setSearchDraft({ query, value: event.target.value })} className="rounded border border-line px-3 py-2 text-sm" />
            <button type="submit" className="rounded border border-line px-3 text-sm">Search</button>
            <button type="button" disabled={loading} onClick={() => setRevision((value) => value + 1)}
              aria-label="Refresh activity" title="Refresh"
              className="inline-flex h-[38px] w-[38px] items-center justify-center rounded border border-line text-ink-2 hover:bg-col disabled:opacity-50">
              <Icon name="refresh" size={15} className={loading ? "animate-spin" : ""} />
            </button>
          </form>
          <label className="flex items-center gap-2 text-xs text-mute">
            <span>Team member</span>
            <Select
              aria-label="Filter activity by team member"
              value={who}
              onChange={(value) => {
                setOffset(0);
                updateActivityUrl({ who: value });
              }}
              className={`${panelSelectClass} h-[34px] w-56 text-[13px]`}
              options={[
                { value: "", label: "All team members" },
                ...actors.flatMap((actor) =>
                  actor.id
                    ? [{ value: actor.id, label: `${actor.name || actor.email || actor.id}${actor.role ? ` · ${actor.role}` : ""}` }]
                    : []
                ),
              ]}
            />
          </label>
        </div>
        {error && <p role="alert" className="mb-4 text-sm text-red-600">{error}</p>}
        {actorsError && <p role="alert" className="mb-4 text-sm text-red-600">{actorsError}</p>}
        {loading ? <p role="status" className="text-sm text-mute">Loading activity…</p> : result && (
          <>
            <div className="overflow-x-auto rounded-lg border border-line">
              <table className="w-full border-collapse text-left text-sm">
                <thead className="bg-col text-xs text-mute">
                  <tr>{["When", "Who", "Activity", "Reference"].map((label) => <th key={label} className="px-3.5 py-3">{label}</th>)}</tr>
                </thead>
                <tbody>
                  {result.events.map((event) => (
                    <tr key={event.id} className="border-t border-line align-top hover:bg-hover/40">
                      <td className="px-3.5 py-3 whitespace-nowrap text-xs text-mute">
                        <time dateTime={event.lastAt}>{displayTime(event.lastAt)}</time>
                        {event.count > 1 && <div className="mt-1 text-[11px]">Grouped since {displayTime(event.firstAt)}</div>}
                      </td>
                      <td className="px-3.5 py-3">
                        <div className="flex items-center gap-2">
                          <Avatar name={event.actor.name || event.actor.type} hue={event.actor.hue || "#64748b"} size="sm" />
                          <div className="min-w-0">
                            <div className="truncate font-medium">{event.actor.name || event.actor.type}</div>
                            <div className="text-xs text-mute">
                              {event.actor.type === "team"
                                ? event.actor.role || "Team member"
                                : event.actor.type === "api_key"
                                  ? "API key"
                                  : event.actor.type}
                            </div>
                          </div>
                        </div>
                      </td>
                      <td className="px-3.5 py-3">
                        <div className="mb-1.5 flex flex-wrap items-center gap-1.5">
                          <Lozenge tone={CATEGORY_TONES[event.category] || "neutral"}>{CATEGORY_LABELS[event.category] || event.category}</Lozenge>
                          <Pill tone={event.severity === "error" ? "danger" : event.severity === "warning" ? "warn" : "brand"}>{typeLabel(event.type)}</Pill>
                          {event.count > 1 && <Lozenge tone="neutral">{event.count} updates</Lozenge>}
                        </div>
                        <div className="font-medium">{event.summary}</div>
                        {Object.keys(event.meta).length > 0 && (
                          <details className="mt-2 text-xs text-mute">
                            <summary className="cursor-pointer">Details</summary>
                            {event.actor.type === "api_key" && event.actor.id && (
                              <div className="mt-2">API key ID: {event.actor.id}</div>
                            )}
                            {Array.isArray(event.meta.changedFields) && (
                              <div className="mt-2 flex flex-wrap gap-1">
                                {(event.meta.changedFields as string[]).map((field) => <Lozenge key={field} tone="neutral">{field}</Lozenge>)}
                              </div>
                            )}
                            <pre className="mt-2 max-w-xl overflow-auto whitespace-pre-wrap break-words">{JSON.stringify(event.meta, null, 2)}</pre>
                          </details>
                        )}
                      </td>
                      <td className="px-3.5 py-3 text-xs text-mute">
                        {event.subject.label && <div className="mb-1 font-medium text-ink">{event.subject.label}</div>}
                        {event.subject.id && <Lozenge tone="neutral">{event.subject.type} · {event.subject.id}</Lozenge>}
                      </td>
                    </tr>
                  ))}
                  {result.events.length === 0 && <tr><td colSpan={4} className="px-4 py-10 text-center text-mute">No activity matches this view.</td></tr>}
                </tbody>
              </table>
            </div>
            <div className="mt-4 flex items-center gap-3 text-sm">
              <button disabled={offset === 0} onClick={() => setOffset(Math.max(0, offset - 50))} className="disabled:opacity-40">Previous</button>
              <span className="text-mute">{result.total ? offset + 1 : 0}–{offset + result.events.length} of {result.total}</span>
              <button disabled={offset + result.events.length >= result.total} onClick={() => setOffset(offset + 50)} className="disabled:opacity-40">Next</button>
            </div>
          </>
        )}
      </div>
    </>
  );
}
