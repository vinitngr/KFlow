"use client";

import { createContext, useContext, useEffect, useRef, useState, type ReactNode } from "react";
import { useRouter } from "next/navigation";
import type {
  Chat,
  Course,
  Demand,
  FormState,
  GroupKind,
  LogEntry,
  LogType,
  Member,
  ModalState,
  Refund,
  Settings,
} from "@/lib/types";
import {
  createInitialData,
  CTPL,
  FALLBACK_PERSONA,
  mk,
  RQUEUE,
  type Data,
  type SeedPersona,
} from "@/lib/mock-data";
import { LOCK_TTL, MIN, escalationOf, first, mAgo, replace, slaFor } from "@/lib/utils";
import { load, rank, type Ranked } from "@/lib/routing";
import { useAuth } from "@/hooks/use-auth";

export interface ToastItem {
  id: number;
  msg: string;
  sub?: string;
}

type ModalKind = "chat" | "refund" | "demand" | "course" | "member";

interface KFlowContext {
  data: Data;
  /** The signed-in user as seen by the mock data: the seeded admin slot. */
  me: string;
  toasts: ToastItem[];
  modal: ModalState;
  form: FormState;
  confirm: boolean;
  fresh: string | null;

  setConfirm: (v: boolean) => void;
  toast: (msg: string, sub?: string) => void;
  openModal: (k: ModalKind, id: string) => void;
  closeModal: () => void;
  goAndOpen: (path: string, k: ModalKind, id: string) => void;

  chatById: (id: string) => Chat | undefined;
  tk: (id: string) => Refund | undefined;
  dById: (id: string) => Demand | undefined;
  cById: (id: string) => Course | undefined;
  mById: (id: string) => Member | undefined;
  gById: (id: string) => import("@/lib/types").AudienceGroup | undefined;
  loadOf: (m: Member) => number;
  rankFor: (c: Chat, tried?: string[]) => Ranked[];
  slaOf: (c: Pick<Chat, "tags">) => number;
  rLock: (t: Refund) => "free" | "mine" | "other";

  escalate: (id: string) => void;
  grab: (id: string) => void;
  replyToChat: (id: string, text: string) => void;
  call: { chatId: string; startedAt: number } | null;
  startCall: (id: string) => void;
  endCall: (noAnswer?: boolean) => void;
  releaseChat: (id: string) => void;
  resolveChat: (id: string) => void;
  reopenChat: (id: string) => void;
  assignTo: (id: string, mid: string) => void;
  simChat: () => void;

  rclaim: (id: string) => void;
  rrelease: (id: string) => void;
  rtick: (id: string, i: number) => void;
  rmove: (id: string, to: Refund["st"]) => void;
  rreopen: (id: string) => void;
  rreject: (id: string) => void;
  simRefund: () => void;

  dStatus: (id: string, s: Demand["status"]) => void;
  dDismiss: (id: string) => void;
  startCourse: (id: string) => void;
  publishCourse: (id: string) => void;
  nudge: (id: string) => void;
  openNewCourse: () => void;
  saveCourse: () => void;

  toggleMember: (id: string) => void;
  editMember: (id: string) => void;
  saveMember: () => void;
  removeMember: (id: string) => void;
  fset: (k: string, v: unknown) => void;
  ftoggle: (v: string) => void;

  setSla: (tag: string, val: number) => void;
  addRule: (tag: string, sla: number) => void;
  removeRule: (tag: string) => void;
  setSetting: <K extends keyof Settings>(k: K, v: Settings[K]) => void;

  createGroup: (name: string, desc: string, kind: GroupKind) => void;
  addPerson: (groupId: string, name: string, phone: string) => void;
  removePerson: (groupId: string, memberId: string) => void;
  sendBroadcast: (groupIds: string[], subject: string, message: string) => void;

  addCourseFile: (courseId: string, name: string, kind: string) => void;
  removeCourseFile: (courseId: string, fileId: string) => void;
}

const Ctx = createContext<KFlowContext | null>(null);

export function useKFlow() {
  const ctx = useContext(Ctx);
  if (!ctx) throw new Error("useKFlow must be used inside KFlowProvider");
  return ctx;
}

export function KFlowProvider({ children }: { children: ReactNode }) {
  const router = useRouter();
  const { user } = useAuth();
  const [data, setData] = useState<Data>(createInitialData);
  const dataRef = useRef(data);
  // True once the hydration effect has read the saved theme from localStorage.
  const themeLoaded = useRef(false);

  const commit = (next: Data) => {
    dataRef.current = next;
    setData(next);
  };

  /* The demo identity is the signed-in user: the mock seeds replace the admin
     persona with the session name so locks, escalations and ownership all read
     as "yours". Before the session resolves (SSR, first paint) the seed
     persona stands in, then the data is rebuilt once the session is known. */
  const persona: SeedPersona = user
    ? { name: user.name.trim() || FALLBACK_PERSONA.name, email: user.email || FALLBACK_PERSONA.email }
    : FALLBACK_PERSONA;
  const me = persona.name;

  useEffect(() => {
    const next = createInitialData(Date.now(), persona);
    if (!themeLoaded.current) {
      // One-time load of the saved theme before the theme effect below can run.
      themeLoaded.current = true;
      try {
        const saved = window.localStorage.getItem("kflow.theme");
        if (saved === "light" || saved === "dark" || saved === "system") next.settings.theme = saved;
      } catch {
        /* ignore */
      }
    } else {
      // Re-seeds (identity change) must not clobber a theme the user picked.
      next.settings.theme = dataRef.current.settings.theme;
    }
    commit(next);
    // eslint-disable-next-line react-hooks/exhaustive-deps -- runs on session identity change
  }, [persona.name, persona.email]);

  /* Theme: "system" follows the OS, otherwise force light/dark. The hydration
     effect above runs first in the same commit, so dataRef already carries the
     saved choice by the time this effect applies it to <html>. */
  useEffect(() => {
    if (!themeLoaded.current) return;
    const root = document.documentElement;
    const mq = window.matchMedia("(prefers-color-scheme: dark)");
    const apply = () => {
      const theme = dataRef.current.settings.theme;
      root.classList.toggle("dark", theme === "dark" || (theme === "system" && mq.matches));
    };
    apply();
    try {
      window.localStorage.setItem("kflow.theme", dataRef.current.settings.theme);
    } catch {
      /* ignore */
    }
    mq.addEventListener("change", apply);
    return () => mq.removeEventListener("change", apply);
  }, [data.settings.theme]);

  const [toasts, setToasts] = useState<ToastItem[]>([]);
  const [modal, setModal] = useState<ModalState>(null);
  const [form, setForm] = useState<FormState>(null);
  const [confirm, setConfirm] = useState(false);
  const [fresh, setFresh] = useState<string | null>(null);

  const toastId = useRef(0);
  const simC = useRef(0);
  const simR = useRef(0);

  const toast = (msg: string, sub?: string) => {
    const id = ++toastId.current;
    setToasts((t) => [...t, { id, msg, sub }]);
    setTimeout(() => setToasts((t) => t.filter((x) => x.id !== id)), sub ? 5000 : 2600);
  };

  const openModal = (k: ModalKind, id: string) => {
    setConfirm(false);
    setForm(null);
    setModal({ k, id } as ModalState);
  };
  const closeModal = () => {
    setModal(null);
    setConfirm(false);
    setForm(null);
  };
  const goAndOpen = (path: string, k: ModalKind, id: string) => {
    router.push(path);
    openModal(k, id);
  };

  const chatById = (id: string) => data.chats.find((c) => c.id === id);
  const tk = (id: string) => data.tickets.find((t) => t.id === id);
  const dById = (id: string) => data.demand.find((d) => d.id === id);
  const cById = (id: string) => data.courses.find((c) => c.id === id);
  const mById = (id: string) => data.team.find((m) => m.id === id);
  const gById = (id: string) => data.groups.find((g) => g.id === id);
  const loadOf = (m: Member) => load(m, data.chats);
  const rankFor = (c: Chat, tried: string[] = []) => rank(c, data.team, data.chats, tried);
  const slaOf = (c: Pick<Chat, "tags">) => slaFor(c, data.rules);
  const rLock = (t: Refund): "free" | "mine" | "other" =>
    !t.lock ? "free" : t.lock.by === me ? "mine" : "other";
  function routeInData(d: Data, id: string, exclude: string[] = []): { data: Data; member: Member | null } {
    const c = d.chats.find((x) => x.id === id);
    if (!c) return { data: d, member: null };
    const tried = [...(c.tried || []), ...exclude];
    const pick = rank({ ...c, tried }, d.team, d.chats, tried).find((x) => !x.ex);
    const chat: Chat = {
      ...c,
      tried,
      status: "ESCALATED",
      owner: null,
      lock: null,
      notified: pick ? { to: pick.m.name, at: Date.now() } : null,
    };
    const event: LogEntry = pick
      ? escalationOf(chat, pick.m, slaFor(chat, d.rules))
      : {
          type: "escalation",
          to: "Nobody available",
          subj: `[${chat.priority}] ${chat.intent} · ${chat.name} (${chat.id})`,
          msg: `No active teammate matched ${chat.tags.join(", ") || "this chat"}. It stays in the escalation queue for anyone to grab.`,
          ts: Date.now(),
          ref: chat.id,
          sla: slaFor(chat, d.rules),
          state: "none",
        };
    return {
      data: { ...d, chats: replace(d.chats, chat), log: [event, ...d.log] },
      member: pick?.m ?? null,
    };
  }

  function routeChat(id: string, exclude: string[] = []): Member | null {
    const c = dataRef.current.chats.find((x) => x.id === id);
    const { data: next, member } = routeInData(dataRef.current, id, exclude);
    commit(next);
    if (!member) toast(`No one available for ${id}`, "Add or activate a teammate with matching skills");
    else if (c) toast(`Emailed ${member.name}`, `${c.intent} · ${c.name}`);
    return member;
  }

  /* ---------- conversations ---------- */
  const escalate = (id: string) => {
    const m = routeChat(id);
    if (m) closeModal();
  };

  const grab = (id: string) => {
    const d = dataRef.current;
    const c = d.chats.find((x) => x.id === id);
    if (!c) return;
    if (c.status === "ACTIVE" && c.owner !== me && !confirm) {
      setConfirm(true);
      return;
    }
    const prev = c.status === "ACTIVE" && c.owner !== me ? c.owner : null;
    const chat: Chat = {
      ...c,
      status: "ACTIVE",
      owner: me,
      lock: { at: Date.now() },
      notified: null,
      tr: [...c.tr, ["tm", `${me} joined the chat`]],
    };
    const log: LogEntry[] = d.settings.welcome
      ? [
          {
            type: "whatsapp",
            to: c.name,
            subj: "",
            msg: `Hi ${first(c.name)}, ${first(me)} from our team has joined this chat and will help you from here.`,
            ts: Date.now(),
            ref: c.id,
          },
          ...d.log,
        ]
      : d.log;
    if (c.status === "ESCALATED") {
      log.unshift({
        type: "escalation",
        to: me,
        subj: "",
        msg: `Picked up after escalation${c.notified ? ` · ${Math.max(1, mAgo(c.notified.at))} min after the email` : ""}. SLA ${slaFor(c, d.rules)} min.`,
        ts: Date.now(),
        ref: c.id,
        sla: slaFor(c, d.rules),
        state: "picked",
      });
    }
    commit({ ...d, chats: replace(d.chats, chat), log });
    setConfirm(false);
    toast(
      prev ? `Took over ${c.id} from ${prev}` : `You're handling ${c.id}`,
      "Continue the conversation in the Kipps.ai inbox"
    );
  };

  const releaseChat = (id: string) => {
    routeChat(id, [me]);
    closeModal();
  };

  const replyToChat = (id: string, text: string) => {
    const d = dataRef.current;
    const c = d.chats.find((x) => x.id === id);
    const msg = text.trim();
    if (!c || !msg) return;
    const chat: Chat = { ...c, tr: [...c.tr, ["tm", msg]] };
    commit({ ...d, chats: replace(d.chats, chat) });
    toast("Sent via Kipps.ai", `${c.name} · delivered on WhatsApp`);
  };

  const callState = useRef<{ chatId: string; startedAt: number } | null>(null);
  const [call, setCall] = useState<{ chatId: string; startedAt: number } | null>(null);
  const startCall = (chatId: string) => {
    const d = dataRef.current;
    const c = d.chats.find((x) => x.id === chatId);
    if (!c) return;
    if (!d.settings.voice.enabled) {
      toast("Voice routing is off", "Enable it in Settings → Kipps Voice");
      return;
    }
    callState.current = { chatId, startedAt: Date.now() };
    setCall(callState.current);
    toast(`Ringing ${c.name}…`, "Via Kipps Voice · your browser mic bridges to their phone");
  };

  const endCall = (noAnswer = false) => {
    const active = callState.current;
    callState.current = null;
    setCall(null);
    if (!active) return;
    const d = dataRef.current;
    const c = d.chats.find((x) => x.id === active.chatId);
    if (!c) return;
    const secs = Math.max(1, Math.round((Date.now() - active.startedAt) / 1000));
    const dur = `${Math.floor(secs / 60)}m ${String(secs % 60).padStart(2, "0")}s`;
    let chat: Chat = {
      ...c,
      tr: [
        ...c.tr,
        [
          "tm",
          noAnswer
            ? `Voice call — no answer after ${dur}. ${d.settings.voice.fallback ? "WhatsApp follow-up queued." : "Agent will retry later."}`
            : `Voice call connected via Kipps Voice · ${dur}. Summary and next steps saved to this chat.`,
        ] as Chat["tr"][number],
      ],
    };
    if (!noAnswer && c.status === "AI") {
      chat = { ...chat, status: "ACTIVE", owner: me, lock: { at: Date.now() } };
    }
    commit({
      ...d,
      chats: replace(d.chats, chat),
      log: [
        {
          type: "voice",
          to: c.name,
          subj: "",
          msg: noAnswer
            ? `No answer on the Kipps Voice call. ${d.settings.voice.fallback ? "WhatsApp follow-up queued." : "Agent will retry later."}`
            : `Voice call via Kipps Voice · summary and next steps saved to ${c.id}.`,
          ts: Date.now(),
          ref: c.id,
          dur,
        },
        ...d.log,
      ],
    });
    toast(
      noAnswer ? "No answer" : `Call ended · ${dur}`,
      noAnswer
        ? d.settings.voice.fallback
          ? "WhatsApp follow-up queued"
          : "Agent will retry later"
        : `${c.name} · summary saved to chat`
    );
  };

  const resolveChat = (id: string) => {
    const d = dataRef.current;
    const c = d.chats.find((x) => x.id === id);
    if (!c) return;
    const chat: Chat = { ...c, status: "RESOLVED", resolvedBy: c.owner ?? me, lock: null };
    const log: LogEntry[] = [
      {
        type: "whatsapp",
        to: c.name,
        subj: "",
        msg: `Thanks ${first(c.name)}, glad we could help. Rate this chat from 1 to 5 by replying with a number.`,
        ts: Date.now(),
        ref: c.id,
      },
      ...d.log,
    ];
    commit({ ...d, chats: replace(d.chats, chat), log });
    toast(`${c.id} resolved`, "Rating request sent on WhatsApp");
    closeModal();
  };

  const reopenChat = (id: string) => {
    const d = dataRef.current;
    const c = d.chats.find((x) => x.id === id);
    if (!c) return;
    commit({
      ...d,
      chats: replace(d.chats, { ...c, status: "ACTIVE", owner: me, lock: { at: Date.now() } }),
    });
    toast(`${c.id} reopened`);
  };

  const assignTo = (id: string, mid: string) => {
    const d = dataRef.current;
    const c = d.chats.find((x) => x.id === id);
    const m = d.team.find((x) => x.id === mid);
    if (!c || !m) return;
    const chat: Chat = {
      ...c,
      status: "ESCALATED",
      owner: null,
      lock: null,
      notified: { to: m.name, at: Date.now() },
    };
    commit({ ...d, chats: replace(d.chats, chat), log: [escalationOf(chat, m, slaFor(chat, d.rules)), ...d.log] });
    toast(`Emailed ${m.name}`, `${c.intent} · ${c.name}`);
    closeModal();
  };

  const simChat = () => {
    const d = dataRef.current;
    const t = CTPL[simC.current % CTPL.length];
    simC.current += 1;
    const id = `CH-${2109 + simC.current}`;
    const now = Date.now();
    let tickets = d.tickets;
    let demand = d.demand;
    const courses = d.courses;
    const links: Chat["links"] = [];

    if (t.refund !== undefined) {
      const rid = `RFD-${1050 + simC.current}`;
      tickets = [
        {
          id: rid,
          order: t.order,
          title: `Payment deducted, no access to ${t.course}`,
          name: t.name,
          email: "learner@example.com",
          date: "Dec 02",
          pay: "UPI",
          cat: "Duplicate charge",
          amt: 5499,
          prog: 0,
          st: "AI_TRIAGE",
          conf: 96,
          ts: now,
          lock: null,
          chat: id,
          sig: [
            ["Debit confirmed by bank, order not created"],
            [`Raised from chat ${id}`],
          ],
          chk: mk(0),
        },
        ...tickets,
      ];
      links.push({ k: "refund", id: rid });
    }

    if (t.demand) {
      const did = `DM-0${7 + simC.current}`;
      demand = [
        {
          id: did,
          topic: t.demand,
          cat: "Tech",
          mode: "Online",
          asks: 1,
          trend: 100,
          wait: 1,
          price: 3999,
          status: "detected",
          spark: [0, 0, 0, 0, 0, 0, 1],
          course: null,
          quotes: ["Do you have a UI/UX course for beginners?"],
          ai: "First ask. Needs more signals before it is worth building.",
        },
        ...demand,
      ];
      links.push({ k: "demand", id: did });
    }

    const chat: Chat = {
      id,
      name: t.name,
      phone: t.phone,
      title: t.title,
      summary: t.summary,
      tags: t.tags,
      intent: t.intent,
      sent: t.sent,
      priority: t.priority,
      status: "AI",
      conf: 92,
      course: t.course,
      order: t.order,
      lang: "English",
      ts: now,
      owner: null,
      lock: null,
      notified: null,
      sig: t.sig,
      links,
      tr: t.tr,
    };

    commit({ ...d, chats: [chat, ...d.chats], tickets, demand, courses });
    setFresh(id);
    setTimeout(() => setFresh(null), 1700);
    router.push("/chats");

    if (t.esc) {
      const m = routeChat(id);
      toast(`New chat ${id}`, m ? `AI tagged it ${t.tags.join(", ")} and emailed ${m.name}` : "AI tagged it but nobody is available");
    } else {
      toast(`New chat ${id}`, "AI is handling it and logged a demand signal");
    }
  };

  /* ---------- refunds ---------- */
  const rclaim = (id: string) => {
    const d = dataRef.current;
    const t = d.tickets.find((x) => x.id === id);
    if (!t) return;
    if (t.lock && t.lock.by !== me && !confirm) {
      setConfirm(true);
      return;
    }
    const prev = t.lock && t.lock.by !== me ? t.lock.by : null;
    commit({ ...d, tickets: replace(d.tickets, { ...t, lock: { by: me, at: Date.now() } }) });
    setConfirm(false);
    toast(prev ? `Took over ${t.id} from ${prev}` : `You're now reviewing ${t.id}`);
  };

  const rrelease = (id: string) => {
    const d = dataRef.current;
    const t = d.tickets.find((x) => x.id === id);
    if (!t) return;
    commit({ ...d, tickets: replace(d.tickets, { ...t, lock: null }) });
    setConfirm(false);
    toast(`Released ${t.id}`);
  };

  const rtick = (id: string, i: number) => {
    const d = dataRef.current;
    const t = d.tickets.find((x) => x.id === id);
    if (!t || rLock(t) !== "mine") return;
    const chk = t.chk.map((c, idx) => (idx === i ? { ...c, done: !c.done } : c));
    commit({ ...d, tickets: replace(d.tickets, { ...t, chk, lock: { by: me, at: Date.now() } }) });
  };

  function sendCust(t: Refund, msg: string, type: LogType = "whatsapp") {
    const d = dataRef.current;
    commit({
      ...d,
      log: [{ type, to: t.name, subj: "", msg, ts: Date.now(), ref: t.id }, ...d.log],
    });
    toast(`Message sent to ${first(t.name)}`, msg);
  }

  const rmove = (id: string, to: Refund["st"]) => {
    const d = dataRef.current;
    const t = d.tickets.find((x) => x.id === id);
    if (!t || rLock(t) !== "mine") return;
    const chk = to === "IN_PROCESS" ? t.chk.map((c) => ({ ...c, done: true })) : t.chk;
    const ticket: Refund = { ...t, st: to, lock: null, chk, ts: to === "IN_PROCESS" ? Date.now() : t.ts };
    commit({ ...d, tickets: replace(d.tickets, ticket) });
    if (to === "IN_PROCESS") {
      sendCust(
        ticket,
        `Hi ${first(t.name)}, your refund of ${"₹" + ticket.amt.toLocaleString("en-IN")} for ${ticket.order} is verified and processing. Expect an update in 2–4 hours.`
      );
    } else if (to === "COMPLETED") {
      sendCust(
        ticket,
        `Hi ${first(t.name)}, your refund of ${"₹" + ticket.amt.toLocaleString("en-IN")} for ${ticket.order} is complete and settled to ${ticket.pay}.`
      );
    } else {
      toast(`${t.id} sent to review`);
    }
    closeModal();
  };

  const rreopen = (id: string) => {
    const d = dataRef.current;
    const t = d.tickets.find((x) => x.id === id);
    if (!t) return;
    commit({
      ...d,
      tickets: replace(d.tickets, { ...t, st: "MANUAL_REVIEW", lock: { by: me, at: Date.now() } }),
    });
    toast(`${t.id} reopened`);
  };

  const rreject = (id: string) => {
    const d = dataRef.current;
    const t = d.tickets.find((x) => x.id === id);
    if (!t || rLock(t) !== "mine") return;
    commit({ ...d, tickets: d.tickets.filter((x) => x.id !== id) });
    sendCust(
      t,
      `Hi ${first(t.name)}, after review of ${t.order}, we couldn't approve refund request ${t.id} under our refund policy.`,
      "email"
    );
    closeModal();
  };

  const simRefund = () => {
    const d = dataRef.current;
    const s = RQUEUE[simR.current % RQUEUE.length];
    simR.current += 1;
    const ticket: Refund = {
      id: `RFD-${1060 + simR.current}`,
      order: s.order,
      title: s.title,
      name: s.name,
      email: s.email,
      date: s.date,
      pay: s.pay,
      cat: s.cat,
      amt: s.amt,
      prog: s.prog,
      st: s.st ?? "AI_TRIAGE",
      conf: s.conf,
      ts: Date.now(),
      lock: null,
      chat: s.chat === "__sim" ? null : s.chat,
      sig: s.sig,
      chk: mk(0),
    };
    commit({ ...d, tickets: [ticket, ...d.tickets] });
    setFresh(ticket.id);
    setTimeout(() => setFresh(null), 1700);
    router.push("/refunds");
    toast(`New claim ${ticket.id}`, `${ticket.name} · ₹${ticket.amt.toLocaleString("en-IN")}`);
  };

  /* ---------- demand / courses ---------- */
  const dStatus = (id: string, s: Demand["status"]) => {
    const d = dataRef.current;
    const item = d.demand.find((x) => x.id === id);
    if (!item) return;
    commit({ ...d, demand: replace(d.demand, { ...item, status: s }) });
    toast(item.topic, `Moved to ${s}`);
  };

  const dDismiss = (id: string) => {
    const d = dataRef.current;
    commit({ ...d, demand: d.demand.filter((x) => x.id !== id) });
    toast("Signal dismissed");
    closeModal();
  };

  const startCourse = (id: string) => {
    const d = dataRef.current;
    const item = d.demand.find((x) => x.id === id);
    if (!item) return;
    setConfirm(false);
    setForm({
      k: "course",
      draft: {
        title: item.topic,
        cat: item.cat,
        mode: item.mode,
        price: item.price,
        modules: 8,
        desc: item.ai,
        demand: id,
      },
    });
    setModal({ k: "course", id: "new" });
  };

  const publishCourse = (cid: string) => {
    const d = dataRef.current;
    const c = d.courses.find((x) => x.id === cid);
    if (!c) return;
    const demand = d.demand.find((x) => x.course === cid || x.id === c.demand);
    let log = d.log;
    if (demand) {
      log = [
        {
          type: "broadcast",
          to: `${demand.wait} waitlisted learners`,
          subj: `${c.title} is live`,
          msg: `New ${c.mode.toLowerCase()} course live: ${c.title} at ₹${c.price.toLocaleString("en-IN")}. Tap to enrol. WhatsApp + email queued.`,
          ts: Date.now(),
          ref: demand.id,
        },
        ...log,
      ];
    }
    commit({
      ...d,
      courses: replace(d.courses, { ...c, status: "Live" }),
      demand: demand ? replace(d.demand, { ...demand, status: "live", course: cid }) : d.demand,
      log,
    });
    toast(`${c.title} is live`, demand ? `Notifying ${demand.wait} people on the waitlist` : undefined);
    closeModal();
  };

  const nudge = (cid: string) => {
    const d = dataRef.current;
    const c = d.courses.find((x) => x.id === cid);
    if (!c) return;
    commit({
      ...d,
      log: [
        {
          type: "broadcast",
          to: `${c.stalled} stalled learners`,
          subj: `Nudge: ${c.title}`,
          msg: `Hi, you're ${Math.round(c.prog)}% through ${c.title}. Pick up where you left off. Your next module is waiting.`,
          ts: Date.now(),
          ref: c.id,
        },
        ...d.log,
      ],
    });
    toast(`Nudge queued for ${c.stalled} learners`, "WhatsApp reminder, no spam within 7 days");
  };

  const openNewCourse = () => {
    setConfirm(false);
    setForm({
      k: "course",
      draft: { title: "", cat: "Tech", mode: "Online", price: 3999, modules: 8, desc: "", demand: null },
    });
    setModal({ k: "course", id: "new" });
  };

  const saveCourse = () => {
    if (!form || form.k !== "course") return;
    const draft = form.draft;
    if (!draft.title.trim()) {
      toast("Give the course a title.");
      return;
    }
    const d = dataRef.current;
    const id = `CRS-${String(d.courses.length + 1).padStart(2, "0")}`;
    const course: Course = {
      id,
      title: draft.title.trim(),
      cat: draft.cat,
      mode: draft.mode,
      price: Number(draft.price) || 0,
      status: "Draft",
      enrolled: 0,
      prog: 0,
      comp: 0,
      rating: 0,
      modules: Number(draft.modules) || 1,
      drop: { m: 1, name: "" },
      dist: [0, 0, 0, 0],
      stalled: 0,
      demand: draft.demand || null,
    };
    const demand = draft.demand
      ? d.demand.map((x) => (x.id === draft.demand ? { ...x, status: "building" as const, course: id } : x))
      : d.demand;
    commit({ ...d, courses: [...d.courses, course], demand });
    toast(`Draft created: ${course.title}`, "Publish it when content is ready");
    setForm(null);
    closeModal();
    router.push("/courses");
  };

  /* ---------- team ---------- */
  const toggleMember = (id: string) => {
    let d = dataRef.current;
    const m = d.team.find((x) => x.id === id);
    if (!m) return;
    if (m.name !== me) {
      toast(`Only ${first(m.name)} can flip their own switch`, "You can see their load and skills, but not change them");
      return;
    }

    if (m.status === "active") {
      d = { ...d, team: replace(d.team, { ...m, status: "inactive", away: m.away || "Marked inactive" }) };
      const waiting = d.chats.filter((c) => c.status === "ESCALATED" && c.notified?.to === m.name);
      for (const c of waiting) d = routeInData(d, c.id, [m.name]).data;
      const owned = d.chats.filter((c) => c.status === "ACTIVE" && c.owner === m.name).length;
      commit(d);
      toast(
        `${m.name} is inactive`,
        (waiting.length ? `Re-routed ${waiting.length} waiting chat${waiting.length > 1 ? "s" : ""}. ` : "") +
          (owned ? `${owned} active chat${owned > 1 ? "s" : ""} still with them.` : "No new escalations will reach them.")
      );
    } else {
      commit({ ...d, team: replace(d.team, { ...m, status: "active", away: "" }) });
      toast(`${m.name} is active`, "Back in the routing pool");
    }
  };

  const editMember = (id: string) => {
    const d = dataRef.current;
    const m = d.team.find((x) => x.id === id);
    const draft = m
      ? { name: m.name, email: m.email, role: m.role, skills: [...m.skills], cap: m.cap, status: m.status, away: m.away }
      : { name: "", email: "", role: "Support", skills: [], cap: 6, status: "active" as const, away: "" };
    setConfirm(false);
    setForm({ k: "member", id, draft });
    setModal({ k: "member", id });
  };

  const saveMember = () => {
    if (!form || form.k !== "member") return;
    const d = form.draft;
    if (!d.name.trim() || !/^\S+@\S+\.\S+$/.test(d.email)) {
      toast("Add a name and a valid email.", "Escalations are sent there.");
      return;
    }
    if (!d.skills.length) {
      toast("Pick at least one skill.", "Routing needs it to know what to send.");
      return;
    }
    const current = dataRef.current;
    if (form.id === "new") {
      const hues = ["#0C66E4", "#6E5DC6", "#1F845A", "#B65C02", "#C9372C", "#42526E"];
      const member: Member = {
        id: `M${current.team.length + 1 + Math.floor(Math.random() * 90)}`,
        name: d.name.trim(),
        email: d.email.trim(),
        role: d.role,
        skills: d.skills,
        status: d.status,
        away: d.status === "active" ? "" : d.away,
        cap: Number(d.cap) || 5,
        rating: 0,
        resp: "n/a",
        done: 0,
        hue: hues[current.team.length % hues.length],
      };
      commit({ ...current, team: [...current.team, member] });
      toast(`${member.name} added`, "Invite email sent. They are in the routing pool now.");
    } else {
      const member = current.team.find((x) => x.id === form.id);
      if (!member) return;
      commit({
        ...current,
        team: replace(current.team, {
          ...member,
          name: d.name.trim(),
          email: d.email.trim(),
          role: d.role,
          skills: d.skills,
          cap: Number(d.cap) || 5,
          status: d.status,
          away: d.status === "active" ? "" : d.away,
        }),
      });
      toast(`Saved ${d.name.trim()}`);
    }
    setForm(null);
    closeModal();
  };

  const removeMember = (id: string) => {
    const d = dataRef.current;
    const m = d.team.find((x) => x.id === id);
    commit({ ...d, team: d.team.filter((x) => x.id !== id) });
    toast(`${m?.name ?? "Member"} removed`);
    setForm(null);
    closeModal();
  };

  const fset = (k: string, v: unknown) => {
    setForm((prev) => {
      if (!prev) return prev;
      if (prev.k === "course") return { ...prev, draft: { ...prev.draft, [k]: v } } as FormState;
      return { ...prev, draft: { ...prev.draft, [k]: v } } as FormState;
    });
  };

  const ftoggle = (v: string) => {
    setForm((prev) => {
      if (!prev || prev.k !== "member") return prev;
      const skills = prev.draft.skills.includes(v)
        ? prev.draft.skills.filter((x) => x !== v)
        : [...prev.draft.skills, v];
      return { ...prev, draft: { ...prev.draft, skills } };
    });
  };

  const setSla = (tag: string, val: number) => {
    const d = dataRef.current;
    const sla = Math.max(1, val || 1);
    commit({ ...d, rules: d.rules.map((r) => (r.tag === tag ? { ...r, sla } : r)) });
    toast(`SLA for ${tag} set to ${sla} min`);
  };

  const addRule = (tag: string, sla: number) => {
    const d = dataRef.current;
    const t = tag.trim();
    if (!t) return;
    if (d.rules.some((r) => r.tag.toLowerCase() === t.toLowerCase())) {
      toast(`${t} already exists`, "Pick a different topic name");
      return;
    }
    commit({ ...d, rules: [...d.rules, { tag: t, sla: Math.max(1, sla || 15) }] });
    toast(`Topic ${t} added`, `SLA ${Math.max(1, sla || 15)} min · AI will tag new chats with it`);
  };

  const removeRule = (tag: string) => {
    const d = dataRef.current;
    commit({ ...d, rules: d.rules.filter((r) => r.tag !== tag) });
    toast(`Tag ${tag} removed`, "Chats already tagged keep their tags");
  };

  const setSetting = <K extends keyof Settings>(k: K, v: Settings[K]) => {
    const d = dataRef.current;
    commit({ ...d, settings: { ...d.settings, [k]: v } });
  };

  /* ---------- audience groups / broadcast ---------- */
  const createGroup = (name: string, desc: string, kind: GroupKind) => {
    const d = dataRef.current;
    const trimmed = name.trim();
    if (!trimmed) {
      toast("Give the group a name");
      return;
    }
    const group = {
      id: `GR-${String(d.groups.length + 1).padStart(2, "0")}`,
      name: trimmed,
      desc: desc.trim() || "No description yet",
      kind,
      auto: false,
      source: "Manual",
      members: [],
      ts: Date.now(),
    };
    commit({ ...d, groups: [group, ...d.groups] });
    toast(`Group ${group.name} created`, "Add people to it from the members panel");
  };

  const addPerson = (groupId: string, name: string, phone: string) => {
    const d = dataRef.current;
    const g = d.groups.find((x) => x.id === groupId);
    const trimmed = name.trim();
    if (!g || !trimmed) {
      toast("Pick a group and add a name");
      return;
    }
    const member = {
      id: `${g.id}-m${g.members.length + 1}-${Date.now() % 10000}`,
      name: trimmed,
      phone: phone.trim() || "—",
      email: "",
      source: "Manual",
    };
    commit({
      ...d,
      groups: replace(d.groups, { ...g, members: [...g.members, member] }),
    });
    toast(`${member.name} added to ${g.name}`);
  };

  const removePerson = (groupId: string, memberId: string) => {
    const d = dataRef.current;
    const g = d.groups.find((x) => x.id === groupId);
    const m = g?.members.find((x) => x.id === memberId);
    if (!g || !m) return;
    commit({
      ...d,
      groups: replace(d.groups, { ...g, members: g.members.filter((x) => x.id !== memberId) }),
    });
    toast(`${m.name} removed from ${g.name}`, "They can be added again any time");
  };

  const sendBroadcast = (groupIds: string[], subject: string, message: string) => {    const d = dataRef.current;
    const gs = d.groups.filter((g) => groupIds.includes(g.id));
    if (!gs.length) {
      toast("Pick at least one group");
      return;
    }
    if (!message.trim()) {
      toast("Write the message first");
      return;
    }
    const total = gs.reduce((n, g) => n + g.members.length, 0);
    const now = Date.now();
    const entries: LogEntry[] = gs.map((g, i) => ({
      type: "broadcast",
      to: `${g.members.length} people · ${g.name}`,
      subj: subject.trim() || g.name,
      msg: message.trim(),
      ts: now - i,
      ref: g.id,
    }));
    commit({ ...d, log: [...entries.reverse(), ...d.log] });
    toast(`Broadcast queued to ${total} people`, `${gs.length} group${gs.length > 1 ? "s" : ""} · WhatsApp + email`);
  };

  /* ---------- background timer ---------- */
  useEffect(() => {
    const timer = setInterval(() => {
      let d = dataRef.current;
      let changed = false;
      const events: [string, string?][] = [];

      for (const c of [...d.chats]) {
        if (c.status === "ACTIVE" && c.owner !== me && c.lock && Date.now() - c.lock.at > LOCK_TTL) {
          const o = c.owner ?? "";
          d = routeInData(d, c.id, [o]).data;
          changed = true;
          events.push([`${c.id} released`, `${o} was idle, re-routed`]);
        } else if (
          d.settings.reroute &&
          c.status === "ESCALATED" &&
          c.notified &&
          Date.now() - c.notified.at > slaFor(c, d.rules) * MIN
        ) {
          const o = c.notified.to;
          const res = routeInData(d, c.id, [o]);
          d = res.data;
          changed = true;
          events.push([
            `${c.id}: no pickup from ${o}`,
            res.member ? `Re-routed to ${res.member.name}` : "Nobody else available",
          ]);
        }
      }

      const tickets = d.tickets.map((t) =>
        t.lock && t.lock.by !== me && Date.now() - t.lock.at > LOCK_TTL ? { ...t, lock: null } : t
      );
      if (tickets.some((t, i) => t !== d.tickets[i])) {
        d = { ...d, tickets };
        changed = true;
      }
      if (changed) {
        commit(d);
        events.forEach(([a, b]) => toast(a, b));
      }
    }, 30_000);
    return () => clearInterval(timer);
  }, [me]);

  /* ---------- course knowledge (RAG) ---------- */
  const addCourseFile = (courseId: string, name: string, kind: string) => {
    const d = dataRef.current;
    const c = d.courses.find((x) => x.id === courseId);
    const trimmed = name.trim();
    if (!c || !trimmed) {
      toast("Pick a file name first");
      return;
    }
    const file = {
      id: `f${Date.now() % 100000}`,
      name: trimmed.endsWith(".pdf") || trimmed.includes(".") ? trimmed : `${trimmed}.pdf`,
      kind,
      size: `${(120 + Math.floor(Math.random() * 2200)).toLocaleString("en-IN")} KB`,
      chunks: 0,
      status: "pending" as const,
    };
    const files = [...(c.files ?? []), file];
    commit({ ...d, courses: replace(d.courses, { ...c, files }) });
    toast(`${file.name} queued for indexing`, "Chunks will be searchable by the AI in a moment");
    setTimeout(() => {
      const cur = dataRef.current.courses.find((x) => x.id === courseId);
      if (!cur) return;
      const done = (cur.files ?? []).map((f) => (f.id === file.id ? { ...f, status: "indexed" as const, chunks: 8 + Math.floor(Math.random() * 90) } : f));
      commit({ ...dataRef.current, courses: replace(dataRef.current.courses, { ...cur, files: done }) });
    }, 1400);
  };

  const removeCourseFile = (courseId: string, fileId: string) => {
    const d = dataRef.current;
    const c = d.courses.find((x) => x.id === courseId);
    if (!c) return;
    const f = (c.files ?? []).find((x) => x.id === fileId);
    commit({ ...d, courses: replace(d.courses, { ...c, files: (c.files ?? []).filter((x) => x.id !== fileId) }) });
    toast(`${f?.name ?? "File"} removed`, "Its chunks are no longer used for answers");
  };

  const value: KFlowContext = {
    data,
    me,
    toasts,
    modal,
    form,
    confirm,
    fresh,
    setConfirm,
    toast,
    openModal,
    closeModal,
    goAndOpen,
    chatById,
    tk,
    dById,
    cById,
    mById,
    gById,
    loadOf,
    rankFor,
    slaOf,
    rLock,
    escalate,
    grab,
    replyToChat,
    call,
    startCall,
    endCall,
    releaseChat,
    resolveChat,
    reopenChat,
    assignTo,
    simChat,
    rclaim,
    rrelease,
    rtick,
    rmove,
    rreopen,
    rreject,
    simRefund,
    dStatus,
    dDismiss,
    startCourse,
    publishCourse,
    nudge,
    openNewCourse,
    saveCourse,
    toggleMember,
    editMember,
    saveMember,
    removeMember,
    fset,
    ftoggle,
    setSla,
    addRule,
    removeRule,
    setSetting,
    createGroup,
    addPerson,
    removePerson,
    sendBroadcast,
    addCourseFile,
    removeCourseFile,
  };

  return <Ctx.Provider value={value}>{children}</Ctx.Provider>;
}
