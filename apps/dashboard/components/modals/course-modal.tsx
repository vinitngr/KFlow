"use client";

import { useState } from "react";
import { useKFlow } from "@/hooks/use-kflow";
import { funnel, learnersOf } from "@/lib/mock-data";
import { Button, Lozenge, Pill, Panel } from "@/components/ui/primitives";
import { inr } from "@/lib/utils";
import { ModalBody, ModalFooter, ModalHead } from "./modal-parts";

const DIST_COLORS = ["#E0A458", "#F5C77E", "var(--color-match-line)", "var(--color-success)"];
const LEGEND = ["0–25%", "25–50%", "50–75%", "Finished"];

export function CourseModal({ id }: { id: string }) {
  const { form, fset, saveCourse, closeModal, cById, dById, publishCourse, nudge, addCourseFile, removeCourseFile, toast } = useKFlow();
  const [ask, setAsk] = useState("");
  const [answer, setAnswer] = useState<string | null>(null);
  const [fileName, setFileName] = useState("");
  const [fileKind, setFileKind] = useState("Syllabus");

  if (form?.k === "course") {
    const d = form.draft;
    return (
      <>
        <ModalHead id="NEW" status="AI_TRIAGE" label="Draft" />
        <ModalBody>
          <h2 className="text-lg font-semibold tracking-[-0.01em]">Create course</h2>
          <p className="mt-1 mb-[18px] text-[13px] text-mute">
            {d.demand ? "Pre-filled from a demand signal. " : ""}It stays a draft until you publish.
          </p>

          <div className="mb-3.5 grid gap-[5px]">
            <label className="text-xs font-semibold text-ink-2">Title</label>
            <input className="h-9 rounded-md border border-line-2 px-2.5 text-[13px] outline-none focus:border-brand focus:ring-2 focus:ring-brand-bg" value={d.title} onChange={(e) => fset("title", e.target.value)} placeholder="e.g. Advanced Rust" />
          </div>

          <div className="grid grid-cols-2 gap-3">
            <div className="grid gap-[5px]">
              <label className="text-xs font-semibold text-ink-2">Category</label>
              <select className="h-9 rounded-md border border-line-2 bg-card px-2.5 text-[13px] outline-none focus:border-brand focus:ring-2 focus:ring-brand-bg" value={d.cat} onChange={(e) => fset("cat", e.target.value)}>
                {["Tech", "Non-tech"].map((o) => <option key={o}>{o}</option>)}
              </select>
            </div>
            <div className="grid gap-[5px]">
              <label className="text-xs font-semibold text-ink-2">Format</label>
              <select className="h-9 rounded-md border border-line-2 bg-card px-2.5 text-[13px] outline-none focus:border-brand focus:ring-2 focus:ring-brand-bg" value={d.mode} onChange={(e) => fset("mode", e.target.value)}>
                {["Online", "Remote live"].map((o) => <option key={o}>{o}</option>)}
              </select>
            </div>
            <div className="grid gap-[5px]">
              <label className="text-xs font-semibold text-ink-2">Price (₹)</label>
              <input type="number" min="0" className="h-9 rounded-md border border-line-2 px-2.5 text-[13px] outline-none focus:border-brand focus:ring-2 focus:ring-brand-bg" value={d.price} onChange={(e) => fset("price", e.target.value)} />
            </div>
            <div className="grid gap-[5px]">
              <label className="text-xs font-semibold text-ink-2">Modules</label>
              <input type="number" min="1" className="h-9 rounded-md border border-line-2 px-2.5 text-[13px] outline-none focus:border-brand focus:ring-2 focus:ring-brand-bg" value={d.modules} onChange={(e) => fset("modules", e.target.value)} />
            </div>
          </div>

          <div className="mt-3.5 grid gap-[5px]">
            <label className="text-xs font-semibold text-ink-2">Short description</label>
            <textarea className="h-[72px] resize-y rounded-md border border-line-2 px-2.5 py-2 text-[13px] outline-none focus:border-brand focus:ring-2 focus:ring-brand-bg" value={d.desc} onChange={(e) => fset("desc", e.target.value)} />
          </div>
        </ModalBody>
        <ModalFooter>
          <Button onClick={closeModal}>Cancel</Button>
          <Button variant="pri" onClick={saveCourse}>Create draft</Button>
        </ModalFooter>
      </>
    );
  }

  const c = cById(id);
  if (!c) return null;
  const live = c.enrolled > 0;
  const fn = live ? funnel(c) : [];
  const L = live ? learnersOf(c) : [];
  const demand = c.demand ? dById(c.demand) : undefined;
  const files = c.files ?? [];
  const chunks = files.reduce((n, f) => n + f.chunks, 0);

  const runAsk = () => {
    if (!ask.trim()) {
      toast("Type a question first");
      return;
    }
    const ready = files.filter((f) => f.status === "indexed");
    if (!ready.length) {
      toast("No files indexed yet", "Upload the syllabus or notes first");
      return;
    }
    const top = ready.slice(0, 2);
    setAnswer(
      `${ask.trim()} — covered in ${top.map((f) => f.name).join(" and ")}. Top chunks matched (0.91, 0.86); the agent would answer from these.`
    );
  };

  const W = 640;
  const H = 130;
  const bw = W / (fn.length || 1);

  return (
    <>
      <ModalHead id={c.id} status={c.status === "Live" ? "COMPLETED" : "AI_TRIAGE"} label={c.status} />
      <ModalBody>
        <div className="flex items-start justify-between gap-4">
          <h2 className="text-lg leading-snug font-semibold tracking-[-0.01em]">{c.title}</h2>
          <span className="text-2xl font-bold tracking-[-0.02em] whitespace-nowrap">{inr(c.price)}</span>
        </div>
        <div className="my-[10px] mb-[18px] flex flex-wrap items-center gap-1.5">
          <Lozenge tone={c.cat === "Tech" ? "brand" : "accent"}>{c.cat}</Lozenge>
          <Lozenge tone="neutral">{c.mode}</Lozenge>
          <Lozenge tone="neutral">{c.modules} modules</Lozenge>
        </div>

        {live ? (
          <>
            <dl className="my-[18px] grid grid-cols-4 gap-x-5 gap-y-3 rounded-lg bg-col px-4 py-3.5">
              <div><dt className="text-[11px] font-medium text-mute">Learners</dt><dd className="text-[13px] font-medium">{c.enrolled}</dd></div>
              <div><dt className="text-[11px] font-medium text-mute">Avg progress</dt><dd className="text-[13px] font-medium">{c.prog}%</dd></div>
              <div><dt className="text-[11px] font-medium text-mute">Completion</dt><dd className="text-[13px] font-medium">{c.comp}%</dd></div>
              <div><dt className="text-[11px] font-medium text-mute">Rating</dt><dd className="text-[13px] font-medium">{c.rating.toFixed(1)} / 5</dd></div>
            </dl>

            <div className="mb-2 flex justify-between text-[11px] font-semibold tracking-[0.07em] text-mute uppercase"><span>Where learners are</span></div>
            <div className="my-1.5 flex h-3 gap-0.5 overflow-hidden rounded-md">
              {c.dist.map((v, i) => (
                <i key={i} className="block" style={{ width: `${v}%`, background: DIST_COLORS[i] }} title={`${v}%`} />
              ))}
            </div>
            <div className="mt-1.5 flex gap-3.5 text-[11.5px] text-mute">
              {LEGEND.map((l, i) => (
                <span key={l}><i className="mr-1 inline-block h-[9px] w-[9px] rounded-[2px]" style={{ background: DIST_COLORS[i] }} />{l} · {c.dist[i]}%</span>
              ))}
            </div>

            <div className="mt-[22px] mb-2 flex justify-between text-[11px] font-semibold tracking-[0.07em] text-mute uppercase">
              <span>Who reaches each module</span>
              <span className="tracking-normal text-warn normal-case">Biggest drop at M{c.drop.m}: {c.drop.name}</span>
            </div>
            <svg viewBox={`0 0 ${W} ${H + 20}`} width="100%" role="img" aria-label="Learners reaching each module">
              {fn.map((v, i) => {
                const h = (H * v) / 100;
                const hot = i === c.drop.m - 1;
                return (
                  <g key={i}>
                    <rect x={i * bw + 4} y={H - h} width={bw - 8} height={h} rx="3" fill={hot ? "var(--color-amber)" : "var(--color-brand-bg)"}>
                      <title>{`Module ${i + 1}: ${v}% reach it`}</title>
                    </rect>
                    <text x={i * bw + bw / 2} y={H + 14} textAnchor="middle" fontSize="10" fill="var(--color-mute)">M{i + 1}</text>
                  </g>
                );
              })}
            </svg>

            <div className="mt-[22px] mb-2 flex justify-between text-[11px] font-semibold tracking-[0.07em] text-mute uppercase">
              <span>Learners who need attention first</span>
              <span className="tracking-normal normal-case">{c.stalled} stalled over 7 days</span>
            </div>
            <Panel className="border-0 p-0">
              <table className="w-full border-collapse overflow-hidden rounded-lg border border-line text-[13px]">
                <thead>
                  <tr>
                    <th className="bg-col px-3.5 py-2 text-left text-[11px] font-semibold tracking-[0.06em] text-mute uppercase">Learner</th>
                    <th className="bg-col px-3.5 py-2 text-left text-[11px] font-semibold tracking-[0.06em] text-mute uppercase">Progress</th>
                    <th className="bg-col px-3.5 py-2 text-left text-[11px] font-semibold tracking-[0.06em] text-mute uppercase">Last active</th>
                  </tr>
                </thead>
                <tbody>
                  {L.map((l) => (
                    <tr key={l.n} className="border-t border-line">
                      <td className="px-3.5 py-2.5">{l.n}</td>
                      <td className="w-[42%] px-3.5 py-2.5">
                        <div className="flex items-center gap-2.5 text-xs">
                          <span className="block h-2 flex-1 overflow-hidden rounded bg-col">
                            <i className={`block h-full rounded ${l.p >= 70 ? "bg-success" : l.d >= 7 ? "bg-amber" : "bg-brand"}`} style={{ width: `${l.p}%` }} />
                          </span>
                          <em className="w-8 text-right font-mono text-[11px] not-italic text-mute">{l.p}%</em>
                        </div>
                      </td>
                      <td className="px-3.5 py-2.5 font-mono text-xs whitespace-nowrap text-mute">{l.d === 0 ? "today" : `${l.d} days ago`}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </Panel>
            <div className="h-[18px]" />
          </>
        ) : (
          <div className="mb-[18px] rounded-lg border border-dashed border-line-2 px-3 py-2.5 text-xs text-mute">
            <b className="font-semibold text-ink-2">Draft.</b> No learners yet.{" "}
            {demand ? `${demand.wait} people are waiting for this course and will be notified on publish.` : "Publish it when content is ready."}
          </div>
        )}

        <div className="mb-2 flex justify-between text-[11px] font-semibold tracking-[0.07em] text-mute uppercase">
          <span>Knowledge (RAG)</span>
          <span className="font-mono tracking-normal">{files.length} files · {chunks} chunks</span>
        </div>
        <p className="mb-2.5 text-xs text-mute">
          Files here feed KFlow’s own RAG — the AI answers course questions from these chunks. Backend will expose <span className="font-mono">POST /api/courses/{c.id}/ask</span> with the question and use these files for retrieval.
        </p>
        {files.length ? (
          <table className="mb-2 w-full border-collapse overflow-hidden rounded-lg border border-line">
            <thead>
              <tr>
                <th className="bg-col px-3 py-2 text-left text-[11px] font-semibold tracking-[0.06em] text-mute uppercase">File</th>
                <th className="bg-col px-3 py-2 text-left text-[11px] font-semibold tracking-[0.06em] text-mute uppercase">Kind</th>
                <th className="bg-col px-3 py-2 text-left text-[11px] font-semibold tracking-[0.06em] text-mute uppercase">Size</th>
                <th className="bg-col px-3 py-2 text-left text-[11px] font-semibold tracking-[0.06em] text-mute uppercase">Chunks</th>
                <th className="bg-col px-3 py-2 text-left text-[11px] font-semibold tracking-[0.06em] text-mute uppercase">Status</th>
                <th className="bg-col px-3 py-2" />
              </tr>
            </thead>
            <tbody>
              {files.map((f) => (
                <tr key={f.id} className="border-t border-line">
                  <td className="px-3 py-2 font-mono text-xs text-ink-2">{f.name}</td>
                  <td className="px-3 py-2 text-[13px]">{f.kind}</td>
                  <td className="px-3 py-2 font-mono text-xs text-mute">{f.size}</td>
                  <td className="px-3 py-2 font-mono text-xs text-mute">{f.chunks || "—"}</td>
                  <td className="px-3 py-2">
                    <Pill tone={f.status === "indexed" ? "success" : "warn"}>{f.status === "indexed" ? "Indexed" : "Indexing…"}</Pill>
                  </td>
                  <td className="px-3 py-2 text-right">
                    <Button size="sm" variant="ghost" onClick={() => removeCourseFile(c.id, f.id)}>Remove</Button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        ) : (
          <div className="mb-2 rounded-lg border border-dashed border-line-2 px-3 py-2.5 text-xs text-mute">
            No files yet — upload the syllabus, notes or an FAQ so the AI can answer questions about this course.
          </div>
        )}

        <div className="mb-3 flex flex-wrap items-center gap-2">
          <input
            value={fileName}
            onChange={(e) => setFileName(e.target.value)}
            placeholder="file name e.g. cohort-schedule.pdf"
            className="h-[30px] min-w-[180px] flex-1 rounded-md border border-line-2 px-2 text-[12.5px] outline-none focus:border-brand focus:ring-2 focus:ring-brand-bg"
          />
          <select
            value={fileKind}
            onChange={(e) => setFileKind(e.target.value)}
            className="h-[30px] rounded-md border border-line-2 bg-card px-2 text-[12.5px] outline-none focus:border-brand focus:ring-2 focus:ring-brand-bg"
          >
            {["Syllabus", "Notes", "FAQ", "Slides", "Policy"].map((k) => (
              <option key={k} value={k}>{k}</option>
            ))}
          </select>
          <Button size="sm" onClick={() => { addCourseFile(c.id, fileName, fileKind); setFileName(""); }}>+ Add file</Button>
        </div>

        <div className="mb-3 flex flex-wrap items-center gap-2">
          <input
            value={ask}
            onChange={(e) => setAsk(e.target.value)}
            placeholder="Try: what does module 7 cover?"
            className="h-[30px] min-w-[200px] flex-1 rounded-md border border-line-2 px-2 text-[12.5px] outline-none focus:border-brand focus:ring-2 focus:ring-brand-bg"
          />
          <Button size="sm" variant="pri" onClick={runAsk}>Test retrieval</Button>
        </div>
        {answer ? (
          <div className="mb-[18px] rounded-lg border border-dashed border-line-2 px-3 py-2.5 text-xs text-mute">
            <b className="font-semibold text-ink-2">RAG answer</b> · sources:{" "}
            <span className="font-mono">{files.filter((f) => f.status === "indexed").slice(0, 2).map((f) => f.name).join(", ") || "—"}</span>
            <br />
            {answer}
          </div>
        ) : null}
      </ModalBody>

      <ModalFooter>
        {live ? (
          <Button onClick={() => nudge(c.id)}>Nudge {c.stalled} stalled learners</Button>
        ) : (
          <Button variant="pri" onClick={() => publishCourse(c.id)}>Publish{demand ? " and notify waitlist" : ""}</Button>
        )}
      </ModalFooter>
    </>
  );
}
