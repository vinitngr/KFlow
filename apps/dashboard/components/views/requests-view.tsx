"use client";

import { ContactDetail } from "@/components/ui/contact-detail";
import { useCallback, useEffect, useMemo, useState } from "react";
import { Button, Chip, Lozenge, buttonClass } from "@/components/ui/primitives";
import { Icon } from "@/components/ui/icons";
import {
  listTeamRequests,
  reopenTeamRequest,
  resolveTeamRequest,
  type TeamRequest,
} from "@/lib/requests-api";
import { ago, parseTs } from "@/lib/utils";

type RequestTab = "open" | "resolved";

const CATEGORY_LABELS: Record<string, string> = {
  email_change: "Email change",
  certificate: "Certificate",
  payment_receipt: "Payment receipt",
  enrollment_change: "Enrollment",
  account_issue: "Account issue",
  other: "Other",
};

function categoryLabel(category: string) {
  return CATEGORY_LABELS[category] ?? category.replaceAll("_", " ");
}

export function RequestsView() {
  const [requests, setRequests] = useState<TeamRequest[]>([]);
  const [tab, setTab] = useState<RequestTab>("open");
  const [loading, setLoading] = useState(true);
  const [refreshing, setRefreshing] = useState(false);
  const [busyId, setBusyId] = useState<string | null>(null);
  const [error, setError] = useState("");
  const [kippsInboxTemplate, setKippsInboxTemplate] = useState("");

  const refresh = useCallback(async (background = false) => {
    if (background) setRefreshing(true);
    else setLoading(true);
    try {
      setRequests(await listTeamRequests());
      setError("");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not load requests.");
    } finally {
      setLoading(false);
      setRefreshing(false);
    }
  }, []);

  useEffect(() => {
    let active = true;
    void listTeamRequests()
      .then((result) => {
        if (active) {
          setRequests(result);
          setError("");
        }
      })
      .catch((err: unknown) => {
        if (active) {
          setError(err instanceof Error ? err.message : "Could not load requests.");
        }
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    const timer = window.setInterval(() => {
      if (!document.hidden) void refresh(true);
    }, 15000);
    const onFocus = () => void refresh(true);
    window.addEventListener("focus", onFocus);
    return () => {
      active = false;
      window.clearInterval(timer);
      window.removeEventListener("focus", onFocus);
    };
  }, [refresh]);

  useEffect(() => {
    let cancelled = false;
    void fetch("/api/admin/settings", { cache: "no-store" })
      .then(async (response) => {
        if (!response.ok) return;
        const body = (await response.json()) as { server?: { kippsInboxUrl?: string } };
        const inbox = body.server?.kippsInboxUrl;
        if (!cancelled && inbox) {
          try {
            new URL(inbox);
            setKippsInboxTemplate(inbox);
          } catch {
            // ignore invalid inbox URL
          }
        }
      })
      .catch(() => {
        // ignore; button will be hidden when URL is unavailable
      });
    return () => {
      cancelled = true;
    };
  }, []);

  const counts = useMemo(
    () => ({
      open: requests.filter((request) => request.status === "open").length,
      resolved: requests.filter((request) => request.status === "resolved").length,
    }),
    [requests],
  );
  const rows = requests.filter((request) => request.status === tab);

  async function updateStatus(row: TeamRequest) {
    setBusyId(row.id);
    setError("");
    try {
      const updated =
        row.status === "open"
          ? await resolveTeamRequest(row.id)
          : await reopenTeamRequest(row.id);
      setRequests((current) =>
        current.map((request) => (request.id === updated.id ? updated : request)),
      );
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not update this request.");
    } finally {
      setBusyId(null);
    }
  }

  function kippsChatUrl(phone: string) {
    if (!kippsInboxTemplate) return "";
    try {
      const url = new URL(kippsInboxTemplate);
      url.searchParams.set("phone", phone);
      return url.toString();
    } catch {
      return "";
    }
  }

  return (
    <main className="px-5 py-6 md:px-8">
      <header className="mb-6 flex flex-wrap items-end justify-between gap-4">
        <div>
          <div className="text-xs text-mute">Workspace / Support</div>
          <h1 className="mt-1 text-2xl font-semibold tracking-[-0.02em]">Requests</h1>
          <p className="mt-1 max-w-2xl text-sm text-mute">
            Learner requests logged by Kipps are collected here for the team to resolve.
          </p>
        </div>
        <Button disabled={refreshing} onClick={() => void refresh(true)} aria-label="Refresh requests" title="Refresh">
          <Icon name="refresh" size={14} className={refreshing ? "animate-spin" : ""} />
          {refreshing ? "Refreshing…" : null}
        </Button>
      </header>

      <section className="mb-5 grid gap-3 sm:grid-cols-2" aria-label="Request summary">
        <div className="rounded-xl border border-line bg-card px-4 py-3">
          <div className="flex items-center justify-between">
            <span className="text-xs font-medium text-mute">Open requests</span>
            <Lozenge tone="warn">Needs attention</Lozenge>
          </div>
          <b className="mt-1 block text-2xl font-semibold">{counts.open}</b>
        </div>
        <div className="rounded-xl border border-line bg-card px-4 py-3">
          <div className="flex items-center justify-between">
            <span className="text-xs font-medium text-mute">Resolved requests</span>
            <Lozenge tone="success">Completed</Lozenge>
          </div>
          <b className="mt-1 block text-2xl font-semibold">{counts.resolved}</b>
        </div>
      </section>

      <div className="mb-4 flex flex-wrap items-center gap-2">
        <Chip active={tab === "open"} onClick={() => setTab("open")}>
          Open <span className="ml-1 opacity-70">{counts.open}</span>
        </Chip>
        <Chip active={tab === "resolved"} onClick={() => setTab("resolved")}>
          Resolved <span className="ml-1 opacity-70">{counts.resolved}</span>
        </Chip>
      </div>

      {error && (
        <div role="alert" className="mb-4 rounded-lg border border-danger bg-danger-bg px-3 py-2 text-sm text-danger">
          {error}
        </div>
      )}

      <div className="overflow-hidden rounded-xl border border-line bg-card">
        {loading ? (
          <p className="px-4 py-12 text-center text-sm text-mute">Loading requests…</p>
        ) : rows.length ? (
          <div className="overflow-x-auto">
            <table className="w-full min-w-[720px] border-collapse text-left">
              <thead>
                <tr className="bg-col text-[11px] font-semibold uppercase tracking-wide text-mute">
                  <th className="px-4 py-3">Learner request</th>
                  <th className="px-4 py-3">Category</th>
                  <th className="px-4 py-3">Received</th>
                  {tab === "resolved" && <th className="px-4 py-3">Resolved by</th>}
                  <th className="px-4 py-3 text-right">Action</th>
                </tr>
              </thead>
              <tbody>
                {rows.map((row) => {
                  const chatUrl = kippsChatUrl(row.phone);
                  return (
                  <tr key={row.id} className="border-t border-line align-top hover:bg-hover">
                    <td className="max-w-[620px] px-4 py-3.5">
                      <div className="font-semibold text-ink">
                        {row.learnerName || "Learner"}
                      </div>
                      <div className="mt-0.5 font-mono text-[11px] text-mute">
                        <ContactDetail value={row.phone} kind="phone" />
                        {row.email ? <> · <ContactDetail value={row.email} kind="email" /></> : ""}
                        {` · ${row.id}`}
                        {row.conversationId ? ` · ${row.conversationId}` : ""}
                      </div>
                      <p className="mt-2 whitespace-pre-wrap text-[13px] leading-relaxed text-ink-2">
                        {row.request}
                      </p>
                    </td>
                    <td className="px-4 py-3.5">
                      <Lozenge>{categoryLabel(row.category)}</Lozenge>
                    </td>
                    <td className="whitespace-nowrap px-4 py-3.5 text-xs text-mute">
                      {ago(parseTs(row.createdAt))} ago
                    </td>
                    {tab === "resolved" && (
                      <td className="px-4 py-3.5 text-xs font-medium text-ink-2">
                        {row.resolvedBy?.name ?? "—"}
                      </td>
                    )}
                    <td className="px-4 py-3.5">
                      <div className="flex items-center justify-end gap-2">
                        {chatUrl && (
                          <a
                            href={chatUrl}
                            target="_blank"
                            rel="noreferrer"
                            className={buttonClass("default", "sm")}
                            aria-label="Open chat in Kipps"
                            title="Open chat in Kipps"
                          >
                            <Icon name="chat" size={13} />
                            Open chat
                          </a>
                        )}
                        <Button
                          size="sm"
                          variant={row.status === "open" ? "pri" : "default"}
                          disabled={busyId === row.id}
                          aria-label={row.status === "open" ? "Resolve request" : "Reopen request"}
                          title={row.status === "open" ? "Resolve request" : "Reopen request"}
                          onClick={() => void updateStatus(row)}
                        >
                          <Icon
                            name={row.status === "open" ? "check" : "refund"}
                            size={13}
                            strokeWidth={2}
                          />
                          {busyId === row.id
                            ? "Saving…"
                            : row.status === "open"
                              ? "Resolve"
                              : "Reopen"}
                        </Button>
                      </div>
                    </td>
                  </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        ) : (
          <div className="px-5 py-14 text-center">
            <div className="mx-auto grid h-10 w-10 place-items-center rounded-full bg-col text-mute">
              <Icon name={tab === "open" ? "check" : "chat"} size={18} />
            </div>
            <h2 className="mt-3 text-sm font-semibold">
              {tab === "open" ? "All caught up" : "No resolved requests yet"}
            </h2>
            <p className="mt-1 text-xs text-mute">
              {tab === "open"
                ? "New requests from Kipps will show up here."
                : "Resolved requests are kept here for reference."}
            </p>
          </div>
        )}
      </div>
    </main>
  );
}
