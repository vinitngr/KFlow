"use client";

import { createContext, useCallback, useContext, useEffect, useRef, useState, type ReactNode } from "react";
import { actOnRefund, createRefund, listRefunds, type RefundCommand, type RefundInput, type RefundRecord } from "@/lib/refunds-api";

interface RefundContext {
  refunds: RefundRecord[]; loading: boolean; error: string | null;
  refresh: () => Promise<void>;
  create: (payload: RefundInput) => Promise<RefundRecord>;
  act: (id: string, payload: RefundCommand) => Promise<RefundRecord>;
}
const Context = createContext<RefundContext | null>(null);
export function RefundProvider({ children }: { children: ReactNode }) {
  const [refunds, setRefunds] = useState<RefundRecord[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const generation = useRef(0);
  const refresh = useCallback(async () => {
    const token = ++generation.current;
    try {
      const result = await listRefunds();
      if (token === generation.current) { setRefunds(result.refunds); setError(null); }
    } catch (err) {
      if (token === generation.current) setError(err instanceof Error ? err.message : "Refund API unavailable");
    } finally { if (token === generation.current) setLoading(false); }
  }, []);
  useEffect(() => {
    void refresh();
    const timer = setInterval(() => { if (!document.hidden) void refresh(); }, 15000);
    const onFocus = () => void refresh();
    window.addEventListener("focus", onFocus);
    return () => { clearInterval(timer); window.removeEventListener("focus", onFocus); generation.current++; };
  }, [refresh]);
  function merge(row: RefundRecord) {
    generation.current++;
    setRefunds(current => [row, ...current.filter(r => r.id !== row.id)].sort((a, b) =>
      b.updatedAt.localeCompare(a.updatedAt) || b.createdAt.localeCompare(a.createdAt),
    ));
  }
  async function create(payload: RefundInput) { const row = await createRefund(payload); merge(row); return row; }
  async function act(id: string, payload: RefundCommand) {
    try { const row = await actOnRefund(id, payload); merge(row); return row; }
    catch (err) { await refresh(); throw err; }
  }
  return <Context.Provider value={{ refunds, loading, error, refresh, create, act }}>{children}</Context.Provider>;
}
export function useRefunds() {
  const context = useContext(Context);
  if (!context) throw new Error("RefundProvider is required");
  return context;
}
