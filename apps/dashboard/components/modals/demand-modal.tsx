"use client";

import { useRouter } from "next/navigation";
import { useKFlow } from "@/hooks/use-kflow";
import { DSTATE, DSTEPS } from "@/lib/mock-data";
import { Button, Lozenge, Pill } from "@/components/ui/primitives";
import { inr } from "@/lib/utils";
import { ModalBody, ModalFooter, ModalHead } from "./modal-parts";

export function DemandModal({ id }: { id: string }) {
  const router = useRouter();
  const { dById, cById, dStatus, dDismiss, courseActions } = useKFlow();
  const d = dById(id);
  if (!d) return null;

  const step = DSTATE[d.status][2];
  const course = d.course ? cById(d.course) : undefined;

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
          <Lozenge tone={d.cat === "Tech" ? "brand" : "accent"}>{d.cat}</Lozenge>
          <Lozenge tone="neutral">{d.mode}</Lozenge>
          <Pill tone={d.trend > 0 ? "success" : "neutral"}>{d.trend > 0 ? "+" : ""}{d.trend}% this week</Pill>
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
          <div><dt className="text-[11px] font-medium text-mute">Waitlist</dt><dd className="text-[13px] font-medium">{d.wait} learners</dd></div>
          <div><dt className="text-[11px] font-medium text-mute">Suggested price</dt><dd className="text-[13px] font-medium">{inr(d.price)}</dd></div>
          <div><dt className="text-[11px] font-medium text-mute">Potential revenue</dt><dd className="text-[13px] font-medium">{inr(d.wait * d.price)}<small className="block font-mono text-[11.5px] font-normal text-mute">if everyone enrols</small></dd></div>
          <div><dt className="text-[11px] font-medium text-mute">Preferred format</dt><dd className="text-[13px] font-medium">{d.mode}</dd></div>
        </dl>

        <div className="mb-2 flex justify-between text-[11px] font-semibold tracking-[0.07em] text-mute uppercase"><span>AI read</span></div>
        <p className="mb-3.5 text-[13px] leading-relaxed text-ink-2">{d.ai}</p>

        <div className="mb-2 flex justify-between text-[11px] font-semibold tracking-[0.07em] text-mute uppercase"><span>What people said</span></div>
        {d.quotes.map((q, i) => (
          <div key={i} className="mb-[7px] border-l-[3px] border-line-2 py-0.5 pl-2.5 text-[12.5px] text-ink-2">{q}</div>
        ))}
        <div className="h-3.5" />

        <div className="mb-[18px] rounded-lg border border-dashed border-line-2 px-3 py-2.5 text-xs text-mute">
          <b className="font-semibold text-ink-2">When you publish</b> · the backend sends a WhatsApp and email to everyone on the waitlist and adds the course to the chat bot’s answers.
        </div>
      </ModalBody>

      <ModalFooter>
        {d.status === "detected" ? (
          <>
            <Button variant="ghost" onClick={() => dDismiss(d.id)}>Dismiss</Button>
            <span className="mr-auto" />
            <Button variant="pri" onClick={() => dStatus(d.id, "considering")}>Review this idea</Button>
          </>
        ) : d.status === "considering" ? (
          <>
            <Button variant="ghost" onClick={() => dDismiss(d.id)}>Dismiss</Button>
            <span className="mr-auto" />
            <Button variant="pri" onClick={() => router.push(`/courses/new?demand=${encodeURIComponent(d.id)}`)}>Create course</Button>
          </>
        ) : d.status === "building" ? (
          <>
            <span className="mr-auto text-xs text-mute">{course ? `${course.title} is a draft` : "Draft course"}</span>
            <Button onClick={() => router.push(`/courses/${d.course}`)}>Open draft</Button>
            <Button variant="pri" onClick={() => courseActions.publishCourse(d.course!)}>Publish and notify {d.wait}</Button>
          </>
        ) : (
          <span className="mr-auto font-medium text-success">Launched, waitlist notified</span>
        )}
      </ModalFooter>
    </>
  );
}
