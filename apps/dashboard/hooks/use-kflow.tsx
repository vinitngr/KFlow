"use client";

import { Suspense, createContext, useCallback, useContext, useEffect, useRef, useState, type ReactNode } from "react";
import { usePathname, useRouter, useSearchParams } from "next/navigation";
import type {
  Course,
  Demand,
  DemandDay,
  GroupKind,
  LogEntry,
  Refund,
  Settings,
} from "@/lib/types";
import {
  createInitialData,
  FALLBACK_PERSONA,
  mk,
  RQUEUE,
  type Data,
  type SeedPersona,
} from "@/lib/mock-data";
import { first, replace } from "@/lib/utils";
import { useAuth } from "@/hooks/use-auth";
import { useCourseSlice, type CourseActions } from "@/hooks/kflow/use-course-slice";
import { deleteDemand, listDemand, updateDemandStatus } from "@/lib/demand-api";

export interface ToastItem {
  id: number;
  msg: string;
  sub?: string;
}

type ModalKind = "refund" | "demand";

interface KFlowContext {
  data: Data;
  /** The signed-in user as seen by the seeded refund board. */
  me: string;
  toasts: ToastItem[];
  modal: ModalState;
  confirm: boolean;
  fresh: string | null;
  courseActions: CourseActions;
  demandDaily: DemandDay[];

  setConfirm: (v: boolean) => void;
  toast: (msg: string, sub?: string) => void;
  openModal: (k: ModalKind, id: string) => void;
  closeModal: () => void;
  goAndOpen: (path: string, k: ModalKind, id: string) => void;

  tk: (id: string) => Refund | undefined;
  dById: (id: string) => Demand | undefined;
  cById: (id: string) => Course | undefined;
  rLock: (t: Refund) => "free" | "mine" | "other";

  rclaim: (id: string) => void;
  rrelease: (id: string) => void;
  rtick: (id: string, i: number) => void;
  rmove: (id: string, to: Refund["st"]) => void;
  rreopen: (id: string) => void;
  rreject: (id: string) => void;
  simRefund: () => void;

  dStatus: (id: string, s: Demand["status"]) => Promise<void>;
  dDismiss: (id: string) => Promise<void>;

  setSetting: <K extends keyof Settings>(k: K, v: Settings[K]) => void;

  createGroup: (name: string, desc: string, kind: GroupKind) => void;
  addPerson: (groupId: string, name: string, phone: string) => void;
  removePerson: (groupId: string, memberId: string) => void;
  sendBroadcast: (groupIds: string[], subject: string, message: string) => void;
}

import type { ModalState } from "@/lib/types";

const Ctx = createContext<KFlowContext | null>(null);

export function useKFlow() {
  const ctx = useContext(Ctx);
  if (!ctx) throw new Error("useKFlow must be used inside KFlowProvider");
  return ctx;
}

export function KFlowProvider({ children }: { children: ReactNode }) {
  const router = useRouter();
  const pathname = usePathname();
  const { user, ready } = useAuth();
  const userId = user?.id ?? null;
  const [data, setData] = useState<Data>(createInitialData);
  const [demandDaily, setDemandDaily] = useState<DemandDay[]>([]);
  const dataRef = useRef(data);
  // True once the hydration effect has read the saved theme from localStorage.
  const themeLoaded = useRef(false);

  const commit = (next: Data) => {
    dataRef.current = next;
    setData(next);
  };

  async function refreshDemand(): Promise<void> {
    const feed = await listDemand();
    commit({ ...dataRef.current, demand: feed.demand });
    setDemandDaily(feed.summary.daily ?? []);
  }

  /* Demand radar comes from the FastAPI demand module. Wait for the auth
     session so a mount on /login does not cache a 401 and leave demand empty
     after the client-side redirect, and retry once on a brief API restart. */
  useEffect(() => {
    if (!ready || !userId) return;
    let cancelled = false;
    async function hydrate(attempt: number): Promise<void> {
      try {
        const feed = await listDemand();
        if (cancelled) return;
        commit({ ...dataRef.current, demand: feed.demand });
        setDemandDaily(feed.summary.daily ?? []);
      } catch {
        if (cancelled) return;
        if (attempt === 0) setTimeout(() => void hydrate(1), 1200);
      }
    }
    void hydrate(0);
    return () => {
      cancelled = true;
    };
  }, [ready, userId]);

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
      // Re-seeds (identity change) must not clobber a theme the user picked
      // or drop server-owned collections that were already hydrated.
      next.settings.theme = dataRef.current.settings.theme;
    }
    next.demand = dataRef.current.demand;
    next.courses = dataRef.current.courses;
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
  const [confirm, setConfirm] = useState(false);
  const [fresh, setFresh] = useState<string | null>(null);

  const toastId = useRef(0);
  const simR = useRef(0);

  const toast = (msg: string, sub?: string) => {
    const id = ++toastId.current;
    setToasts((t) => [...t, { id, msg, sub }]);
    setTimeout(() => setToasts((t) => t.filter((x) => x.id !== id)), sub ? 5000 : 2600);
  };

  const openModal = (k: ModalKind, id: string) => {
    setConfirm(false);
    setModal({ k, id } as ModalState);
    if (k === "refund") {
      const params = new URLSearchParams(window.location.search);
      params.set("id", id);
      router.replace(`${pathname}?${params.toString()}`, { scroll: false });
    }
  };
  const closeModal = () => {
    if (modal?.k === "refund") {
      const params = new URLSearchParams(window.location.search);
      params.delete("id");
      const qs = params.toString();
      router.replace(qs ? `${pathname}?${qs}` : pathname, { scroll: false });
    }
    setModal(null);
    setConfirm(false);
  };
  const goAndOpen = (path: string, k: ModalKind, id: string) => {
    router.push(path);
    openModal(k, id);
  };

  const syncRefundDeepLink = useCallback((refundId: string | null) => {
    if (refundId) {
      setModal((current) =>
        current?.k === "refund" && current.id === refundId
          ? current
          : ({ k: "refund", id: refundId } as ModalState),
      );
      return;
    }
    setModal((current) => (current?.k === "refund" ? null : current));
  }, []);

  const tk = (id: string) => data.tickets.find((t) => t.id === id);
  const dById = (id: string) => data.demand.find((d) => d.id === id);
  const cById = (id: string) => data.courses.find((c) => c.id === id);
  const rLock = (t: Refund): "free" | "mine" | "other" =>
    !t.lock ? "free" : t.lock.by === me ? "mine" : "other";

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

  const rmove = (id: string, to: Refund["st"]) => {
    const d = dataRef.current;
    const t = d.tickets.find((x) => x.id === id);
    if (!t || rLock(t) !== "mine") return;
    const chk = to === "IN_PROCESS" ? t.chk.map((c) => ({ ...c, done: true })) : t.chk;
    const ticket: Refund = { ...t, st: to, lock: null, chk, ts: to === "IN_PROCESS" ? Date.now() : t.ts };
    commit({ ...d, tickets: replace(d.tickets, ticket) });
    const message =
      to === "COMPLETED" ? `${t.id} marked settled` : to === "IN_PROCESS" ? `${t.id} is processing` : `${t.id} sent to review`;
    toast(message);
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
    toast(`${t.id} declined`);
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
  const dStatus = async (id: string, s: Demand["status"]) => {
    const item = dataRef.current.demand.find((x) => x.id === id);
    try {
      await updateDemandStatus(id, s);
      await refreshDemand();
      toast(item?.topic ?? "Demand", `Moved to ${s}`);
    } catch {
      toast("Could not update demand", "Check that the KFlow API is running, then retry.");
    }
  };

  const dDismiss = async (id: string) => {
    try {
      await deleteDemand(id);
      await refreshDemand();
      toast("Signal dismissed");
      closeModal();
    } catch {
      toast("Could not dismiss demand", "Check that the KFlow API is running, then retry.");
    }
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

  const sendBroadcast = (groupIds: string[], subject: string, message: string) => {
    const d = dataRef.current;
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

  /* ---------- refund lock expiry ---------- */
  useEffect(() => {
    const timer = setInterval(() => {
      const d = dataRef.current;
      const tickets = d.tickets.map((t) =>
        t.lock && t.lock.by !== me && Date.now() - t.lock.at > 10 * 60 * 1000 ? { ...t, lock: null } : t
      );
      if (tickets.some((t, i) => t !== d.tickets[i])) {
        commit({ ...d, tickets });
      }
    }, 30_000);
    return () => clearInterval(timer);
  }, [me]);

  const courseActions = useCourseSlice({ dataRef, commit, toast, hydrated: ready && Boolean(userId), identity: userId });

  const value: KFlowContext = {
    data,
    me,
    toasts,
    modal,
    confirm,
    fresh,
    courseActions,
    demandDaily,
    setConfirm,
    toast,
    openModal,
    closeModal,
    goAndOpen,
    tk,
    dById,
    cById,
    rLock,
    rclaim,
    rrelease,
    rtick,
    rmove,
    rreopen,
    rreject,
    simRefund,
    dStatus,
    dDismiss,
    setSetting,
    createGroup,
    addPerson,
    removePerson,
    sendBroadcast,
  };

  return (
    <Ctx.Provider value={value}>
      <Suspense fallback={null}>
        <RefundDeepLink onRefundId={syncRefundDeepLink} />
      </Suspense>
      {children}
    </Ctx.Provider>
  );
}

/** Reads `?id=` on the refunds page and opens that ticket. Isolated inside
 * Suspense because useSearchParams opts its subtree out of static prerender. */
function RefundDeepLink({ onRefundId }: { onRefundId: (id: string | null) => void }) {
  const pathname = usePathname();
  const searchParams = useSearchParams();

  useEffect(() => {
    if (pathname === "/refunds") onRefundId(searchParams.get("id"));
  }, [pathname, searchParams, onRefundId]);

  return null;
}
