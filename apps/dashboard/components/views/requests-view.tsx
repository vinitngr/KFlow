"use client";

import { useState } from "react";
import { Button, Chip, Kpi, Lozenge, Pill } from "@/components/ui/primitives";
import { ago } from "@/lib/utils";

/**
 * Mock preview of the user-request queue: things the agent logged via
 * `request_team_help` that the team must handle manually. Real data comes
 * once the tool route + persistence exist; the Mock badge marks that.
 */

type RequestStatus = "open" | "done";

interface MockRequest {
  id: string;
  name: string;
  phone: string;
  category: string;
  request: string;
  status: RequestStatus;
  ts: number;
}

const CATEGORY_LABELS: Record<string, string> = {
  email_change: "Email change",
  certificate: "Certificate",
  payment_receipt: "Receipt",
  enrollment_change: "Enrollment",
  account_issue: "Account",
  other: "Other",
};

const STATUS_TONE: Record<RequestStatus, "warn" | "success"> = {
  open: "warn",
  done: "success",
};

const MIN = 60_000;

const MOCK_REQUESTS: MockRequest[] = [
  { id: "REQ-001", name: "Rohan Kulkarni", phone: "+91 98•• ••4821", category: "certificate", request: "Completed Go for Backend but the certificate never appeared in the portal.", status: "open", ts: Date.now() - 18 * MIN },
  { id: "REQ-002", name: "Ananya Sharma", phone: "+91 99•• ••9014", category: "email_change", request: "Wants her contact email changed to the new company address.", status: "open", ts: Date.now() - 95 * MIN },
  { id: "REQ-003", name: "Marcus Vance", phone: "+91 97•• ••1008", category: "payment_receipt", request: "Needs a GST invoice for the 25-seat team plan.", status: "done", ts: Date.now() - 26 * 60 * MIN },
  { id: "REQ-004", name: "Meera Nair", phone: "+91 96•• ••7732", category: "account_issue", request: "Cannot log in to the learner portal from her new phone.", status: "open", ts: Date.now() - 4 * 60 * MIN },
  { id: "REQ-005", name: "Siddharth Rao", phone: "+91 93•• ••2290", category: "enrollment_change", request: "Wants to withdraw from Public Speaking before the cohort starts.", status: "done", ts: Date.now() - 50 * 60 * MIN },
];

export function RequestsView() {
  const [requests, setRequests] = useState<MockRequest[]>(MOCK_REQUESTS);
  const [filter, setFilter] = useState<"all" | RequestStatus>("all");

  const counts = {
    all: requests.length,
    open: requests.filter((r) => r.status === "open").length,
    done: requests.filter((r) => r.status === "done").length,
  };
  const rows = requests.filter((r) => filter === "all" || r.status === filter);

  // Mock action — resets on refresh until the real API lands.
  const setStatus = (id: string, status: RequestStatus) =>
    setRequests((prev) => prev.map((r) => (r.id === id ? { ...r, status } : r)));

  return (
    <>
      <header className="px-8 pt-[22px]">
        <div className="flex items-center gap-2.5">
          <div className="text-xs text-mute">Workspace / Requests</div>
          <Pill tone="warn">Mock</Pill>
        </div>
        <h1 className="mt-0.5 mb-1 text-2xl font-semibold tracking-[-0.02em]">Requests</h1>
        <div className="text-[13px] text-mute">
          Logged by the agent for things it cannot do itself. Mark done once the team handled it and followed up.
        </div>
      </header>

      <div className="px-8 pt-5 pb-11">
        <div className="grid grid-cols-2 gap-3 lg:grid-cols-3">
          <Kpi label="Open" value={String(counts.open)} detail="waiting on the team" />
          <Kpi label="Done" value={String(counts.done)} detail="handled and follow-up sent" />
          <Kpi label="Total" value={String(counts.all)} detail="all logged requests" />
        </div>

        <div className="mt-4 flex flex-wrap gap-1.5">
          {(
            [
              ["all", `All · ${counts.all}`],
              ["open", `Open · ${counts.open}`],
              ["done", `Done · ${counts.done}`],
            ] as const
          ).map(([key, label]) => (
            <Chip key={key} active={filter === key} onClick={() => setFilter(key)}>
              {label}
            </Chip>
          ))}
        </div>

        <table className="mt-4 w-full border-collapse overflow-hidden rounded-lg border border-line">
          <thead>
            <tr>
              {["Request", "Category", "Status", "Age", ""].map((h, i) => (
                <th key={i} className="bg-col px-3.5 py-2.5 text-left text-[11px] font-semibold tracking-[0.06em] text-mute uppercase">
                  {h}
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {rows.map((r) => (
              <tr key={r.id} className="border-t border-line">
                <td className="px-3.5 py-2.5 align-top">
                  <b className="block text-[13px] font-semibold">{r.name}</b>
                  <span className="font-mono text-[11.5px] text-mute">{r.phone} · {r.id}</span>
                  <span className="mt-0.5 block max-w-[520px] text-[12.5px] leading-snug text-ink-2">{r.request}</span>
                </td>
                <td className="px-3.5 py-2.5 align-top text-[13px]">
                  <Lozenge tone="neutral">{CATEGORY_LABELS[r.category] ?? r.category}</Lozenge>
                </td>
                <td className="px-3.5 py-2.5 align-top">
                  <Lozenge tone={STATUS_TONE[r.status]}>{r.status === "open" ? "Open" : "Done"}</Lozenge>
                </td>
                <td className="px-3.5 py-2.5 align-top font-mono text-xs whitespace-nowrap text-mute">{ago(r.ts)} ago</td>
                <td className="px-3.5 py-2.5 text-right align-top">
                  {r.status === "open" ? (
                    <Button size="sm" variant="pri" onClick={() => setStatus(r.id, "done")}>Mark done</Button>
                  ) : (
                    <Button size="sm" variant="ghost" onClick={() => setStatus(r.id, "open")}>Reopen</Button>
                  )}
                </td>
              </tr>
            ))}
            {rows.length === 0 ? (
              <tr>
                <td colSpan={5} className="px-3.5 py-8 text-center text-[13px] text-mute">Nothing here.</td>
              </tr>
            ) : null}
          </tbody>
        </table>
      </div>
    </>
  );
}
