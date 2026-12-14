"use client";

import { useState } from "react";
import { useKFlow } from "@/hooks/use-kflow";
import { SKILLS, TAGC } from "@/lib/mock-data";
import type { Chat } from "@/lib/types";
import type { Tone } from "@/components/ui/primitives";
import { Avatar, Button, Lozenge, Pill, Toggle } from "@/components/ui/primitives";
import { SettingRow, SettingsBody, SettingsCard, SettingsHead } from "@/components/ui/settings";
import { cn } from "@/lib/cn";

export function EscalationPanel() {
  const { data, rankFor, setSla, addRule, removeRule, setSetting, toast } = useKFlow();
  const [simTags, setSimTags] = useState<string[]>(["Refund"]);
  const [newTag, setNewTag] = useState("");
  const [newSla, setNewSla] = useState("15");

  const allTags = Array.from(new Set([...SKILLS, ...data.rules.map((r) => r.tag)]));
  const fake = { tags: simTags, priority: "Normal", id: "SIM" } as Chat;
  const rk = simTags.length ? rankFor(fake) : [];
  const best = rk.find((x) => !x.ex);

  const flow = [
    { own: "Kipps.ai", title: "WhatsApp workflow", text: "Customer messages arrive and the bot replies", partner: true },
    { own: "KFlow", title: "AI layer", text: "Summarise, tag, detect intent and mood", partner: false },
    { own: "KFlow", title: "Link and learn", text: "Attach refunds, log unmet course demand", partner: false },
    { own: "KFlow", title: "Escalate", text: "Best active person by skill and load", partner: false },
    { own: "KFlow", title: "Email", text: "Teammate gets the summary and a grab link", partner: false },
    { own: "Kipps.ai", title: "Inbox", text: "They grab it here, then chat in Kipps", partner: true },
  ];

  return (
    <>
      <SettingsCard>
        <SettingsHead title="Escalation behaviour" desc="Applies to every chat the AI hands over to the team. Each escalation is logged on the Activity page." />
        <SettingsBody>
          <SettingRow title="Auto re-route on missed SLA" desc="If nobody grabs a chat in time, email the next best person.">
            <Toggle on={data.settings.reroute} onClick={() => setSetting("reroute", !data.settings.reroute)} />
          </SettingRow>
          <SettingRow title="Tell the customer when a person joins" desc="Sends a short WhatsApp message when someone grabs the chat.">
            <Toggle on={data.settings.welcome} onClick={() => setSetting("welcome", !data.settings.welcome)} />
          </SettingRow>
        </SettingsBody>
      </SettingsCard>

      <div className="mt-4 grid gap-4 xl:grid-cols-[minmax(0,1fr)_minmax(0,1.15fr)]">
        <SettingsCard>
          <SettingsHead title="Escalation simulator" desc="Pick what a chat is about to see who would get the email." />
          <div className="px-5 py-4">
            <div className="mb-3 flex flex-wrap gap-1.5">
              {allTags.map((tag) => {
                const on = simTags.includes(tag);
                return (
                  <button
                    key={tag}
                    onClick={() => setSimTags((prev) => (prev.includes(tag) ? prev.filter((x) => x !== tag) : [...prev, tag]))}
                    className={cn(
                      "h-7 rounded-full border px-2.5 text-[12px] font-medium transition-colors",
                      on ? "border-brand/40 bg-brand-bg text-brand-dark" : "border-line-2 bg-card text-ink-2 hover:border-line-2 hover:bg-col"
                    )}
                  >
                    {tag}
                  </button>
                );
              })}
            </div>

            {rk.length ? (
              <div className="divide-y divide-line overflow-hidden rounded-lg border border-line">
                {rk.map((x) => {
                  const winner = x.m.id === best?.m.id;
                  return (
                    <div key={x.m.id} className={cn("flex items-center gap-2.5 px-3 py-2.5 text-[13px]", x.ex ? "bg-col opacity-55" : winner ? "bg-match" : "")}>
                      <Avatar name={x.m.name} hue={x.m.hue} size="sm" />
                      <span className="min-w-0 flex-1">
                        <span className="flex items-center gap-1.5">
                          <b className="truncate font-semibold">{x.m.name}</b>
                          {winner ? <Pill tone="success">Would get the email</Pill> : null}
                        </span>
                        <small className="block truncate text-[11.5px] text-mute">
                          {x.ex ? x.ex : `${x.hit.length ? x.hit.join(", ") : "No skill match"} · ${x.l}/${x.m.cap} chats · ${x.m.rating.toFixed(1)}★`}
                        </small>
                      </span>
                      <span className="font-mono text-xs text-ink-2">{x.ex ? "skipped" : x.score}</span>
                    </div>
                  );
                })}
              </div>
            ) : (
              <div className="rounded-lg border border-dashed border-line-2 py-6 text-center text-[12.5px] text-mute">Pick at least one topic</div>
            )}

            <div className="mt-3 rounded-lg bg-col px-3 py-2.5 text-xs leading-relaxed text-mute">
              <b className="font-semibold text-ink-2">Score</b> = 55 skill match + 25 free capacity + 20 rating. Inactive, full or already-tried teammates are skipped. If nobody matches, the admin lead gets a boost.
            </div>
          </div>
        </SettingsCard>

        <SettingsCard>
          <SettingsHead title="Escalation rules" desc="How long someone has to pick up before KFlow emails the next best person." />
          <div className="px-5 pt-4">
            <div className="-mx-1 overflow-x-auto px-1">
              <table className="w-full border-collapse text-left">
                <thead>
                  <tr>
                    <th className="bg-col px-3 py-2 text-[11px] font-semibold tracking-[0.06em] text-mute uppercase">Topic / tag</th>
                    <th className="bg-col px-3 py-2 text-[11px] font-semibold tracking-[0.06em] text-mute whitespace-nowrap uppercase">Pick up within</th>
                    <th className="bg-col px-3 py-2 text-[11px] font-semibold tracking-[0.06em] text-mute whitespace-nowrap uppercase">Covered by</th>
                    <th className="bg-col px-3 py-2" />
                  </tr>
                </thead>
                <tbody>
                  {data.rules.map((r) => (
                    <tr key={r.tag} className="border-t border-line">
                      <td className="px-3 py-2 text-[13px]"><Lozenge tone={(TAGC[r.tag] ?? "neutral") as Tone}>{r.tag}</Lozenge></td>
                      <td className="px-3 py-2 text-[13px] whitespace-nowrap">
                        <input
                          type="number"
                          min="1"
                          max="600"
                          defaultValue={r.sla}
                          onBlur={(e) => setSla(r.tag, Number(e.target.value))}
                          className="h-[30px] w-16 rounded-md border border-line-2 bg-card px-2 text-[12.5px] outline-none focus:border-brand focus:ring-2 focus:ring-brand-bg"
                        />{" "}
                        min
                      </td>
                      <td className="px-3 py-2 font-mono text-xs whitespace-nowrap text-mute">
                        {data.team.filter((m) => m.status === "active" && m.skills.includes(r.tag)).length} active
                      </td>
                      <td className="px-3 py-2 text-right">
                        {SKILLS.includes(r.tag) ? null : (
                          <Button size="sm" variant="ghost" onClick={() => removeRule(r.tag)}>Remove</Button>
                        )}
                      </td>
                    </tr>
                  ))}
                  <tr className="border-t border-line">
                    <td className="px-3 py-2">
                      <input
                        value={newTag}
                        onChange={(e) => setNewTag(e.target.value)}
                        placeholder="New topic e.g. Partnerships"
                        className="h-[30px] w-full min-w-[140px] rounded-md border border-line-2 bg-card px-2 text-[12.5px] outline-none placeholder:text-mute focus:border-brand focus:ring-2 focus:ring-brand-bg"
                      />
                    </td>
                    <td className="px-3 py-2 text-[13px] whitespace-nowrap">
                      <input
                        type="number"
                        min="1"
                        max="600"
                        value={newSla}
                        onChange={(e) => setNewSla(e.target.value)}
                        className="h-[30px] w-16 rounded-md border border-line-2 bg-card px-2 text-[12.5px] outline-none focus:border-brand focus:ring-2 focus:ring-brand-bg"
                      />{" "}
                      min
                    </td>
                    <td className="px-3 py-2 text-xs whitespace-nowrap text-mute">No one covers it yet</td>
                    <td className="px-3 py-2 text-right">
                      <Button
                        size="sm"
                        variant="pri"
                        onClick={() => {
                          if (!newTag.trim()) { toast("Give the topic a name"); return; }
                          addRule(newTag, Number(newSla) || 15);
                          setNewTag("");
                          setNewSla("15");
                        }}
                      >
                        Add tag
                      </Button>
                    </td>
                  </tr>
                </tbody>
              </table>
            </div>
            <p className="mt-3 pb-4 text-[12.5px] leading-relaxed text-mute">
              {data.settings.reroute ? "Auto re-route is on: if nobody grabs a chat within its SLA, KFlow emails the next best person." : "Auto re-route is off: chats stay with the first person emailed."} Every escalation is recorded on the Activity page.
            </p>
          </div>
        </SettingsCard>
      </div>

      <SettingsCard className="mt-4">
        <SettingsHead title="How a chat travels" desc="Kipps.ai owns the WhatsApp conversation. KFlow adds the brain on top." />
        <div className="flex flex-wrap items-stretch gap-2 px-5 py-4">
          {flow.map((f, i) => (
            <div key={f.title} className="flex min-w-[150px] flex-1 items-center gap-2">
              <div className={cn("flex-1 rounded-[10px] border px-3 py-[11px] text-xs", f.partner ? "border-dashed border-line bg-col text-mute" : "border-brand/30 bg-brand-bg text-mute")}>
                <div className={cn("mb-1 text-[10px] font-semibold tracking-[0.07em] uppercase", f.partner ? "" : "text-brand-dark")}>{f.own}</div>
                <b className="mb-0.5 block text-[12.5px] text-ink">{f.title}</b>
                {f.text}
              </div>
              {i < flow.length - 1 ? <span className="self-center text-base text-line-2">→</span> : null}
            </div>
          ))}
        </div>
      </SettingsCard>
    </>
  );
}
