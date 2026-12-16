"use client";

import { useRouter } from "next/navigation";
import { useKFlow } from "@/hooks/use-kflow";
import { useConfirm } from "@/hooks/use-confirm";
import { DSTATE, DSTEPS } from "@/lib/mock-data";
import { Spark } from "@/components/charts";
import { Button, Lozenge, Pill } from "@/components/ui/primitives";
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

function EntryRow({ entry }: { entry: DemandEntry }) {
  const verified = Boolean(entry.contactId);
  const name = entry.learnerName && entry.learnerName !== entry.phone ? entry.learnerName : null;
  return (
    <div className="mb-[7px] rounded-md border border-line px-3 py-2 text-[12.5px] text-ink-2">
      <div className="flex items-center justify-between gap-3">
        <span className="flex min-w-0 items-center gap-1.5">
          {verified ? (
            <>
              <b className="truncate font-semibold text-ink">{name || entry.phone || "Contact"}</b>
              {name && entry.phone ? <span className="font-mono text-[11px] text-mute">{entry.phone}</span> : null}
              <Lozenge tone="success">verified</Lozenge>
            </>
          ) : (
            <>
              <b className="font-semibold text-mute">Anonymous ask</b>
              <Lozenge tone="neutral">no number</Lozenge>
            </>
          )}
        </span>
        <span className="shrink-0 text-[11px] text-mute">{when(entry.createdAt)}</span>
      </div>
      {verified && entry.email ? <div className="mt-0.5 text-[11px] text-mute">{entry.email}</div> : null}
      <div className="mt-0.5 text-xs text-mute">{entryDetail(entry) || "No extra details provided"}</div>
    </div>
  );
}

export function DemandModal({ id }: { id: string }) {
  const router = useRouter();
  const { dById, cById, dStatus, dDismiss, courseActions } = useKFlow();
  const { confirm, dialog } = useConfirm();
  const d = dById(id);
  if (!d) return null;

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
  const verifiedEntries = d.entries.filter((entry) => Boolean(entry.contactId));
  const anonymousEntries = d.entries.filter((entry) => !entry.contactId);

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
            <dd className="text-[13px] font-medium">{d.waitlistCount} verified · {d.asks - d.waitlistCount} anonymous</dd>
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

        <div className="mb-2 flex justify-between text-[11px] font-semibold tracking-[0.07em] text-mute uppercase">
          <span>Verified demand · {verifiedEntries.length}</span>
          <span className="font-normal normal-case tracking-normal">name resolves from contacts by phone</span>
        </div>
        {verifiedEntries.map((entry) => <EntryRow key={entry.id} entry={entry} />)}
        {verifiedEntries.length === 0 ? (
          <div className="mb-[7px] rounded-md border border-dashed border-line-2 px-3 py-2.5 text-xs text-mute">No phone numbers given yet.</div>
        ) : null}

        <div className="mt-4 mb-2 flex justify-between text-[11px] font-semibold tracking-[0.07em] text-mute uppercase">
          <span>Anonymous asks · {anonymousEntries.length}</span>
          <span className="font-normal normal-case tracking-normal">topic only, no learner linked</span>
        </div>
        {anonymousEntries.map((entry) => <EntryRow key={entry.id} entry={entry} />)}
        {anonymousEntries.length === 0 ? (
          <div className="rounded-md border border-dashed border-line-2 px-3 py-2.5 text-xs text-mute">No anonymous asks.</div>
        ) : null}
        <div className="h-3.5" />

        <div className="mb-[18px] rounded-lg border border-dashed border-line-2 px-3 py-2.5 text-xs text-mute">
          <b className="font-semibold text-ink-2">When you publish</b> · the backend sends a WhatsApp and email to everyone on the waitlist and adds the course to the chat bot’s answers.
        </div>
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
            <Button variant="pri" onClick={() => router.push(`/courses/new?demand=${encodeURIComponent(d.id)}`)}>Create course</Button>
          </>
        ) : d.status === "building" ? (
          <>
            <span className="mr-auto text-xs text-mute">{course ? `${course.title} is a draft` : d.course ? "Draft course linked" : "Draft course"}</span>
            {d.course ? <Button onClick={() => router.push(`/courses/${d.course}`)}>Open draft</Button> : null}
            {d.course ? (
              <Button variant="pri" onClick={() => void courseActions.publishCourse(d.course!)}>Publish and notify {d.wait}</Button>
            ) : null}
          </>
        ) : (
          <span className="mr-auto font-medium text-success">Launched, waitlist notified</span>
        )}
      </ModalFooter>
      {dialog}
    </>
  );
}
