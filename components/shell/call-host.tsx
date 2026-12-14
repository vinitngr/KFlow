"use client";

import { useEffect, useState } from "react";
import { useKFlow } from "@/hooks/use-kflow";
import { cn } from "@/lib/cn";
import { first, ini } from "@/lib/utils";
import { Icon } from "@/components/ui/icons";

const LINES: ["cu" | "me", string][] = [
  ["cu", "Hi, yes — I just saw the refund email."],
  ["me", "Thanks for picking up. The refund is approved; it settles to your card in 2–4 hours."],
  ["cu", "And the missing module? Will it be added?"],
  ["me", "It ships with the next cohort — you'll get access automatically, no extra charge."],
  ["cu", "Okay, that works. Thanks for calling!"],
];

const fmt = (s: number) => `${String(Math.floor(s / 60)).padStart(2, "0")}:${String(s % 60).padStart(2, "0")}`;

export function CallHost() {
  const { call, chatById, endCall } = useKFlow();
  const [phase, setPhase] = useState<"ringing" | "live">("ringing");
  const [elapsed, setElapsed] = useState(0);
  const [muted, setMuted] = useState(false);
  const [turn, setTurn] = useState(0);

  useEffect(() => {
    if (!call) return;
    setPhase("ringing");
    setElapsed(0);
    setTurn(0);
    setMuted(false);
    const t = setTimeout(() => setPhase("live"), 2600);
    return () => clearTimeout(t);
  }, [call?.chatId]); // eslint-disable-line react-hooks/exhaustive-deps

  useEffect(() => {
    if (phase !== "live" || !call) return;
    const timer = setInterval(() => setElapsed((e) => e + 1), 1000);
    const script = setInterval(() => setTurn((t) => Math.min(t + 1, LINES.length)), 3400);
    return () => {
      clearInterval(timer);
      clearInterval(script);
    };
  }, [phase, call?.chatId]); // eslint-disable-line react-hooks/exhaustive-deps

  if (!call) return null;
  const chat = chatById(call.chatId);
  if (!chat) return null;

  const name = first(chat.name);

  return (
    <div className="fixed inset-0 z-[55] flex items-center justify-center bg-[rgba(9,30,66,.7)] p-5">
      <div className="w-full max-w-[400px] animate-[pop_.15s_ease-out] overflow-hidden rounded-2xl bg-nav text-white shadow-modal">
        <div className="flex items-center gap-2.5 px-5 pt-4">
          <span className="font-mono text-[11px] text-[#7f93b5]">{chat.id}</span>
          <span className={cn("rounded-full px-2 py-0.5 text-[10px] font-semibold tracking-[0.08em] uppercase", phase === "live" ? "bg-live/15 text-live" : "bg-amber/15 text-amber")}>
            {phase === "live" ? "Live" : "Ringing"}
          </span>
          <span className="ml-auto text-[11px] text-[#7f93b5]">Kipps Voice</span>
        </div>

        <div className="flex flex-col items-center px-5 pt-5 pb-3">
          <span className="relative">
            {phase === "ringing" ? <span className="absolute inset-0 animate-ping rounded-full bg-[#388bff]/30" /> : null}
            <span className="relative grid h-16 w-16 place-items-center rounded-full bg-[#1e3a66] text-lg font-semibold text-[#cfe0ff]">
              {ini(chat.name)}
            </span>
          </span>
          <b className="mt-3 text-[15px] font-semibold">{chat.name}</b>
          <span className="text-xs text-[#7f93b5]">{chat.phone}</span>
          <span className="mt-1.5 rounded-md bg-white/5 px-2 py-1 text-[10.5px] text-[#9fb0cc]">
            Your browser mic → {chat.phone} · bridged by Kipps Voice
          </span>
          <span className="mt-3 font-mono text-2xl tabular-nums">{phase === "live" ? fmt(elapsed) : "00:00"}</span>
          {muted ? <span className="mt-1 text-[11px] font-medium text-amber">Mic muted</span> : null}
        </div>

        <div className="mx-5 h-[168px] overflow-auto rounded-lg bg-white/5 p-3" id="call-transcript">
          <div className="mb-1.5 text-[10px] font-semibold tracking-[0.08em] text-[#5e7396] uppercase">Live transcript</div>
          {phase === "ringing" ? (
            <div className="py-6 text-center text-xs text-[#7f93b5]">Connecting… transcript appears once they pick up</div>
          ) : (
            <div className="grid gap-1.5">
              {LINES.slice(0, turn).map(([role, text], i) => (
                <div key={i} className={cn("max-w-[88%] rounded-[10px] px-2.5 py-1.5 text-[12px] leading-relaxed", role === "cu" ? "justify-self-start bg-white/10 text-[#e6eefb]" : "justify-self-end bg-[#388bff]/25 text-[#dbe9ff]")}>
                  <small className="mb-0.5 block text-[9.5px] font-semibold tracking-[0.05em] uppercase opacity-70">{role === "cu" ? name : "You"}</small>
                  {text}
                </div>
              ))}
              {turn < LINES.length ? <div className="text-[11px] text-[#7f93b5]">listening…</div> : null}
            </div>
          )}
        </div>

        <div className="flex items-center justify-center gap-3 px-5 py-4">
          <button
            onClick={() => setMuted((m) => !m)}
            className={cn("grid h-11 w-11 place-items-center rounded-full border transition-colors", muted ? "border-amber bg-amber/20 text-amber" : "border-white/15 text-[#cfe0ff] hover:bg-white/10")}
            aria-label="Toggle mute"
          >
            <Icon name="mic" size={18} />
          </button>
          <button
            onClick={() => endCall(phase === "ringing")}
            className="flex h-11 flex-1 items-center justify-center gap-2 rounded-full bg-danger text-[13px] font-semibold text-page transition-colors hover:bg-danger-strong"
          >
            <Icon name="call" size={15} />
            {phase === "ringing" ? "Cancel" : "End call"}
          </button>
        </div>
      </div>
    </div>
  );
}
