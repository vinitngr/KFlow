"use client";

import { ContactDetail } from "@/components/ui/contact-detail";
import { useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import { useKFlow } from "@/hooks/use-kflow";
import { useAuth } from "@/hooks/use-auth";
import { useConfirm } from "@/hooks/use-confirm";
import { launchStatus, sendCourseLaunch } from "@/lib/demand-api";
import { canManageTeam } from "@/lib/roles";
import { LaunchRecipientPicker } from "@/components/course/launch-recipient-picker";
import { DSTATE, DSTEPS } from "@/lib/mock-data";
import { Spark } from "@/components/charts";
import { Button, Lozenge, Pill, type Tone } from "@/components/ui/primitives";
import { inr } from "@/lib/utils";
import { ModalBody, ModalFooter, ModalHead } from "./modal-parts";
import type { DemandEntry } from "@/lib/types";

function when(iso: string): string {
  return new Date(iso).toLocaleString("en-US", {
    month: "short",
    day: "numeric",
    hour: "numeric",
    minute: "2-digit",
  });
}

function entryDetail(entry: DemandEntry): string {
  const parts: string[] = [];
  if (entry.askedTopic) parts.push(`“${entry.askedTopic}”`);
  if (entry.format) parts.push(entry.format);
  if (entry.level) parts.push(entry.level);
  if (entry.budgetMin != null || entry.budgetMax != null) {
    const lo = entry.budgetMin != null ? inr(entry.budgetMin) : "?";
    const hi = entry.budgetMax != null ? inr(entry.budgetMax) : "?";
    parts.push(`${lo} – ${hi}`);
  }
  if (entry.notes) parts.push(entry.notes);
  return parts.join(" · ");
}

const INTEREST_TONE: Record<string, Tone> = {
  high: "success",
  warm: "warn",
  casual: "neutral",
};

function EntryRow({ entry }: { entry: DemandEntry }) {
  const verified = Boolean(entry.contactId);
  const name = entry.learnerName && entry.learnerName !== entry.phone ? entry.learnerName : null;
  return (
    <div className="mb-[7px] rounded-md border border-line px-3 py-2 text-[12.5px] text-ink-2">
      <div className="flex items-center justify-between gap-3">
        <span className="flex min-w-0 items-center gap-1.5">
          {verified ? (
            <>
              <b className="truncate font-semibold text-ink">{name || (entry.phone ? <ContactDetail value={entry.phone} kind="phone" /> : "Contact")}</b>
              {name && entry.phone ? <span className="font-mono text-[11px] text-mute"><ContactDetail value={entry.phone} kind="phone" /></span> : null}
              <Lozenge tone="success">verified</Lozenge>
            </>
          ) : (
            <b className="truncate font-semibold text-mute">{entry.phone ? <ContactDetail value={entry.phone} kind="phone" /> : "Learner"}</b>
          )}
          {entry.askCount > 1 ? <Lozenge tone="brand">{entry.askCount}× asked</Lozenge> : null}
          <Lozenge tone={INTEREST_TONE[entry.interestLevel] ?? "neutral"}>{entry.interestLevel} interest</Lozenge>
        </span>
        <span className="shrink-0 text-[11px] text-mute">{when(entry.createdAt)}</span>
      </div>
      {verified && entry.email ? <div className="mt-0.5 text-[11px] text-mute"><ContactDetail value={entry.email} kind="email" /></div> : null}
      <div className="mt-0.5 text-xs text-mute">{entryDetail(entry) || "No extra details provided"}</div>
    </div>
  );
}

export function DemandModal({ id }: { id: string }) {
  const router = useRouter();
  const { user } = useAuth();
  const { dById, cById, dStatus, dDismiss, courseActions, closeModal, toast } = useKFlow();
  const { confirm, dialog } = useConfirm();
  const d = dById(id);
  const [selected, setSelected] = useState<string[]>([]);
  const [statuses, setStatuses] = useState<Record<string, string>>({});
  const [earlyBirdUntil, setEarlyBirdUntil] = useState("");
  const [sending, setSending] = useState(false);
  const [statusError, setStatusError] = useState("");
  useEffect(() => {
    if (!d?.course || d.status !== "live") return;
    let active = true;
    launchStatus(d.course).then((next) => {
      if (!active) return;
      setStatuses(next);
      setSelected([]);
    }).catch((error) => { if (active) setStatusError(error instanceof Error ? error.message : "Could not load delivery status"); });
    return () => { active = false; };
  }, [d?.course, d?.status, d?.entries]);
  if (!d) return null;

  async function handleSend() {
    if (!d?.course || !selected.length || !earlyBirdUntil || sending) return;
    setSending(true);
    try {
      const result = await sendCourseLaunch(d.course, selected, earlyBirdUntil);
      const next = await launchStatus(d.course);
      setStatuses(next);
      setSelected([]);
      toast("Launch requests submitted", `${result.accepted} accepted · ${result.uncertain} need review`);
    } catch (error) {
      toast("Could not send launch", error instanceof Error ? error.message : "Please try again.");
    } finally {
      setSending(false);
    }
  }

  async function handleDismiss() {
    if (!d) return;
    const ok = await confirm({
      title: `Dismiss "${d.topic}"?`,
      message: "The demand topic, its asks and its wishlist tag are deleted. This can't be undone.",
      confirmLabel: "Dismiss demand",
      danger: true,
    });
    if (!ok) return;
    await dDismiss(d.id);
  }

  const step = DSTATE[d.status][2];
  const course = d.course ? cById(d.course) : undefined;
  const firstAsk = d.entries.length ? d.entries[d.entries.length - 1].createdAt : d.createdAt;

  return (
    <>
      <ModalHead id={d.id} status="AI_TRIAGE" label={DSTATE[d.status][0]} />
      <ModalBody>
        <div className="flex items-start justify-between gap-4">
          <h2 className="text-lg leading-snug font-semibold tracking-[-0.01em]">{d.topic}</h2>
          <span className="text-2xl font-bold tracking-[-0.02em] whitespace-nowrap">
            {d.asks}
            <small className="text-xs font-medium text-mute"> asks</small>
          </span>
        </div>
        <div className="my-[10px] mb-[18px] flex flex-wrap items-center gap-1.5">
          <Lozenge tone={d.category === "Tech" ? "brand" : "accent"}>{d.category}</Lozenge>
          <Lozenge tone="neutral">{d.mode}</Lozenge>
          <Pill tone={d.trendPct > 0 ? "success" : "neutral"}>{d.trendPct > 0 ? "+" : ""}{d.trendPct}% this week</Pill>
        </div>

        <div className="my-1.5 mb-5 flex">
          {DSTEPS.map((s, i) => (
            <div
              key={s}
              className={`relative flex-1 pt-5 text-center text-[11px] ${i < step ? "font-medium text-ink-2 before:bg-success after:bg-success" : "text-mute before:bg-line-2 after:bg-line-2"} before:absolute before:top-[5px] before:left-1/2 before:z-[1] before:h-2.5 before:w-2.5 before:-translate-x-1/2 before:rounded-full after:absolute after:top-[9px] after:-left-1/2 after:h-0.5 after:w-full first:after:hidden`}
            >
              {s}
            </div>
          ))}
        </div>

        <dl className="my-[18px] grid grid-cols-2 gap-x-5 gap-y-3 rounded-lg bg-col px-4 py-3.5">
          <div>
            <dt className="text-[11px] font-medium text-mute">Waitlist</dt>
            <dd className="text-[13px] font-medium">{d.waitlistCount} verified learners</dd>
          </div>
          <div>
            <dt className="text-[11px] font-medium text-mute">7-day graph</dt>
            <dd className="flex h-[18px] items-center gap-2">
              {d.spark.length > 1 ? <Spark values={d.spark} color="var(--color-brand)" /> : <span className="text-[13px] font-medium">—</span>}
              <span className={`text-xs font-semibold ${d.trendPct > 0 ? "text-success" : "text-mute"}`}>{d.trendPct > 0 ? "+" : ""}{d.trendPct}%</span>
            </dd>
          </div>
          <div><dt className="text-[11px] font-medium text-mute">Suggested price</dt><dd className="text-[13px] font-medium">{d.price ? inr(d.price) : "—"}</dd></div>
          <div><dt className="text-[11px] font-medium text-mute">Potential revenue</dt><dd className="text-[13px] font-medium">{inr(d.potentialRevenue)}<small className="block font-mono text-[11.5px] font-normal text-mute">if everyone enrols</small></dd></div>
          <div><dt className="text-[11px] font-medium text-mute">Preferred format</dt><dd className="text-[13px] font-medium">{d.format ?? "Not specified"}</dd></div>
          <div><dt className="text-[11px] font-medium text-mute">Level</dt><dd className="text-[13px] font-medium">{d.level ?? "Not specified"}</dd></div>
          <div><dt className="text-[11px] font-medium text-mute">Budget</dt><dd className="text-[13px] font-medium">{d.budgetMin != null || d.budgetMax != null ? `${d.budgetMin != null ? inr(d.budgetMin) : "?"} – ${d.budgetMax != null ? inr(d.budgetMax) : "?"}` : "Not specified"}</dd></div>
          <div><dt className="text-[11px] font-medium text-mute">Timeline</dt><dd className="text-[13px] font-medium">{when(firstAsk)} → {when(d.updatedAt)}</dd></div>
        </dl>

        {d.status !== "live" ? (
          <div className="mb-5">
            <div className="mb-2 flex justify-between text-[11px] font-semibold tracking-[0.07em] text-mute uppercase">
              <span>Demand entries · {d.entries.length}</span>
              <span className="font-normal normal-case tracking-normal">name resolves from contacts by phone</span>
            </div>
            {d.entries.map((entry) => <EntryRow key={entry.id} entry={entry} />)}
            {d.entries.length === 0 ? (
              <div className="rounded-md border border-dashed border-line-2 px-3 py-2.5 text-xs text-mute">No entries yet.</div>
            ) : null}
          </div>
        ) : null}

        {d.status === "live" && d.course ? (
          <div className="mb-5 space-y-4">
            <div>
              <h3 className="text-[15px] font-semibold">Launch announcement</h3>
              <p className="mt-1 text-[12px] text-mute">Choose the learners to invite. Previously attempted sends stay out of the list.</p>
            </div>
            {statusError ? <p className="text-xs text-warn">{statusError}</p> : (
              <LaunchRecipientPicker entries={d.entries} selected={selected} onChange={setSelected} statuses={statuses} />
            )}
            <div className="flex flex-wrap items-end justify-between gap-4 rounded-lg bg-col/50 p-4">
              <label className="block min-w-[200px] text-[12px] font-medium text-ink-2">Early-bird price ends
                <input type="date" value={earlyBirdUntil} min={new Date().toISOString().slice(0, 10)} onChange={(event) => setEarlyBirdUntil(event.target.value)} className="mt-1.5 block h-[34px] w-full rounded-md border border-line-2 bg-card px-2.5 text-[12.5px] text-ink focus:border-brand" />
              </label>
              {user && canManageTeam(user.role) ? <Button variant="pri" disabled={sending || !!statusError || !selected.length || !earlyBirdUntil} onClick={() => void handleSend()}>{sending ? "Sending…" : `Send to ${selected.length} selected`}</Button> : null}
              <p className="w-full text-[11.5px] leading-relaxed text-mute">The template uses the course banner, current price, and each learner’s requested topic.</p>
            </div>
            {Object.values(statuses).length ? <p className="text-[12px] text-mute">{Object.values(statuses).filter((s) => s === "accepted").length} accepted by Kipps · {Object.values(statuses).filter((s) => s !== "accepted").length} need review</p> : null}
          </div>
        ) : null}
      </ModalBody>

      <ModalFooter>
        {d.status === "detected" ? (
          <>
            <Button variant="ghost" onClick={() => void handleDismiss()}>Dismiss</Button>
            <span className="mr-auto" />
            <Button variant="pri" onClick={() => void dStatus(d.id, "considering")}>Review this idea</Button>
          </>
        ) : d.status === "considering" ? (
          <>
            <Button variant="ghost" onClick={() => void handleDismiss()}>Dismiss</Button>
            <span className="mr-auto" />
            <Button variant="pri" onClick={() => { closeModal(); router.push(`/courses/new?demand=${encodeURIComponent(d.id)}`); }}>Create course</Button>
          </>
        ) : d.status === "building" ? (
          <>
            <span className="mr-auto text-xs text-mute">{course ? `${course.title} is a draft` : d.course ? "Draft course linked" : "Draft course"}</span>
            {d.course ? <Button onClick={() => router.push(`/courses/${d.course}`)}>Open draft</Button> : null}
            {d.course ? (
              <Button variant="pri" onClick={() => void courseActions.publishCourse(d.course!)}>Publish course</Button>
            ) : null}
          </>
        ) : (
          <span className="mr-auto font-medium text-success">Course live · notifications available above</span>
        )}
      </ModalFooter>
      {dialog}
    </>
  );
}
